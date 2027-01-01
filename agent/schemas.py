"""Pydantic schemas cho Agent, Retrieval và Citation Validator.

Các schema CitationItem và AgentResponse tương thích trực tiếp với hợp đồng API
trong backend/schemas.py (AskResponse, Citation, CitationStatus).
"""

from __future__ import annotations

import re
from typing import Any, Literal
from uuid import uuid4

from langchain_core.documents import Document
from pydantic import BaseModel, Field

CitationStatus = Literal[
    "NOT_VALIDATED",
    "VALID",
    "INVALID",
    "PARTIALLY_VALID",
]

LegalDomain = Literal[
    "dan_su",
    "giao_thong",
    "giao_duc",
    "lao_dong",
    "tong_hop",
]

IssueType = Literal[
    "NONE",
    "NO_EVIDENCE",
    "OUT_OF_RANGE_SOURCE",
    "FABRICATED_CITATION",
    "WRONG_ARTICLE_OR_LAW",
    "UNSUPPORTED_CLAIM",
    "MISATTRIBUTED_QUOTE",
    "MISSING_AMENDMENT",
]


class LegalDocumentChunk(BaseModel):
    """Một đoạn văn bản pháp luật được truy xuất từ RAG hoặc kho dữ liệu."""

    chunk_id: str = Field(..., description="Mã định danh đoạn văn bản")
    doc_code: str = Field(default="", description="Mã văn bản theo Phụ lục, vd: DS01, GT06")
    document_name: str = Field(..., description="Tên văn bản pháp luật")
    document_number: str | None = Field(default=None, description="Số hiệu văn bản, vd: 91/2015/QH13")
    domain: str = Field(default="tong_hop", description="Lĩnh vực: dan_su, giao_thong, giao_duc, lao_dong")
    article: str | None = Field(default=None, description="Điều luật, vd: Điều 328")
    clause: str | None = Field(default=None, description="Khoản, vd: Khoản 2")
    point: str | None = Field(default=None, description="Điểm, vd: Điểm a")
    phan: int | None = Field(default=None, description="Phần trong văn bản (0=chính, >0=Quy chế/đính kèm)")
    ten_phan: str | None = Field(default=None, description="Tên phần đính kèm nếu có")
    trich_dan: str | None = Field(default=None, description="Chuỗi trích dẫn chuẩn từ RAG")
    la_vbhn: bool | None = Field(default=None, description="Cờ văn bản hợp nhất")
    la_van_ban_sua_doi: bool | None = Field(default=None, description="Cờ văn bản sửa đổi")
    ngay_ban_hanh: str | None = Field(default=None, description="Ngày ban hành YYYY-MM-DD")
    topic: str | None = Field(default=None, description="Chủ đề pháp lý")
    source_file: str | None = Field(default=None, description="Tên file nguồn trong Phụ lục")
    url: str | None = Field(default=None, description="Đường dẫn văn bản nguồn nếu có")
    content: str = Field(..., description="Nội dung đoạn văn bản pháp luật")
    score: float = Field(default=0.0, description="Điểm tương đồng / độ phù hợp truy xuất")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Metadata bổ sung")

    @classmethod
    def from_rag_payload(
        cls,
        payload: dict[str, Any],
        score: float | None = None,
        fallback_index: int = 0,
    ) -> "LegalDocumentChunk":
        """Chuẩn hóa từ payload Qdrant/tim_kiem() của rag/ hoặc dict tiếng Anh."""
        meta = dict(payload.get("metadata") or {})
        merged = {**meta, **payload}

        so_hieu = merged.get("so_hieu") or merged.get("document_number")
        raw_dieu = merged.get("dieu") or merged.get("article")
        raw_khoan = merged.get("khoan") or merged.get("clause")
        raw_diem = merged.get("diem") or merged.get("point")

        def _fmt_prefix(val: Any, prefix: str) -> str | None:
            if val is None:
                return None
            text = str(val).strip()
            if not text:
                return None
            if text.lower().startswith(prefix.lower()):
                return text
            return f"{prefix} {text}"

        raw_phan = merged.get("phan")
        phan_val = int(raw_phan) if raw_phan is not None and str(raw_phan).strip() != "" else None

        doc_name = (
            merged.get("van_ban")
            or merged.get("document_name")
            or merged.get("ten_van_ban")
            or merged.get("source")
            or "Văn bản pháp luật"
        )
        content = (
            merged.get("noi_dung")
            or merged.get("content")
            or merged.get("page_content")
            or merged.get("text")
            or ""
        )
        resolved_score = (
            float(score)
            if score is not None
            else float(merged.get("diem_tuong_dong") or merged.get("score") or 0.0)
        )
        doc_code = str(merged.get("doc_code") or "")
        if so_hieu and (not doc_code or not re.fullmatch(r"(?:DS|GT|GD|LD)\d+", doc_code)):
            try:
                from agent.corpus import get_so_hieu_to_doc_code

                doc_code = get_so_hieu_to_doc_code().get(str(so_hieu), doc_code)
            except Exception:
                doc_code = ""

        return cls(
            chunk_id=str(merged.get("chunk_id") or merged.get("id") or f"rag_{fallback_index}"),
            doc_code=doc_code,
            document_name=str(doc_name),
            document_number=str(so_hieu) if so_hieu else None,
            domain=str(merged.get("linh_vuc") or merged.get("domain") or "tong_hop"),
            article=_fmt_prefix(raw_dieu, "Điều"),
            clause=_fmt_prefix(raw_khoan, "Khoản"),
            point=_fmt_prefix(raw_diem, "Điểm"),
            phan=phan_val,
            ten_phan=merged.get("ten_phan") or None,
            trich_dan=merged.get("trich_dan") or None,
            la_vbhn=merged.get("la_vbhn"),
            la_van_ban_sua_doi=merged.get("la_van_ban_sua_doi"),
            ngay_ban_hanh=merged.get("ngay_ban_hanh") or None,
            topic=merged.get("ten_dieu") or merged.get("topic"),
            source_file=merged.get("file_goc") or merged.get("source_file"),
            url=merged.get("url"),
            content=str(content),
            score=resolved_score,
            metadata=merged,
        )

    def to_langchain_document(self) -> Document:
        """Chuyển đổi sang LangChain Document để tương thích LangChain/Qdrant."""
        meta = {
            "chunk_id": self.chunk_id,
            "doc_code": self.doc_code,
            "source": self.document_name,
            "document_name": self.document_name,
            "document_number": self.document_number,
            "domain": self.domain,
            "article": self.article,
            "clause": self.clause,
            "point": self.point,
            "topic": self.topic,
            "source_file": self.source_file,
            "url": self.url,
            "score": self.score,
            **self.metadata,
        }
        return Document(page_content=self.content, metadata=meta)

    @classmethod
    def from_langchain_document(
        cls,
        doc: Document,
        fallback_index: int = 0,
    ) -> "LegalDocumentChunk":
        """Chuyển đổi từ LangChain Document (ví dụ từ QdrantVectorStore)."""
        meta = dict(doc.metadata or {})
        doc_name = (
            meta.get("document_name")
            or meta.get("source")
            or meta.get("title")
            or "Văn bản pháp luật chưa rõ tên"
        )
        chunk_id = str(meta.get("chunk_id") or meta.get("id") or f"chunk_{fallback_index}")
        return cls(
            chunk_id=chunk_id,
            doc_code=str(meta.get("doc_code") or ""),
            document_name=str(doc_name),
            document_number=meta.get("document_number"),
            domain=str(meta.get("domain") or "tong_hop"),
            article=meta.get("article"),
            clause=meta.get("clause"),
            point=meta.get("point"),
            topic=meta.get("topic"),
            source_file=meta.get("source_file"),
            url=meta.get("url"),
            content=doc.page_content,
            score=float(meta.get("score") or 0.0),
            metadata=meta,
        )


class LegalIssue(BaseModel):
    """Một vấn đề pháp lý con sau khi phân rã câu hỏi phức tạp."""

    issue_id: str
    description: str
    domain: str = "tong_hop"
    sub_query: str
    target_doc_codes: list[str] = Field(default_factory=list)
    target_articles: list[str] = Field(default_factory=list)


class CitationItem(BaseModel):
    """Trích dẫn pháp luật có cấu trúc, khớp schema Citation của Backend."""

    document_name: str
    document_number: str | None = None
    article: str | None = None
    clause: str | None = None
    point: str | None = None
    url: str | None = None
    excerpt: str
    validation_status: CitationStatus = "NOT_VALIDATED"

    doc_code: str | None = None
    chunk_id: str | None = None
    phan: int | None = None
    trich_dan: str | None = None
    source_index: int | None = None
    reason: str | None = None

    def to_backend_citation(self) -> dict[str, Any]:
        """Xuất đúng các trường của backend/schemas.py::Citation."""
        return {
            "document_name": self.document_name,
            "document_number": self.document_number,
            "article": self.article,
            "clause": self.clause,
            "point": self.point,
            "url": self.url,
            "excerpt": self.excerpt,
            "validation_status": self.validation_status,
        }


class ClaimVerification(BaseModel):
    """Kết quả đối chiếu từng khẳng định pháp lý trong câu trả lời với nguồn."""

    claim: str
    cited_refs: list[str] = Field(default_factory=list)
    supported: bool
    matched_chunk_id: str | None = None
    matched_chunk_ids: list[str] = Field(default_factory=list)
    issue_type: IssueType = "NONE"
    reason: str = ""


class ValidationResult(BaseModel):
    """Kết quả tổng hợp của Citation Validator."""

    is_valid: bool
    status: CitationStatus
    reason: str
    supported_claims: list[str] = Field(default_factory=list)
    unsupported_claims: list[str] = Field(default_factory=list)
    invalid_citations: list[str] = Field(default_factory=list)
    claim_verifications: list[ClaimVerification] = Field(default_factory=list)
    missing_aspects: list[str] = Field(default_factory=list)
    suggested_queries: list[str] = Field(default_factory=list)
    citation_accuracy: float = 0.0
    citation_completeness: float = 0.0


class AgentResponse(BaseModel):
    """Đầu ra hoàn chỉnh của Agent điều phối và Citation Validator."""

    answer: str
    explanation: str = ""
    citations: list[CitationItem] = Field(default_factory=list)
    citation_status: CitationStatus = "NOT_VALIDATED"
    legal_issues: list[LegalIssue] = Field(default_factory=list)
    retrieved_doc_codes: list[str] = Field(default_factory=list)
    validation_result: ValidationResult | None = None
    retry_count: int = 0
    self_corrected: bool = False
    validation_history: list[dict[str, Any]] = Field(default_factory=list)
    latency_ms: float = 0.0
    trace: list[str] = Field(default_factory=list)

    def to_backend_dict(self, request_id: str | None = None) -> dict[str, Any]:
        """Xuất payload tương thích hoàn toàn với backend/schemas.py::AskResponse.

        Đồng thời đánh lại số `[Nguồn X]` trong `answer` khớp 1-1 với danh sách `citations` (1..N).
        """
        import re as _re

        answer_out = self.answer
        if answer_out and self.citations:
            old_to_new: dict[int, int] = {}
            for new_idx, c in enumerate(self.citations, start=1):
                if isinstance(c.source_index, int) and c.source_index >= 1 and c.source_index not in old_to_new:
                    old_to_new[c.source_index] = new_idx
            if old_to_new and any(k != v for k, v in old_to_new.items()):
                def _remap(match: _re.Match[str]) -> str:
                    nums = [int(n) for n in _re.findall(r"\d+", match.group(0))]
                    mapped = [f"[Nguồn {old_to_new[n]}]" for n in nums if n in old_to_new]
                    return " ".join(mapped) if mapped else match.group(0)

                answer_out = _re.sub(
                    r"\[Nguồn\s+\d+(?:\s*(?:,|;|và|&)\s*\d+)*\]",
                    _remap,
                    answer_out,
                    flags=_re.IGNORECASE,
                )
        return {
            "answer": answer_out,
            "citations": [c.to_backend_citation() for c in self.citations],
            "citation_status": self.citation_status,
            "request_id": request_id or str(uuid4()),
        }
