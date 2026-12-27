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

    assert "Không đủ thông tin" in res.answer or "chưa tìm thấy đủ nguồn" in res.answer
    assert res.citation_status in {"NOT_VALIDATED", "INVALID"}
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


class _Q5RoleAwareLLM(BaseLLMClient):
    def __init__(self, *, add_uncited_claims: bool = False) -> None:
        self.add_uncited_claims = add_uncited_claims
        self.system_prompts: list[str] = []
        self.user_prompts: list[str] = []

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        if "phân rã câu hỏi" in system_prompt:
            return "{}"
        if "CITATION_VALIDATOR" in system_prompt:
            return '{"is_valid": true, "reason": "Khớp nguồn.", "unsupported_claims": []}'

        self.system_prompts.append(system_prompt)
        self.user_prompts.append(user_prompt)

        idx_73 = _find_source_idx(user_prompt, "73/2025/QH15")
        idx_248 = _find_source_idx(user_prompt, "248/2025/QH15")
        idx_66a = _find_source_idx(user_prompt, "Điều 66a")
        idx_66b = _find_source_idx(user_prompt, "Điều 66b")

        lines = [
            "### Chế độ đối với giáo viên và nhân lực trường phổ thông",
            f"- Nhà giáo/giáo viên: theo Điều 23 Luật Nhà giáo 73/2025/QH15 [Nguồn {idx_73}], "
            "lương nhà giáo được xếp cao nhất trong hệ thống thang bậc lương hành chính sự nghiệp và hưởng phụ cấp ưu đãi nghề.",
            f"- Giáo viên và nhân viên trường phổ thông công lập: theo Khoản 2 Điều 2 Nghị quyết 248/2025/QH15 [Nguồn {idx_248}], "
            "phụ cấp ưu đãi nghề tối thiểu 70% đối với giáo viên, tối thiểu 30% đối với nhân viên và 100% đối với giáo viên vùng biên giới, hải đảo, miền núi.",
            f"- Cán bộ quản lý cơ sở giáo dục công lập: theo Điều 66a Luật Giáo dục 43/2019/QH14 [Nguồn {idx_66a}], "
            "được hưởng phụ cấp ưu đãi nghề theo quy định của Chính phủ.",
            f"- Nhân sự hỗ trợ giáo dục công lập: theo Điều 66b Luật Giáo dục 43/2019/QH14 [Nguồn {idx_66b}], "
            "được hưởng phụ cấp ưu đãi nghề theo quy định của Chính phủ.",
        ]
        if self.add_uncited_claims:
            lines.append("- Định mức tiết dạy của giáo viên phổ thông là 19 tiết/tuần.")
            lines.append("- Giáo viên được bổ nhiệm chức danh nghề nghiệp hạng II theo quy định.")
        return "\n".join(lines)


def _find_source_idx(prompt: str, marker: str) -> int:
    import re

    for m in re.finditer(r"^\[Nguồn\s+(\d+)\]\s*\(([^\n]+)\):", prompt, flags=re.MULTILINE):
        if marker in m.group(2):
            return int(m.group(1))
    return 1


def test_q5_teacher_regime_e2e_filters_irrelevant_law_and_distinguishes_roles():
    docs = [
        LegalDocumentChunk(
            chunk_id="73_2025_qh15_d23_c1",
            document_name="Luật 73/2025/QH15",
            document_number="73/2025/QH15",
            domain="giao_duc",
            article="Điều 23",
            trich_dan="Điều 23 khoản 1-4, Luật 73/2025/QH15",
            metadata={"van_ban": "Luật 73/2025/QH15", "ten_van_ban": "LUẬT NHÀ GIÁO"},
            content=(
                "Tiền lương và phụ cấp đối với nhà giáo: lương của nhà giáo được xếp cao nhất "
                "trong hệ thống thang bậc lương hành chính sự nghiệp; phụ cấp ưu đãi nghề và phụ cấp khác."
            ),
            score=0.72,
        ),
        LegalDocumentChunk(
            chunk_id="248_2025_qh15_d2_c2",
            doc_code="GD07",
            document_name="Nghị quyết 248/2025/QH15",
            document_number="248/2025/QH15",
            domain="giao_duc",
            article="Điều 2",
            clause="Khoản 2",
            trich_dan="Điều 2 khoản 2, Nghị quyết 248/2025/QH15",
            metadata={"van_ban": "Nghị quyết 248/2025/QH15", "ten_van_ban": "CƠ CHẾ ĐẶC THÙ GIÁO DỤC"},
            content=(
                "Phụ cấp ưu đãi nghề đối với cơ sở giáo dục mầm non, giáo dục phổ thông công lập "
                "tối thiểu 70% đối với giáo viên, tối thiểu 30% đối với nhân viên và 100% đối với "
                "giáo viên vùng biên giới, hải đảo, miền núi."
            ),
            score=0.71,
        ),
        LegalDocumentChunk(
            chunk_id="43_2019_qh14_d66a_c3",
            doc_code="GD01",
            document_name="Luật 43/2019/QH14",
            document_number="43/2019/QH14",
            domain="giao_duc",
            article="Điều 66a",
            trich_dan="Điều 66a, Luật 43/2019/QH14",
            metadata={"van_ban": "Luật 43/2019/QH14", "ten_van_ban": "LUẬT GIÁO DỤC"},
            content="Cán bộ quản lý cơ sở giáo dục công lập được hưởng chế độ phụ cấp ưu đãi nghề theo quy định của Chính phủ.",
            score=0.66,
        ),
        LegalDocumentChunk(
            chunk_id="43_2019_qh14_d66b_c1",
            doc_code="GD01",
            document_name="Luật 43/2019/QH14",
            document_number="43/2019/QH14",
            domain="giao_duc",
            article="Điều 66b",
            trich_dan="Điều 66b, Luật 43/2019/QH14",
            metadata={"van_ban": "Luật 43/2019/QH14", "ten_van_ban": "LUẬT GIÁO DỤC"},
            content="Nhân sự hỗ trợ giáo dục trong cơ sở giáo dục công lập được hưởng phụ cấp ưu đãi nghề theo quy định của Chính phủ.",
            score=0.65,
        ),
        LegalDocumentChunk(
            chunk_id="19_2023_qh15_d4",
            document_name="Luật Bảo vệ quyền lợi người tiêu dùng 19/2023/QH15",
            document_number="19/2023/QH15",
            domain="dan_su",
            article="Điều 4",
            content="Nguyên tắc bảo vệ quyền lợi người tiêu dùng trong giao dịch thương mại.",
            score=0.80,
        ),
    ]

    # Trường hợp 1: Nguồn ngoài lĩnh vực 19/2023/QH15 bị loại hoàn toàn; câu trả lời phân biệt rõ 3 nhóm -> VALID
    good_llm = _Q5RoleAwareLLM(add_uncited_claims=False)
    agent_good = LegalAssistantAgent(
        config=AgentConfig(llm_provider="mock", max_retries=2, enable_amendment_expansion=False),
        retriever=_StaticRetirementRetriever(docs),
        llm=good_llm,
    )
    res_good = agent_good.ask("Chế độ giáo viên trường phổ thông?")

    assert "19/2023/QH15" not in good_llm.user_prompts[0]
    assert "19/2023/QH15" not in res_good.answer
    assert all(c.document_number != "19/2023/QH15" for c in res_good.citations)
    assert "định mức tiết dạy" in good_llm.system_prompts[0]
    assert "chức danh nghề nghiệp" in good_llm.system_prompts[0]
    assert "nhân sự hỗ trợ giáo dục" in good_llm.system_prompts[0]
    assert "cán bộ quản lý cơ sở giáo dục" in good_llm.system_prompts[0]
    assert res_good.citation_status == "VALID"
    assert res_good.retry_count == 0
    assert {c.document_number for c in res_good.citations} == {
        "73/2025/QH15",
        "248/2025/QH15",
        "43/2019/QH14",
    }

    # Trường hợp 2: LLM thêm claim không nguồn (định mức tiết dạy / chức danh nghề nghiệp) -> KHÔNG ép VALID
    bad_llm = _Q5RoleAwareLLM(add_uncited_claims=True)
    agent_bad = LegalAssistantAgent(
        config=AgentConfig(llm_provider="mock", max_retries=1, enable_amendment_expansion=False),
        retriever=_StaticRetirementRetriever(docs),
        llm=bad_llm,
    )
    res_bad = agent_bad.ask("Chế độ giáo viên trường phổ thông?")
    assert res_bad.retry_count == 1
    assert res_bad.citation_status == "PARTIALLY_VALID"
    assert res_bad.citations
    assert all(c.validation_status == "VALID" for c in res_bad.citations)
    assert "19 tiết/tuần" not in res_bad.answer
    assert "hạng II" not in res_bad.answer
    assert not res_bad.validation_history[-1]["is_valid"]
    assert "fallback_response(status=PARTIALLY_VALID)" in res_bad.trace
    assert all(c.document_number != "19/2023/QH15" for c in res_bad.citations)
