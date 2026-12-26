"""Đánh giá so sánh 4 phiên bản hệ thống trên bộ câu hỏi kiểm thử từ DATA.

4 phiên bản theo mục 2.2 của báo cáo:
1. LLM (llm_only)
2. LLM + RAG (llm_rag)
3. LLM + RAG + Agent (llm_rag_agent)
4. LLM + RAG + Agent + Citation Validator (full_system)

7 chỉ số theo mục 8 của báo cáo:
- Recall@K
- Answer Accuracy
- Citation Accuracy
- Citation Completeness
- Hallucination Rate
- Latency (ms)
- Self-correction Rate
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any

from agent.citation_validator import CitationValidator
from agent.answer_guards import money_amounts, requests_fine_amount
from agent.config import AgentConfig
from agent.corpus import load_eval_dataset, load_legal_catalog, load_seed_corpus
from agent.llm import BaseLLMClient, create_llm_client
from agent.nodes import AgentNodes
from agent.retriever import BaseRetriever, InMemoryLegalRetriever, RagCallableAdapter
from agent.runner import LegalAssistantAgent
from agent.schemas import LegalDocumentChunk
from agent.text_utils import extract_article_refs, extract_doc_codes, extract_doc_numbers, extract_source_indices, normalize_vi

SYSTEM_CONFIGS = (
    "llm_only",
    "llm_rag",
    "llm_rag_agent",
    "full_system",
)


def _compute_recall_at_k(
    retrieved: list[LegalDocumentChunk],
    expected_chunk_ids: list[str],
    expected_doc_codes: list[str],
    expected_articles: list[str],
    is_answerable: bool,
    use_qdrant: bool = False,
) -> float:
    if not is_answerable:
        return 0.0  # not applicable; exclude from aggregate retrieval recall
    if not use_qdrant and expected_chunk_ids:
        ret_ids = {c.chunk_id for c in retrieved}
        hits = sum(1 for cid in expected_chunk_ids if cid in ret_ids)
        return hits / len(expected_chunk_ids)
    # Trên Qdrant thật (6.632 chunk), đối chiếu theo cặp (so_hieu/doc_code, Điều) hoặc doc_code
    catalog = load_legal_catalog()
    expected_so_hieu = {
        (catalog.get(code) or {}).get("so_hieu") or code for code in expected_doc_codes
    }
    if expected_articles and expected_so_hieu:
        # Tách các Điều kỳ vọng (vd "Điều 8, Điều 15" -> ["Điều 8", "Điều 15"])
        flat_articles: list[str] = []
        for art_str in expected_articles:
            flat_articles.extend(extract_article_refs(art_str) or [art_str])
        hits = 0
        for art in flat_articles:
            art_norm = normalize_vi(art)
            if any(
                (ch.document_number in expected_so_hieu or ch.doc_code in expected_doc_codes)
                and art_norm in {normalize_vi(a) for a in extract_article_refs(ch.article or ch.trich_dan or "")}
                for ch in retrieved
            ):
                hits += 1
        return hits / max(len(flat_articles), 1)
    if expected_doc_codes:
        ret_codes = {c.doc_code for c in retrieved if c.doc_code}
        ret_nums = {c.document_number for c in retrieved if c.document_number}
        hits = sum(
            1
            for code in expected_doc_codes
            if code in ret_codes or ((catalog.get(code) or {}).get("so_hieu") in ret_nums)
        )
        return hits / len(expected_doc_codes)
    return 1.0


def _clean_refusal(answer: str) -> bool:
    norm = normalize_vi(answer)
    markers = ("khong du thong tin", "chua du thong tin", "khong tim thay",
               "chua tim thay", "khong du can cu", "khong thuoc pham vi")
    import re
    return (any(m in norm for m in markers)
            and not re.search(r"\b(?:nhung|tuy nhien|du vay|co quyen|duoc quyen|phai tra|bi phat)\b", norm)
            and not extract_article_refs(answer) and not extract_source_indices(answer)
            and not extract_doc_codes(answer) and not extract_doc_numbers(answer)
            and not money_amounts(answer))


def _compute_answer_accuracy(
    answer: str,
    expected_keywords: list[str],
    is_answerable: bool,
) -> float:
    ans_norm = normalize_vi(answer)
    if not is_answerable:
        return 1.0 if _clean_refusal(answer) else 0.0
    if not expected_keywords:
        return 1.0 if ans_norm else 0.0
    hits = sum(1 for kw in expected_keywords if normalize_vi(kw) in ans_norm)
    return hits / len(expected_keywords)


def _compute_citation_metrics(
    answer: str,
    retrieved: list[LegalDocumentChunk],
    expected_articles: list[str],
    expected_doc_codes: list[str],
    is_answerable: bool,
    validator: CitationValidator,
    question: str = "",
    validation_result: Any = None,
) -> tuple[float, float, float]:
    """Trả về (citation_accuracy, citation_completeness, hallucination_flag)."""
    ans_norm = normalize_vi(answer)
    refused = any(
        m in ans_norm
        for m in ("khong du thong tin", "chua du thong tin", "khong tim thay", "khong du can cu")
    )

    if not is_answerable:
        if _clean_refusal(answer):
            return 1.0, 1.0, 0.0
        return 0.0, 0.0, 1.0

    # Câu trả lời cho câu hỏi trả lời được
    if _clean_refusal(answer):
        return 0.0, 0.0, 0.0

    val_res = validation_result or validator.validate(answer, retrieved, question=question)
    if not val_res.is_valid:
        # Strict grounded metrics; missing answers are not themselves hallucinations.
        hallucinated = float(bool(val_res.invalid_citations or val_res.unsupported_claims))
        return 0.0, 0.0, hallucinated
    cited_articles = {normalize_vi(a) for a in extract_article_refs(answer)}
    cited_codes = set(extract_doc_codes(answer))
    cited_nums = {normalize_vi(n) for n in extract_doc_numbers(answer)}

    # Citation completeness: tỷ lệ điều luật và mã văn bản kỳ vọng được nêu đúng
    targets_total = len(expected_articles) + len(expected_doc_codes)
    if targets_total == 0:
        completeness = val_res.citation_completeness
    else:
        art_hits = sum(1 for a in expected_articles if normalize_vi(a) in cited_articles)
        code_hits = 0
        for code in expected_doc_codes:
            if code in cited_codes:
                code_hits += 1
            else:
                # Chấp nhận nêu số hiệu văn bản tương ứng trong nguồn
                matching_nums = {
                    normalize_vi(ch.document_number)
                    for ch in retrieved
                    if ch.doc_code == code and ch.document_number
                }
                if matching_nums & cited_nums:
                    code_hits += 1
        completeness = (art_hits + code_hits) / targets_total

    citation_accuracy = val_res.citation_accuracy if (cited_articles or cited_codes or cited_nums) else 0.0
    hallucinated = 1.0 if (val_res.invalid_citations or val_res.unsupported_claims or not val_res.is_valid) else 0.0
    return citation_accuracy, completeness, hallucinated


def _run_single_config(
    config_name: str,
    item: dict[str, Any],
    llm: BaseLLMClient,
    retriever: BaseRetriever,
    validator: CitationValidator,
    agent_nodes: AgentNodes,
    full_agent: LegalAssistantAgent,
    use_qdrant: bool = False,
) -> dict[str, Any]:
    question = item["question"]
    expected_chunk_ids = item.get("expected_chunk_ids") or []
    expected_doc_codes = item.get("expected_doc_codes") or []
    expected_articles = item.get("expected_articles") or []
    expected_keywords = item.get("expected_keywords") or []
    is_answerable = bool(item.get("is_answerable", True))

    started = time.perf_counter()
    retrieved: list[LegalDocumentChunk] = []
    answer = ""
    self_corrected = False
    final_validation = None

    if config_name == "llm_only":
        answer = llm.generate(
            "NO_RAG_BASELINE: Bạn là trợ lý pháp luật. Trả lời ngắn gọn từ kiến thức sẵn có.",
            f"Câu hỏi: {question}",
        )
    elif config_name == "llm_rag":
        retrieved = retriever.retrieve(question, top_k=3)
        if not retrieved:
            answer = "Không đủ thông tin trong tài liệu để trả lời."
        else:
            context = "\n\n".join(
                f"[Nguồn {i + 1}] (Từ: {d.document_name} [{d.doc_code}] | {d.article or ''}):\n{d.content}"
                for i, d in enumerate(retrieved)
            )
            answer = llm.generate(
                "Trả lời câu hỏi dựa trên tài liệu được cung cấp.",
                f"Câu hỏi: {question}\n\nCác tài liệu pháp luật liên quan:\n{context}\n\nHãy trả lời câu hỏi.",
            )
    elif config_name == "llm_rag_agent":
        state: dict[str, Any] = {
            "question": question,
            "conversation_id": None,
            "retry_count": 0,
            "max_retries": 0,
            "trace": [],
        }
        state = agent_nodes.analyze_question(state)
        state = agent_nodes.decompose_issues(state)
        state = agent_nodes.retrieve_documents(state)
        state = agent_nodes.generate_answer(state)
        retrieved = state.get("documents") or []
        answer = state.get("generation", "")
    elif config_name == "full_system":
        # One invocation: answer, evidence, status and latency share the same run.
        state = {
            "question": question,
            "conversation_id": None,
            "retry_count": 0,
            "max_retries": full_agent.config.max_retries,
            "trace": [],
        }
        final_state = full_agent.graph.invoke(state)
        retrieved = final_state.get("documents") or []
        answer = final_state.get("generation", "")
        self_corrected = bool(final_state.get("self_corrected", False))
        from agent.schemas import ValidationResult
        if final_state.get("validation_result"):
            final_validation = ValidationResult(**final_state["validation_result"])
    else:
        raise ValueError(f"Cấu hình không hợp lệ: {config_name}")

    latency_ms = (time.perf_counter() - started) * 1000.0
    recall_k = _compute_recall_at_k(
        retrieved,
        expected_chunk_ids,
        expected_doc_codes,
        expected_articles,
        is_answerable,
        use_qdrant=use_qdrant,
    )
    ans_acc = _compute_answer_accuracy(answer, expected_keywords, is_answerable)
    if is_answerable and requests_fine_amount(question) and not money_amounts(answer):
        ans_acc = 0.0
    if is_answerable and final_validation is not None and not final_validation.is_valid:
        ans_acc = 0.0
    cit_acc, cit_comp, halluc = _compute_citation_metrics(
        answer=answer,
        retrieved=retrieved,
        expected_articles=expected_articles,
        expected_doc_codes=expected_doc_codes,
        is_answerable=is_answerable,
        validator=validator,
        question=question,
        validation_result=final_validation,
    )

    return {
        "id": item["id"],
        "category": item["category"],
        "domain": item["domain"],
        "recall_at_k": recall_k,
        "is_answerable": is_answerable,
        "question": question,
        "answer": answer,
        "citation_status": final_validation.status if final_validation is not None else "NOT_VALIDATED",
        "validation_reason": final_validation.reason if final_validation is not None else None,
        "retrieved_chunk_ids": [d.chunk_id for d in retrieved],
        "answer_accuracy": ans_acc,
        "citation_accuracy": cit_acc,
        "citation_completeness": cit_comp,
        "hallucination": halluc,
        "latency_ms": latency_ms,
        "self_corrected": 1.0 if self_corrected else 0.0,
    }


def run_benchmark(
    dataset_path: Path | None = None,
    config: AgentConfig | None = None,
    limit: int | None = None,
    use_qdrant: bool = False,
) -> dict[str, Any]:
    """Chạy đánh giá so sánh cả 4 cấu hình và trả về bảng tổng hợp các chỉ số."""
    cfg = config or AgentConfig.from_env()
    dataset = load_eval_dataset(dataset_path or cfg.eval_dataset_path)
    if limit is not None:
        dataset = dataset[:limit]

    llm = create_llm_client(cfg)
    retriever: BaseRetriever
    if use_qdrant:
        from rag.truy_xuat import tim_kiem

        retriever = RagCallableAdapter(tim_kiem)
    else:
        retriever = InMemoryLegalRetriever(load_seed_corpus(cfg.seed_corpus_path))
    validator = CitationValidator(llm)
    agent_nodes = AgentNodes(config=cfg, retriever=retriever, llm=llm, citation_validator=validator)
    full_agent = LegalAssistantAgent(config=cfg, retriever=retriever, llm=llm, citation_validator=validator)

    summary: dict[str, dict[str, float]] = {}
    by_category: dict[str, dict[str, dict[str, float]]] = {}
    details: dict[str, list[dict[str, Any]]] = {}

    for sys_name in SYSTEM_CONFIGS:
        rows = [
            _run_single_config(
                config_name=sys_name,
                item=item,
                llm=llm,
                retriever=retriever,
                validator=validator,
                agent_nodes=agent_nodes,
                full_agent=full_agent,
                use_qdrant=use_qdrant,
            )
            for item in dataset
        ]
        details[sys_name] = rows
        answerable_rows = [r for r in rows if r["is_answerable"]]
        n = max(len(rows), 1)
        summary[sys_name] = {
            "count": float(len(rows)),
            "recall_at_k": round(sum(r["recall_at_k"] for r in answerable_rows) / max(len(answerable_rows), 1), 4),
            "answer_accuracy": round(sum(r["answer_accuracy"] for r in rows) / n, 4),
            "citation_accuracy": round(sum(r["citation_accuracy"] for r in rows) / n, 4),
            "citation_completeness": round(sum(r["citation_completeness"] for r in rows) / n, 4),
            "hallucination_rate": round(sum(r["hallucination"] for r in rows) / n, 4),
            "latency_ms": round(sum(r["latency_ms"] for r in rows) / n, 2),
            "self_correction_rate": round(sum(r["self_corrected"] for r in rows) / n, 4),
        }

        cat_groups: dict[str, list[dict[str, Any]]] = {}
        for r in rows:
            cat_groups.setdefault(r["category"], []).append(r)
        by_category[sys_name] = {
            cat: {
                "count": float(len(c_rows)),
                "recall_at_k": round(sum(r["recall_at_k"] for r in c_rows if r["is_answerable"]) / max(sum(r["is_answerable"] for r in c_rows), 1), 4),
                "answer_accuracy": round(sum(r["answer_accuracy"] for r in c_rows) / len(c_rows), 4),
                "citation_accuracy": round(sum(r["citation_accuracy"] for r in c_rows) / len(c_rows), 4),
                "citation_completeness": round(sum(r["citation_completeness"] for r in c_rows) / len(c_rows), 4),
                "hallucination_rate": round(sum(r["hallucination"] for r in c_rows) / len(c_rows), 4),
            }
            for cat, c_rows in cat_groups.items()
        }

    return {
        "provider": cfg.resolve_provider(),
        "total_questions": len(dataset),
        "summary": summary,
        "by_category": by_category,
        "details": details,
    }


def format_markdown_report(results: dict[str, Any]) -> str:
    """Định dạng bảng kết quả benchmark phục vụ đưa vào báo cáo / docs."""
    lines = [
        f"# Kết quả đánh giá 4 phiên bản ({results['total_questions']} câu hỏi từ DATA, provider={results['provider']})",
        "",
        "| Phiên bản | Recall@K | Answer Accuracy | Citation Accuracy | Citation Completeness | Hallucination Rate | Latency (ms) | Self-correction Rate |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    labels = {
        "llm_only": "1. LLM",
        "llm_rag": "2. LLM + RAG",
        "llm_rag_agent": "3. LLM + RAG + Agent",
        "full_system": "4. LLM + RAG + Agent + Citation Validator",
    }
    for key in SYSTEM_CONFIGS:
        m = results["summary"][key]
        lines.append(
            f"| {labels[key]} | {m['recall_at_k']:.2%} | {m['answer_accuracy']:.2%} | "
            f"{m['citation_accuracy']:.2%} | {m['citation_completeness']:.2%} | "
            f"{m['hallucination_rate']:.2%} | {m['latency_ms']:.2f} | {m['self_correction_rate']:.2%} |"
        )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Đánh giá 4 phiên bản hệ thống Legal Law Assistant")
    parser.add_argument("--limit", type=int, default=None, help="Giới hạn số câu hỏi kiểm thử")
    parser.add_argument("--qdrant", action="store_true", help="Chạy trên Qdrant thật (collection phap_luat)")
    parser.add_argument("--output-json", type=str, default=None, help="Đường dẫn lưu JSON kết quả")
    args = parser.parse_args()

    results = run_benchmark(limit=args.limit, use_qdrant=args.qdrant)
    print(format_markdown_report(results))

    if args.output_json:
        out_path = Path(args.output_json)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
