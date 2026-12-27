"""Facade `LegalAssistantAgent` và các hàm chạy Agent dùng chung cho Backend và CLI."""

from __future__ import annotations

import time
from typing import Any

from agent.citation_validator import CitationValidator
from agent.config import AgentConfig
from agent.graph import build_agent_graph
from agent.request_budget import request_budget
from agent.nodes import AgentNodes
from agent.retriever import BaseRetriever, RagCallableAdapter
from agent.schemas import AgentResponse, ValidationResult
from agent.state import AgentState


class LegalAssistantAgent:
    """Lớp điều phối cấp cao tích hợp RAG, LangGraph Agent và Citation Validator."""

    def __init__(
        self,
        config: AgentConfig | None = None,
        retriever: BaseRetriever | Any | None = None,
        llm: Any = None,
        citation_validator: CitationValidator | None = None,
    ) -> None:
        self.config = config or AgentConfig.from_env()
        resolved_retriever: BaseRetriever | None
        if retriever is None or isinstance(retriever, BaseRetriever):
            resolved_retriever = retriever
        else:
            resolved_retriever = RagCallableAdapter(retriever)

        self.nodes = AgentNodes(
            config=self.config,
            retriever=resolved_retriever,
            llm=llm,
            citation_validator=citation_validator,
        )
        self.graph = build_agent_graph(self.nodes)

    def ask(
        self,
        question: str,
        conversation_id: str | None = None,
        max_retries: int | None = None,
    ) -> AgentResponse:
        """Xử lý câu hỏi pháp luật từ đầu đến cuối và trả về AgentResponse."""
        clean_q = (question or "").strip()
        if not clean_q:
            raise ValueError("Câu hỏi pháp luật không được để trống.")

        started = time.perf_counter()
        initial_state: AgentState = {
            "question": clean_q,
            "conversation_id": conversation_id,
            "question_analysis": {},
            "domains": [],
            "legal_issues": [],
            "sub_queries": [],
            "documents": [],
            "evidence_by_issue": {},
            "generation": "",
            "explanation": "",
            "extracted_citations": [],
            "structured_citations": [],
            "validation_result": {},
            "validation_history": [],
            "retry_count": 0,
            "max_retries": self.config.max_retries if max_retries is None else max_retries,
            "needs_re_retrieval": False,
            "self_corrected": False,
            "correction_feedback": "",
            "trace": [],
        }

        with request_budget():
            final_state = self.graph.invoke(initial_state)
        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)

        val_dict = final_state.get("validation_result") or {}
        val_obj = ValidationResult(**val_dict) if val_dict else None
        docs = final_state.get("documents") or []
        doc_codes = sorted({d.doc_code for d in docs if d.doc_code})

        return AgentResponse(
            answer=final_state.get("generation", ""),
            explanation=final_state.get("explanation", ""),
            citations=final_state.get("structured_citations") or [],
            citation_status=val_obj.status if val_obj else "NOT_VALIDATED",
            legal_issues=final_state.get("legal_issues") or [],
            retrieved_doc_codes=doc_codes,
            validation_result=val_obj,
            retry_count=int(final_state.get("retry_count", 0)),
            self_corrected=bool(final_state.get("self_corrected", False)),
            validation_history=final_state.get("validation_history") or [],
            latency_ms=elapsed_ms,
            trace=final_state.get("trace") or [],
        )

    def ask_backend(
        self,
        question: str,
        conversation_id: str | None = None,
        request_id: str | None = None,
    ) -> dict[str, Any]:
        """Trả về dict đúng schema AskResponse của FastAPI Backend (backend/schemas.py)."""
        response = self.ask(question=question, conversation_id=conversation_id)
        return response.to_backend_dict(request_id=request_id)


def run_agent(
    question: str,
    conversation_id: str | None = None,
    config: AgentConfig | None = None,
) -> AgentResponse:
    """Hàm tiện ích chạy nhanh một câu hỏi qua LegalAssistantAgent."""
    agent = LegalAssistantAgent(config=config)
    return agent.ask(question=question, conversation_id=conversation_id)


def answer_question(request: Any) -> dict[str, Any]:
    """Hàm cầu nối để Backend FastAPI gọi trực tiếp từ backend/services/chat_service.py."""
    question = getattr(request, "question", None) or request["question"]
    conversation_id = getattr(request, "conversation_id", None) or (
        request.get("conversation_id") if isinstance(request, dict) else None
    )
    agent = LegalAssistantAgent()
    return agent.ask_backend(question=question, conversation_id=conversation_id)
