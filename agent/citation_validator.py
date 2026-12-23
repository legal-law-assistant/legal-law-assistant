"""Citation Validator — kiểm tra tính chính xác của nguồn trích dẫn và hỗ trợ Self-correction.

Kết hợp kiểm tra dựa trên luật (Rule-based verification) và kiểm tra ngữ nghĩa bằng LLM
(Semantic entailment) nhằm phát hiện:
- Nguồn trích dẫn vượt ngoài phạm vi truy xuất ([Nguồn X] không tồn tại).
- Trích dẫn bịa đặt (Điều/Khoản, số hiệu văn bản hoặc tên văn bản không có trong nguồn).
- Gán nhầm văn bản (Điều luật của văn bản A nhưng gán cho văn bản B).
- Khẳng định pháp lý không được nguồn hỗ trợ hoặc thiếu văn bản sửa đổi mới (2026).
"""

from __future__ import annotations

import re
from typing import Any, Sequence

from langchain_core.documents import Document

from agent.llm import BaseLLMClient, DeterministicLegalLLM, LangChainLLMAdapter
from agent.schemas import (
    CitationItem,
    CitationStatus,
    ClaimVerification,
    LegalDocumentChunk,
    ValidationResult,
)
from agent.text_utils import (
    extract_article_refs,
    extract_citations_strings,
    extract_clause_refs,
    extract_doc_codes,
    extract_doc_numbers,
    extract_doc_title_mentions,
    extract_point_refs,
    extract_source_indices,
    normalize_vi,
    split_legal_sentences,
    tokenize_vi,
)

_REFUSAL_MARKERS = (
    "khong du thong tin",
    "chua du thong tin",
    "khong tim thay quy dinh",
    "khong co can cu",
    "khong thuoc pham vi",
)

_STOP_NUMBERS = frozenset({"1", "2", "3", "4", "5", "6"})

# Các quy định đã được sửa đổi/bổ sung trong bộ DATA (2026)
_AMENDMENT_HINTS: list[dict[str, Any]] = [
    {
        "base_doc": "GT06",
        "base_keywords": ("bien so", "che lap", "roi vai", "vat lieu xay dung", "dat da"),
        "amending_doc": "GT07",
        "amending_name": "Nghị định 238/2026/NĐ-CP",
        "query": "Nghị định 238/2026/NĐ-CP sửa đổi Nghị định 168/2024/NĐ-CP",
    },
    {
        "base_doc": "GD05",
        "base_keywords": ("phuc khao", "khong du dieu kien du thi", "phong thi", "tot nghiep thpt"),
        "amending_doc": "GD06",
        "amending_name": "Thông tư 13/2026/TT-BGDĐT",
        "query": "Thông tư 13/2026/TT-BGDĐT sửa đổi quy chế thi tốt nghiệp THPT",
    },
]


def _coerce_chunks(documents: Sequence[LegalDocumentChunk | Document]) -> list[LegalDocumentChunk]:
    chunks: list[LegalDocumentChunk] = []
    for idx, doc in enumerate(documents):
        if isinstance(doc, LegalDocumentChunk):
            chunks.append(doc)
        else:
            chunks.append(LegalDocumentChunk.from_langchain_document(doc, fallback_index=idx))
    return chunks


def _is_refusal_answer(text: str) -> bool:
    norm = normalize_vi(text)
    return any(marker in norm for marker in _REFUSAL_MARKERS)


def _chunk_searchable_norm(chunk: LegalDocumentChunk) -> str:
    return normalize_vi(
        " ".join(
            filter(
                None,
                [
                    chunk.doc_code,
                    chunk.document_name,
                    chunk.document_number,
                    chunk.article,
                    chunk.clause,
                    chunk.point,
                    chunk.topic,
                    chunk.content,
                ],
            )
        )
    )


def _article_matches_chunk(article_ref: str, chunk: LegalDocumentChunk) -> bool:
    art_norm = normalize_vi(article_ref)
    chunk_art = normalize_vi(chunk.article or "")
    chunk_content = normalize_vi(chunk.content)
    chunk_art_refs = {normalize_vi(a) for a in extract_article_refs(chunk.article or "")}
    if art_norm in chunk_art_refs or art_norm in chunk_art:
        return True
    # Khớp biên giới số Điều (tránh "điều 6" khớp nhầm "điều 60")
    pattern = re.escape(art_norm) + r"(?!\d)"
    return bool(re.search(pattern, chunk_art) or re.search(pattern, chunk_content))


def _phan_matches_claim(sentence: str, chunk: LegalDocumentChunk) -> bool:
    """Kiểm tra khớp trường `phan` (phân biệt Điều trùng số giữa văn bản chính phan=0 và phần đính kèm phan>0)."""
    if chunk.phan is None:
        return True
    norm = normalize_vi(sentence)
    phan_match = re.search(r"\bphan\s+(\d+)\b", norm)
    if phan_match:
        return int(phan_match.group(1)) == chunk.phan
    attached_markers = ("quy che kem theo", "dieu khoan thi hanh cua van ban sua doi", "phan dinh kem")
    if any(m in norm for m in attached_markers):
        return chunk.phan > 0
    return True


def _doc_matches_chunk(
    doc_codes: list[str],
    doc_numbers: list[str],
    doc_titles: list[str],
    chunk: LegalDocumentChunk,
) -> bool:
    if doc_codes and chunk.doc_code not in doc_codes:
        return False
    if doc_numbers:
        chunk_num = normalize_vi(chunk.document_number or "")
        chunk_search = _chunk_searchable_norm(chunk)
        if not any(normalize_vi(num) == chunk_num or normalize_vi(num) in chunk_search for num in doc_numbers):
            return False
    if doc_titles and not doc_codes and not doc_numbers:
        chunk_name = normalize_vi(chunk.document_name)
        chunk_search = _chunk_searchable_norm(chunk)
        for title in doc_titles:
            title_norm = normalize_vi(title)
            title_tokens = [t for t in tokenize_vi(title) if len(t) > 2]
            if title_norm in chunk_name or title_norm in chunk_search:
                continue
            if len(title_tokens) >= 2 and sum(1 for t in title_tokens if t in chunk_name) >= max(2, len(title_tokens) - 1):
                continue
            return False
    return True


def _extract_numeric_claims(sentence: str) -> set[str]:
    """Lấy các giá trị số/tỷ lệ/thời hạn quan trọng (vd 85%, 45 ngày, 15 năm) để kiểm tra sai số."""
    norm = normalize_vi(sentence)
    # Bỏ qua số hiệu Điều/Khoản/Số văn bản và [Nguồn X]
    cleaned = re.sub(r"\[nguon\s+\d+\]", " ", norm)
    cleaned = re.sub(r"\b(?:dieu|khoan)\s+\d+", " ", cleaned)
    cleaned = re.sub(r"\b\d+/\d{4}/[a-z0-9-]+\b", " ", cleaned)
    cleaned = re.sub(r"\[[a-z]{2}\d{2}\]", " ", cleaned)

    nums: set[str] = set()
    for match in re.finditer(r"\b(\d+(?:[.,]\d+)?%?(?:\s*(?:ngay|thang|nam|gio|phut|diem|tuoi|km/h|m))?)", cleaned):
        token = match.group(1).strip()
        bare_num = re.match(r"^\d+$", token)
        if bare_num and bare_num.group(0) in _STOP_NUMBERS:
            continue
        if len(token) >= 2 or "%" in token:
            nums.add(token)
    return nums


class CitationValidator:
    """Bộ kiểm tra trích dẫn kết hợp Rule-based và LLM Semantic Validation."""

    def __init__(self, llm: Any = None) -> None:
        if llm is None:
            self.llm: BaseLLMClient = DeterministicLegalLLM()
        elif isinstance(llm, BaseLLMClient):
            self.llm = llm
        else:
            self.llm = LangChainLLMAdapter(llm)

    @staticmethod
    def extract_citations(generation: str) -> list[str]:
        """Trích xuất mọi dạng trích dẫn pháp luật Việt Nam trong câu trả lời."""
        return extract_citations_strings(generation)

    def validate(
        self,
        generation: str,
        documents: Sequence[LegalDocumentChunk | Document],
        question: str = "",
        strict_llm: bool = True,
    ) -> ValidationResult:
        """Đối chiếu câu trả lời với danh sách tài liệu nguồn và trả về ValidationResult."""
        chunks = _coerce_chunks(documents)
        gen_text = (generation or "").strip()

        if not gen_text:
            return ValidationResult(
                is_valid=False,
                status="INVALID",
                reason="Câu trả lời rỗng, không thể xác minh trích dẫn.",
                unsupported_claims=["<empty_generation>"],
                missing_aspects=["Cần sinh lại câu trả lời có căn cứ pháp luật."],
                suggested_queries=[question] if question else [],
            )

        is_refusal = _is_refusal_answer(gen_text)

        # Trường hợp không có tài liệu truy xuất
        if not chunks:
            return ValidationResult(
                is_valid=False,
                status="INVALID",
                reason="Không có tài liệu nguồn nào được truy xuất để đối chiếu.",
                unsupported_claims=[] if is_refusal else [gen_text],
                missing_aspects=["Chưa truy xuất được tài liệu pháp luật phù hợp."],
                suggested_queries=[question] if question else [],
            )

        # Nếu là câu trả lời từ chối trung thực ("Không đủ thông tin...") khi tài liệu không khớp
        if is_refusal and not extract_article_refs(gen_text) and not extract_source_indices(gen_text):
            return ValidationResult(
                is_valid=True,
                status="VALID",
                reason="Hệ thống thừa nhận không đủ thông tin trong tài liệu nguồn thay vì suy đoán.",
                supported_claims=[gen_text],
                unsupported_claims=[],
                citation_accuracy=1.0,
                citation_completeness=1.0,
            )

        # 1. Kiểm tra trích dẫn toàn cục ([Nguồn X], Điều luật, Mã văn bản, Số hiệu, Tên văn bản)
        invalid_citations: list[str] = []
        missing_aspects: list[str] = []
        suggested_queries: list[str] = []

        src_indices = extract_source_indices(gen_text)
        for idx in src_indices:
            if idx < 1 or idx > len(chunks):
                invalid_citations.append(f"[Nguồn {idx}] (vượt quá {len(chunks)} nguồn truy xuất)")

        all_articles = extract_article_refs(gen_text)
        for art in all_articles:
            if not any(_article_matches_chunk(art, ch) for ch in chunks):
                invalid_citations.append(f"{art} (không có trong tài liệu đã truy xuất)")
                if question:
                    suggested_queries.append(f"{question} {art}")

        all_doc_codes = extract_doc_codes(gen_text)
        retrieved_codes = {ch.doc_code for ch in chunks if ch.doc_code}
        retrieved_searchable = [_chunk_searchable_norm(ch) for ch in chunks]
        for code in all_doc_codes:
            code_norm = f"[{code.lower()}]"
            if code not in retrieved_codes and not any(code_norm in text for text in retrieved_searchable):
                invalid_citations.append(f"[{code}] (không nằm trong các nguồn đã truy xuất)")

        all_doc_numbers = extract_doc_numbers(gen_text)
        for num in all_doc_numbers:
            num_norm = normalize_vi(num)
            if not any(num_norm in text for text in retrieved_searchable):
                invalid_citations.append(f"Số hiệu {num} (không có trong nguồn đã truy xuất)")

        # 2. Đối chiếu từng câu khẳng định pháp lý (claim-by-claim), giữ ngữ cảnh trích dẫn trong cùng gạch đầu dòng / mục con
        raw_lines = [line.strip() for line in gen_text.splitlines() if line.strip()]
        bullet_blocks: list[str] = []
        for raw_line in raw_lines:
            is_new_bullet = bool(re.match(r"^[-*•]\s+", raw_line))
            is_sub_item = bool(re.match(r"^(?:\d+\.|[a-zđ]\))\s+", raw_line, flags=re.IGNORECASE))
            if is_sub_item and bullet_blocks and not is_new_bullet:
                bullet_blocks[-1] = f"{bullet_blocks[-1]} {raw_line}"
            else:
                bullet_blocks.append(raw_line)

        sentence_items: list[tuple[str, str]] = []
        for block in bullet_blocks:
            clean_block = re.sub(r"^[-*•]\s+", "", block).strip()
            if not clean_block:
                continue
            norm_block = normalize_vi(clean_block)
            if norm_block.endswith(":") and len(clean_block.split()) <= 12:
                continue
            parts = split_legal_sentences(clean_block) or [clean_block]
            # Nếu câu đầu trong cùng gạch đầu dòng có trích dẫn nguồn, các câu tiếp theo cùng dòng có thể kế thừa nguồn đó nếu không tự trích nguồn khác
            lead_refs = extract_citations_strings(parts[0])
            lead_prefix = ""
            if lead_refs and any(r.startswith("[Nguồn") or r.startswith("Điều") for r in lead_refs):
                lead_prefix = " ".join(lead_refs)
            for p_idx, part in enumerate(parts):
                inherited = lead_prefix if (p_idx > 0 and not extract_citations_strings(part)) else ""
                sentence_items.append((part, inherited))

        if not sentence_items:
            sentence_items = [(gen_text, "")]

        claim_verifications: list[ClaimVerification] = []
        supported_claims: list[str] = []
        unsupported_claims: list[str] = []

        for sentence, inherited_refs in sentence_items:
            verdict = self._verify_single_claim(sentence, chunks, inherited_refs=inherited_refs)
            claim_verifications.append(verdict)
            if verdict.supported:
                supported_claims.append(sentence)
            else:
                unsupported_claims.append(sentence)
                if verdict.issue_type == "WRONG_ARTICLE_OR_LAW":
                    invalid_citations.append(f"Gán sai văn bản/điều luật trong câu: {sentence[:80]}")
                missing_aspects.append(verdict.reason)
                if question:
                    suggested_queries.append(f"{question} {' '.join(tokenize_vi(sentence)[:6])}".strip())
                else:
                    suggested_queries.append(" ".join(tokenize_vi(sentence)[:8]).strip())

        # 3. Kiểm tra thiếu văn bản sửa đổi/bổ sung 2026 (Amendment Awareness)
        amendment_missing = self._check_missing_amendments(gen_text, question, chunks)
        for miss in amendment_missing:
            missing_aspects.append(miss["reason"])
            suggested_queries.append(miss["query"])

        # 4. Kiểm tra ngữ nghĩa bổ sung bằng LLM (nếu cấu hình LLM thực hoặc custom mock)
        if strict_llm and not isinstance(self.llm, DeterministicLegalLLM):
            llm_verdict = self._run_llm_validation(gen_text, chunks)
            if llm_verdict is not None and not llm_verdict.get("is_valid", True):
                for bad_claim in llm_verdict.get("unsupported_claims", []):
                    if bad_claim and bad_claim not in unsupported_claims:
                        unsupported_claims.append(str(bad_claim))
                llm_reason = str(llm_verdict.get("reason") or "").strip()
                if llm_reason:
                    missing_aspects.append(f"LLM Validator: {llm_reason}")

        # 5. Tổng hợp kết quả và trạng thái CitationStatus
        total_claims = max(len(claim_verifications), 1)
        completeness = round(len(supported_claims) / total_claims, 4)

        total_cited_items = max(len(src_indices) + len(all_articles) + len(all_doc_codes), 1)
        valid_cited_items = max(total_cited_items - len(invalid_citations), 0)
        accuracy = round(valid_cited_items / total_cited_items, 4)

        has_citations = bool(src_indices or all_articles or all_doc_codes or all_doc_numbers)
        has_errors = bool(invalid_citations or unsupported_claims or amendment_missing or not has_citations)

        if not has_errors:
            status: CitationStatus = "VALID"
            is_valid = True
            reason = (
                f"Hợp lệ: toàn bộ {len(supported_claims)}/{len(claim_verifications)} "
                f"khẳng định pháp lý được nguồn trích dẫn hỗ trợ chính xác."
            )
        elif supported_claims and not invalid_citations and len(unsupported_claims) < len(claim_verifications):
            status = "PARTIALLY_VALID"
            is_valid = False
            reason = (
                f"Hỗ trợ một phần ({len(supported_claims)}/{len(claim_verifications)} ý): "
                + "; ".join(missing_aspects[:3])
            )
        else:
            status = "INVALID"
            is_valid = False
            reasons = invalid_citations + missing_aspects
            if not has_citations:
                reasons.insert(0, "Câu trả lời không kèm trích dẫn [Nguồn X] hoặc Điều luật cụ thể.")
            reason = "Trích dẫn không hợp lệ: " + "; ".join(dict.fromkeys(reasons[:4]))

        dedup_queries = list(dict.fromkeys(q for q in suggested_queries if q.strip()))
        return ValidationResult(
            is_valid=is_valid,
            status=status,
            reason=reason,
            supported_claims=supported_claims,
            unsupported_claims=unsupported_claims,
            invalid_citations=list(dict.fromkeys(invalid_citations)),
            claim_verifications=claim_verifications,
            missing_aspects=list(dict.fromkeys(missing_aspects)),
            suggested_queries=dedup_queries[:4],
            citation_accuracy=accuracy,
            citation_completeness=completeness,
        )

    def _verify_single_claim(
        self,
        sentence: str,
        chunks: list[LegalDocumentChunk],
        inherited_refs: str = "",
    ) -> ClaimVerification:
        """Đối chiếu một câu khẳng định với các đoạn tài liệu đã truy xuất."""
        ref_source = f"{sentence} {inherited_refs}".strip() if inherited_refs else sentence
        cited_refs = extract_citations_strings(ref_source)
        src_indices = extract_source_indices(ref_source)
        art_refs = extract_article_refs(ref_source)
        doc_codes = extract_doc_codes(ref_source)
        doc_numbers = extract_doc_numbers(ref_source)
        doc_titles = extract_doc_title_mentions(sentence)

        # Câu tổng hợp liên văn bản ở cuối (nếu chỉ tổng kết tên các nguồn hợp lệ đã trích)
        norm_sentence = normalize_vi(sentence)
        if norm_sentence.startswith("tong hop lien van ban:") and (doc_codes or doc_titles):
            all_codes_ok = all(any(ch.doc_code == c for ch in chunks) for c in doc_codes)
            if all_codes_ok:
                return ClaimVerification(
                    claim=sentence,
                    cited_refs=cited_refs,
                    supported=True,
                    matched_chunk_id=chunks[0].chunk_id,
                    issue_type="NONE",
                    reason="Tổng hợp liên văn bản khớp các nguồn đã truy xuất.",
                )

        # Phải có trích dẫn hoặc nguồn ánh xạ rõ ràng
        if not cited_refs and not doc_titles:
            return ClaimVerification(
                claim=sentence,
                cited_refs=[],
                supported=False,
                issue_type="UNSUPPORTED_CLAIM",
                reason=f"Khẳng định thiếu nguồn trích dẫn: '{sentence[:70]}...'",
            )

        # Kiểm tra chỉ số [Nguồn X]
        candidate_chunks: list[LegalDocumentChunk] = []
        if src_indices:
            for idx in src_indices:
                if idx < 1 or idx > len(chunks):
                    return ClaimVerification(
                        claim=sentence,
                        cited_refs=cited_refs,
                        supported=False,
                        issue_type="OUT_OF_RANGE_SOURCE",
                        reason=f"Chỉ số [Nguồn {idx}] không tồn tại trong {len(chunks)} nguồn truy xuất.",
                    )
                candidate_chunks.append(chunks[idx - 1])
        else:
            candidate_chunks = list(chunks)

        # Lọc các chunk thỏa mãn đồng thời Điều luật, Văn bản (so_hieu) và Phần (phan)
        matched_chunks: list[LegalDocumentChunk] = []
        for ch in candidate_chunks:
            articles_ok = all(_article_matches_chunk(art, ch) for art in art_refs) if art_refs else True
            doc_ok = _doc_matches_chunk(doc_codes, doc_numbers, doc_titles, ch)
            phan_ok = _phan_matches_claim(sentence, ch)
            if articles_ok and doc_ok and phan_ok:
                matched_chunks.append(ch)

        if not matched_chunks:
            # Phân biệt bịa đặt vs gán nhầm văn bản
            any_art_exists = bool(art_refs) and any(
                _article_matches_chunk(art, ch) for art in art_refs for ch in chunks
            )
            any_doc_exists = any(
                _doc_matches_chunk(doc_codes, doc_numbers, doc_titles, ch) for ch in chunks
            )
            if any_art_exists and not any_doc_exists or (any_art_exists and any_doc_exists):
                return ClaimVerification(
                    claim=sentence,
                    cited_refs=cited_refs,
                    supported=False,
                    issue_type="WRONG_ARTICLE_OR_LAW",
                    reason="Điều luật và tên/số hiệu văn bản trong trích dẫn không khớp nhau trong nguồn.",
                )
            return ClaimVerification(
                claim=sentence,
                cited_refs=cited_refs,
                supported=False,
                issue_type="FABRICATED_CITATION",
                reason="Trích dẫn Điều luật hoặc văn bản không có trong kết quả truy xuất.",
            )

        # Kiểm tra đối chiếu nội dung & con số pháp lý (nếu nguồn có trích dẫn)
        claim_tokens = set(tokenize_vi(sentence))
        claim_nums = _extract_numeric_claims(sentence)

        best_chunk = matched_chunks[0]
        best_overlap = 0.0
        num_mismatch_reason = ""

        for ch in matched_chunks:
            ch_text_norm = _chunk_searchable_norm(ch)
            ch_tokens = set(tokenize_vi(ch_text_norm))
            overlap_count = len(claim_tokens & ch_tokens)
            overlap_ratio = overlap_count / max(len(claim_tokens), 1)

            # Kiểm tra mọi số liệu pháp lý quan trọng (vd 85%, 45 ngày) nếu xuất hiện trong câu trả lời
            missing_nums: list[str] = []
            for num in claim_nums:
                num_bare = num.split()[0].replace(",", ".")
                if num not in ch_text_norm and num_bare not in ch_text_norm.replace(",", "."):
                    missing_nums.append(num)

            if missing_nums and overlap_ratio < 0.7:
                num_mismatch_reason = (
                    f"Thông số '{', '.join(missing_nums)}' không xuất hiện trong {ch.article or ch.document_name}."
                )
                continue

            if overlap_ratio > best_overlap:
                best_overlap = overlap_ratio
                best_chunk = ch

        if num_mismatch_reason and best_overlap < 0.25:
            return ClaimVerification(
                claim=sentence,
                cited_refs=cited_refs,
                supported=False,
                matched_chunk_id=best_chunk.chunk_id,
                issue_type="MISATTRIBUTED_QUOTE",
                reason=num_mismatch_reason,
            )

        if best_overlap < 0.12 and len(claim_tokens) >= 6:
            return ClaimVerification(
                claim=sentence,
                cited_refs=cited_refs,
                supported=False,
                matched_chunk_id=best_chunk.chunk_id,
                issue_type="UNSUPPORTED_CLAIM",
                reason="Nội dung khẳng định không khớp ngữ nghĩa với đoạn văn bản được trích dẫn.",
            )

        return ClaimVerification(
            claim=sentence,
            cited_refs=cited_refs,
            supported=True,
            matched_chunk_id=best_chunk.chunk_id,
            issue_type="NONE",
            reason="Khớp nguồn trích dẫn.",
        )

    @staticmethod
    def _check_missing_amendments(
        generation: str,
        question: str,
        chunks: list[LegalDocumentChunk],
    ) -> list[dict[str, str]]:
        """Phát hiện trường hợp trích dẫn văn bản gốc nhưng bỏ sót văn bản sửa đổi năm 2026."""
        combined = normalize_vi(f"{question} {generation}")
        chunk_codes = {ch.doc_code for ch in chunks if ch.doc_code}
        gen_codes = set(extract_doc_codes(generation))
        gen_nums = {normalize_vi(n) for n in extract_doc_numbers(generation)}

        missing: list[dict[str, str]] = []
        for rule in _AMENDMENT_HINTS:
            base_doc = rule["base_doc"]
            amend_doc = rule["amending_doc"]
            amend_num = normalize_vi(rule["amending_name"])
            mentions_topic = any(kw in combined for kw in rule["base_keywords"])
            uses_base = base_doc in gen_codes or (
                base_doc in chunk_codes and any(kw in normalize_vi(generation) for kw in rule["base_keywords"])
            )
            cites_amend = (
                amend_doc in gen_codes
                or any(n in amend_num for n in gen_nums)
                or amend_num in normalize_vi(generation)
            )
            if mentions_topic and uses_base and not cites_amend:
                missing.append(
                    {
                        "reason": (
                            f"Tình huống liên quan quy định sửa đổi năm 2026 ({rule['amending_name']} "
                            f"[{amend_doc}]) nhưng câu trả lời chưa trích dẫn văn bản cập nhật."
                        ),
                        "query": rule["query"],
                    }
                )
        return missing

    def _run_llm_validation(
        self,
        generation: str,
        chunks: list[LegalDocumentChunk],
    ) -> dict[str, Any] | None:
        """Gọi LLM kiểm tra đối chiếu ngữ nghĩa mức sâu (semantic entailment)."""
        docs_text = "\n\n".join(
            f"[Nguồn {i + 1}] ({ch.document_name} [{ch.doc_code}] - {ch.article or ''}):\n{ch.content}"
            for i, ch in enumerate(chunks)
        )
        system_prompt = (
            "CITATION_VALIDATOR: Bạn là chuyên gia kiểm tra trích dẫn pháp luật.\n"
            "Đối chiếu câu trả lời với các tài liệu nguồn. Trả về JSON gồm:\n"
            '{"is_valid": bool, "reason": str, "unsupported_claims": [str]}.\n'
            "Chỉ đánh dấu is_valid=true khi mọi khẳng định pháp lý và Điều/Khoản "
            "đều được nguồn hỗ trợ chính xác."
        )
        user_prompt = (
            f"Câu trả lời của hệ thống:\n{generation}\n\n"
            f"Các tài liệu nguồn:\n{docs_text}\n\n"
            "Hãy trả về JSON đánh giá."
        )
        try:
            parsed = self.llm.generate_json(system_prompt, user_prompt)
            return parsed if parsed else None
        except Exception:
            return None

    def build_structured_citations(
        self,
        generation: str,
        documents: Sequence[LegalDocumentChunk | Document],
        validation_result: ValidationResult,
    ) -> list[CitationItem]:
        """Tạo danh sách CitationItem chuẩn hóa tương thích backend/schemas.py."""
        chunks = _coerce_chunks(documents)
        if not chunks:
            return []

        src_indices = extract_source_indices(generation)
        art_refs = extract_article_refs(generation)
        clause_refs = extract_clause_refs(generation)
        point_refs = extract_point_refs(generation)

        selected_chunks: list[tuple[int, LegalDocumentChunk]] = []
        if src_indices:
            for idx in src_indices:
                if 1 <= idx <= len(chunks):
                    ch = chunks[idx - 1]
                    if all(existing_idx != idx for existing_idx, _ in selected_chunks):
                        selected_chunks.append((idx, ch))

        if not selected_chunks and art_refs:
            for idx, ch in enumerate(chunks, start=1):
                if any(_article_matches_chunk(art, ch) for art in art_refs):
                    selected_chunks.append((idx, ch))

        items: list[CitationItem] = []
        for idx, ch in selected_chunks:
            bad_for_chunk = any(
                (not v.supported and v.matched_chunk_id == ch.chunk_id)
                for v in validation_result.claim_verifications
            )
            item_status: CitationStatus = (
                "VALID"
                if validation_result.is_valid
                else ("INVALID" if bad_for_chunk else validation_result.status)
            )
            chunk_clauses = extract_clause_refs(ch.content)
            chunk_points = extract_point_refs(ch.content)
            excerpt_text = ch.content.strip()
            if len(excerpt_text) > 280:
                excerpt_text = excerpt_text[:280].rsplit(" ", 1)[0].rstrip(",;:") + "..."

            items.append(
                CitationItem(
                    document_name=ch.document_name,
                    document_number=ch.document_number,
                    article=ch.article or (extract_article_refs(ch.content)[0] if extract_article_refs(ch.content) else None),
                    clause=ch.clause or (chunk_clauses[0] if chunk_clauses else None),
                    point=ch.point or (chunk_points[0] if chunk_points else None),
                    url=ch.url,
                    excerpt=excerpt_text,
                    validation_status=item_status,
                    doc_code=ch.doc_code or None,
                    chunk_id=ch.chunk_id,
                    phan=ch.phan,
                    trich_dan=ch.trich_dan,
                    source_index=idx,
                    reason=None if item_status == "VALID" else validation_result.reason,
                )
            )
        return items
