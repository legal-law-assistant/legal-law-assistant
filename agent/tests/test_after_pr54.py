"""Regression coverage for safe partial answers and targeted searches (no live API)."""
import json
from agent.citation_validator import CitationValidator
from agent.config import AgentConfig
from agent.llm import BaseLLMClient
from agent.nodes import AgentNodes
from agent.partial_response import verified_partial
from agent.schemas import LegalDocumentChunk
from agent.retriever import BaseRetriever


class Judge(BaseLLMClient):
    def __init__(self, verdict=True):
        self.verdict = verdict
        self.calls = 0
    def generate(self, system_prompt, user_prompt):
        self.calls += 1
        return json.dumps({"is_valid": self.verdict, "reason": "fixture", "unsupported_claims": []})


class StaticRetriever(BaseRetriever):
    def retrieve(self, query, top_k=5, filters=None):
        return []


def fixture():
    docs = [LegalDocumentChunk(chunk_id="noise", document_name="Văn bản kiểm thử", article="Điều 3",
                 content="Quy định khác.", domain="lao_dong"),
            LegalDocumentChunk(chunk_id="notice", document_name="Bộ luật Lao động", document_number="45/2019/QH14",
                 article="Điều 35", clause="Khoản 1", domain="lao_dong",
                 content="Người lao động làm việc theo hợp đồng không xác định thời hạn phải báo trước ít nhất 45 ngày.")]
    answer = "- Theo Khoản 1 Điều 35 [Nguồn 2]: " + docs[1].content + "\n- Người lao động được hưởng một khoản thưởng đặc biệt."
    question = "Người lao động nghỉ việc phải báo trước bao lâu?"
    return docs, answer, question


def make_state(judge):
    docs, answer, question = fixture()
    validator = CitationValidator(judge)
    result = validator.validate(answer, docs, question=question)
    assert result.status == "PARTIALLY_VALID", result.reason
    assert not result.invalid_citations and judge.calls == 0
    return validator, {"question": question, "documents": docs, "domains": ["lao_dong"],
                       "generation": answer, "validation_result": result.model_dump(), "retry_count": 1}


def test_partial_fallback_keeps_only_semantically_verified_claims_and_renumbers():
    judge = Judge()
    validator, state = make_state(judge)
    nodes = AgentNodes(config=AgentConfig(llm_provider="mock"), retriever=StaticRetriever(), llm=judge,
                       citation_validator=validator)
    result = nodes.fallback_response(state)
    assert result["validation_result"]["status"] == "PARTIALLY_VALID"
    assert result["validation_result"]["is_valid"] is False
    assert "thưởng đặc biệt" not in result["generation"]
    assert "[Nguồn 1]" in result["generation"] and "[Nguồn 2]" not in result["generation"]
    assert result["documents"][0].chunk_id == "notice"
    assert len(result["structured_citations"]) == 1
    assert result["structured_citations"][0].validation_status == "VALID"
    assert judge.calls == 1


def test_partial_semantic_rejection_fails_closed():
    judge = Judge(False)
    validator, state = make_state(judge)
    assert verified_partial(state, validator) is None
    assert judge.calls == 1


def test_partial_invalid_citation_never_salvaged():
    judge = Judge()
    validator, state = make_state(judge)
    state["validation_result"]["invalid_citations"] = ["wrong"]
    assert verified_partial(state, validator) is None
    assert judge.calls == 0


def test_partial_requires_valid_semantic_json():
    class Malformed(Judge):
        def generate(self, system_prompt, user_prompt):
            self.calls += 1
            return '{"is_valid": true}'
    judge = Malformed()
    validator, state = make_state(judge)
    assert verified_partial(state, validator) is None
    assert judge.calls == 1


def test_partial_missing_required_fine_never_salvaged():
    judge = Judge()
    validator, state = make_state(judge)
    state["question"] = "Mức tiền phạt là bao nhiêu?"
    assert verified_partial(state, validator) is None
    assert judge.calls == 0


def test_single_topic_labor_and_edu_use_targeted_queries_without_decomposition_call():
    judge = Judge()
    nodes = AgentNodes(config=AgentConfig(llm_provider="mock"), retriever=StaticRetriever(), llm=judge)
    for question, expected in [("Người lao động đơn phương chấm dứt hợp đồng cần báo trước bao lâu?", "Điều 35"),
                               ("Chế độ phụ cấp ưu đãi nghề giáo viên phổ thông?", "73/2025/QH15")]:
        state = nodes.decompose_issues(nodes.analyze_question({"question": question}))
        assert any(expected in q for q in state["sub_queries"]), state["sub_queries"]
    assert judge.calls == 0


def test_generation_provider_error_fails_closed_without_retrieval_retry():
    from agent.llm import GeminiAPIError
    class TimeoutLLM(Judge):
        def generate(self, system_prompt, user_prompt):
            raise GeminiAPIError("provider timeout")
    llm = TimeoutLLM()
    docs, _, question = fixture()
    nodes = AgentNodes(config=AgentConfig(llm_provider="mock"), retriever=StaticRetriever(), llm=llm)
    state = {"question": question, "documents": docs[1:], "domains": ["lao_dong"], "retry_count": 0}
    failed = nodes.generate_answer(state)
    assert failed["generation_error"]
    validated = nodes.validate_citations(failed)
    assert not validated["needs_re_retrieval"]
    result = nodes.fallback_response(validated)
    assert result["validation_result"]["status"] == "NOT_VALIDATED"
    assert not result["structured_citations"]


def test_request_budget_is_scoped_and_restored(monkeypatch):
    import math
    from agent.request_budget import request_budget, remaining_seconds
    monkeypatch.setenv("AGENT_REQUEST_BUDGET_SECONDS", "38")
    assert math.isinf(remaining_seconds())
    with request_budget():
        assert 0 < remaining_seconds() <= 38
    assert math.isinf(remaining_seconds())
