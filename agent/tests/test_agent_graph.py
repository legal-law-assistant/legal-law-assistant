"""Integration & End-to-End tests cho LangGraph Agent và vòng lặp Self-correction."""

from __future__ import annotations

from agent.config import AgentConfig
from agent.llm import BaseLLMClient
from agent.main import LegalAssistantAgent, answer_question
from agent.retriever import BaseRetriever
from agent.schemas import LegalDocumentChunk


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


class _StaticRetirementRetriever(BaseRetriever):
    def __init__(self, docs: list[LegalDocumentChunk]) -> None:
        self._docs = docs

    def retrieve(self, query: str, top_k: int = 5, filters=None) -> list[LegalDocumentChunk]:
        return list(self._docs[:top_k])


class _GeminiMarkdownRetirementLLM(BaseLLMClient):
    def __init__(self) -> None:
        self.system_prompts: list[str] = []
        self.user_prompts: list[str] = []

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        if "phân rã câu hỏi" in system_prompt:
            return "{}"
        if "CITATION_VALIDATOR" in system_prompt:
            return '{"is_valid": true, "reason": "Khớp nguồn.", "unsupported_claims": []}'

        self.system_prompts.append(system_prompt)
        self.user_prompts.append(user_prompt)
        return (
            "### Tuổi nghỉ hưu của lao động nữ năm 2026\n\n"
            "Dựa trên các tài liệu được cung cấp, dưới đây là quy định chi tiết:\n\n"
            "**1. Điều kiện lao động bình thường:**\n"
            "- Theo Khoản 2 Điều 169 Bộ luật Lao động 45/2019/QH14 [Nguồn 2] và Điều 4 Nghị định 135/2020/NĐ-CP [Nguồn 1], "
            "tuổi nghỉ hưu của lao động nữ được điều chỉnh theo lộ trình đến đủ 60 tuổi vào năm 2035; "
            "trong năm 2026, tuổi nghỉ hưu của lao động nữ là **57 tuổi** [Nguồn 1].\n\n"
            "---\n"
            "*Lưu ý: Thông tin trên chỉ mang tính tham khảo.*"
        )


def test_generate_answer_prompt_enforces_exact_source_tags_and_validates_gemini_markdown_retirement_answer():
    docs = [
        LegalDocumentChunk(
            chunk_id="135_2020_nd_cp_d4_c1",
            doc_code="",
            document_name="Nghị định 135/2020/NĐ-CP",
            document_number="135/2020/NĐ-CP",
            domain="lao_dong",
            article="Điều 4",
            phan=0,
            trich_dan="Điều 4 khoản 1-2, Nghị định 135/2020/NĐ-CP",
            metadata={
                "van_ban": "Nghị định 135/2020/NĐ-CP",
                "ten_van_ban": "QUY ĐỊNH VỀ TUỔI NGHỈ HƯU",
                "so_hieu": "135/2020/NĐ-CP",
            },
            content=(
                "Tuổi nghỉ hưu của người lao động trong điều kiện lao động bình thường theo khoản 2 Điều 169 "
                "của Bộ luật Lao động: cứ mỗi năm tăng thêm 04 tháng đối với lao động nữ cho đến khi đủ 60 tuổi "
                "vào năm 2035. Năm 2026 | 57 tuổi."
            ),
        ),
        LegalDocumentChunk(
            chunk_id="45_2019_qh14_d169",
            doc_code="LD01",
            document_name="Bộ luật 45/2019/QH14",
            document_number="45/2019/QH14",
            domain="lao_dong",
            article="Điều 169",
            phan=0,
            trich_dan="Điều 169, Bộ luật 45/2019/QH14",
            metadata={
                "van_ban": "Bộ luật 45/2019/QH14",
                "ten_van_ban": "LAO ĐỘNG Bộ luật Lao động số 45/2019/QH14 ngày 20 tháng 11 năm 2019",
                "so_hieu": "45/2019/QH14",
            },
            content=(
                "2. Tuổi nghỉ hưu của người lao động trong điều kiện lao động bình thường được điều chỉnh theo lộ trình "
                "cho đến khi đủ 62 tuổi đối với lao động nam vào năm 2028 và đủ 60 tuổi đối với lao động nữ vào năm 2035."
            ),
        ),
    ]
    llm = _GeminiMarkdownRetirementLLM()
    agent = LegalAssistantAgent(
        config=AgentConfig(llm_provider="mock", max_retries=2, enable_amendment_expansion=False),
        retriever=_StaticRetirementRetriever(docs),
        llm=llm,
    )
    res = agent.ask("Tuổi nghỉ hưu của lao động nữ năm 2026?")

    assert len(llm.system_prompts) == 1
    sys_prompt = llm.system_prompts[0]
    assert "[Nguồn i]" in sys_prompt
    assert "không gộp kiểu `[Nguồn 1, 3]`" in sys_prompt
    assert "nhắc chéo" in sys_prompt
    assert "Tên: LAO ĐỘNG Bộ luật Lao động" in llm.user_prompts[0]

    assert res.citation_status == "VALID"
    assert res.retry_count == 0
    assert {c.document_number for c in res.citations} == {"135/2020/NĐ-CP", "45/2019/QH14"}
