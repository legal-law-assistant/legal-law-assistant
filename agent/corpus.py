"""Nạp danh mục 65 văn bản pháp luật thống nhất theo so_hieu (kèm alias DS01-LD04) và dữ liệu DATA."""

from __future__ import annotations

from functools import lru_cache
import json
from pathlib import Path
from typing import Any

from agent.config import DATA_DIR
from agent.schemas import LegalDocumentChunk


def load_legal_catalog_entries(path: Path | None = None) -> list[dict[str, Any]]:
    """Nạp danh sách đầy đủ 65 văn bản pháp luật chuẩn hóa theo so_hieu."""
    target = path or (DATA_DIR / "legal_catalog.json")
    with target.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def load_legal_catalog(path: Path | None = None) -> dict[str, dict[str, Any]]:
    """Nạp bảng tra cứu văn bản theo cả so_hieu, doc_code (DS01..LD04) và aliases."""
    entries = load_legal_catalog_entries(path)
    index: dict[str, dict[str, Any]] = {}
    for item in entries:
        so_hieu = item.get("so_hieu") or item.get("document_number")
        if so_hieu:
            index[so_hieu] = item
        doc_code = item.get("doc_code")
        if doc_code:
            index[doc_code] = item
        for alias in item.get("aliases") or []:
            if alias and alias not in index:
                index[alias] = item
    return index


@lru_cache(maxsize=1)
def get_so_hieu_to_doc_code() -> dict[str, str]:
    """Ánh xạ nhanh từ so_hieu (và aliases) sang doc_code DS01..LD04 nếu có."""
    mapping: dict[str, str] = {}
    for item in load_legal_catalog_entries():
        code = item.get("doc_code") or ""
        if not code:
            continue
        if item.get("so_hieu"):
            mapping[str(item["so_hieu"])] = code
        for alias in item.get("aliases") or []:
            mapping[str(alias)] = code
    return mapping


def load_seed_corpus(path: Path | None = None) -> list[LegalDocumentChunk]:
    """Nạp tập 63 đoạn văn bản pháp luật hạt giống gắn với bộ câu hỏi DATA (offline/test)."""
    target = path or (DATA_DIR / "legal_corpus_seed.json")
    with target.open("r", encoding="utf-8") as fh:
        rows = json.load(fh)
    chunks: list[LegalDocumentChunk] = []
    for row in rows:
        metadata = {
            "source_type": row.get("source_type", "data_seed_reference"),
            "data_question_ids": row.get("data_question_ids", []),
        }
        chunks.append(
            LegalDocumentChunk(
                chunk_id=row["chunk_id"],
                doc_code=row.get("doc_code", ""),
                document_name=row["document_name"],
                document_number=row.get("document_number"),
                domain=row.get("domain", "tong_hop"),
                article=row.get("article"),
                clause=row.get("clause"),
                point=row.get("point"),
                phan=row.get("phan", 0),
                ten_phan=row.get("ten_phan"),
                topic=row.get("topic"),
                source_file=row.get("source_file"),
                url=row.get("url"),
                content=row["content"],
                metadata=metadata,
            )
        )
    return chunks


def load_eval_dataset(path: Path | None = None) -> list[dict[str, Any]]:
    """Nạp bộ câu hỏi kiểm thử 5 nhóm (Easy, Medium, Multi-document, Hard, Citation-focused)."""
    target = path or (DATA_DIR / "eval_questions.json")
    with target.open("r", encoding="utf-8") as fh:
        return json.load(fh)
