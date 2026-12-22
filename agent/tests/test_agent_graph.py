"""Integration & End-to-End tests cho LangGraph Agent và vòng lặp Self-correction."""

from __future__ import annotations

from agent.config import AgentConfig
from agent.llm import BaseLLMClient
from agent.main import LegalAssistantAgent, answer_question


class _SelfCorrectingTestLLM(BaseLLMClient):
    """LLM giả lập: lần sinh đáp án 1 bịa trích dẫn sai; lần 2 nhận feedback và sửa đúng theo nguồn."""

    def __init__(self) -> None:
        self.generate_calls: int = 0
        self.prompts_seen: list[str] = []

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        if "phân rã câu hỏi" in system_prompt:
            return "{}"
        if "CITATION_VALIDATOR" in system_prompt:
            return '{"is_valid": true, "reason": "Khớp nguồn.", "unsupported_claims": []}'

        self.generate_calls += 1
        self.prompts_seen.append(user_prompt)

        if self.generate_calls == 1:
            # Lần 1 cố tình sinh trích dẫn sai (Điều 999 và [Nguồn 9]) để kích hoạt Validator
            return (
                "Theo Điều 999 Bộ luật Dân sự [Nguồn 9], "
                "bên nhận cọc không phải trả lại tiền cọc."
            )

        # Lần 2 sau khi nhận phản hồi kiểm tra trích dẫn sẽ sinh đúng theo nguồn
        return (
            "- Theo Điều 328 Bộ luật Dân sự 91/2015/QH13 [DS01] [Nguồn 1]: "
            "khi bên nhận đặt cọc từ chối giao kết hợp đồng thì phải trả cho bên đặt cọc "
            "tài sản đặt cọc và một khoản tiền tương đương giá trị tài sản đặt cọc."
        )


class _AlwaysBadLLM(BaseLLMClient):
    """LLM luôn bịa trích dẫn để kiểm tra cơ chế fallback an toàn khi hết lượt retry."""

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        if "phân rã câu hỏi" in system_prompt:
            return "{}"
        if "CITATION_VALIDATOR" in system_prompt:
            return '{"is_valid": false, "reason": "Không khớp nguồn.", "unsupported_claims": ["all"]}'
        return "Theo Điều 888 Luật Giả Định [Nguồn 8], hành vi này bị phạt 500 triệu đồng."


def test_agent_handles_multi_document_civil_situation_end_to_end():
    agent = LegalAssistantAgent(config=AgentConfig(llm_provider="mock"))
    question = (
        "Một người mua căn hộ đang xây dựng muốn chuyển một khoản tiền trước nhưng không ghi rõ "
        "đặt cọc hay trả trước, đồng thời muốn dùng căn hộ này làm tài sản bảo đảm. "
        "Pháp luật xác định tài sản này, khoản tiền đó và việc bảo đảm ra sao?"
    )

    res = agent.ask(question)
    assert res.citation_status == "VALID"
    assert "DS01" in res.retrieved_doc_codes
    assert "DS04" in res.retrieved_doc_codes
    assert len(res.legal_issues) >= 2
    assert len(res.citations) >= 2
    assert "Điều 108" in res.answer or "Điều 24" in res.answer


def test_agent_handles_multi_document_labor_and_social_insurance():
    agent = LegalAssistantAgent(config=AgentConfig(llm_provider="mock"))
    question = (
        "Thời gian nghỉ thai sản của lao động nữ khi sinh con theo Bộ luật Lao động và "
        "điều kiện hưởng chế độ thai sản khi vợ sinh con hoặc nhận nuôi con nuôi dưới 6 tháng tuổi "
        "theo Luật Bảo hiểm xã hội 2024 quy định ra sao?"
    )

    res = agent.ask(question)
    assert res.citation_status == "VALID"
    assert "LD01" in res.retrieved_doc_codes
    assert "LD02" in res.retrieved_doc_codes
    assert res.validation_result is not None
    assert res.validation_result.is_valid is True


def test_agent_self_correction_loop_recovers_from_bad_citations():
    scripted_llm = _SelfCorrectingTestLLM()
    agent = LegalAssistantAgent(
        config=AgentConfig(llm_provider="mock", max_retries=2),
        llm=scripted_llm,
    )

    res = agent.ask("Bên nhận cọc từ chối bán nhà sau khi nhận đặt cọc thì xử lý thế nào?")

    assert scripted_llm.generate_calls >= 2
    assert res.retry_count == 1
    assert res.self_corrected is True
    assert res.citation_status == "VALID"
    assert len(res.validation_history) == 2
    assert res.validation_history[0]["is_valid"] is False
    assert res.validation_history[1]["is_valid"] is True
    assert "Phản hồi kiểm tra trích dẫn lần trước" in scripted_llm.prompts_seen[1]


def test_agent_triggers_safe_fallback_when_retries_exhausted():
    agent = LegalAssistantAgent(
        config=AgentConfig(llm_provider="mock", max_retries=1),
        llm=_AlwaysBadLLM(),
    )

    res = agent.ask("Bên nhận cọc từ chối giao kết hợp đồng thì xử lý thế nào?")
    assert res.retry_count == 1
    assert res.citation_status == "INVALID"
    assert res.citations == []
    assert "chưa tìm thấy đủ nguồn văn bản pháp luật được kiểm chứng" in res.answer


def test_agent_refuses_out_of_scope_question_without_hallucination():
    agent = LegalAssistantAgent(config=AgentConfig(llm_provider="mock"))
    res = agent.ask(
        "Mức thuế suất thuế thu nhập doanh nghiệp tiêu chuẩn theo Luật Thuế thu nhập doanh nghiệp là bao nhiêu?"
    )

    assert "Không đủ thông tin" in res.answer
    assert res.citation_status == "VALID"
    assert res.citations == []


def test_backend_response_contract_compatibility(monkeypatch):
    monkeypatch.setenv("QDRANT_URL", "")
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    payload = answer_question(
        {
            "question": "Người lao động hợp đồng không xác định thời hạn nghỉ việc cần báo trước bao lâu?",
            "conversation_id": "conv-123",
        }
    )
    assert set(payload.keys()) == {"answer", "citations", "citation_status", "request_id"}
    assert payload["citation_status"] == "VALID"
    assert isinstance(payload["citations"], list) and len(payload["citations"]) >= 1
    first_cit = payload["citations"][0]
    assert set(first_cit.keys()) == {
        "document_name",
        "document_number",
        "article",
        "clause",
        "point",
        "url",
        "excerpt",
        "validation_status",
    }
    assert first_cit["validation_status"] == "VALID"
