"""Định nghĩa LangGraph AgentState cho luồng hỏi-đáp pháp luật đa văn bản."""

from __future__ import annotations

from typing import Any, TypedDict

from agent.schemas import CitationItem, LegalDocumentChunk, LegalIssue
from agent.conversation_context import HistoryMessage


class AgentState(TypedDict, total=False):
    """Trạng thái xuyên suốt đồ thị xử lý LangGraph."""

    question: str
    conversation_id: str | None
    original_question: str
    history: list[HistoryMessage]
    history_used: bool
    as_of_date: str | None

    # Phân tích câu hỏi & phân rã vấn đề pháp lý
    question_analysis: dict[str, Any]
    domains: list[str]
    legal_issues: list[LegalIssue]
    sub_queries: list[str]

    # Multi-document retrieval
    documents: list[LegalDocumentChunk]
    evidence_by_issue: dict[str, list[str]]

    # Answer generation & citation extraction
    generation: str
    generation_error: str
    explanation: str
    extracted_citations: list[str]
    structured_citations: list[CitationItem]

    # Citation validation & self-correction
    validation_result: dict[str, Any]
    validation_history: list[dict[str, Any]]
    retry_count: int
    max_retries: int
    needs_re_retrieval: bool
    self_corrected: bool
    correction_feedback: str

    # Telemetry
    trace: list[str]
    latency_ms: float
