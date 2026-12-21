"""Tests cho bộ dữ liệu DATA (27 văn bản, 60 câu hỏi) và script đánh giá 4 phiên bản."""

from __future__ import annotations

from agent.config import AgentConfig
from agent.corpus import load_eval_dataset, load_legal_catalog, load_seed_corpus
from agent.eval.evaluate import format_markdown_report, run_benchmark


def test_catalog_and_eval_dataset_match_data_specification():
    catalog = load_legal_catalog()
    assert len(catalog) == 27
    for prefix, count in (("DS", 8), ("GT", 7), ("GD", 8), ("LD", 4)):
        for idx in range(1, count + 1):
            assert f"{prefix}0{idx}" in catalog

    chunks = load_seed_corpus()
    assert len(chunks) >= 35

    eval_items = load_eval_dataset()
    assert 50 <= len(eval_items) <= 100
    categories = {item["category"] for item in eval_items}
    assert categories == {"Easy", "Medium", "Multi-document", "Hard", "Citation-focused"}
    domains = {item["domain"] for item in eval_items}
    assert domains == {"dan_su", "giao_thong", "giao_duc", "lao_dong"}


def test_four_version_benchmark_shows_improvement_with_agent_and_validator():
    results = run_benchmark(config=AgentConfig(llm_provider="mock"), limit=20)
    summary = results["summary"]

    assert set(summary.keys()) == {
        "llm_only",
        "llm_rag",
        "llm_rag_agent",
        "full_system",
    }
    # Full system phải đạt Citation Accuracy >= LLM + RAG và Hallucination <= LLM only
    assert summary["full_system"]["citation_accuracy"] >= summary["llm_rag"]["citation_accuracy"]
    assert summary["full_system"]["hallucination_rate"] <= summary["llm_only"]["hallucination_rate"]

    md = format_markdown_report(results)
    assert "LLM + RAG + Agent + Citation Validator" in md
