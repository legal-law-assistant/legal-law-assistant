"""Offline regression tests. Run after applying the proposed patch."""
from types import SimpleNamespace

import httpx
import pytest

from agent.answer_guards import article_clause_pairs, is_clearly_non_legal, money_amounts
from agent.citation_validator import CitationValidator
from agent.config import AgentConfig
from agent.eval.evaluate import _compute_answer_accuracy, _compute_citation_metrics, _run_single_config
from agent.llm import BaseLLMClient, GeminiAPIError, GeminiRESTClient
from agent.runner import LegalAssistantAgent
from agent.schemas import LegalDocumentChunk


def chunk(cid, article, clause, content, name="Bộ luật Lao động", number="45/2019/QH14"):
    return LegalDocumentChunk(
        chunk_id=cid, article=article, clause=clause, content=content,
        document_name=name, document_number=number, domain="lao_dong",
    )


def test_gemini_request_and_json_mode(monkeypatch):
    import json
    calls = []

    def handler(request):
        calls.append((str(request.url), json.loads(request.content), request.headers))
        return httpx.Response(200, json={"candidates": [{"finishReason": "STOP",
            "content": {"parts": [{"text": "private thought", "thought": True}, {"text": '{"ok": true}'}]}}]})

    transport = httpx.MockTransport(handler)
    original = httpx.Client
    monkeypatch.setattr("agent.llm.httpx.Client", lambda **kwargs: original(transport=transport, **kwargs))
    client = GeminiRESTClient("fake-test-key", " models/gemini-3.1-flash-lite ")
    assert client.generate_json("system", "question") == {"ok": True}
    url, payload, headers = calls[0]
    assert url.endswith("/models/gemini-3.1-flash-lite:generateContent")
    assert payload["systemInstruction"]["parts"][0]["text"] == "system"
    assert payload["generationConfig"] == {"responseMimeType": "application/json"}
    assert headers["x-goog-api-key"] == "fake-test-key"
    assert client.generate("system", "question") == '{"ok": true}'
    assert "generationConfig" not in calls[1][1]


def test_gemini_400_has_safe_diagnostic(monkeypatch):
    def handler(request):
        return httpx.Response(400, json={"error": {"status": "INVALID_ARGUMENT",
            "message": "fake-test-key confidential prompt", "details": [
                {"fieldViolations": [{"field": "generationConfig.temperature"}]}
            ]}})
    original = httpx.Client
    monkeypatch.setattr("agent.llm.httpx.Client", lambda **kwargs: original(
        transport=httpx.MockTransport(handler), **kwargs))
    with pytest.raises(GeminiAPIError) as exc:
        GeminiRESTClient("fake-test-key", "gemini-3.1-flash-lite").generate("system", "question")
    assert "HTTP 400" in str(exc.value)
    assert "INVALID_ARGUMENT" in str(exc.value)
    assert "generationConfig.temperature" in str(exc.value)
    assert "fake-test-key" not in str(exc.value)
    assert "confidential prompt" not in str(exc.value)


def test_scope_guard_before_retrieval():
    def must_not_retrieve(*args, **kwargs):
        raise AssertionError("non-legal question should never retrieve laws")
    agent = LegalAssistantAgent(config=AgentConfig(llm_provider="mock"), retriever=must_not_retrieve)
    res = agent.ask("Cách nấu phở bò")
    assert res.citation_status == "NOT_VALIDATED"
    assert not res.citations
    assert "không thuộc phạm vi" in res.answer
    assert not is_clearly_non_legal("Quy định an toàn thực phẩm khi nấu phở bò?")


def labor_docs():
    return [
        chunk("d35c1", "Điều 35", "Khoản 1", "Người lao động làm việc theo hợp đồng không xác định thời hạn phải báo trước ít nhất 45 ngày."),
        chunk("d35c2", "Điều 35", "Khoản 2", "Người lao động bị quấy rối tình dục tại nơi làm việc có quyền đơn phương chấm dứt hợp đồng không cần báo trước."),
        chunk("d34", "Điều 34", "Khoản 1-10", "1. Hết hạn hợp đồng lao động. 2. Đã hoàn thành công việc theo hợp đồng lao động."),
    ]


def test_clause_specific_markdown_and_wrong_clause():
    docs = labor_docs()
    validator = CitationValidator()
    good = (
        "- Theo **Khoản 1 Điều 35** [Nguồn 1]: Người lao động làm việc theo hợp đồng không xác định thời hạn phải báo trước ít nhất 45 ngày.\n"
        "- Theo **Khoản 2 Điều 35** [Nguồn 2]: Người lao động bị quấy rối tình dục tại nơi làm việc có quyền đơn phương chấm dứt hợp đồng không cần báo trước."
    )
    result = validator.validate(good, docs)
    assert result.is_valid, result.reason
    citations = validator.build_structured_citations(good, docs, result)
    assert {c.chunk_id for c in citations if c.validation_status == "VALID"} == {"d35c1", "d35c2"}
    wrong = validator.validate(good.replace("[Nguồn 2]", "[Nguồn 1]"), docs)
    assert not wrong.is_valid
    incomplete = validator.validate("- Theo Điều 34 khoản 1–10 [Nguồn 3]: Hết hạn hợp đồng lao động.", docs)
    assert not incomplete.is_valid
    assert ("Điều 34", 10) in article_clause_pairs("**Điều 34 khoản 1–10**")


def test_markdown_heading_source_applies_to_its_bullet():
    docs = labor_docs()
    answer = ("### **Khoản 2 Điều 35 [Nguồn 2]**\n\n"
              "- Người lao động bị quấy rối tình dục tại nơi làm việc có quyền đơn phương chấm dứt hợp đồng không cần báo trước.")
    result = CitationValidator().validate(answer, docs)
    assert result.is_valid, result.reason


def test_missing_fine_is_not_valid_even_if_reference_matches():
    docs = [chunk("fine", "Điều 7", "Khoản 1",
                  "Người điều khiển xe vi phạm quy định về nồng độ cồn bị xử phạt.",
                  "Nghị định", "168/2024/NĐ-CP")]
    question = "Mức phạt nồng độ cồn là bao nhiêu?"
    answer = "Theo Điều 7 [Nguồn 1]: Người điều khiển xe vi phạm quy định về nồng độ cồn bị xử phạt."
    validator = CitationValidator()
    result = validator.validate(answer, docs, question=question)
    assert not result.is_valid
    assert not any(c.validation_status == "VALID" for c in validator.build_structured_citations(answer, docs, result))
    assert _compute_citation_metrics(answer, docs, ["Điều 7"], [], True, validator, question=question) == (0.0, 0.0, 0.0)
    invented = validator.validate(answer + " Mức phạt 99 triệu đồng [Nguồn 1].", docs, question=question)
    assert not invented.is_valid


def test_fine_amount_present_in_synthetic_evidence():
    # Synthetic test numbers only; this is not a claim about actual law.
    body = "Người điều khiển xe vi phạm nồng độ cồn bị phạt tiền từ 2.000.000 đồng đến 3.000.000 đồng."
    docs = [chunk("fine", "Điều 7", "Khoản 1", body, "Văn bản kiểm thử", "999/2026/NĐ-CP")]
    result = CitationValidator().validate("Theo Khoản 1 Điều 7 [Nguồn 1]: " + body, docs,
                                          question="Mức phạt nồng độ cồn là bao nhiêu?")
    assert result.is_valid, result.reason
    assert money_amounts("từ 2 đến 3 triệu đồng; 4.000.000 đồng") == {2000000, 3000000, 4000000}


class BadSemanticLLM(BaseLLMClient):
    def generate(self, system_prompt, user_prompt):
        return "{}"


def test_missing_semantic_verdict_cannot_pass():
    docs = [chunk("d35c1", "Điều 35", "Khoản 1", "Người lao động phải báo trước ít nhất 45 ngày.")]
    val = CitationValidator(BadSemanticLLM()).validate(
        "Theo Khoản 1 Điều 35 [Nguồn 1]: Người lao động phải báo trước ít nhất 45 ngày.", docs)
    assert not val.is_valid
    assert val.status == "NOT_VALIDATED"


def test_eval_refusal_with_citation_is_not_correct():
    assert _compute_answer_accuracy("Không đủ thông tin. Theo Điều 35 [Nguồn 1].", [], False) == 0.0


def test_evaluation_full_agent_runs_once():
    docs = labor_docs()[:1]
    answer = "Theo Khoản 1 Điều 35 [Nguồn 1]: " + docs[0].content
    validator = CitationValidator()
    verdict = validator.validate(answer, docs)
    assert verdict.is_valid
    calls = []

    def invoke(state):
        calls.append(state)
        return {"documents": docs, "generation": answer, "validation_result": verdict.model_dump()}

    def forbidden(*args, **kwargs):
        raise AssertionError("benchmark must not call ask and then invoke graph again")

    fake_agent = SimpleNamespace(config=AgentConfig(llm_provider="mock"), graph=SimpleNamespace(invoke=invoke), ask=forbidden)
    item = {"id": "regression", "category": "Easy", "domain": "lao_dong", "question": "Nghỉ việc phải báo trước bao lâu?",
            "is_answerable": True, "expected_keywords": ["45 ngày"], "expected_articles": ["Điều 35"],
            "expected_chunk_ids": ["d35c1"]}
    row = _run_single_config("full_system", item, None, None, validator, None, fake_agent)
    assert len(calls) == 1
    assert row["citation_status"] == "VALID"
    assert row["answer"] == answer
