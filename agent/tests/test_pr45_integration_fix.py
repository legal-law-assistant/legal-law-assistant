"""Focused regressions for the PR45 Agent integration patch."""
from agent.config import AgentConfig
from agent.citation_validator import _clause_is_covered
from agent.schemas import LegalDocumentChunk


def test_retry_default_and_environment_cap(monkeypatch):
    monkeypatch.delenv("AGENT_MAX_RETRIES", raising=False)
    assert AgentConfig.from_env().max_retries == 1
    monkeypatch.setenv("AGENT_MAX_RETRIES", "9")
    assert AgentConfig.from_env().max_retries == 1
    monkeypatch.setenv("AGENT_MAX_RETRIES", "0")
    assert AgentConfig.from_env().max_retries == 0


def test_range_clause_lowercase_line_header():
    chunk = LegalDocumentChunk(chunk_id="regression_clause", document_name="Test law",
        document_number="45/2019/QH14", article="Điều 35", clause="Khoản 1-3",
        content="1. Noi dung mot.\n2. noi dung hai.", domain="lao_dong")
    assert _clause_is_covered("Điều 35", 2, chunk)
    assert not _clause_is_covered("Điều 35", 3, chunk)


def test_rule_failure_skips_remote_semantic_validation():
    from agent.citation_validator import CitationValidator
    from agent.llm import BaseLLMClient
    class CountingLLM(BaseLLMClient):
        calls = 0
        def generate(self, system_prompt, user_prompt):
            self.calls += 1
            return '{}'
    llm = CountingLLM()
    doc = LegalDocumentChunk(chunk_id="c1", document_name="Bộ luật Lao động",
        document_number="45/2019/QH14", article="Điều 35", clause="Khoản 1",
        content="Người lao động phải báo trước ít nhất 45 ngày.", domain="lao_dong")
    result = CitationValidator(llm).validate("Theo Khoản 2 Điều 35 [Nguồn 1]: " + doc.content, [doc])
    assert not result.is_valid
    assert llm.calls == 0
