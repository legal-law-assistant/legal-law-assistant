"""Unit tests cho Query Rewriter, chunk_id grounding và đồng bộ cấu hình LLM_BASE_URL."""
from __future__ import annotations

from agent.citation_validator import CitationValidator
from agent.config import AgentConfig
from agent.llm import BaseLLMClient
from agent.query_rewriter import _REWRITE_CACHE, rewrite_legal_queries
from agent.schemas import LegalDocumentChunk
from agent.text_utils import extract_chunk_id_tags, normalize_chunk_id_tags_to_sources


class _SuccessLLM(BaseLLMClient):
    def generate(self, system_prompt: str, user_prompt: str) -> str:
        return '{"queries": ["người sử dụng lao động đơn phương chấm dứt hợp đồng lao động", "thời hạn báo trước hợp đồng không xác định thời hạn", "trợ cấp thôi việc trách nhiệm khi chấm dứt hợp đồng lao động"]}'


class _FailingLLM(BaseLLMClient):
    def generate(self, system_prompt: str, user_prompt: str) -> str:
        raise RuntimeError("HTTP 429 Too Many Requests")


def test_query_rewriter_returns_original_plus_3_legal_queries() -> None:
    _REWRITE_CACHE.clear()
    q = "Công ty đuổi việc ngang nhân viên hợp đồng vô thời hạn thì sao?"
    out = rewrite_legal_queries(q, llm=_SuccessLLM(), num_queries=3, include_original=True)
    assert out[0] == q
    assert len(out) == 4


def test_query_rewriter_falls_back_to_original_on_llm_error() -> None:
    _REWRITE_CACHE.clear()
    q = "Sếp nợ lương 2 tháng nghỉ luôn có được không?"
    out = rewrite_legal_queries(q, llm=_FailingLLM(), num_queries=3, include_original=True)
    assert out == [q]


def test_chunk_id_tags_resolve_valid_and_reject_fabricated() -> None:
    doc = LegalDocumentChunk(
        chunk_id="45_2019_qh14_d36_c2",
        document_name="Bộ luật Lao động",
        document_number="45/2019/QH14",
        domain="lao_dong",
        article="Điều 36",
        clause="Khoản 2",
        content="Khi đơn phương chấm dứt hợp đồng lao động không xác định thời hạn phải báo trước ít nhất 45 ngày.",
    )
    raw = "- Người sử dụng lao động phải báo trước ít nhất 45 ngày [45_2019_qh14_d36_c2]."
    normalized = normalize_chunk_id_tags_to_sources(raw, [doc])
    assert "[Nguồn 1]" in normalized
    assert "[45_2019_qh14_d36_c2]" not in normalized

    # Fabricated chunk_id must NOT be mapped and MUST be flagged by CitationValidator
    bad = "- Quy định mức phạt 99 triệu đồng [99_2099_qh99_d999_c1]."
    bad_norm = normalize_chunk_id_tags_to_sources(bad, [doc])
    assert extract_chunk_id_tags(bad_norm) == ["99_2099_qh99_d999_c1"]
    validator = CitationValidator()
    verdict = validator.validate(bad_norm, [doc], question="Thời hạn báo trước?", strict_llm=False)
    assert not verdict.is_valid
    assert any("99_2099_qh99_d999_c1" in c for c in verdict.invalid_citations)


def test_agent_config_reads_llm_base_url(monkeypatch) -> None:
    monkeypatch.setenv("LLM_BASE_URL", "https://api.groq.com/openai/v1")
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    cfg = AgentConfig.from_env()
    assert cfg.openai_base_url == "https://api.groq.com/openai/v1"
