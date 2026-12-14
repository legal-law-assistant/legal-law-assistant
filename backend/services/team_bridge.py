"""
Cầu nối tích hợp liên nhóm (Team Integration Bridge — Đỗ Lê Hân / feature/backend).

Kết nối trực tiếp Backend FastAPI với:
1. Module RAG của Nguyễn Thanh Hiền (`feature/rag`):
   - `rag.truy_xuat.tim_kiem` (Qdrant Vector Search)
   - Dự phòng đọc trực tiếp `data/chunks/chunks.jsonl` nếu Qdrant chưa khởi tạo.
2. Module LangGraph Agent & Citation Validator của Đặng Thị Ngọc Ánh (`feature/agent`):
   - `agent.runner.LegalAssistantAgent` (`StateGraph` + Multi-Document Retrieval + Self-Correction)
   - Bọc hàm truy xuất RAG của Hiền qua `RagCallableAdapter` để Agent sử dụng dữ liệu thật.
3. Dự phòng an toàn:
   - Nếu chạy độc lập trong môi trường kiểm thử tách biệt (chưa ghép `agent/` hoặc `rag/`),
     trả về `NOT_VALIDATED` theo đúng hợp đồng API, tuyệt đối không giả mạo trích dẫn hoặc `VALID`/`PASS`.
"""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any
from uuid import uuid4

logger = logging.getLogger(__name__)

_CHUNKS_CACHE: list[dict[str, Any]] | None = None


def _tokenize(text: str) -> set[str]:
    return set(re.findall(r"[0-9A-Za-zÀ-ỹ]{2,}", (text or "").lower()))


def _find_repo_root() -> Path:
    here = Path(__file__).resolve()
    for parent in [here.parents[1], here.parents[2], Path.cwd()]:
        if (parent / "data").exists() or (parent / "agent").exists() or (parent / "rag").exists():
            return parent
    return Path.cwd()


def _load_hien_chunks_jsonl() -> list[dict[str, Any]]:
    global _CHUNKS_CACHE
    if _CHUNKS_CACHE is not None:
        return _CHUNKS_CACHE
    root = _find_repo_root()
    candidates = [
        root / "data" / "chunks" / "chunks.jsonl",
        Path("data/chunks/chunks.jsonl"),
    ]
    rows: list[dict[str, Any]] = []
    for path in candidates:
        if path.exists():
            try:
                with path.open("r", encoding="utf-8") as fh:
                    for line in fh:
                        line = line.strip()
                        if line:
                            rows.append(json.loads(line))
                break
            except Exception as exc:
                logger.warning("Không đọc được %s: %s", path, exc)
    _CHUNKS_CACHE = rows
    return rows


def retrieve_from_hien_rag(
    query: str,
    top_k: int = 5,
    domain: str | None = None,
) -> list[dict[str, Any]]:
    """
    Truy xuất đoạn luật từ module RAG của Nguyễn Thanh Hiền (`feature/rag`).
    Ưu tiên `rag.truy_xuat.tim_kiem` (Qdrant); nếu chưa build Qdrant cục bộ thì tìm trên `data/chunks/chunks.jsonl`.
    """
    root = _find_repo_root()
    cfg_path = root / "data" / "chunks" / "qdrant_cau_hinh.json"

    if cfg_path.exists():
        try:
            from rag.truy_xuat import tim_kiem  # type: ignore

            raw_hits = tim_kiem(query, k=top_k, linh_vuc=domain, cau_hinh=str(cfg_path))
            normalized: list[dict[str, Any]] = []
            for idx, item in enumerate(raw_hits):
                normalized.append(
                    {
                        "chunk_id": str(item.get("id") or f"rag_{idx}"),
                        "doc_code": str(item.get("ma_van_ban") or ""),
                        "document_name": str(item.get("van_ban") or item.get("trich_dan") or "Văn bản pháp luật"),
                        "document_number": item.get("so_hieu"),
                        "domain": str(item.get("linh_vuc") or domain or "tong_hop"),
                        "article": item.get("dieu"),
                        "clause": item.get("khoan"),
                        "point": item.get("diem"),
                        "content": str(item.get("noi_dung") or item.get("text") or ""),
                        "score": float(item.get("diem_tuong_dong") or 0.0),
                    }
                )
            if normalized:
                return normalized
        except Exception as exc:
            logger.info("Bỏ qua rag.truy_xuat.tim_kiem (chuyển sang JSONL fallback): %s", exc)

    # Fallback tìm trên data/chunks/chunks.jsonl của Hiền (không cần server Qdrant vẫn chạy offline)
    chunks = _load_hien_chunks_jsonl()
    if not chunks:
        return []

    q_tokens = _tokenize(query)
    if not q_tokens:
        return []

    scored: list[tuple[float, dict[str, Any]]] = []
    for idx, ch in enumerate(chunks):
        if domain and ch.get("linh_vuc") and ch.get("linh_vuc") != domain:
            continue
        text = str(ch.get("noi_dung") or ch.get("text") or "")
        title = str(ch.get("van_ban") or ch.get("trich_dan") or "")
        hay_tokens = _tokenize(f"{title} {text}")
        if not hay_tokens:
            continue
        overlap = len(q_tokens & hay_tokens) / max(len(q_tokens), 1)
        if overlap > 0.12:
            scored.append(
                (
                    round(overlap, 4),
                    {
                        "chunk_id": str(ch.get("id") or f"jsonl_{idx}"),
                        "doc_code": str(ch.get("ma_van_ban") or ""),
                        "document_name": title or "Văn bản pháp luật",
                        "document_number": ch.get("so_hieu"),
                        "domain": str(ch.get("linh_vuc") or "tong_hop"),
                        "article": ch.get("dieu"),
                        "clause": ch.get("khoan"),
                        "point": ch.get("diem"),
                        "content": text,
                        "score": round(overlap, 4),
                    },
                )
            )
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [item for _, item in scored[:top_k]]


def run_team_ask(question: str, conversation_id: str | None = None) -> dict[str, Any]:
    """
    Thực thi truy vấn theo hợp đồng API `POST /api/v1/ask` (`AskResponse`):
    1. Nếu module LangGraph Agent của Đặng Thị Ngọc Ánh (`agent.runner.LegalAssistantAgent`) có mặt:
       nối kèm retriever từ RAG của Hiền (nếu có) và chạy trọn luồng LangGraph + Citation Validator + Self-Correction.
    2. Nếu chưa ghép `agent/`, trả phản hồi an toàn `NOT_VALIDATED` đúng hợp đồng `test_main.py`.
    """
    request_id = str(uuid4())

    try:
        from agent.runner import LegalAssistantAgent  # type: ignore

        retriever_fn = None
        if _load_hien_chunks_jsonl() or (_find_repo_root() / "data" / "chunks" / "qdrant_cau_hinh.json").exists():
            retriever_fn = lambda q, top_k=5: retrieve_from_hien_rag(q, top_k=top_k)

        agent = LegalAssistantAgent(retriever=retriever_fn)
        return agent.ask_backend(
            question=question,
            conversation_id=conversation_id,
            request_id=request_id,
        )
    except Exception as exc:
        logger.info("Module LangGraph agent chưa khả dụng trong môi trường hiện tại (%s) -> dùng fallback an toàn.", exc)

    # Nếu có dữ liệu chunks của Hiền dù chưa cài LangGraph, trả đoạn trích thật nhưng giữ trạng thái NOT_VALIDATED
    hits = retrieve_from_hien_rag(question, top_k=3)
    if hits:
        citations = [
            {
                "document_name": h["document_name"],
                "document_number": h.get("document_number"),
                "article": h.get("article"),
                "clause": h.get("clause"),
                "point": h.get("point"),
                "url": None,
                "excerpt": h["content"][:480],
                "validation_status": "NOT_VALIDATED",
            }
            for h in hits
        ]
        summary_lines = [
            f"- {c['document_name']}" + (f" ({c['article']})" if c.get("article") else "")
            for c in citations
        ]
        return {
            "answer": (
                "Đã truy xuất các đoạn văn bản liên quan từ kho RAG (chưa kích hoạt bộ kiểm chứng LangGraph Agent):\n"
                + "\n".join(summary_lines)
            ),
            "citations": citations,
            "citation_status": "NOT_VALIDATED",
            "request_id": request_id,
        }

    return {
        "answer": (
            "Đây là phản hồi mẫu để kiểm tra API. "
            "Hệ thống chưa truy xuất văn bản pháp luật "
            "và chưa xác minh trích dẫn."
        ),
        "citations": [],
        "citation_status": "NOT_VALIDATED",
        "request_id": request_id,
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
    return {
        "rag_module_connected": rag_module,
        "agent_langgraph_connected": agent_module,
        "hien_chunks_jsonl_count": len(_load_hien_chunks_jsonl()),
    }
