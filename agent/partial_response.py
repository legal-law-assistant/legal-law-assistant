"""Return only independently grounded claims, never the rejected original draft."""
from __future__ import annotations

import re
from agent.answer_guards import is_clearly_non_legal
from agent.schemas import ValidationResult
from agent.conversation_context import validation_kwargs
from agent.llm import DeterministicLegalLLM
from agent.text_utils import extract_source_indices, normalize_vi, strip_markdown

# Salvage only explicit source tags, not inherited or ambiguous references.
_TAG = re.compile(r"\[Nguồn\s+(\d+)\]", re.IGNORECASE)
WARNING = ("Lưu ý: Hệ thống mới xác minh được một phần nội dung. Các ý chưa đủ căn cứ "
           "đã được lược bỏ; cần đối chiếu văn bản gốc hoặc cung cấp thêm thông tin.")


def verified_partial(state, validator):
    if isinstance(validator.llm, DeterministicLegalLLM):
        return None
    old = ValidationResult.model_validate(state.get("validation_result") or {})
    question = state["question"]
    docs = state.get("documents") or []
    if (old.status != "PARTIALLY_VALID" or old.invalid_citations or not docs
            or is_clearly_non_legal(question)):
        return None
    if len({d.chunk_id for d in docs}) != len(docs):
        return None
    claims = []
    order = []
    for v in old.claim_verifications:
        if not v.supported:
            continue
        claim = strip_markdown(v.claim).strip()
        if not claim or normalize_vi(claim).startswith("tong hop lien van ban:"):
            continue
        # Do not reconstruct a missing attribution or invent a new source tag.
        indices = list(dict.fromkeys(int(m.group(1)) for m in _TAG.finditer(claim)))
        if (not indices or set(indices) != set(extract_source_indices(claim))
                or any(i < 1 or i > len(docs) for i in indices)):
            continue
        verified = set(v.matched_chunk_ids or [])
        if v.matched_chunk_id:
            verified.add(v.matched_chunk_id)
        if verified != {docs[i - 1].chunk_id for i in indices}:
            continue
        if claim not in claims:
            claims.append(claim)
            order.extend(i for i in indices if i not in order)
    if not claims:
        return None
    original = "\n".join("- " + c for c in claims)
    # Preserve global amendment and requested-answer checks against ALL original evidence.
    full_check = validator.validate(original, docs, question=question, strict_llm=False, **validation_kwargs(state))
    if not full_check.is_valid or not full_check.claim_verifications:
        return None
    mapping = {old_index: new_index for new_index, old_index in enumerate(order, 1)}
    compact_docs = [docs[i - 1] for i in order]
    compact = _TAG.sub(lambda m: f"[Nguồn {mapping[int(m.group(1))]}]", original)
    # A separate semantic verdict is required for the retained content. One batch call at most.
    checked = validator.validate(compact, compact_docs, question=question, partial_answer=True, **validation_kwargs(state))
    if not checked.is_valid or not checked.claim_verifications:
        return None
    items = validator.build_structured_citations(compact, compact_docs, checked,
                                                 allowed_domains=state.get("domains"))
    # Backend drops source_index; return dense 1..N in the same order as the answer tags.
    valid = {c.source_index: c for c in items if c.validation_status == "VALID"}
    if set(valid) != set(range(1, len(compact_docs) + 1)):
        return None
    items = [valid[i] for i in range(1, len(compact_docs) + 1)]
    result = checked.model_copy(update={
        "status": "PARTIALLY_VALID", "is_valid": False,
        "reason": "Chỉ phần nội dung được giữ đã qua kiểm chứng; câu trả lời chưa đầy đủ.",
        "unsupported_claims": old.unsupported_claims,
        "missing_aspects": old.missing_aspects,
        "suggested_queries": old.suggested_queries,
        "citation_completeness": round(len(checked.supported_claims) /
                                      max(len(old.claim_verifications), len(checked.supported_claims), 1), 4),
    })
    return compact + "\n\n" + WARNING, compact_docs, items, result
