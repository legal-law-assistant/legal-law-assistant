"""Xây dựng LangGraph StateGraph cho Agent điều phối và vòng lặp Self-correction."""

from __future__ import annotations

import logging
import time

from langgraph.graph import END, StateGraph

from agent.nodes import AgentNodes
from agent.state import AgentState


def build_agent_graph(nodes: AgentNodes):
    """Tạo đồ thị LangGraph hoàn chỉnh theo kiến trúc mục 5.1 của báo cáo:

    START -> analyze -> decompose -> retrieve -> generate -> validate
        - VALID -> finalize -> END
        - FAIL & còn lượt retry -> retrieve (self-correction loop)
        - FAIL & hết lượt -> fallback -> END
    """
    workflow = StateGraph(AgentState)

    def timed(name, node):
        def run(state: AgentState) -> AgentState:
            started = time.perf_counter()
            outcome = "ok"
            try:
                return node(state)
            except Exception as exc:
                outcome = type(exc).__name__
                # Log node and error class only, never a provider key or raw prompt.
                raise
            finally:
                logging.getLogger(__name__).info(
                    "agent_node name=%s attempt=%s elapsed_ms=%.1f outcome=%s",
                    name, int(state.get("retry_count", 0)) + 1,
                    (time.perf_counter() - started) * 1000, outcome,
                )
        return run

    workflow.add_node("analyze", timed("analyze", nodes.analyze_question))
    workflow.add_node("decompose", timed("decompose", nodes.decompose_issues))
    workflow.add_node("retrieve", timed("retrieve", nodes.retrieve_documents))
    workflow.add_node("generate", timed("generate", nodes.generate_answer))
    workflow.add_node("validate", timed("validate", nodes.validate_citations))
    workflow.add_node("finalize", timed("finalize", nodes.finalize_response))
    workflow.add_node("fallback", timed("fallback", nodes.fallback_response))

    workflow.set_entry_point("analyze")
    workflow.add_edge("analyze", "decompose")
    workflow.add_edge("decompose", "retrieve")
    workflow.add_edge("retrieve", "generate")
    workflow.add_edge("generate", "validate")

    def should_continue(state: AgentState) -> str:
        validation = state.get("validation_result") or {}
        if validation.get("is_valid"):
            return "finalize"
        if state.get("needs_re_retrieval", False):
            return "re_retrieve"
        return "fallback"

    workflow.add_conditional_edges(
        "validate",
        should_continue,
        {
            "finalize": "finalize",
            "re_retrieve": "retrieve",
            "fallback": "fallback",
        },
    )

    workflow.add_edge("finalize", END)
    workflow.add_edge("fallback", END)

    return workflow.compile()
