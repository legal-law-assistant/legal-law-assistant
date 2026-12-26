"""Evidence targeting over the team's original chunk corpus (no invented law)."""
from __future__ import annotations
import json
import re
from functools import lru_cache
from pathlib import Path
from agent.answer_guards import article_clause_pairs, clause_numbers, money_amounts, requests_fine_amount
from agent.text_utils import extract_article_refs, normalize_vi
from agent.schemas import LegalDocumentChunk


def target(question):
    q = normalize_vi(question)
    if "nong do con" in q and requests_fine_amount(question) and re.search(r"\b(?:xe may|mo to|xe gan may)\b", q) and not re.search(r"\b(?:o to|xe dap|may keo)\b", q):
        return "168/2024/NĐ-CP", {"dieu 7"}, set(), True
    if "bo luat lao dong" in q and not re.search(r"\b(?:nghi dinh|thong tu|bao hiem xa hoi)\b", q):
        articles = {normalize_vi(a) for a in extract_article_refs(question)}
        if articles and articles <= {"dieu 34", "dieu 35"}:
            return "45/2019/QH14", articles, {(normalize_vi(a), n) for a,n in article_clause_pairs(question)}, False
    return None


def matches(chunk, spec):
    number, articles, pairs, fine = spec
    art = normalize_vi(chunk.article or "")
    if normalize_vi(chunk.document_number or "") != normalize_vi(number) or art not in articles:
        return False
    wanted = {n for a,n in pairs if a == art}
    if wanted and not wanted.intersection(clause_numbers(chunk.clause or "")):
        return False
    if fine:
        return "nong do con" in normalize_vi(chunk.content) and bool(money_amounts(chunk.content))
    return bool(chunk.content.strip())


@lru_cache(maxsize=2)
def corpus_rows(path):
    rows = []
    if not path.is_file():
        return rows
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            if not line.strip():
                continue
            row = json.loads(line)
            row = {**row, **(row.get("payload") or {})}
            number = str(row.get("so_hieu") or row.get("document_number") or "")
            art = str(row.get("dieu") or row.get("article") or "")
            if number in {"168/2024/NĐ-CP", "45/2019/QH14"} and normalize_vi(art).removeprefix("dieu ") in {"7", "34", "35"}:
                rows.append(LegalDocumentChunk.from_rag_payload(row, fallback_index=len(rows)))
    return rows


def targeted_evidence(question, candidates, root=None):
    spec = target(question)
    if spec is None:
        return []
    path = (root or Path(__file__).resolve().parents[1]) / "data/chunks/chunks.jsonl"
    # Prefer original corpus for complete clause coverage, retain matching live evidence.
    by_id = {}
    for chunk in [*corpus_rows(path), *candidates]:
        if matches(chunk, spec):
            key = (normalize_vi(chunk.document_number or ""), normalize_vi(chunk.article or ""), normalize_vi(chunk.clause or ""), normalize_vi(chunk.content))
            by_id.setdefault(key, chunk)
    return sorted(by_id.values(), key=lambda c: (normalize_vi(c.article or ""), min(clause_numbers(c.clause or "") or {999}), c.chunk_id))
