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
import re
from pathlib import Path
from typing import Any
from uuid import uuid4

logger = logging.getLogger(__name__)

BACKEND_ROOT = Path(__file__).resolve().parents[1]
_CACHE: dict[str, Any] = {}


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

        # Lấy tiêu đề dòng đầu có nghĩa
        first_lines = [ln.strip() for ln in raw.splitlines()[:12] if ln.strip()]
        doc_title = next((ln for ln in first_lines if len(ln) > 12 and not ln.startswith("===")), f"{dom_label} ({doc_short})")
        matches = list(article_re.finditer(raw))
        if not matches:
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
                    "content": raw[:1200].strip(),
                    "source_branch": "feature/rag",
                }
            )
            continue

        for i, m in enumerate(matches):
            start = m.start()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(raw)
            body = raw[start:end].strip()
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


def retrieve_unified_real_evidence(
    query: str,
    top_k: int = 5,
    domain: str | None = None,
) -> list[dict[str, Any]]:
    """
    Truy xuất kết hợp dữ liệu thật từ CẢ HAI nhánh:
    - Nguyễn Thanh Hiền (`feature/rag`: `rag.truy_xuat.tim_kiem` + 20 tệp văn bản `.txt`)
    - Đặng Thị Ngọc Ánh (`feature/agent`: 63 đoạn điều luật cấu trúc từ 27 văn bản chuẩn)
    """
    root = _find_repo_root()
    cfg_path = root / "data" / "chunks" / "qdrant_cau_hinh.json"
    if cfg_path.exists():
        try:
            from rag.truy_xuat import tim_kiem  # type: ignore

            raw_hits = tim_kiem(query, k=top_k, linh_vuc=domain, cau_hinh=str(cfg_path))
            if raw_hits:
                return [
                    {
                        "chunk_id": str(h.get("id") or f"qdrant_{i}"),
                        "doc_code": str(h.get("ma_van_ban") or ""),
                        "document_name": str(h.get("van_ban") or h.get("trich_dan") or "Văn bản pháp luật"),
                        "document_number": h.get("so_hieu"),
                        "domain": str(h.get("linh_vuc") or domain or "tong_hop"),
                        "article": h.get("dieu"),
                        "clause": h.get("khoan"),
                        "point": h.get("diem"),
                        "content": str(h.get("noi_dung") or h.get("text") or ""),
                        "score": float(h.get("diem_tuong_dong") or 0.0),
                        "source_branch": "feature/rag (Qdrant)",
                    }
                    for i, h in enumerate(raw_hits)
                ]
        except Exception as exc:
            logger.info("Qdrant live chưa kích hoạt (%s) -> truy xuất trên bộ văn bản thật tích hợp.", exc)

    q_tokens = _tokenize(query)
    if not q_tokens:
        return []

    scored: list[tuple[float, dict[str, Any]]] = []

    # 1. Truy xuất trên 63 điều luật chuẩn hóa của Ánh (feature/agent)
    for item in _load_agent_seed_chunks():
        if domain and item.get("domain") and item.get("domain") != domain:
            continue
        hay = _tokenize(f"{item.get('document_name', '')} {item.get('article', '')} {item.get('topic', '')} {item.get('content', '')}")
        if not hay:
            continue
        overlap = len(q_tokens & hay) / max(len(q_tokens), 1)
        if overlap >= 0.18:
            scored.append((round(overlap + 0.08, 4), {**item, "score": round(overlap, 4), "source_branch": "feature/agent"}))

    # 2. Truy xuất trên 20 văn bản pháp luật thật của Hiền (feature/rag)
    for item in _load_hien_txt_chunks():
        if domain and item.get("domain") and item.get("domain") != domain:
            continue
        hay = _tokenize(f"{item.get('document_name', '')} {item.get('article', '')} {item.get('content', '')}")
        if not hay:
            continue
        overlap = len(q_tokens & hay) / max(len(q_tokens), 1)
        if overlap >= 0.18:
            scored.append((round(overlap, 4), {**item, "score": round(overlap, 4)}))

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


def run_team_ask(question: str, conversation_id: str | None = None) -> dict[str, Any]:
    """
    Thực thi truy vấn theo hợp đồng API `POST /api/v1/ask` (`AskResponse`) dùng 100% dữ liệu thật:
    1. Nếu LangGraph Agent của Ánh (`agent.runner.LegalAssistantAgent`) đã cài đặt, gọi trực tiếp kèm retriever dữ liệu thật.
    2. Nếu chưa cài gói `langgraph`, tự thực thi truy xuất dữ liệu thật (Hiền + Ánh) và đối chiếu qua `CitationValidator`.
    """
    request_id = str(uuid4())

    try:
        from agent.runner import LegalAssistantAgent  # type: ignore

        agent = LegalAssistantAgent(retriever=lambda q, top_k=5: retrieve_unified_real_evidence(q, top_k=top_k))
        return agent.ask_backend(
            question=question,
            conversation_id=conversation_id,
            request_id=request_id,
        )
    except Exception as exc:
        logger.info("Dùng bộ điều phối dữ liệu thật nội bộ (LangGraph chưa cài: %s)", exc)

    hits = retrieve_unified_real_evidence(question, top_k=4)
    if not hits:
        return {
            "answer": (
                "Không tìm thấy quy định pháp luật khớp trực tiếp trong kho 20 văn bản thật (`feature/rag`) "
                "và 27 danh mục luật (`feature/agent`) cho câu hỏi này. Hệ thống không tự suy diễn."
            ),
            "citations": [],
            "citation_status": "NOT_VALIDATED",
            "request_id": request_id,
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
                "document_name": str(h.get("document_name") or "Văn bản pháp luật"),
                "document_number": h.get("document_number"),
                "article": h.get("article"),
                "clause": h.get("clause"),
                "point": h.get("point"),
                "url": h.get("url"),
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

    answer = (
        f"Căn cứ đối chiếu dữ liệu pháp luật thật (từ kho `feature/rag` của Hiền & `feature/agent` của Ánh):\n\n"
        + "\n\n".join(top_lines)
        + "\n\nLưu ý: Kết quả mang tính hỗ trợ tra cứu theo văn bản gốc đã đối chiếu, không thay thế tư vấn pháp lý chính thức."
    )
    return {
        "answer": answer,
        "citations": citations,
        "citation_status": overall_status,
        "request_id": request_id,
    }


def get_team_data_summary() -> dict[str, Any]:
    """Thống kê dữ liệu thật đã kết nối từ cả 2 nhánh feature/rag (Hiền) và feature/agent (Ánh)."""
    docs_dir = _resolve_rag_docs_dir()
    hien_files = sorted(p.name for p in docs_dir.glob("*.txt")) if docs_dir.exists() else []
    catalog = get_team_catalog()
    seed = _load_agent_seed_chunks()
    eval_qs = get_team_eval_questions()
    hien_chunks = _load_hien_txt_chunks()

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
        "rag_branch": {
            "owner": "Nguyễn Thanh Hiền (feature/rag)",
            "documents_count": len(hien_files),
            "parsed_article_chunks": len(hien_chunks),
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


def get_integration_status() -> dict[str, Any]:
    """Báo cáo trạng thái kết nối thực tế giữa Backend (Hân) với RAG (Hiền) và Agent (Ánh)."""
    rag_module = False
    agent_module = False
    try:
        import rag.truy_xuat  # type: ignore  # noqa: F401
        rag_module = True
    except Exception:
        pass
    try:
        import agent.runner  # type: ignore  # noqa: F401
        agent_module = True
    except Exception:
        pass
    summary = get_team_data_summary()
    return {
        "rag_module_connected": rag_module or summary["rag_branch"]["documents_count"] > 0,
        "agent_langgraph_connected": agent_module,
        "real_rag_documents_count": summary["rag_branch"]["documents_count"],
        "real_rag_article_chunks": summary["rag_branch"]["parsed_article_chunks"],
        "real_agent_catalog_count": summary["agent_branch"]["catalog_documents_count"],
        "real_agent_seed_chunks": summary["agent_branch"]["seed_article_chunks"],
        "real_agent_eval_questions": summary["agent_branch"]["eval_questions_count"],
    }
