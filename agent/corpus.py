"""Nạp danh mục 27 văn bản pháp luật và dữ liệu hạt giống trích xuất từ DATA."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from agent.config import DATA_DIR
from agent.schemas import LegalDocumentChunk


def load_legal_catalog(path: Path | None = None) -> dict[str, dict[str, Any]]:
    """Nạp danh mục 27 văn bản nguồn từ Phụ lục DATA, khóa theo doc_code."""
    target = path or (DATA_DIR / "legal_catalog.json")
    with target.open("r", encoding="utf-8") as fh:
        entries = json.load(fh)
    return {item["doc_code"]: item for item in entries}


def load_seed_corpus(path: Path | None = None) -> list[LegalDocumentChunk]:
    """Nạp tập đoạn văn bản pháp luật mẫu gắn với bộ 400 câu hỏi DATA."""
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
