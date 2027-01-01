"""
Cầu nối tích hợp Dữ liệu Thật Liên Nhóm (Team Real-Data Bridge — Đỗ Lê Hân / feature/backend).

Kết nối trực tiếp dữ liệu thật từ cả 2 nhánh của nhóm:
1. Nguyễn Thanh Hiền (`feature/rag` — 1_Hien_feature_rag.zip):
   - 20 văn bản pháp luật Việt Nam thật đã làm sạch (`data/legal_documents/*.txt` hoặc `backend/data_bundle/legal_documents/*.txt`)
   - Pipeline `rag.truy_xuat.tim_kiem` / `rag.pipeline.parse_legal_document_file` + `chunk_legal_document`
2. Đặng Thị Ngọc Ánh (`feature/agent` — legal-law-assistant-feature-agent.zip):
   - `agent.runner.LegalAssistantAgent` (LangGraph StateGraph + Citation Validator + Self-Correction)
   - Danh mục 27 văn bản pháp luật chính thức (`legal_catalog.json`: DS01..DS08, GT01..GT07, GD01..GD08, LD01..LD04)
   - 63 đoạn điều luật cấu trúc thật (`legal_corpus_seed.json`)
   - 60 câu hỏi kiểm thử Ground-Truth 5 mức độ (`eval_questions.json`)
"""

from __future__ import annotations

import json
import logging
import os
import re
from contextvars import ContextVar
from datetime import date, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

try:
    from dotenv import load_dotenv

    load_dotenv()
except Exception:
    pass

logger = logging.getLogger(__name__)

BACKEND_ROOT = Path(__file__).resolve().parents[1]
_CACHE: dict[str, Any] = {}
_LLM_RUNTIME_STATE: dict[str, Any] = {"status": "unverified", "last_error": None}


def record_llm_runtime_state(ok: bool, error: str | None = None) -> None:
    """Ghi nhận trạng thái gọi LLM thực tế (không bao giờ kết luận LIVE chỉ từ biến môi trường)."""
    _LLM_RUNTIME_STATE["status"] = "live" if ok else "degraded"
    _LLM_RUNTIME_STATE["last_error"] = None if ok else (error or "LLMError")


def get_llm_runtime_state() -> dict[str, Any]:
    return dict(_LLM_RUNTIME_STATE)


def _tokenize(text: str) -> set[str]:
    tokens = set(re.findall(r"[0-9A-Za-zÀ-ỹ]{2,}", (text or "").lower()))
    stop = {
        "của", "và", "các", "những", "được", "trong", "theo", "tại", "về",
        "cho", "với", "khi", "nếu", "thì", "một", "như", "này", "đó", "là",
        "có", "không", "hay", "hoặc", "nhưng", "phải", "quy", "định", "pháp", "luật",
    }
    return {t for t in tokens if t not in stop}


def _find_repo_root() -> Path:
    for parent in [BACKEND_ROOT.parent, Path.cwd()]:
        if (parent / "data").exists() or (parent / "agent").exists() or (parent / "rag").exists():
            return parent
    return Path.cwd()


def _resolve_agent_data_dir() -> Path:
    root = _find_repo_root()
    candidates = [
        root / "agent" / "data",
        BACKEND_ROOT / "data_bundle" / "agent_data",
    ]
    for p in candidates:
        if p.exists() and (p / "legal_catalog.json").exists():
            return p
    return BACKEND_ROOT / "data_bundle" / "agent_data"


def _resolve_rag_docs_dir() -> Path:
    root = _find_repo_root()
    candidates = [
        root / "data" / "legal_documents",
        BACKEND_ROOT / "data_bundle" / "legal_documents",
    ]
    for p in candidates:
        if p.exists() and any(f.suffix.lower() == ".txt" for f in p.iterdir() if f.is_file()):
            return p
    return BACKEND_ROOT / "data_bundle" / "legal_documents"


def get_team_catalog() -> list[dict[str, Any]]:
    if "catalog" not in _CACHE:
        fp = _resolve_agent_data_dir() / "legal_catalog.json"
        _CACHE["catalog"] = json.loads(fp.read_text(encoding="utf-8")) if fp.exists() else []
    return _CACHE["catalog"]


def get_team_eval_questions(category: str | None = None, domain: str | None = None) -> list[dict[str, Any]]:
    if "eval_questions" not in _CACHE:
        fp = _resolve_agent_data_dir() / "eval_questions.json"
        _CACHE["eval_questions"] = json.loads(fp.read_text(encoding="utf-8")) if fp.exists() else []
    rows: list[dict[str, Any]] = _CACHE["eval_questions"]
    if category:
        rows = [r for r in rows if str(r.get("category", "")).lower() == category.lower()]
    if domain:
        rows = [r for r in rows if str(r.get("domain", "")).lower() == domain.lower()]
    return rows


def _load_agent_seed_chunks() -> list[dict[str, Any]]:
    if "seed_chunks" not in _CACHE:
        fp = _resolve_agent_data_dir() / "legal_corpus_seed.json"
        _CACHE["seed_chunks"] = json.loads(fp.read_text(encoding="utf-8")) if fp.exists() else []
    return _CACHE["seed_chunks"]


def _load_hien_txt_chunks() -> list[dict[str, Any]]:
    """Tách nhanh các Điều luật thật từ 20 tệp .txt của Nguyễn Thanh Hiền (feature/rag)."""
    if "hien_txt_chunks" in _CACHE:
        return _CACHE["hien_txt_chunks"]

    docs_dir = _resolve_rag_docs_dir()
    chunks: list[dict[str, Any]] = []
    if not docs_dir.exists():
        _CACHE["hien_txt_chunks"] = chunks
        return chunks

    article_re = re.compile(r"(?m)^(Điều\s+\d+[a-zA-Z]?\.?[^\n]*)$")
    domain_map = {
        "dân sự": "dan_su",
        "giao thông": "giao_thong",
        "giáo dục": "giao_duc",
        "lao động": "lao_dong",
    }

    for fp in sorted(docs_dir.glob("*.txt")):
        try:
            raw = fp.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        stem = fp.stem
        parts = stem.split("__", 1)
        dom_label = parts[0].strip() if len(parts) > 1 else "Pháp luật Việt Nam"
        doc_short = parts[1].strip() if len(parts) > 1 else stem
        dom_key = "tong_hop"
        for k, v in domain_map.items():
            if k in dom_label.lower():
                dom_key = v
                break

        # Lấy tiêu đề thật (bỏ qua quốc hiệu/tiêu ngữ/số hiệu hành chính)
        skip_prefixes = (
            "cộng hòa xã hội",
            "độc lập - tự do",
            "độc lập – tự do",
            "=== ",
            "[trang ",
            "quốc hội",
            "chính phủ",
            "số:",
            "văn bản hợp nhất",
            "bộ ",
        )
        first_lines = [ln.strip() for ln in raw.splitlines()[:35] if ln.strip()]
        doc_title = next(
            (
                ln
                for ln in first_lines
                if len(ln) > 10
                and not ln.startswith("===")
                and not any(ln.lower().startswith(p) for p in skip_prefixes)
                and not re.search(r",\s*ngày\s+\d+\s+tháng\s+\d+", ln.lower())
                and not re.match(r"^(chương|mục|phần|điều)\s+", ln.lower())
                and not re.match(r"^[\d\W]+$", ln)
            ),
            f"{dom_label} ({doc_short})",
        )
        matches = list(article_re.finditer(raw))
        if not matches:
            clean_body = re.sub(r"\[Trang\s+\d+\]\s*\d*", " ", raw)
            clean_body = re.sub(r"\s+", " ", clean_body).strip()
            chunks.append(
                {
                    "chunk_id": f"RAG_{stem[:20]}_0",
                    "doc_code": doc_short[:20],
                    "document_name": doc_title[:160],
                    "document_number": doc_short,
                    "domain": dom_key,
                    "article": None,
                    "clause": None,
                    "point": None,
                    "source_file": fp.name,
                    "content": clean_body[:1200],
                    "source_branch": "feature/rag",
                }
            )
            continue

        for i, m in enumerate(matches):
            start = m.start()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(raw)
            body = raw[start:end].strip()
            body = re.sub(r"\[Trang\s+\d+\]\s*\d*", " ", body)
            body = re.sub(r"\s+", " ", body).strip()
            art_header = m.group(1).strip()
            art_match = re.match(r"^(Điều\s+\d+[a-zA-Z]?)", art_header, re.IGNORECASE)
            art_num = art_match.group(1) if art_match else art_header[:24]
            chunks.append(
                {
                    "chunk_id": f"RAG_{fp.stem[:18]}_{i}",
                    "doc_code": doc_short[:24],
                    "document_name": doc_title[:160],
                    "document_number": doc_short,
                    "domain": dom_key,
                    "article": art_num,
                    "clause": None,
                    "point": None,
                    "source_file": fp.name,
                    "content": body[:1400],
                    "source_branch": "feature/rag",
                }
            )

    _CACHE["hien_txt_chunks"] = chunks
    return chunks


def _probe_embedding_backend() -> tuple[bool, str | None]:
    """Kiểm tra một lần xem PyTorch / sentence-transformers có nạp được trên máy hay không."""
    if "embedding_probe" in _CACHE:
        return _CACHE["embedding_probe"]
    try:
        import sentence_transformers  # type: ignore  # noqa: F401

        result = (True, None)
    except Exception as exc:
        result = (False, f"{type(exc).__name__}: {exc}")
        logger.warning("Embedding local (BAAI/bge-m3) chưa sẵn sàng: %s", result[1])
    _CACHE["embedding_probe"] = result
    return result


def _probe_qdrant_status() -> dict[str, Any]:
    """Kiểm tra kết nối Qdrant server (env/config) hoặc kho Qdrant nhúng cục bộ (`data/qdrant`)."""
    root = _find_repo_root()
    cfg_path = root / "data" / "chunks" / "qdrant_cau_hinh.json"
    cfg: dict[str, Any] = {}
    if cfg_path.exists():
        try:
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        except Exception:
            cfg = {}

    collection = os.getenv("QDRANT_COLLECTION") or str(cfg.get("collection") or "phap_luat")
    embedding_model = os.getenv("EMBEDDING_MODEL") or str(cfg.get("model") or "BAAI/bge-m3")
    qdrant_url = os.getenv("QDRANT_URL") or cfg.get("qdrant_url")
    local_path = root / "data" / "qdrant"

    info: dict[str, Any] = {
        "qdrant_connected": False,
        "qdrant_mode": "unavailable",
        "qdrant_collection": collection,
        "qdrant_url": qdrant_url,
        "qdrant_points": 0,
        "qdrant_dim": int(cfg.get("dim") or 0),
        "embedding_model": embedding_model,
        "qdrant_error": None,
    }

    # 1. Ưu tiên kiểm tra Qdrant server qua pure REST (httpx, không phụ thuộc cygrpc/grpcio)
    if qdrant_url:
        try:
            import httpx  # type: ignore

            headers = {}
            api_key = os.getenv("QDRANT_API_KEY")
            if api_key:
                headers["api-key"] = api_key
            r = httpx.get(
                f"{str(qdrant_url).rstrip('/')}/collections/{collection}",
                headers=headers,
                timeout=3.0,
            )
            r.raise_for_status()
            res = (r.json() or {}).get("result") or {}
            vec_cfg = ((res.get("config") or {}).get("params") or {}).get("vectors") or {}
            dim = vec_cfg.get("size") if isinstance(vec_cfg, dict) else None
            info.update(
                {
                    "qdrant_connected": True,
                    "qdrant_mode": "server",
                    "qdrant_points": int(res.get("points_count") or 0),
                    "qdrant_dim": int(dim or info["qdrant_dim"] or 0),
                    "qdrant_error": None,
                }
            )
            return info
        except Exception as exc:
            info["qdrant_error"] = f"Server {qdrant_url}: {type(exc).__name__}: {exc}"

    try:
        from qdrant_client import QdrantClient  # type: ignore
    except Exception as exc:
        info["qdrant_error"] = f"{info['qdrant_error'] or ''} | qdrant_client: {type(exc).__name__}: {exc}".strip(" |")
        return info

    # 2. Fallback kiểm tra kho Qdrant nhúng cục bộ (read-only metadata)
    if local_path.exists():
        if "local_qdrant_meta" in _CACHE:
            info.update(_CACHE["local_qdrant_meta"])
            return info
        try:
            client = QdrantClient(path=str(local_path))
            try:
                col = client.get_collection(collection)
                vec_cfg = col.config.params.vectors
                dim = getattr(vec_cfg, "size", None) or info["qdrant_dim"]
                meta = {
                    "qdrant_connected": True,
                    "qdrant_mode": "local",
                    "qdrant_points": int(col.points_count or 0),
                    "qdrant_dim": int(dim or 0),
                }
                _CACHE["local_qdrant_meta"] = meta
                info.update(meta)
            finally:
                client.close()
        except Exception as exc:
            info["qdrant_error"] = f"Local {local_path}: {type(exc).__name__}: {exc}"

    return info


def _map_qdrant_hit(hit: dict[str, Any], index: int, fallback_domain: str | None = None) -> dict[str, Any]:
    """Chuẩn hóa payload Qdrant thật của Hiền (`phap_luat`) sang schema Agent/Backend."""
    trich_dan = hit.get("trich_dan")
    doc_name = str(
        hit.get("ten_van_ban")
        or hit.get("van_ban")
        or trich_dan
        or "Văn bản pháp luật"
    )
    return {
        "chunk_id": str(hit.get("chunk_id") or hit.get("id") or f"qdrant_{index}"),
        "doc_code": str(hit.get("dieu_id") or hit.get("ma_van_ban") or hit.get("so_hieu") or ""),
        "document_name": doc_name,
        "document_number": hit.get("so_hieu"),
        "domain": str(hit.get("linh_vuc") or fallback_domain or "tong_hop"),
        "article": hit.get("dieu"),
        "clause": hit.get("khoan"),
        "point": hit.get("diem"),
        "topic": hit.get("ten_dieu"),
        "source_file": hit.get("file_goc"),
        "content": re.sub(r"\s+", " ", str(hit.get("noi_dung") or hit.get("text") or "")).strip(),
        "score": float(hit.get("diem_tuong_dong") or 0.0),
        "metadata": {
            "trich_dan": trich_dan,
            "chuong": hit.get("chuong"),
            "phan": hit.get("phan"),
            "ten_phan": hit.get("ten_phan"),
            "ten_dieu": hit.get("ten_dieu"),
            "loai_van_ban": hit.get("loai_van_ban"),
            "ngay_ban_hanh": hit.get("ngay_ban_hanh"),
            "la_vbhn": hit.get("la_vbhn"),
            "la_van_ban_sua_doi": hit.get("la_van_ban_sua_doi"),
            "file_goc": hit.get("file_goc"),
            "source_branch": "feature/rag (Qdrant)",
        },
        "source_branch": "feature/rag (Qdrant)",
    }


def _get_cached_agent() -> Any:
    """Khởi tạo và cache singleton LangGraph LegalAssistantAgent (tương thích cả Agent cũ và Agent b6fad0a)."""
    if "agent" in _CACHE:
        return _CACHE["agent"]
    from agent.runner import LegalAssistantAgent  # type: ignore

    agent = LegalAssistantAgent(
        retriever=lambda q, top_k=5, filters=None, as_of_date=None: retrieve_unified_real_evidence(
            q,
            top_k=top_k,
            filters=filters,
            as_of_date=as_of_date,
        )
    )
    _CACHE["agent"] = agent
    return agent


_FTS_CACHE: dict[tuple[str, int, str, str, str], tuple[float, list[dict[str, Any]]]] = {}
_FTS_CACHE_MAX = 128
_FTS_CACHE_TTL_SEC = 300.0
_CORPUS_VERSION = os.getenv("LEGAL_CORPUS_VERSION", "v1")
_CURRENT_AS_OF_DATE: ContextVar[str | None] = ContextVar("_CURRENT_AS_OF_DATE", default=None)


def parse_legal_date(raw: Any) -> date | None:
    """Phân tích ngày theo YYYY-MM-DD, DD/MM/YYYY hoặc DD-MM-YYYY (không suy đoán ngày thiếu)."""
    if raw is None:
        return None
    if isinstance(raw, datetime):
        return raw.date()
    if isinstance(raw, date):
        return raw
    s = str(raw).strip()
    if not s:
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(s[:10], fmt).date()
        except ValueError:
            continue
    return None


def validate_as_of_date(as_of_date: str | None) -> date | None:
    """Kiểm tra nghiêm ngặt định dạng YYYY-MM-DD cho tham số as_of_date."""
    if as_of_date is None or not str(as_of_date).strip():
        return None
    clean = str(as_of_date).strip()
    try:
        return datetime.strptime(clean, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValueError("Ngày hiệu lực không hợp lệ. Vui lòng dùng định dạng YYYY-MM-DD.") from exc


def _collect_meta_layers(item: dict[str, Any]) -> list[dict[str, Any]]:
    layers = [item]
    for key in ("metadata", "payload"):
        sub = item.get(key)
        if isinstance(sub, dict):
            layers.append(sub)
            for k2 in ("metadata", "payload"):
                sub2 = sub.get(k2)
                if isinstance(sub2, dict) and sub2 not in layers:
                    layers.append(sub2)
    return layers


def _pick_first_meta(layers: list[dict[str, Any]], keys: tuple[str, ...]) -> Any:
    for layer in layers:
        for k in keys:
            val = layer.get(k)
            if val is not None and str(val).strip() != "":
                return val
    return None


def resolve_item_dates(item: dict[str, Any]) -> tuple[date | None, date | None, date | None]:
    """
    Trích xuất (issue_date, effective_date, expiry_date) CHỈ từ metadata thực tế của văn bản/chunk.
    - TUYỆT ĐỐI KHÔNG lấy `ngay_ban_hanh` thay cho `ngay_hieu_luc`.
    - TUYỆT ĐỐI KHÔNG dùng bảng hardcode hay suy đoán ngày còn thiếu.
    """
    layers = _collect_meta_layers(item)
    issue_d = parse_legal_date(_pick_first_meta(layers, ("issue_date", "ngay_ban_hanh", "issued_date")))
    eff_d = parse_legal_date(
        _pick_first_meta(layers, ("effective_date", "ngay_hieu_luc", "valid_from", "version_effective_date"))
    )
    exp_d = parse_legal_date(
        _pick_first_meta(layers, ("expiry_date", "ngay_het_hieu_luc", "valid_to", "expiration_date"))
    )
    return issue_d, eff_d, exp_d


def is_item_effective_on(item: dict[str, Any], as_of: date) -> bool:
    """
    Kiểm tra bảo thủ (fail-closed) xem văn bản/chunk có bằng chứng hiệu lực tại ngày `as_of` hay không:
    - Bắt buộc có `ngay_hieu_luc` / `effective_date` tường minh (KHÔNG thay bằng ngày ban hành).
    - Nếu là văn bản hợp nhất (`la_vbhn` / VBHN), bắt buộc có `version_date` / `ngay_hop_nhat` <= `as_of`.
    - Nếu trạng thái ghi hết hiệu lực/bãi bỏ mà thiếu `ngay_het_hieu_luc` -> fail-closed (False).
    - Năm số hiệu văn bản lớn hơn năm `as_of` -> False.
    """
    layers = _collect_meta_layers(item)
    issue_d, eff_d, exp_d = resolve_item_dates(item)

    # 1. Fail-closed khi thiếu ngày hiệu lực tường minh
    if eff_d is None:
        return False
    if as_of < eff_d:
        return False
    if exp_d is not None and as_of > exp_d:
        return False
    if issue_d is not None and as_of < issue_d:
        return False

    # 2. Kiểm tra phiên bản / ngày hợp nhất (version_date / ngay_hop_nhat)
    ver_d = parse_legal_date(
        _pick_first_meta(layers, ("version_date", "ngay_hop_nhat", "consolidation_date", "consolidated_on"))
    )
    is_vbhn = str(_pick_first_meta(layers, ("la_vbhn", "is_consolidated")) or "").lower() in {"true", "1"}
    if not is_vbhn:
        doc_hint = " ".join(
            str(_pick_first_meta(layers, (k,)) or "").lower()
            for k in ("source_file", "file_goc", "document_name", "document_number", "so_hieu")
        )
        is_vbhn = "vbhn" in doc_hint or "văn bản hợp nhất" in doc_hint
    if is_vbhn and ver_d is None:
        return False
    if ver_d is not None and as_of < ver_d:
        return False

    # 3. Kiểm tra tình trạng hiệu lực bất định (hết hiệu lực một phần / bãi bỏ không rõ ngày kết thúc)
    status_str = str(_pick_first_meta(layers, ("tinh_trang_hieu_luc", "legal_status", "status")) or "").lower()
    if "hết hiệu lực một phần" in status_str or "superseded in part" in status_str:
        return False
    if exp_d is None and any(tok in status_str for tok in ("hết hiệu lực", "bãi bỏ", "ngừng sử dụng", "expired", "repealed")):
        return False

    # 4. Năm trong số hiệu văn bản (vd 168/2024/NĐ-CP) không thể lớn hơn năm as_of
    so_hieu = str(_pick_first_meta(layers, ("document_number", "so_hieu")) or "")
    ym = re.search(r"/((?:19|20)\d{2})/", so_hieu)
    if ym and int(ym.group(1)) > as_of.year:
        return False

    return True


def invalidate_retrieval_cache(new_corpus_version: str | None = None) -> None:
    """Xóa cache truy xuất và cache trạng thái khi cập nhật phiên bản dữ liệu pháp luật."""
    global _CORPUS_VERSION
    if new_corpus_version:
        _CORPUS_VERSION = new_corpus_version
    _FTS_CACHE.clear()
    _CACHE.pop("integration_status_ttl", None)
    _CACHE.pop("integration_status_light_ttl", None)


def _normalize_pg_dsn(raw_url: str) -> str:
    dsn = (raw_url or "").strip()
    if dsn.startswith("postgresql+psycopg://"):
        return dsn.replace("postgresql+psycopg://", "postgresql://", 1)
    if dsn.startswith("postgresql+psycopg2://"):
        return dsn.replace("postgresql+psycopg2://", "postgresql://", 1)
    if dsn.startswith("postgres://"):
        return dsn.replace("postgres://", "postgresql://", 1)
    return dsn


import queue
import threading
from contextlib import contextmanager

_SUPA_POOL_LOCK = threading.Lock()
_SUPA_POOL_MAX = 5
_SUPA_POOL_DSN: str = ""
_SUPA_POOL: "queue.LifoQueue[tuple[Any, Any]]" = queue.LifoQueue(maxsize=_SUPA_POOL_MAX)


def _open_supabase_connection(raw_url: str, timeout: int = 10):
    """Mở kết nối PostgreSQL hỗ trợ cả psycopg2 và psycopg v3 (không log URL/secret)."""
    dsn = _normalize_pg_dsn(raw_url)
    try:
        import psycopg2  # type: ignore
        from psycopg2.extras import RealDictCursor  # type: ignore

        conn = psycopg2.connect(dsn, connect_timeout=timeout)
        conn.autocommit = True
        return conn, RealDictCursor
    except ImportError:
        import psycopg  # type: ignore
        from psycopg.rows import dict_row  # type: ignore

        conn = psycopg.connect(dsn, connect_timeout=timeout, row_factory=dict_row, autocommit=True)
        return conn, None


def _reset_supabase_connection() -> None:
    """Đóng toàn bộ kết nối đang rảnh trong pool (tránh rò rỉ kết nối khi đổi DSN hoặc reset)."""
    global _SUPA_POOL_DSN
    with _SUPA_POOL_LOCK:
        _SUPA_POOL_DSN = ""
        while True:
            try:
                conn, _ = _SUPA_POOL.get_nowait()
                try:
                    conn.close()
                except Exception:
                    pass
            except queue.Empty:
                break


@contextmanager
def _checkout_supabase_connection(raw_url: str, timeout: int = 10):
    """
    Cấp phát kết nối PostgreSQL độc quyền cho từng request đồng thời (thread-safe bounded pool, tối đa 5 kết nối):
    - Mỗi request sở hữu riêng 1 kết nối (`autocommit=True`), không dùng chung transaction hay cursor.
    - Nếu phát sinh lỗi: đóng ngay kết nối lỗi, không trả lại pool.
    - Nếu hoàn tất bình thường: trả về pool (nếu pool đầy thì đóng sạch để tránh connection leak).
    """
    global _SUPA_POOL_DSN
    dsn = _normalize_pg_dsn(raw_url)
    conn = None
    cf = None
    with _SUPA_POOL_LOCK:
        if _SUPA_POOL_DSN != dsn:
            while True:
                try:
                    old_conn, _ = _SUPA_POOL.get_nowait()
                    try:
                        old_conn.close()
                    except Exception:
                        pass
                except queue.Empty:
                    break
            _SUPA_POOL_DSN = dsn
        while True:
            try:
                cand, cand_cf = _SUPA_POOL.get_nowait()
                if not getattr(cand, "closed", 1):
                    conn, cf = cand, cand_cf
                    break
            except queue.Empty:
                break
    if conn is None:
        conn, cf = _open_supabase_connection(raw_url, timeout=timeout)

    broken = False
    try:
        yield conn, cf
    except Exception:
        broken = True
        try:
            if not getattr(conn, "autocommit", True):
                conn.rollback()
        except Exception:
            pass
        try:
            conn.close()
        except Exception:
            pass
        raise
    finally:
        if not broken and conn is not None and not getattr(conn, "closed", 1):
            try:
                _SUPA_POOL.put_nowait((conn, cf))
            except queue.Full:
                try:
                    conn.close()
                except Exception:
                    pass


def _matches_exact_article_label(candidate: str | None, query_article: str | None) -> bool:
    """So khớp chính xác số Điều (Điều 1 KHÔNG khớp Điều 10, 11, 100)."""
    if not query_article or not query_article.strip():
        return True
    if not candidate or not candidate.strip():
        return False
    q_raw = query_article.strip().lower()
    c_raw = candidate.strip().lower()
    qm = re.search(r"(?:điều\s+)?(\d+[a-z]?)(?:\b|$)", q_raw, re.IGNORECASE)
    cm = re.search(r"(?:điều\s+)?(\d+[a-z]?)(?:\b|$)", c_raw, re.IGNORECASE)
    if qm and cm:
        return qm.group(1).lower() == cm.group(1).lower()
    return c_raw == q_raw


_VI_LETTER_ORDER = {
    ch: idx
    for idx, ch in enumerate(
        ["a", "ă", "â", "b", "c", "d", "đ", "e", "ê", "g", "h", "i", "k", "l", "m",
         "n", "o", "ô", "ơ", "p", "q", "r", "s", "t", "u", "ư", "v", "w", "x", "y", "z"],
        start=1,
    )
}

_ROMAN_VALS = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}


def _parse_roman(token: str) -> int | None:
    s = (token or "").strip().upper()
    if not s or any(ch not in _ROMAN_VALS for ch in s):
        return None
    total = 0
    prev = 0
    for ch in reversed(s):
        v = _ROMAN_VALS[ch]
        total = total - v if v < prev else total + v
        prev = v
    return total if total > 0 else None


def _vi_alpha_rank(ch_str: str | None) -> tuple[int, ...]:
    if not ch_str:
        return (0,)
    s = ch_str.strip().lower()
    if not s:
        return (0,)
    return tuple(_VI_LETTER_ORDER.get(c, 100 + ord(c)) for c in s)


def _natural_chunk_id_key(chunk_id: str | None) -> tuple:
    parts = re.split(r"(\d+)", str(chunk_id or "").lower())
    out: list[tuple[int, int | str]] = []
    for p in parts:
        if not p:
            continue
        if p.isdigit():
            out.append((0, int(p)))
        else:
            out.append((1, p))
    return tuple(out)


def legal_chunk_sort_key(row: dict[str, Any]) -> tuple:
    """Khóa sắp xếp tự nhiên chuẩn thứ tự văn bản pháp luật Việt Nam:
    Phần -> Chương (La Mã/Ả Rập) -> Điều (2 < 5 < 5a < 5b < 10) -> Khoản (2 < 10, khoảng 1-6 < 7-8) -> Điểm (d < đ < e).
    """
    # 1. Phần (nếu có; mặc định 0)
    phan_raw = row.get("phan")
    try:
        phan_num = int(phan_raw) if phan_raw not in (None, "") else 0
    except (ValueError, TypeError):
        phan_num = 0

    # 2. Chương (Chương I..XXXVIII hoặc Chương 1..99; thiếu chương để (1, 0) để không đẩy lên trước Chương I khi có một phần chương)
    ch_raw = str(row.get("chapter") or row.get("chuong") or "").strip()
    if not ch_raw:
        chapter_key = (0, 0, "")
    else:
        m_ch = re.search(r"chương\s+([ivxlc]+|\d+)", ch_raw, re.IGNORECASE)
        if m_ch:
            tok = m_ch.group(1)
            if tok.isdigit():
                chapter_key = (0, int(tok), ch_raw.lower())
            else:
                rom = _parse_roman(tok)
                chapter_key = (0, rom if rom is not None else 9999, ch_raw.lower())
        else:
            chapter_key = (0, 9999, ch_raw.lower())

    # 3. Điều (2 < 5 < 5a < 5b < 10; xử lý cả hậu tố tiếng Việt như 5đ)
    art_raw = str(row.get("article") or row.get("dieu") or "").strip()
    m_art = re.search(r"(?:điều\s+)?(\d+)([a-zđăâêôơư]?)", art_raw, re.IGNORECASE)
    if m_art:
        art_num = int(m_art.group(1))
        art_suf = _vi_alpha_rank(m_art.group(2)) if m_art.group(2) else (0,)
        art_key = (0, art_num, art_suf)
    else:
        art_key = (1, 999999, (0,))

    # 4. Khoản (số đơn hoặc khoảng như "1-6", "7-8", "10")
    cl_raw = str(row.get("clause") or row.get("khoan") or "").strip()
    cl_nums = [int(n) for n in re.findall(r"\d+", cl_raw)]
    if cl_nums:
        clause_key = (0, cl_nums[0], cl_nums[-1])
    else:
        clause_key = (0, 0, 0)

    # 5. Điểm (bảng chữ cái tiếng Việt chuẩn: d < đ < e; hỗ trợ khoảng như "c-đ", "đ-e")
    pt_raw = str(row.get("point") or row.get("diem") or "").strip()
    pt_clean = re.sub(r"^điểm\s+", "", pt_raw, flags=re.IGNORECASE).strip().lower()
    pt_letters = re.findall(r"[a-zđăâêôơư]", pt_clean)
    if pt_letters:
        point_key = (0, _vi_alpha_rank(pt_letters[0]), _vi_alpha_rank(pt_letters[-1]))
    else:
        point_key = (0, (0,), (0,))

    return (phan_num, chapter_key, art_key, clause_key, point_key, _natural_chunk_id_key(row.get("chunk_id")))


def get_document_chunks_from_cloud(
    document_id: str,
    article: str | None = None,
    search: str | None = None,
    chapter: str | None = None,
    page: int = 1,
    page_size: int = 50,
) -> dict[str, Any] | None:
    """
    Truy xuất nguyên văn đầy đủ các đoạn (chunks) của văn bản thật từ Supabase Cloud (chỉ đọc SELECT, không LIMIT 200),
    sắp xếp đúng thứ tự pháp lý (Phần -> Chương -> Điều -> Khoản -> Điểm), hỗ trợ phân trang và lọc theo Chương/Điều.
    Nếu Supabase lỗi, ghi log lỗi rõ ràng và đánh dấu `is_fallback=True`, `data_source="fallback_repo"` khi dùng kho cục bộ.
    """
    import unicodedata as _ud

    doc_key = (document_id or "").strip()
    if not doc_key:
        return None
    doc_key_nfc = _ud.normalize("NFC", doc_key)
    doc_key_nfd = _ud.normalize("NFD", doc_key)

    page = max(1, int(page or 1))
    page_size = max(1, min(200, int(page_size or 50)))

    rows: list[dict[str, Any]] = []
    doc_title = ""
    doc_number: str | None = None
    data_source = "supabase"
    is_fallback = False
    fallback_warning: str | None = None
    supabase_error: str | None = None

    supa_url = (os.getenv("SUPABASE_DB_URL") or "").strip()
    if supa_url:
        try:
            conn, cur_factory = _open_supabase_connection(supa_url, timeout=15)
            try:
                cur = conn.cursor(cursor_factory=cur_factory) if cur_factory else conn.cursor()
                with cur:
                    cur.execute(
                        """
                        SELECT chunk_id, ten_van_ban, so_hieu, phan, chuong, dieu, khoan, diem, noi_dung, file_goc
                        FROM public.phap_luat_chunks
                        WHERE lower(coalesce(so_hieu, '')) IN (lower(%s), lower(%s))
                           OR lower(coalesce(file_goc, '')) IN (lower(%s), lower(%s))
                           OR lower(coalesce(ten_van_ban, '')) IN (lower(%s), lower(%s));
                        """,
                        (doc_key_nfc, doc_key_nfd, doc_key_nfc, doc_key_nfd, doc_key_nfc, doc_key_nfd),
                    )
                    supa_rows = [dict(r) for r in cur.fetchall()]
                    for idx, r in enumerate(supa_rows):
                        doc_title = doc_title or str(r.get("ten_van_ban") or doc_key)
                        doc_number = doc_number or r.get("so_hieu")
                        raw_dieu = str(r.get("dieu") or "").strip()
                        art = f"Điều {raw_dieu}" if raw_dieu and not raw_dieu.lower().startswith("điều") else (raw_dieu or None)
                        raw_khoan = str(r.get("khoan") or "").strip()
                        clause = f"Khoản {raw_khoan}" if raw_khoan and not raw_khoan.lower().startswith("khoản") else (raw_khoan or None)
                        raw_diem = str(r.get("diem") or "").strip()
                        point = f"Điểm {raw_diem}" if raw_diem and not raw_diem.lower().startswith("điểm") else (raw_diem or None)
                        raw_chuong = str(r.get("chuong") or "").strip() or None
                        rows.append(
                            {
                                "chunk_id": str(r.get("chunk_id") or f"supa-{idx}"),
                                "document_id": doc_key,
                                "version_id": None,
                                "version_number": 1,
                                "chunk_index": idx,
                                "phan": r.get("phan"),
                                "chapter": raw_chuong,
                                "article": art,
                                "clause": clause,
                                "point": point,
                                "content": str(r.get("noi_dung") or "").strip(),
                            }
                        )
            finally:
                conn.close()
        except Exception as exc:
            supabase_error = type(exc).__name__
            logger.error(
                "Lỗi truy vấn Supabase khi tải văn bản '%s' (%s) -> kiểm tra dữ liệu dự phòng cục bộ.",
                doc_key,
                supabase_error,
            )

    if not rows:
        # Tra cứu trong kho seed/Hiền thật đã nạp cục bộ (chỉ trả đúng văn bản có thật, báo rõ is_fallback)
        key_lows = {doc_key_nfc.lower(), doc_key_nfd.lower()}
        for src in (_load_agent_seed_chunks(), _load_hien_txt_chunks()):
            for idx, item in enumerate(src):
                candidates = {
                    _ud.normalize("NFC", str(item.get("document_number") or "")).lower(),
                    _ud.normalize("NFC", str(item.get("doc_code") or "")).lower(),
                    _ud.normalize("NFC", str(item.get("source_file") or "")).lower(),
                    _ud.normalize("NFC", str(item.get("chunk_id") or "")).lower(),
                }
                if key_lows & candidates:
                    doc_title = doc_title or str(item.get("document_name") or doc_key)
                    doc_number = doc_number or item.get("document_number")
                    raw_chuong = str(item.get("chapter") or "").strip() or None
                    rows.append(
                        {
                            "chunk_id": str(item.get("chunk_id") or f"local-{idx}"),
                            "document_id": doc_key,
                            "version_id": None,
                            "version_number": 1,
                            "chunk_index": len(rows),
                            "phan": item.get("phan"),
                            "chapter": raw_chuong,
                            "article": item.get("article"),
                            "clause": item.get("clause"),
                            "point": item.get("point"),
                            "content": str(item.get("content") or "").strip(),
                        }
                    )
        if rows:
            data_source = "fallback_repo"
            is_fallback = True
            if supabase_error:
                fallback_warning = (
                    f"Đang hiển thị dữ liệu dự phòng từ kho cục bộ do lỗi kết nối Supabase ({supabase_error}); "
                    "nội dung có thể chưa đầy đủ."
                )
            else:
                fallback_warning = (
                    "Đang hiển thị dữ liệu dự phòng từ kho cục bộ (không tìm thấy trên Supabase); "
                    "nội dung có thể chưa đầy đủ."
                )

    if not rows:
        return None

    # Sắp xếp toàn bộ đoạn theo đúng thứ tự văn bản pháp luật trước khi phân trang
    rows.sort(key=legal_chunk_sort_key)
    for idx, r in enumerate(rows):
        r["chunk_index"] = idx

    # Bộ lọc Điều / tìm kiếm (áp dụng trước khi thống kê danh sách Chương hiện có)
    if article and article.strip():
        rows = [r for r in rows if _matches_exact_article_label(r.get("article"), article)]
    if search and search.strip():
        term = search.strip().lower()
        rows = [
            r
            for r in rows
            if term in (r.get("content") or "").lower()
            or term in (r.get("article") or "").lower()
            or term in (r.get("clause") or "").lower()
            or term in (r.get("chapter") or "").lower()
        ]

    # Thống kê danh sách Chương thực tế từ DB (TUYỆT ĐỐI KHÔNG tự đặt tên chương cho đoạn thiếu `chuong`)
    chapter_counts: dict[str, int] = {}
    for r in rows:
        cname = str(r.get("chapter") or "").strip()
        if cname:
            chapter_counts[cname] = chapter_counts.get(cname, 0) + 1
    chapters = [{"name": name, "chunk_count": cnt} for name, cnt in chapter_counts.items()]

    # Lọc theo Chương nếu người dùng chọn
    if chapter and chapter.strip():
        ch_target = chapter.strip().lower()
        rows = [r for r in rows if str(r.get("chapter") or "").strip().lower() == ch_target]

    total_chunks = len(rows)
    start = (page - 1) * page_size
    paged_rows = rows[start : start + page_size]
    has_more = (start + len(paged_rows)) < total_chunks

    # Loại trường phụ nội bộ `phan` trước khi trả về schema `LegalChunk`
    clean_items = [{k: v for k, v in r.items() if k != "phan"} for r in paged_rows]

    return {
        "document_id": doc_key,
        "version_id": None,
        "version_number": 1,
        "document_title": doc_title or doc_key,
        "document_number": doc_number,
        "total_chunks": total_chunks,
        "page": page,
        "page_size": page_size,
        "has_more": has_more,
        "chapters": chapters,
        "data_source": data_source,
        "is_fallback": is_fallback,
        "fallback_warning": fallback_warning,
        "items": clean_items,
    }


_VALID_DOMAINS = {"dan_su", "dat_dai", "giao_thong", "giao_duc", "lao_dong"}


def _detect_legal_domain(query: str) -> str | None:
    """
    Nhận diện lĩnh vực pháp luật (dan_su | giao_thong | giao_duc | lao_dong) theo điểm cụm từ có trọng số.
    - Tránh nhầm lẫn bởi chuỗi con đơn lẻ như 'trường' trong 'trường hợp', 'xử phạt', hoặc 'học sinh' trong câu giao thông.
    - Trả None (truy xuất đa lĩnh vực) khi không đủ chắc chắn hoặc có dấu hiệu đa lĩnh vực.
    """
    q = f" {(query or '').lower()} "
    weighted_signals: dict[str, tuple[tuple[str, int], ...]] = {
        "lao_dong": (
            ("bộ luật lao động", 4),
            ("hợp đồng lao động", 4),
            ("người lao động", 3),
            ("người sử dụng lao động", 3),
            ("đơn phương chấm dứt", 3),
            ("tuổi nghỉ hưu", 3),
            ("nghỉ hưu", 3),
            ("bảo hiểm xã hội", 3),
            ("làm thêm giờ", 3),
            ("sa thải", 3),
            ("thử việc", 3),
            ("trợ cấp thôi việc", 3),
            ("nghỉ phép năm", 3),
            ("kỷ luật lao động", 3),
            ("tai nạn lao động", 3),
            ("45/2019/qh14", 4),
            ("145/2020/nđ-cp", 4),
            ("135/2020/nđ-cp", 4),
            ("12/2022/nđ-cp", 4),
            ("lao động", 2),
            ("tiền lương", 2),
            ("nợ lương", 2),
            ("tăng ca", 2),
            ("nghỉ việc", 2),
        ),
        "giao_thong": (
            ("an toàn giao thông", 4),
            ("trật tự, an toàn giao thông", 4),
            ("luật giao thông", 4),
            ("đèn tín hiệu giao thông", 4),
            ("giấy phép lái xe", 4),
            ("nồng độ cồn", 4),
            ("xe gắn máy", 3),
            ("xe mô tô", 3),
            ("điều khiển xe", 3),
            ("vượt đèn đỏ", 3),
            ("đèn đỏ", 3),
            ("chuyển làn", 3),
            ("điểm gplx", 4),
            ("gplx", 3),
            ("bằng lái", 3),
            ("đường bộ", 3),
            ("tài xế", 3),
            ("giao thông", 3),
            ("168/2024/nđ-cp", 4),
            ("36/2024/qh15", 4),
            ("100/2019/nđ-cp", 4),
            ("xe máy", 2),
            ("ô tô", 2),
            ("lái xe", 2),
            ("mũ bảo hiểm", 2),
            ("tốc độ", 2),
        ),
        "giao_duc": (
            ("luật giáo dục", 4),
            ("cơ sở giáo dục", 4),
            ("nhà giáo", 3),
            ("giáo dục", 3),
            ("học phí", 3),
            ("tuyển sinh", 3),
            ("tốt nghiệp", 3),
            ("bảo lưu kết quả", 3),
            ("chương trình đào tạo", 3),
            ("trường đại học", 3),
            ("trường học", 3),
            ("nhà trường", 3),
            ("giảng viên", 3),
            ("giáo viên", 3),
            ("sinh viên", 3),
            ("43/2019/qh14", 4),
            ("04/2021/nđ-cp", 4),
            ("127/2021/nđ-cp", 4),
            ("học bổng", 2),
            ("kỳ thi", 2),
            ("học sinh", 1),
        ),
        "dan_su": (
            ("bộ luật dân sự", 4),
            ("năng lực hành vi dân sự", 4),
            ("giao dịch dân sự", 4),
            ("bồi thường thiệt hại ngoài hợp đồng", 4),
            ("thừa kế", 3),
            ("di chúc", 3),
            ("công chứng", 3),
            ("thế chấp", 3),
            ("quyền sở hữu", 3),
            ("hôn nhân", 3),
            ("ly hôn", 3),
            ("người tiêu dùng", 3),
            ("91/2015/qh13", 4),
            ("52/2014/qh13", 4),
            ("dân sự", 2),
            ("bồi thường", 2),
            ("tài sản", 2),
            ("thuê nhà", 2),
            ("cho vay", 2),
            ("vay tiền", 2),
            ("chuyển nhượng", 2),
            ("giao dịch", 2),
            ("tòa án", 2),
            ("hợp đồng", 1),
        ),
        "dat_dai": (
            ("luật đất đai", 5),
            ("31/2024/qh15", 5),
            ("luật nhà ở", 5),
            ("27/2023/qh15", 5),
            ("giao đất nông nghiệp", 4),
            ("thời hạn sử dụng đất", 4),
            ("thời hạn giao đất", 4),
            ("giấy chứng nhận quyền sử dụng đất", 4),
            ("quyền sử dụng đất", 4),
            ("thu hồi đất", 3),
            ("tái định cư", 3),
            ("đất nông nghiệp", 3),
            ("giao đất", 3),
            ("cho thuê đất", 3),
            ("nhà ở xã hội", 3),
            ("sổ đỏ", 3),
            ("đất đai", 3),
            ("nhà ở", 2),
            ("chung cư", 2),
        ),
    }

    scores: dict[str, int] = {}
    for dom, pairs in weighted_signals.items():
        total = 0
        for phrase, weight in pairs:
            if phrase in q:
                total += weight
        scores[dom] = total

    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    top_dom, top_score = ranked[0]
    second_score = ranked[1][1] if len(ranked) > 1 else 0

    # Không đủ tín hiệu rõ ràng, gần hòa, hoặc cả 2 lĩnh vực đều có tín hiệu mạnh (>=4) -> truy xuất đa lĩnh vực
    if top_score < 2:
        return None
    if second_score >= 4 or (second_score >= 2 and (top_score - second_score) < 2):
        return None
    return top_dom


def _search_supabase_fts(
    query: str,
    top_k: int = 5,
    domain: str | None = None,
    as_of_date: str | None = None,
) -> list[dict[str, Any]]:
    """Ủy quyền sang cơ chế truy xuất Hybrid tổng quát (GIN FTS + pgvector HNSW + RRF + IDF rerank).
    Đã loại bỏ hoàn toàn các đoạn mở rộng từ khóa viết cứng theo từng câu hỏi.
    """
    from backend.services.hybrid_retriever import retrieve_hybrid_supabase

    return retrieve_hybrid_supabase(
        query,
        top_k=top_k,
        domain=domain,
        as_of_date=as_of_date,
        enable_query_rewrite=False,
    )

def retrieve_unified_real_evidence(
    query: str,
    top_k: int = 5,
    domain: str | None = None,
    filters: dict[str, Any] | None = None,
    as_of_date: str | None = None,
) -> list[dict[str, Any]]:
    """
    Truy xuất kết hợp dữ liệu thật có hỗ trợ lọc theo ngày hiệu lực `as_of_date`:
    - Ưu tiên 1 (Cloud Free): Supabase PostgreSQL Full-Text Search (6.632 chunks / 65 VB, không cần HF_TOKEN).
    - Ưu tiên 2 (Local): `rag.truy_xuat.tim_kiem` (Qdrant + BAAI/bge-m3).
    - Fallback nội bộ: 63 seed chunks (`feature/agent`) + 20 tệp `.txt` (`feature/rag`).
    """
    eff_as_of_str = as_of_date or (filters.get("as_of_date") if filters else None) or _CURRENT_AS_OF_DATE.get()
    parsed_as_of = validate_as_of_date(eff_as_of_str)

    effective_domain: str | None = None
    explicit_multi_domain = False
    if domain and domain in _VALID_DOMAINS:
        effective_domain = domain
    elif filters:
        raw_domains = filters.get("domains")
        if isinstance(raw_domains, (list, tuple, set)):
            valid_list = [str(d) for d in raw_domains if str(d) in _VALID_DOMAINS]
            if len(valid_list) == 1:
                effective_domain = valid_list[0]
            elif len(valid_list) > 1:
                explicit_multi_domain = True
        raw_dom = filters.get("domain")
        if not effective_domain and not explicit_multi_domain and raw_dom:
            if str(raw_dom) in _VALID_DOMAINS:
                effective_domain = str(raw_dom)
            elif str(raw_dom) == "tong_hop":
                explicit_multi_domain = True
    if not effective_domain and not explicit_multi_domain:
        effective_domain = _detect_legal_domain(query)

    supa_succeeded = False
    if (os.getenv("SUPABASE_DB_URL") or "").strip():
        try:
            from backend.services.hybrid_retriever import retrieve_hybrid_supabase

            use_rewrite = os.getenv("QUERY_REWRITE_ENABLED", "true").strip().lower() not in {"0", "false", "no"}
            supa_hits = retrieve_hybrid_supabase(
                query,
                top_k=max(int(top_k), 5),
                candidate_pool=30,
                domain=effective_domain,
                as_of_date=eff_as_of_str,
                enable_query_rewrite=use_rewrite,
            )
            supa_succeeded = True
            if supa_hits:
                return supa_hits[: int(top_k)]
            # Nếu Supabase Cloud đã kết nối thành công nhưng lọc as_of_date còn 0 hit (thiếu metadata/chưa hiệu lực)
            # -> trả [] ngay theo nguyên tắc fail-closed, KHÔNG khởi tạo embedding local dư thừa (~24s).
            if parsed_as_of is not None:
                return []
        except Exception as exc:
            logger.warning("Supabase Hybrid retrieval lỗi (%s) -> thử phương án dự phòng.", exc)

    root = _find_repo_root()
    cfg_path = root / "data" / "chunks" / "qdrant_cau_hinh.json"
    if cfg_path.exists():
        emb_ok, _ = _probe_embedding_backend()
        if emb_ok:
            try:
                from rag.truy_xuat import tim_kiem  # type: ignore

                raw_hits = tim_kiem(query, k=top_k * 2 if parsed_as_of else top_k, linh_vuc=effective_domain, cau_hinh=str(cfg_path))
                if raw_hits:
                    mapped_q = [_map_qdrant_hit(h, i, fallback_domain=effective_domain) for i, h in enumerate(raw_hits)]
                    if parsed_as_of is not None:
                        mapped_q = [m for m in mapped_q if is_item_effective_on(m, parsed_as_of)]
                    if mapped_q:
                        return mapped_q[:top_k]
            except Exception as exc:
                logger.info("Qdrant semantic retrieval chưa kích hoạt (%s) -> truy xuất trên bộ văn bản thật tích hợp.", exc)

    q_tokens = _tokenize(query)
    if not q_tokens:
        return []

    scored: list[tuple[float, dict[str, Any]]] = []

    # 1. Truy xuất trên 63 điều luật chuẩn hóa của Ánh (feature/agent)
    for item in _load_agent_seed_chunks():
        if effective_domain and item.get("domain") and item.get("domain") != effective_domain:
            continue
        if parsed_as_of is not None and not is_item_effective_on(item, parsed_as_of):
            continue
        hay = _tokenize(f"{item.get('document_name', '')} {item.get('article', '')} {item.get('topic', '')} {item.get('content', '')}")
        if not hay:
            continue
        overlap = len(q_tokens & hay) / max(len(q_tokens), 1)
        if overlap >= 0.18:
            issue_d, eff_d, exp_d = resolve_item_dates(item)
            scored.append(
                (
                    round(overlap + 0.08, 4),
                    {
                        **item,
                        "document_id": str(item.get("document_number") or item.get("doc_code") or item.get("chunk_id") or ""),
                        "issue_date": issue_d.isoformat() if issue_d else None,
                        "effective_date": eff_d.isoformat() if eff_d else None,
                        "expiry_date": exp_d.isoformat() if exp_d else None,
                        "score": round(overlap, 4),
                        "source_branch": "feature/agent",
                    },
                )
            )

    # 2. Truy xuất trên 20 văn bản pháp luật thật của Hiền (feature/rag)
    for item in _load_hien_txt_chunks():
        if effective_domain and item.get("domain") and item.get("domain") != effective_domain:
            continue
        if parsed_as_of is not None and not is_item_effective_on(item, parsed_as_of):
            continue
        hay = _tokenize(f"{item.get('document_name', '')} {item.get('article', '')} {item.get('content', '')}")
        if not hay:
            continue
        overlap = len(q_tokens & hay) / max(len(q_tokens), 1)
        if overlap >= 0.18:
            issue_d, eff_d, exp_d = resolve_item_dates(item)
            scored.append(
                (
                    round(overlap, 4),
                    {
                        **item,
                        "document_id": str(item.get("document_number") or item.get("doc_code") or item.get("chunk_id") or ""),
                        "issue_date": issue_d.isoformat() if issue_d else None,
                        "effective_date": eff_d.isoformat() if eff_d else None,
                        "expiry_date": exp_d.isoformat() if exp_d else None,
                        "score": round(overlap, 4),
                    },
                )
            )

    scored.sort(key=lambda pair: pair[0], reverse=True)
    # Khử trùng lặp theo (document_name, article)
    unique: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for _, hit in scored:
        key = (str(hit.get("document_name", "")).lower()[:60], str(hit.get("article") or "").lower())
        if key in seen:
            continue
        seen.add(key)
        unique.append(hit)
        if len(unique) >= top_k:
            break
    return unique


_LEGAL_SCOPE_KEYWORDS = (
    "luật", "nghị định", "thông tư", "nghị quyết", "bộ luật", "điều ", "khoản ",
    "hợp đồng", "xử phạt", "bị phạt", "mức phạt", "phạt tiền", "phạt nguội",
    "quy định", "bồi thường", "nghỉ hưu", "giao thông", "lái xe", "điều khiển xe",
    "rượu bia", "nồng độ cồn", "mũ bảo hiểm", "tốc độ", "bằng lái", "giấy phép lái xe",
    "tước bằng", "trừ điểm", "vượt đèn", "đèn đỏ", "tín hiệu", "xe máy", "mô tô", "ô tô",
    "lao động", "dân sự", "giáo dục", "giáo viên", "nhà giáo", "học sinh", "sinh viên",
    "vi phạm", "quyền", "nghĩa vụ", "tòa án", "khiếu nại", "khởi kiện", "hành chính",
    "bảo hiểm", "lương", "phụ cấp", "thôi việc", "nghỉ việc", "chấm dứt", "sa thải",
    "thai sản", "thừa kế", "hôn nhân", "ly hôn", "tranh chấp", "tài sản", "đất đai",
    "nhà ở", "sổ đỏ", "sổ hồng", "chung cư", "thuê nhà", "giao đất", "thu hồi đất",
    "giấy chứng nhận", "tách thửa", "sang tên", "đuổi việc", "tăng ca", "làm thêm",
    "nghỉ đẻ", "ngoại tình", "nuôi con", "cấp dưỡng", "đặt cọc", "vay", "nợ", "di chúc",
    "kết hôn", "khai sinh", "hộ tịch", "công chứng", "thế chấp", "cầm cố", "kiện", "tố cáo",
    "đăng kiểm", "lương hưu", "thất nghiệp", "học phí", "tuyển sinh", "chủ nhà",
)


def _is_in_legal_scope(question: str) -> bool:
    """Chặn câu hỏi ngoài phạm vi pháp luật trước khi truy xuất."""
    q = (question or "").strip().lower()
    if not q:
        return False
    if _detect_legal_domain(q) is not None:
        return True
    return any(kw in q for kw in _LEGAL_SCOPE_KEYWORDS)


def run_team_ask(
    question: str,
    conversation_id: str | None = None,
    as_of_date: str | None = None,
    history: list[dict[str, str]] | None = None,
    request_id: str | None = None,
    agent_override: Any = None,
) -> dict[str, Any]:
    """
    Thực thi truy vấn theo hợp đồng API `POST /api/v1/ask` (`AskResponse`) dùng 100% dữ liệu thật:
    1. Kiểm tra định dạng `as_of_date` (YYYY-MM-DD) và chuẩn hóa `history` (server-side, chỉ user/assistant).
    2. Tự phát hiện năng lực Agent (tương thích cả Agent cũ và Agent `b6fad0a` có `as_of_date` & `history`):
       - Nếu Agent hỗ trợ `as_of_date`/`history` -> truyền trực tiếp sang `agent.ask_backend(...)`.
       - Nếu Agent cũ chưa hỗ trợ `as_of_date` mà người dùng yêu cầu ngày cụ thể -> giữ đường lọc fail-closed an toàn,
         không trả quy định hiện hành thay cho ngày lịch sử khi thiếu metadata hiệu lực.
    3. Bảo toàn `request_id`, `conversation_id`, citation metadata, `retry_count` thực tế và Citation Validator.
    """
    import inspect as _inspect

    parsed_as_of = validate_as_of_date(as_of_date)
    normalized_as_of = parsed_as_of.isoformat() if parsed_as_of else None
    eff_request_id = (request_id or "").strip() or str(uuid4())
    eff_conversation_id = (conversation_id or "").strip() or f"CONV-{uuid4().hex[:10].upper()}"
    safe_history = [
        {"role": str(m["role"]).lower(), "content": str(m["content"]).strip()[:1200]}
        for m in (history or [])
        if isinstance(m, dict)
        and str(m.get("role") or "").lower() in {"user", "assistant"}
        and str(m.get("content") or "").strip()
    ][-12:]
    limitations: list[str] = []

    has_llm_key = bool((os.getenv("LLM_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip())
    has_cloud_store = bool((os.getenv("SUPABASE_DB_URL") or os.getenv("QDRANT_URL") or "").strip())
    runtime_app_mode = "live" if (has_llm_key and has_cloud_store) else "demo"
    if not has_llm_key:
        limitations.append("Thiếu cấu hình khóa LLM (LLM_API_KEY / GOOGLE_API_KEY); kết quả đang ở chế độ đối chiếu văn bản.")

    # Fast-path cho câu chào hỏi / hỏi chức năng (tránh treo 30s+ trong pipeline RAG)
    if agent_override is None:
        try:
            from agent.answer_guards import GREETING_ANSWER, is_greeting_or_capability_query

            if is_greeting_or_capability_query(question):
                return {
                    "answer": GREETING_ANSWER,
                    "citations": [],
                    "citation_status": "NOT_VALIDATED",
                    "request_id": eff_request_id,
                    "conversation_id": eff_conversation_id,
                    "as_of_date": normalized_as_of,
                    "app_mode": runtime_app_mode,
                    "is_mock": False,
                    "retry_count": 0,
                    "self_correction_attempts": 0,
                    "history_used": False,
                    "limitations": [],
                }
        except Exception:
            pass

    token = _CURRENT_AS_OF_DATE.set(normalized_as_of)
    try:
        try:
            agent = agent_override if agent_override is not None else _get_cached_agent()
            sig_params = _inspect.signature(agent.ask_backend).parameters
            supports_as_of = "as_of_date" in sig_params
            supports_history = "history" in sig_params

            if not supports_history and safe_history:
                limitations.append(
                    "Phiên bản Agent hiện cài đặt chưa hỗ trợ ngữ cảnh nhiều lượt; câu hỏi đang được xử lý độc lập."
                )

            # Nếu Agent cũ chưa hỗ trợ as_of_date và người dùng hỏi ngày cụ thể, chỉ gọi Agent khi có chứng cứ đã xác minh thời điểm
            can_invoke_agent = True
            if normalized_as_of and not supports_as_of:
                dated_hits = retrieve_unified_real_evidence(question, top_k=4, as_of_date=normalized_as_of)
                if not dated_hits:
                    can_invoke_agent = False
                    limitations.append(
                        f"Không có văn bản mang metadata ngày hiệu lực đầy đủ để xác minh quy định tại ngày {normalized_as_of}."
                    )

            if can_invoke_agent:
                call_kwargs: dict[str, Any] = {
                    "question": question,
                    "conversation_id": eff_conversation_id,
                    "request_id": eff_request_id,
                }
                if supports_as_of:
                    call_kwargs["as_of_date"] = normalized_as_of
                if supports_history:
                    call_kwargs["history"] = safe_history

                agent_resp = agent.ask_backend(**call_kwargs)
                if isinstance(agent_resp, dict):
                    actual_retry = int(
                        agent_resp.get("retry_count")
                        or agent_resp.get("self_correction_attempts")
                        or 0
                    )
                    agent_resp["request_id"] = agent_resp.get("request_id") or eff_request_id
                    agent_resp.setdefault("conversation_id", eff_conversation_id)
                    agent_resp.setdefault("as_of_date", normalized_as_of)
                    agent_resp.setdefault("app_mode", runtime_app_mode)
                    agent_resp.setdefault("is_mock", not has_llm_key)
                    agent_resp["retry_count"] = actual_retry
                    agent_resp["self_correction_attempts"] = actual_retry
                    agent_resp.setdefault("history_used", bool(supports_history and safe_history))
                    existing_lim = list(agent_resp.get("limitations") or [])
                    for lim in limitations:
                        if lim not in existing_lim:
                            existing_lim.append(lim)
                    agent_resp["limitations"] = existing_lim
                    if isinstance(agent_resp.get("citations"), list) and agent_resp["citations"]:
                        agent_resp["citations"] = hydrate_citations_from_supabase(agent_resp["citations"])
                        if isinstance(agent_resp.get("answer"), str):
                            agent_resp["answer"], agent_resp["citations"] = _renumber_answer_citations(
                                agent_resp["answer"],
                                agent_resp["citations"],
                            )
                    if agent_override is None and has_llm_key and not agent_resp.get("is_mock"):
                        record_llm_runtime_state(True)
                    return agent_resp
        except Exception as exc:
            if agent_override is None and has_llm_key:
                record_llm_runtime_state(False, type(exc).__name__)
            err_name = type(exc).__name__
            if any(tok in err_name.lower() for tok in ("timeout", "gemini", "apierror", "connection")):
                limitations.append(
                    f"Lỗi hệ thống/timeout khi gọi dịch vụ AI ({err_name}) — kết quả chưa thể xác minh, không phải kết luận pháp lý."
                )
            else:
                limitations.append(
                    f"LangGraph Agent không khả dụng cục bộ ({err_name}); đang đối chiếu trực tiếp nguồn văn bản thật."
                )
            logger.warning("Không thể chạy LangGraph Agent (%s) -> chuyển sang bộ điều phối dữ liệu thật nội bộ.", exc)

        if not _is_in_legal_scope(question):
            return {
                "answer": (
                    "Câu hỏi nằm ngoài phạm vi tra cứu pháp luật Việt Nam (Lao động, Giao thông, Dân sự, Giáo dục). "
                    "Hệ thống không truy xuất văn bản không liên quan."
                ),
                "citations": [],
                "citation_status": "NOT_VALIDATED",
                "request_id": eff_request_id,
                "conversation_id": eff_conversation_id,
                "as_of_date": normalized_as_of,
                "app_mode": "degraded" if has_llm_key else runtime_app_mode,
                "is_mock": False,
                "retry_count": 0,
                "self_correction_attempts": 0,
                "history_used": False,
                "limitations": limitations,
            }

        hits = retrieve_unified_real_evidence(question, top_k=4, as_of_date=normalized_as_of)
        if not hits:
            if normalized_as_of:
                limitations.append(
                    f"Thiếu bằng chứng metadata ngày hiệu lực (ngay_hieu_luc / phiên bản lịch sử) cho ngày {normalized_as_of}. "
                    "Hệ thống không trả quy định hiện hành thay cho ngày lịch sử đã chọn."
                )
                answer_msg = (
                    f"Chưa đủ căn cứ thời điểm hiệu lực để xác minh quy định áp dụng tại ngày {normalized_as_of}. "
                    "Các văn bản hiện có trong cơ sở dữ liệu thiếu metadata ngày hiệu lực tương ứng hoặc không còn/chưa có hiệu lực tại thời điểm này."
                )
            else:
                answer_msg = (
                    "Không tìm thấy quy định pháp luật khớp trực tiếp trong kho văn bản thật "
                    "cho câu hỏi này. Hệ thống không tự suy diễn."
                )
            return {
                "answer": answer_msg,
                "citations": [],
                "citation_status": "NOT_VALIDATED",
                "request_id": eff_request_id,
                "conversation_id": eff_conversation_id,
                "as_of_date": normalized_as_of,
                "app_mode": "degraded" if has_llm_key else runtime_app_mode,
                "is_mock": False,
                "retry_count": 0,
                "self_correction_attempts": 0,
                "history_used": False,
                "limitations": limitations,
            }

        # Kiểm chứng thực tế bằng CitationValidator nội bộ
        try:
            from backend.app._compat.agent_validator import CitationValidator
        except ImportError:
            CitationValidator = None  # type: ignore

        validator = CitationValidator() if CitationValidator else None
        citations: list[dict[str, Any]] = []
        valid_cnt = 0

        for h in hits:
            excerpt = str(h.get("content") or "").strip()[:520]
            issue_d, eff_d, _ = resolve_item_dates(h)
            v_status = "NOT_VALIDATED"
            if validator is not None and excerpt:
                res = validator.validate(claim=question, evidence=excerpt, is_mock_source=False)
                if res.status == "PASS":
                    v_status = "VALID"
                    valid_cnt += 1
                elif res.status == "FAIL":
                    v_status = "INVALID"
            citations.append(
                {
                    "document_id": h.get("document_id") or h.get("document_number") or h.get("doc_code"),
                    "version_id": h.get("version_id"),
                    "chunk_id": h.get("chunk_id"),
                    "document_name": str(h.get("document_name") or "Văn bản pháp luật"),
                    "document_number": h.get("document_number"),
                    "article": h.get("article"),
                    "clause": h.get("clause"),
                    "point": h.get("point"),
                    "url": h.get("url"),
                    "issue_date": issue_d.isoformat() if issue_d else None,
                    "effective_date": eff_d.isoformat() if eff_d else None,
                    "excerpt": excerpt,
                    "validation_status": v_status,
                }
            )

        if valid_cnt == len(citations) and valid_cnt > 0:
            overall_status = "VALID"
        elif valid_cnt > 0:
            overall_status = "PARTIALLY_VALID"
        else:
            overall_status = "NOT_VALIDATED"

        top_lines = []
        for idx, c in enumerate(citations[:3], 1):
            ref = f"{c['document_name']}" + (f" — {c['article']}" if c.get("article") else "")
            top_lines.append(f"[{idx}] {ref}: {c['excerpt'][:260]}...")

        date_header = f" (áp dụng tại ngày {normalized_as_of})" if normalized_as_of else ""
        answer = (
            f"Căn cứ đối chiếu dữ liệu pháp luật thật{date_header}:\n\n"
            + "\n\n".join(top_lines)
            + "\n\nLưu ý: Kết quả mang tính hỗ trợ tra cứu theo văn bản gốc đã đối chiếu, không thay thế tư vấn pháp lý chính thức."
        )
        return {
            "answer": answer,
            "citations": citations,
            "citation_status": overall_status,
            "request_id": eff_request_id,
            "conversation_id": eff_conversation_id,
            "as_of_date": normalized_as_of,
            "app_mode": "degraded" if runtime_app_mode == "live" else runtime_app_mode,
            "is_mock": False,
            "retry_count": 0,
            "self_correction_attempts": 0,
            "history_used": False,
            "limitations": limitations,
        }
    finally:
        _CURRENT_AS_OF_DATE.reset(token)

def _clean_display_document_name(name: str) -> str:
    """Làm sạch tiêu đề hiển thị bị cắt lửng hoặc lặp từ (không sửa DB)."""
    s = re.sub(r"\s+", " ", (name or "").strip())
    if not s:
        return s
    s = re.sub(r"(?i)\bQuy định\s+quy định\b", "Quy định", s)
    s = re.sub(r"\s+được sửa đổi,\s*bổ sung bởi\s*:?\s*$", "", s, flags=re.IGNORECASE)
    s = re.sub(r"[\s,;:-]+$", "", s)
    return s


def _renumber_answer_citations(
    answer: str,
    citations: list[dict[str, Any]],
) -> tuple[str, list[dict[str, Any]]]:
    """Đánh lại số [Nguồn X] trong câu trả lời khớp 1-1 với danh sách citations (1..N)."""
    if not answer or not citations:
        return answer, citations
    old_to_new: dict[int, int] = {}
    updated: list[dict[str, Any]] = []
    for new_idx, c in enumerate(citations, start=1):
        if isinstance(c, dict):
            c_copy = dict(c)
            old_idx = c_copy.get("source_index")
            if isinstance(old_idx, int) and old_idx >= 1 and old_idx not in old_to_new:
                old_to_new[old_idx] = new_idx
            c_copy["source_index"] = new_idx
            updated.append(c_copy)
        else:
            updated.append(c)
    if not old_to_new or all(k == v for k, v in old_to_new.items()):
        return answer, updated

    def _replace_tag(match: re.Match[str]) -> str:
        raw_nums = re.findall(r"\d+", match.group(0))
        mapped: list[str] = []
        for n_str in raw_nums:
            n = int(n_str)
            target = old_to_new.get(n)
            if target is not None:
                mapped.append(f"[Nguồn {target}]")
        if mapped:
            return " ".join(mapped)
        return match.group(0)

    renumbered = re.sub(
        r"\[Nguồn\s+\d+(?:\s*(?:,|;|và|&)\s*\d+)*\]",
        _replace_tag,
        answer,
        flags=re.IGNORECASE,
    )
    return renumbered, updated


def hydrate_citations_from_supabase(citations: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Lấy Tên văn bản, Số hiệu, Điều, Khoản, Điểm trực tiếp từ Supabase theo `chunk_id` (chỉ đọc)."""
    if not citations:
        return citations
    supa_url = (os.getenv("SUPABASE_DB_URL") or "").strip()
    chunk_ids = [
        str(c.get("chunk_id") or "").strip()
        for c in citations
        if isinstance(c, dict) and str(c.get("chunk_id") or "").strip()
    ]
    db_map: dict[str, dict[str, Any]] = {}
    if supa_url and chunk_ids:
        try:
            with _checkout_supabase_connection(supa_url, timeout=8) as (conn, cur_factory):
                cur = conn.cursor(cursor_factory=cur_factory) if cur_factory else conn.cursor()
                with cur:
                    cur.execute(
                        """
                        SELECT chunk_id, ten_van_ban, so_hieu, file_goc, dieu, khoan, diem, ngay_ban_hanh, trich_dan
                        FROM public.phap_luat_chunks
                        WHERE chunk_id = ANY(%s);
                        """,
                        (chunk_ids,),
                    )
                    db_map = {str(r["chunk_id"]): dict(r) for r in cur.fetchall()}
        except Exception as exc:
            logger.debug("hydrate_citations_from_supabase bỏ qua (%s)", type(exc).__name__)

    hydrated: list[dict[str, Any]] = []
    for c in citations:
        if not isinstance(c, dict):
            hydrated.append(c)
            continue
        c = dict(c)
        cid = str(c.get("chunk_id") or "").strip()
        row = db_map.get(cid)
        if row is not None:
            if row.get("ten_van_ban"):
                c["document_name"] = _clean_display_document_name(str(row["ten_van_ban"]))
            if row.get("so_hieu"):
                c["document_number"] = str(row["so_hieu"])
            if not c.get("document_id"):
                c["document_id"] = str(row.get("so_hieu") or row.get("file_goc") or "").strip() or None
            if row.get("dieu"):
                dieu_s = str(row["dieu"]).strip()
                c["article"] = dieu_s if dieu_s.lower().startswith("điều") else f"Điều {dieu_s}"
            if row.get("khoan"):
                khoan_s = str(row["khoan"]).strip()
                c["clause"] = khoan_s if khoan_s.lower().startswith("khoản") else f"Khoản {khoan_s}"
            if row.get("diem"):
                diem_s = str(row["diem"]).strip()
                c["point"] = diem_s if diem_s.lower().startswith("điểm") else f"Điểm {diem_s}"
        else:
            if c.get("document_name"):
                c["document_name"] = _clean_display_document_name(str(c["document_name"]))
            if not c.get("document_id") and c.get("document_number"):
                c["document_id"] = str(c["document_number"]).strip()
        hydrated.append(c)
    return hydrated


def _embed_query_hf_api(query: str) -> list[float]:
    """Tạo vector truy vấn BAAI/bge-m3 (1024-dim, L2-normalized) qua Hugging Face Inference API."""
    token = (os.getenv("HF_TOKEN") or "").strip()
    if not token:
        raise RuntimeError("Thiếu biến môi trường HF_TOKEN để gọi Hugging Face Inference API cho BAAI/bge-m3.")
    import math
    import httpx

    url = os.getenv(
        "HF_EMBEDDING_URL",
        "https://router.huggingface.co/hf-inference/models/BAAI/bge-m3/pipeline/feature-extraction",
    ).strip()
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    with httpx.Client(timeout=20.0) as client:
        resp = client.post(url, json={"inputs": query}, headers=headers)
        resp.raise_for_status()
        data = resp.json()
    vec = data[0] if (isinstance(data, list) and data and isinstance(data[0], list)) else data
    if not isinstance(vec, list) or len(vec) != 1024:
        raise ValueError(f"HF Inference trả vector không hợp lệ: dim={len(vec) if isinstance(vec, list) else type(vec).__name__} (cần 1024)")
    vec_f = [float(x) for x in vec]
    norm = math.sqrt(sum(x * x for x in vec_f)) or 1.0
    return [x / norm for x in vec_f]


def get_qdrant_domain_stats() -> dict[str, Any]:
    """Đếm trực tiếp số văn bản và chunks theo 4 lĩnh vực (ưu tiên Supabase pgvector, fallback Qdrant)."""
    if "qdrant_domain_stats" in _CACHE:
        return _CACHE["qdrant_domain_stats"]

    supa_url = (os.getenv("SUPABASE_DB_URL") or "").strip()
    if supa_url:
        try:
            from rag.pgvector_retriever import get_pgvector_stats  # type: ignore

            pg_stats = get_pgvector_stats(supa_url)
            if pg_stats.get("connected") and pg_stats.get("total_chunks", 0) > 0:
                _CACHE["qdrant_domain_stats"] = pg_stats
                return pg_stats
        except Exception as exc:
            logger.warning("rag.pgvector_retriever.get_pgvector_stats fallback (%s) -> truy vấn trực tiếp qua _open_supabase_connection.", type(exc).__name__)
            try:
                conn, cf = _open_supabase_connection(supa_url, timeout=10)
                try:
                    cur = conn.cursor(cursor_factory=cf) if cf else conn.cursor()
                    with cur:
                        cur.execute(
                            """
                            SELECT linh_vuc, COUNT(DISTINCT file_goc)::int AS docs, COUNT(*)::int AS chunks
                            FROM public.phap_luat_chunks
                            WHERE file_goc <> ''
                            GROUP BY linh_vuc
                            ORDER BY linh_vuc;
                            """
                        )
                        by_dom: dict[str, dict[str, int]] = {}
                        tot_docs = 0
                        tot_chunks = 0
                        for row in cur.fetchall():
                            rd = dict(row)
                            lv = str(rd.get("linh_vuc") or "khac")
                            d_cnt = int(rd.get("docs") or 0)
                            c_cnt = int(rd.get("chunks") or 0)
                            by_dom[lv] = {"documents_count": d_cnt, "chunks_count": c_cnt}
                            tot_docs += d_cnt
                            tot_chunks += c_cnt
                        if tot_chunks > 0:
                            pg_stats = {
                                "connected": True,
                                "collection": "phap_luat_chunks",
                                "total_chunks": tot_chunks,
                                "total_documents": tot_docs,
                                "vector_dim": 1024,
                                "by_domain": by_dom,
                            }
                            _CACHE["qdrant_domain_stats"] = pg_stats
                            return pg_stats
                finally:
                    conn.close()
            except Exception as exc2:
                logger.warning("Không thể thống kê Supabase pgvector: %s", type(exc2).__name__)

    info = _probe_qdrant_status()
    result: dict[str, Any] = {
        "connected": info["qdrant_connected"],
        "collection": info["qdrant_collection"],
        "total_chunks": info["qdrant_points"],
        "total_documents": 0,
        "vector_dim": info["qdrant_dim"],
        "by_domain": {},
    }
    if not info["qdrant_connected"]:
        return result

    # Ưu tiên pure REST (httpx) khi Qdrant server đang chạy — tránh bị Windows chặn DLL cygrpc
    if info["qdrant_mode"] == "server" and info["qdrant_url"]:
        try:
            import httpx  # type: ignore

            headers = {"Content-Type": "application/json"}
            api_key = os.getenv("QDRANT_API_KEY")
            if api_key:
                headers["api-key"] = api_key
            base = str(info["qdrant_url"]).rstrip("/")
            dom_docs: dict[str, set[str]] = {}
            dom_chunks: dict[str, int] = {}
            all_docs: set[str] = set()
            offset = None
            with httpx.Client(timeout=15.0) as hclient:
                while True:
                    body: dict[str, Any] = {
                        "limit": 1000,
                        "with_payload": ["file_goc", "linh_vuc"],
                        "with_vector": False,
                    }
                    if offset is not None:
                        body["offset"] = offset
                    resp = hclient.post(f"{base}/collections/{info['qdrant_collection']}/points/scroll", json=body, headers=headers)
                    resp.raise_for_status()
                    data = (resp.json() or {}).get("result") or {}
                    pts = data.get("points") or []
                    for p in pts:
                        payload = p.get("payload") or {}
                        lv = str(payload.get("linh_vuc") or "khac")
                        fg = payload.get("file_goc")
                        dom_chunks[lv] = dom_chunks.get(lv, 0) + 1
                        if fg:
                            all_docs.add(str(fg))
                            dom_docs.setdefault(lv, set()).add(str(fg))
                    offset = data.get("next_page_offset")
                    if offset is None:
                        break
            result["total_documents"] = len(all_docs)
            result["by_domain"] = {
                lv: {"documents_count": len(dom_docs.get(lv, set())), "chunks_count": cnt}
                for lv, cnt in sorted(dom_chunks.items())
            }
            _CACHE["qdrant_domain_stats"] = result
            return result
        except Exception as exc:
            logger.warning("Không thể thống kê Qdrant REST theo lĩnh vực: %s", exc)
            return result

    try:
        from qdrant_client import QdrantClient  # type: ignore

        root = _find_repo_root()
        if info["qdrant_mode"] == "server" and info["qdrant_url"]:
            client = QdrantClient(url=str(info["qdrant_url"]), timeout=10, check_compatibility=False)
        else:
            client = QdrantClient(path=str(root / "data" / "qdrant"))
        try:
            dom_docs: dict[str, set[str]] = {}
            dom_chunks: dict[str, int] = {}
            all_docs: set[str] = set()
            offset = None
            while True:
                pts, offset = client.scroll(
                    info["qdrant_collection"],
                    limit=1000,
                    offset=offset,
                    with_payload=["file_goc", "linh_vuc"],
                    with_vectors=False,
                )
                for p in pts:
                    payload = p.payload or {}
                    lv = str(payload.get("linh_vuc") or "khac")
                    fg = payload.get("file_goc")
                    dom_chunks[lv] = dom_chunks.get(lv, 0) + 1
                    if fg:
                        all_docs.add(str(fg))
                        dom_docs.setdefault(lv, set()).add(str(fg))
                if offset is None:
                    break
            result["total_documents"] = len(all_docs)
            result["by_domain"] = {
                lv: {"documents_count": len(dom_docs.get(lv, set())), "chunks_count": cnt}
                for lv, cnt in sorted(dom_chunks.items())
            }
            _CACHE["qdrant_domain_stats"] = result
        finally:
            client.close()
    except Exception as exc:
        logger.warning("Không thể thống kê Qdrant theo lĩnh vực: %s", exc)
    return result


_LAST_DOCUMENTS_ERROR: str | None = None


def get_qdrant_documents_error() -> str | None:
    """Trả lỗi gần nhất khi lấy danh sách văn bản từ Supabase/Qdrant (không chứa secret)."""
    return _LAST_DOCUMENTS_ERROR


def get_qdrant_documents(domain: str | None = None) -> list[dict[str, Any]]:
    """Lấy danh sách văn bản pháp luật THẬT (ưu tiên Supabase pgvector, fallback Qdrant)."""
    global _LAST_DOCUMENTS_ERROR
    _LAST_DOCUMENTS_ERROR = None
    if "qdrant_documents_list" not in _CACHE:
        supa_url = (os.getenv("SUPABASE_DB_URL") or "").strip()
        if supa_url:
            try:
                conn, cur_factory = _open_supabase_connection(supa_url, timeout=10)
                try:
                    cur = conn.cursor(cursor_factory=cur_factory) if cur_factory else conn.cursor()
                    with cur:
                        cur.execute(
                            """
                            SELECT file_goc, linh_vuc,
                                   MAX(ten_van_ban) AS ten_van_ban,
                                   MAX(so_hieu) AS so_hieu,
                                   MAX(loai_van_ban) AS loai_van_ban,
                                   MAX(ngay_ban_hanh) AS ngay_ban_hanh,
                                   COUNT(*)::int AS chunks_count,
                                   MIN(trich_dan) AS sample_citation,
                                   LEFT(MIN(noi_dung), 900) AS sample_content
                            FROM public.phap_luat_chunks
                            WHERE file_goc <> ''
                            GROUP BY file_goc, linh_vuc
                            ORDER BY linh_vuc, LOWER(MAX(ten_van_ban));
                            """
                        )
                        pg_docs = [dict(r) for r in cur.fetchall()]
                    if pg_docs:
                        _CACHE["qdrant_documents_list"] = pg_docs
                    else:
                        _LAST_DOCUMENTS_ERROR = "Supabase connected but returned 0 documents"
                finally:
                    conn.close()
            except Exception as exc:
                _LAST_DOCUMENTS_ERROR = f"Supabase error: {type(exc).__name__}"
                logger.warning("Không thể lấy danh sách văn bản từ Supabase pgvector: %s", type(exc).__name__)

    if "qdrant_documents_list" not in _CACHE:
        info = _probe_qdrant_status()
        docs_map: dict[str, dict[str, Any]] = {}
        if info["qdrant_connected"] and info["qdrant_mode"] == "server" and info["qdrant_url"]:
            try:
                import httpx  # type: ignore

                headers = {"Content-Type": "application/json"}
                api_key = os.getenv("QDRANT_API_KEY")
                if api_key:
                    headers["api-key"] = api_key
                base = str(info["qdrant_url"]).rstrip("/")
                offset = None
                with httpx.Client(timeout=15.0) as hclient:
                    while True:
                        body: dict[str, Any] = {
                            "limit": 1000,
                            "with_payload": ["file_goc", "linh_vuc", "ten_van_ban", "so_hieu", "loai_van_ban", "ngay_ban_hanh", "noi_dung", "trich_dan"],
                            "with_vector": False,
                        }
                        if offset is not None:
                            body["offset"] = offset
                        resp = hclient.post(f"{base}/collections/{info['qdrant_collection']}/points/scroll", json=body, headers=headers)
                        resp.raise_for_status()
                        data = (resp.json() or {}).get("result") or {}
                        for p in data.get("points") or []:
                            pl = p.get("payload") or {}
                            fg = str(pl.get("file_goc") or "").strip()
                            if not fg:
                                continue
                            if fg not in docs_map:
                                docs_map[fg] = {
                                    "file_goc": fg,
                                    "linh_vuc": str(pl.get("linh_vuc") or "khac"),
                                    "ten_van_ban": str(pl.get("ten_van_ban") or pl.get("so_hieu") or fg),
                                    "so_hieu": str(pl.get("so_hieu") or ""),
                                    "loai_van_ban": str(pl.get("loai_van_ban") or ""),
                                    "ngay_ban_hanh": str(pl.get("ngay_ban_hanh") or ""),
                                    "chunks_count": 0,
                                    "sample_citation": str(pl.get("trich_dan") or ""),
                                    "sample_content": str(pl.get("noi_dung") or "")[:900],
                                }
                            docs_map[fg]["chunks_count"] += 1
                        offset = data.get("next_page_offset")
                        if offset is None:
                            break
                _CACHE["qdrant_documents_list"] = sorted(
                    docs_map.values(),
                    key=lambda d: (d["linh_vuc"], d["ten_van_ban"].lower()),
                )
            except Exception as exc:
                logger.warning("Không thể lấy danh sách văn bản từ Qdrant REST: %s", exc)
                return []
        elif info["qdrant_connected"]:
            try:
                from qdrant_client import QdrantClient  # type: ignore

                root = _find_repo_root()
                client = QdrantClient(path=str(root / "data" / "qdrant"))
                try:
                    offset = None
                    while True:
                        pts, offset = client.scroll(
                            info["qdrant_collection"],
                            limit=1000,
                            offset=offset,
                            with_payload=["file_goc", "linh_vuc", "ten_van_ban", "so_hieu", "loai_van_ban", "ngay_ban_hanh", "noi_dung", "trich_dan"],
                            with_vectors=False,
                        )
                        for p in pts:
                            pl = p.payload or {}
                            fg = str(pl.get("file_goc") or "").strip()
                            if not fg:
                                continue
                            if fg not in docs_map:
                                docs_map[fg] = {
                                    "file_goc": fg,
                                    "linh_vuc": str(pl.get("linh_vuc") or "khac"),
                                    "ten_van_ban": str(pl.get("ten_van_ban") or pl.get("so_hieu") or fg),
                                    "so_hieu": str(pl.get("so_hieu") or ""),
                                    "loai_van_ban": str(pl.get("loai_van_ban") or ""),
                                    "ngay_ban_hanh": str(pl.get("ngay_ban_hanh") or ""),
                                    "chunks_count": 0,
                                    "sample_citation": str(pl.get("trich_dan") or ""),
                                    "sample_content": str(pl.get("noi_dung") or "")[:900],
                                }
                            docs_map[fg]["chunks_count"] += 1
                        if offset is None:
                            break
                    _CACHE["qdrant_documents_list"] = sorted(
                        docs_map.values(),
                        key=lambda d: (d["linh_vuc"], d["ten_van_ban"].lower()),
                    )
                finally:
                    client.close()
            except Exception as exc:
                logger.warning("Không thể lấy danh sách văn bản từ Qdrant: %s", exc)
                return []
        else:
            return []

    items: list[dict[str, Any]] = _CACHE["qdrant_documents_list"]
    if domain:
        return [d for d in items if d["linh_vuc"] == domain]
    return items


def get_team_data_summary() -> dict[str, Any]:
    """Thống kê dữ liệu thật đã kết nối từ cả 2 nhánh feature/rag (Hiền) và feature/agent (Ánh)."""
    docs_dir = _resolve_rag_docs_dir()
    hien_files = sorted(p.name for p in docs_dir.glob("*.txt")) if docs_dir.exists() else []
    catalog = get_team_catalog()
    seed = _load_agent_seed_chunks()
    eval_qs = get_team_eval_questions()
    hien_chunks = _load_hien_txt_chunks()
    qdrant_stats = get_qdrant_domain_stats()

    cat_by_domain: dict[str, int] = {}
    for item in catalog:
        d = str(item.get("domain") or "other")
        cat_by_domain[d] = cat_by_domain.get(d, 0) + 1

    eval_by_category: dict[str, int] = {}
    for q in eval_qs:
        c = str(q.get("category") or "Other")
        eval_by_category[c] = eval_by_category.get(c, 0) + 1

    return {
        "connected": True,
        "qdrant_corpus": qdrant_stats,
        "rag_branch": {
            "owner": "Nguyễn Thanh Hiền (feature/rag)",
            "documents_count": qdrant_stats["total_documents"] or len(hien_files),
            "parsed_article_chunks": qdrant_stats["total_chunks"] or len(hien_chunks),
            "by_domain": qdrant_stats["by_domain"],
            "bundled_txt_count": len(hien_files),
            "files": hien_files,
        },
        "agent_branch": {
            "owner": "Đặng Thị Ngọc Ánh (feature/agent)",
            "catalog_documents_count": len(catalog),
            "catalog_by_domain": cat_by_domain,
            "seed_article_chunks": len(seed),
            "eval_questions_count": len(eval_qs),
            "eval_by_category": eval_by_category,
        },
    }


def _probe_supabase_status() -> dict[str, Any]:
    """Kiểm tra kết nối Supabase PostgreSQL (không bao giờ trả về hoặc log SUPABASE_DB_URL)."""
    supa_url = (os.getenv("SUPABASE_DB_URL") or "").strip()
    if not supa_url:
        return {
            "supabase_configured": False,
            "supabase_connected": False,
            "supabase_chunks": 0,
            "supabase_documents": 0,
            "supabase_error": "SUPABASE_DB_URL is not configured",
        }
    try:
        conn, _ = _open_supabase_connection(supa_url, timeout=10)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT COUNT(*)::int AS cnt, COUNT(DISTINCT file_goc)::int AS docs "
                    "FROM public.phap_luat_chunks WHERE file_goc <> '';"
                )
                row = cur.fetchone()
            if isinstance(row, dict):
                cnt_val = int(row.get("cnt") or 0)
                docs_val = int(row.get("docs") or 0)
            elif row:
                cnt_val = int(row[0] or 0)
                docs_val = int(row[1] or 0)
            else:
                cnt_val, docs_val = 0, 0
            return {
                "supabase_configured": True,
                "supabase_connected": True,
                "supabase_chunks": cnt_val,
                "supabase_documents": docs_val,
                "supabase_error": None,
            }
        finally:
            conn.close()
    except Exception as exc:
        return {
            "supabase_configured": True,
            "supabase_connected": False,
            "supabase_chunks": 0,
            "supabase_documents": 0,
            "supabase_error": f"{type(exc).__name__}",
        }


_INTEGRATION_STATUS_TTL_SEC = 30.0


def get_integration_status(force_refresh: bool = False, *, lightweight: bool = False) -> dict[str, Any]:
    """Báo cáo trạng thái kết nối thực tế giữa Backend (Hân) với RAG (Hiền), Agent (Ánh), Supabase, Qdrant và LLM (có TTL cache 30s)."""
    import time as _time

    cache_key = "integration_status_light_ttl" if lightweight else "integration_status_ttl"
    if not force_refresh:
        cached = _CACHE.get(cache_key) or _CACHE.get("integration_status_ttl")
        if cached is not None:
            ts, payload = cached
            if (_time.monotonic() - ts) <= _INTEGRATION_STATUS_TTL_SEC:
                return dict(payload)
    rag_module = False
    agent_module = False
    llm_provider = "unavailable"
    llm_configured = False
    try:
        import rag.truy_xuat  # type: ignore  # noqa: F401

        rag_module = True
    except Exception:
        pass
    try:
        import agent.runner  # type: ignore  # noqa: F401
        from agent.config import AgentConfig  # type: ignore

        agent_module = True
        cfg = AgentConfig.from_env()
        resolved = cfg.resolve_provider()
        llm_provider = resolved
        llm_configured = resolved in {"gemini", "openai"}
    except Exception:
        pass

    supabase_info = _probe_supabase_status()
    if lightweight:
        # Readiness probe không tải mô hình embedding nặng hay đọc toàn bộ corpus .txt
        qdrant_info = (
            {
                "qdrant_connected": False,
                "qdrant_mode": "supabase_cloud",
                "qdrant_collection": "phap_luat_chunks",
                "qdrant_points": supabase_info["supabase_chunks"],
                "qdrant_dim": 0,
                "qdrant_url": None,
                "qdrant_error": None,
                "embedding_model": "",
            }
            if supabase_info["supabase_connected"]
            else _probe_qdrant_status()
        )
        result = {
            "rag_module_connected": rag_module or supabase_info["supabase_connected"] or qdrant_info["qdrant_connected"],
            "agent_langgraph_connected": agent_module,
            "supabase_configured": supabase_info["supabase_configured"],
            "supabase_connected": supabase_info["supabase_connected"],
            "supabase_chunks": supabase_info["supabase_chunks"],
            "supabase_documents": supabase_info["supabase_documents"],
            "supabase_error": supabase_info["supabase_error"],
            "qdrant_connected": qdrant_info["qdrant_connected"],
            "qdrant_mode": qdrant_info["qdrant_mode"],
            "qdrant_collection": qdrant_info["qdrant_collection"],
            "qdrant_points": qdrant_info["qdrant_points"],
            "qdrant_dim": qdrant_info["qdrant_dim"],
            "qdrant_url": qdrant_info["qdrant_url"],
            "qdrant_error": qdrant_info["qdrant_error"],
            "llm_provider": llm_provider,
            "llm_configured": llm_configured,
            "llm_runtime_status": _LLM_RUNTIME_STATE["status"],
            "llm_last_error": _LLM_RUNTIME_STATE["last_error"],
            "retrieval_mode": "supabase_fts" if supabase_info["supabase_connected"] else "real_corpus_lexical",
        }
        _CACHE[cache_key] = (_time.monotonic(), result)
        return dict(result)
    qdrant_info = _probe_qdrant_status()
    emb_ok, emb_err = _probe_embedding_backend()
    semantic_live = bool(qdrant_info["qdrant_connected"] and qdrant_info["qdrant_mode"] == "server" and emb_ok)
    if supabase_info["supabase_connected"]:
        retrieval_mode = "supabase_fts"
    elif semantic_live:
        retrieval_mode = "qdrant_semantic"
    else:
        retrieval_mode = "real_corpus_lexical"
    summary = get_team_data_summary()
    result = {
        "rag_module_connected": rag_module or summary["rag_branch"]["documents_count"] > 0,
        "agent_langgraph_connected": agent_module,
        "supabase_configured": supabase_info["supabase_configured"],
        "supabase_connected": supabase_info["supabase_connected"],
        "supabase_chunks": supabase_info["supabase_chunks"],
        "supabase_documents": supabase_info["supabase_documents"],
        "supabase_error": supabase_info["supabase_error"],
        "qdrant_connected": qdrant_info["qdrant_connected"],
        "qdrant_mode": qdrant_info["qdrant_mode"],
        "qdrant_collection": qdrant_info["qdrant_collection"],
        "qdrant_points": qdrant_info["qdrant_points"],
        "qdrant_dim": qdrant_info["qdrant_dim"],
        "qdrant_url": qdrant_info["qdrant_url"],
        "qdrant_error": qdrant_info["qdrant_error"],
        "embedding_model": qdrant_info["embedding_model"],
        "embedding_ready": emb_ok,
        "embedding_error": emb_err,
        "llm_provider": llm_provider,
        "llm_configured": llm_configured,
        "llm_runtime_status": _LLM_RUNTIME_STATE["status"],
        "llm_last_error": _LLM_RUNTIME_STATE["last_error"],
        "retrieval_mode": retrieval_mode,
        "real_rag_documents_count": summary["rag_branch"]["documents_count"],
        "real_rag_article_chunks": summary["rag_branch"]["parsed_article_chunks"],
        "real_agent_catalog_count": summary["agent_branch"]["catalog_documents_count"],
        "real_agent_seed_chunks": summary["agent_branch"]["seed_article_chunks"],
        "real_agent_eval_questions": summary["agent_branch"]["eval_questions_count"],
    }
    _CACHE["integration_status_ttl"] = (_time.monotonic(), result)
    return dict(result)
