"""Citation Validator — kiểm tra tính chính xác của nguồn trích dẫn và hỗ trợ Self-correction.

Kết hợp kiểm tra dựa trên luật (Rule-based verification) và kiểm tra ngữ nghĩa bằng LLM
(Semantic entailment) nhằm phát hiện:
- Nguồn trích dẫn vượt ngoài phạm vi truy xuất ([Nguồn X] không tồn tại).
- Trích dẫn bịa đặt (Điều/Khoản, số hiệu văn bản hoặc tên văn bản không có trong nguồn).
- Gán nhầm văn bản (Điều luật của văn bản A nhưng gán cho văn bản B).
- Khẳng định pháp lý không được nguồn hỗ trợ hoặc thiếu văn bản sửa đổi mới (2026).
"""

from __future__ import annotations

from agent.conversation_context import eligible_at, normalize_as_of_date, temporal_label

from functools import lru_cache
import re
from typing import Any, Sequence

from langchain_core.documents import Document

from agent.llm import BaseLLMClient, DeterministicLegalLLM, LangChainLLMAdapter
from agent.answer_guards import (
    article_clause_pairs, clause_numbers, is_outside_supported_scope, money_amounts, requests_fine_amount,
)
from agent.exact_evidence import exact_claim_error
from agent.education_evidence import education_kind, education_missing, leading_refusal
from agent.schemas import (
    CitationItem,
    CitationStatus,
    ClaimVerification,
    LegalDocumentChunk,
    ValidationResult,
)
from agent.text_utils import (
    _SOURCE_TAG_GROUP_RE,
    extract_article_refs,
    extract_chunk_id_tags,
    extract_citations_strings,
    extract_clause_refs,
    extract_doc_codes,
    extract_doc_numbers,
    extract_doc_title_mentions,
    extract_point_refs,
    extract_source_indices,
    normalize_vi,
    sanitize_invisible_unicode,
    split_legal_sentences,
    strip_markdown,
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


_FRAMING_PHRASES = (
    "duoi day la",
    "sau day la",
    "tren day la",
    "dua tren cac tai lieu",
    "dua vao cac tai lieu",
    "can cu cac tai lieu",
    "can cu vao cac tai lieu",
    "can cu cac van ban",
    "can cu vao cac van ban",
    "theo cac tai lieu duoc cung cap",
    "theo cac nguon duoc cung cap",
    "tu cac nguon duoc cung cap",
    "chi mang tinh tham khao",
    "ve cau hoi",
    "doi voi cau hoi",
    "de tra loi cau hoi",
    "tom lai",
)

_LEGAL_ASSERTION_MARKERS = (
    "phat tien",
    "bi phat",
    "vo hieu",
    "bi cam",
    "tu giam",
    "tich thu",
    "phai tra",
    "phai dong",
    "duoc thuong",
    "boi thuong",
)

_NUMERIC_UNIT_RE = re.compile(
    r"\b\d+(?:[.,]\d+)?\s*(?:%|tuoi|thang|ngay|gio|phut|trieu|nghin|ty|dong|diem|km/h)\b"
)
_NUMERIC_UNIT_WITH_YEAR_RE = re.compile(
    r"\b\d+(?:[.,]\d+)?\s*(?:%|tuoi|thang|ngay|gio|phut|nam|trieu|nghin|ty|dong|diem|km/h)\b"
)
_TABLE_SEPARATOR_RE = re.compile(r"^\|?[\s:-]+\|[\s|:-]*$")
_HORIZONTAL_RULE_RE = re.compile(r"^[-*_]{3,}$")
_ATX_HEADING_RE = re.compile(r"^#{1,6}\s+")
_LEADING_BULLET_RE = re.compile(r"^[-*•]\s+")
_LEADING_SECTION_NUM_RE = re.compile(r"^(?:\d+|[ivx]+)\.\s+", flags=re.IGNORECASE)
_WRAPPED_BOLD_RE = re.compile(r"^(\*\*|__)(.+?)\1(?:\s*:)?$")
_CLAUSE_SPLIT_RE = re.compile(
    r"(?:;|(?<!\d),\s*(?!\d)|\s+(?:và|hoặc|cùng|đồng thời|kết hợp|đối chiếu với)\s+)",
    flags=re.IGNORECASE,
)
_TITLE_NOISE_TAIL_RE = re.compile(
    r"\s+(?:quy dinh|co hieu luc|ap dung|duoc|neu|cho biet|xac dinh|ban hanh|va\b|thi\b|la\b|co\b).*$"
)


@lru_cache(maxsize=1)
def _get_catalog_titles_map() -> dict[str, str]:
    """Ánh xạ so_hieu/doc_code/alias sang tên văn bản và tên file nguồn đã chuẩn hóa."""
    mapping: dict[str, str] = {}
    try:
        from agent.corpus import load_legal_catalog_entries

        catalog = load_legal_catalog_entries()
    except Exception:
        return mapping

    for item in catalog:
        parts = [
            str(item.get("document_name") or ""),
            str(item.get("ten_van_ban") or ""),
            re.sub(r"[_.-]+", " ", str(item.get("source_file") or "")),
        ]
        combined = " ".join(p for p in parts if p).strip()
        if not combined:
            continue
        keys = [
            str(item.get("so_hieu") or ""),
            str(item.get("document_number") or ""),
            str(item.get("doc_code") or ""),
            *(str(a) for a in (item.get("aliases") or [])),
        ]
        for key in keys:
            key_norm = normalize_vi(key)
            if not key_norm:
                continue
            existing = mapping.get(key_norm, "")
            mapping[key_norm] = f"{existing} {combined}".strip() if existing else combined
    return mapping


def _is_generic_metadata(chunk: LegalDocumentChunk) -> bool:
    return not chunk.document_number and normalize_vi(chunk.document_name) in (
        "van ban phap luat",
        "van ban phap luat chua ro ten",
        "",
    )


def _chunk_doc_metadata_norm(chunk: LegalDocumentChunk) -> str:
    meta = chunk.metadata or {}
    catalog_map = _get_catalog_titles_map()
    catalog_extra: list[str] = []
    for key in (chunk.document_number, chunk.doc_code):
        if key:
            found = catalog_map.get(normalize_vi(key))
            if found:
                catalog_extra.append(found)
    return normalize_vi(
        " ".join(
            filter(
                None,
                [
                    chunk.doc_code,
                    chunk.document_name,
                    chunk.document_number,
                    chunk.trich_dan,
                    str(meta.get("van_ban") or ""),
                    str(meta.get("ten_van_ban") or ""),
                    *catalog_extra,
                ],
            )
        )
    )


def _chunk_searchable_norm(chunk: LegalDocumentChunk) -> str:
    meta = chunk.metadata or {}
    return normalize_vi(
        " ".join(
            filter(
                None,
                [
                    chunk.doc_code,
                    chunk.document_name,
                    chunk.document_number,
                    chunk.trich_dan,
                    str(meta.get("ten_van_ban") or ""),
                    chunk.article,
                    chunk.clause,
                    chunk.point,
                    chunk.topic,
                    chunk.content,
                ],
            )
        )
    )


_CONCRETE_DOMAINS = frozenset({"dan_su", "giao_thong", "giao_duc", "lao_dong"})


def _resolve_chunk_domain_for_citation(chunk: LegalDocumentChunk) -> str:
    """Xác định lĩnh vực thực tế của chunk từ metadata hoặc danh mục 65 văn bản."""
    if chunk.domain in _CONCRETE_DOMAINS:
        return chunk.domain
    try:
        from agent.corpus import load_legal_catalog

        catalog = load_legal_catalog()
    except Exception:
        return chunk.domain or "tong_hop"
    for key in (chunk.document_number, chunk.doc_code):
        if not key:
            continue
        entry = catalog.get(key)
        if entry and entry.get("domain") in _CONCRETE_DOMAINS:
            return str(entry["domain"])
    return chunk.domain or "tong_hop"


def _article_match_strength(article_ref: str, chunk: LegalDocumentChunk) -> int:
    """2 = khớp metadata (article/trich_dan), 1 = chỉ nhắc trong nội dung, 0 = không khớp."""
    art_norm = normalize_vi(article_ref)
    pattern = re.escape(art_norm) + r"(?![0-9a-z])"

    chunk_art = normalize_vi(chunk.article or "")
    chunk_trich = normalize_vi(chunk.trich_dan or "")
    chunk_art_refs = {normalize_vi(a) for a in extract_article_refs(chunk.article or "")}
    if (
        art_norm in chunk_art_refs
        or bool(re.search(pattern, chunk_art))
        or bool(re.search(pattern, chunk_trich))
    ):
        return 2

    chunk_content = normalize_vi(chunk.content)
    if re.search(pattern, chunk_content):
        return 1
    return 0


def _clause_is_covered(article: str, number: int, chunk: LegalDocumentChunk) -> bool:
    # A cross-reference in the body is not proof of the referenced clause.
    if _article_match_strength(article, chunk) != 2 or not chunk.content.strip():
        return False
    declared = clause_numbers(chunk.clause or "")
    if not declared:
        declared = {n for a, n in article_clause_pairs(chunk.trich_dan or "")
                    if normalize_vi(a) == normalize_vi(article)}
    numbered = {int(n) for n in re.findall(r"(?:^|\s)(\d+)\.\s+(?=[A-ZĐÀ-Ỹ])", chunk.content)}
    numbered.update(int(n) for n in re.findall(
        r"(?m)^[ \t]*(\d+)\.[ \t]+(?=\S)", chunk.content
    ))
    if len(declared) == 1:
        return number in declared
    # A range label must not be mistaken for the presence of every clause body.
    return number in numbered and (not declared or number in declared)


def _article_matches_chunk(article_ref: str, chunk: LegalDocumentChunk) -> bool:
    return _article_match_strength(article_ref, chunk) > 0


def _article_matches_chunk_strict(
    article_ref: str,
    chunk: LegalDocumentChunk,
    all_chunks: Sequence[LegalDocumentChunk],
) -> bool:
    """Không gán nhầm Điều nhắc chéo trong nội dung khi có nguồn khác khớp chính xác metadata."""
    strength = _article_match_strength(article_ref, chunk)
    if strength == 2:
        return True
    if strength == 0:
        return False
    if chunk.article and len(all_chunks) > 1:
        has_other_exact = any(
            other is not chunk and _article_match_strength(article_ref, other) == 2
            for other in all_chunks
        )
        if has_other_exact:
            return False
    return True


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


def _clean_doc_title_for_match(title: str) -> str:
    cleaned = strip_markdown(title)
    # Tách khỏi số hiệu, dấu phẩy/chấm phẩy hoặc đuôi mô tả mệnh đề không phải tên văn bản
    norm = normalize_vi(cleaned)
    norm = re.split(r"[,;]", norm, maxsplit=1)[0]
    norm = re.sub(r"\b\d+/\d{4}/[a-z0-9-]+\b", " ", norm)
    norm = _TITLE_NOISE_TAIL_RE.sub("", norm)
    return re.sub(r"\s+", " ", norm).strip()


def _single_doc_title_matches_chunk(title: str, chunk: LegalDocumentChunk) -> bool:
    title_norm = _clean_doc_title_for_match(title) or normalize_vi(strip_markdown(title))
    if not title_norm:
        return True
    haystack = _chunk_searchable_norm(chunk) if _is_generic_metadata(chunk) else _chunk_doc_metadata_norm(chunk)
    if title_norm in haystack:
        return True
    title_tokens = [t for t in tokenize_vi(title_norm) if len(t) > 1]
    if len(title_tokens) >= 2:
        matched_count = sum(1 for t in title_tokens if re.search(r"\b" + re.escape(t) + r"\b", haystack))
        if matched_count >= max(2, len(title_tokens) - (1 if len(title_tokens) >= 4 else 0)):
            return True
    return False


def _single_doc_number_matches_chunk(doc_number: str, chunk: LegalDocumentChunk) -> bool:
    num_norm = normalize_vi(doc_number)
    chunk_num = normalize_vi(chunk.document_number or "")
    if num_norm == chunk_num:
        return True
    haystack = _chunk_searchable_norm(chunk) if _is_generic_metadata(chunk) else _chunk_doc_metadata_norm(chunk)
    return num_norm in haystack


def _doc_matches_chunk(
    doc_codes: list[str],
    doc_numbers: list[str],
    doc_titles: list[str],
    chunk: LegalDocumentChunk,
) -> bool:
    if doc_codes and chunk.doc_code not in doc_codes:
        return False
    if doc_numbers:
        if not any(_single_doc_number_matches_chunk(num, chunk) for num in doc_numbers):
            return False
    if doc_titles and not doc_codes and not doc_numbers:
        for title in doc_titles:
            if not _single_doc_title_matches_chunk(title, chunk):
                return False
    return True


def _is_table_separator(raw_line: str) -> bool:
    s = raw_line.strip()
    return bool(s and "|" in s and _TABLE_SEPARATOR_RE.match(s))


def _is_heading_or_reset_line(raw_line: str) -> bool:
    s = raw_line.strip()
    if not s:
        return False
    if _HORIZONTAL_RULE_RE.match(s) or _ATX_HEADING_RE.match(s):
        return True
    without_bullet = _LEADING_BULLET_RE.sub("", s).strip()
    without_sec_num = _LEADING_SECTION_NUM_RE.sub("", without_bullet).strip()
    plain = strip_markdown(without_sec_num)
    if (
        _WRAPPED_BOLD_RE.match(without_sec_num)
        and not re.search(r"[.!?]$", plain)
        and not extract_citations_strings(plain)
        and not _NUMERIC_UNIT_WITH_YEAR_RE.search(normalize_vi(plain))
    ):
        return True
    return False


def _is_non_claim_line(raw_line: str) -> bool:
    """Nhận diện tiêu đề Markdown, đường kẻ ngang, câu dẫn kết thúc ':' không phải claim."""
    s = raw_line.strip()
    if not s:
        return True
    if _HORIZONTAL_RULE_RE.match(s) or _is_table_separator(s) or _ATX_HEADING_RE.match(s):
        return True
    without_bullet = _LEADING_BULLET_RE.sub("", s).strip()
    without_sec_num = _LEADING_SECTION_NUM_RE.sub("", without_bullet).strip()
    plain = strip_markdown(without_sec_num)
    if not plain:
        return True
    if (
        _WRAPPED_BOLD_RE.match(without_sec_num)
        and not re.search(r"[.!?]$", plain)
        and not extract_citations_strings(plain)
        and not _NUMERIC_UNIT_WITH_YEAR_RE.search(normalize_vi(plain))
    ):
        return True
    if plain.endswith(":"):
        return True
    return False


def _is_intro_or_disclaimer_sentence(sentence: str) -> bool:
    """Loại bỏ câu mở đầu, chuyển tiếp hoặc lưu ý tham khảo thuần túy (không chứa khẳng định pháp lý)."""
    plain = strip_markdown(sentence).strip()
    if not plain:
        return True
    if extract_citations_strings(sentence):
        return False
    norm = normalize_vi(plain)
    # Câu thừa nhận trung thực thiếu dữ liệu cho một ý phụ (không bịa đặt số tiền/điều luật)
    if (
        "[khong du thong tin trong tai lieu" in norm
        or "khong du thong tin trong tai lieu de tra loi" in norm
        or "khong duoc neu cu the trong cac tai lieu" in norm
        or "khong duoc neu trong cac tai lieu da cung cap" in norm
    ) and not money_amounts(plain):
        return True
    norm_no_years = re.sub(r"\b20\d{2}\b", " ", norm)
    if _NUMERIC_UNIT_RE.search(norm_no_years):
        return False
    if any(marker in norm for marker in _LEGAL_ASSERTION_MARKERS):
        return False
    return any(phrase in norm for phrase in _FRAMING_PHRASES)


def _extract_local_source_bindings(sentence: str) -> list[tuple[int, str]]:
    """Tìm các cặp (source_index, clause_span) trong câu tổng hợp có nhiều thẻ [Nguồn k]."""
    matches = list(_SOURCE_TAG_GROUP_RE.finditer(sentence))
    if len(matches) < 2:
        return []

    bindings: list[tuple[int, str]] = []
    prev_end = 0
    for i, m in enumerate(matches):
        nums = [int(n) for n in re.findall(r"\d+", m.group(0))]
        between = sentence[prev_end : m.start()]
        next_is_adjacent = (
            i + 1 < len(matches) and sentence[m.end() : matches[i + 1].start()].strip() == ""
        )
        prev_end = m.end()

        # Bỏ qua thẻ gộp [Nguồn 1, 3] hoặc cụm liền kề [Nguồn 1] [Nguồn 3]
        if len(nums) != 1 or not between.strip() or next_is_adjacent:
            continue

        parts = _CLAUSE_SPLIT_RE.split(between.strip())
        local_span = (parts[-1] if parts else between).strip(" ,;:-")
        if not local_span:
            continue
        has_ref = bool(
            extract_article_refs(local_span)
            or extract_doc_codes(local_span)
            or extract_doc_numbers(local_span)
            or extract_doc_title_mentions(local_span)
        )
        if has_ref:
            bindings.append((nums[0], local_span))
    return bindings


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
        partial_answer: bool = False,
        *,
        as_of_date: str | None = None,
        current_question: str | None = None,
    ) -> ValidationResult:
        """Đối chiếu câu trả lời với danh sách tài liệu nguồn và trả về ValidationResult."""
        chunks = _coerce_chunks(documents)
        as_of_date = normalize_as_of_date(as_of_date)
        gen_text = sanitize_invisible_unicode(generation or "").strip()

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
        if question and is_outside_supported_scope(question):
            return ValidationResult(is_valid=False, status="NOT_VALIDATED",
                                    reason="Câu hỏi ngoài phạm vi dữ liệu pháp luật được hỗ trợ; không xác minh trích dẫn.")

        # Reject, do not remove or renumber sources once a draft has source tags.
        if as_of_date and (not chunks or any(not eligible_at(ch, as_of_date) for ch in chunks)):
            return ValidationResult(is_valid=False, status="NOT_VALIDATED",
                reason="Chưa xác minh được thời điểm hiệu lực của nguồn tại " + as_of_date,
                missing_aspects=["Cần chứng cứ hiệu lực và phiên bản tương ứng."])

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

        # An outright refusal cannot be made VALID by citing unrelated provisions.
        # A later caveat in a substantive answer remains subject to normal checks.
        if leading_refusal(gen_text):
            return ValidationResult(is_valid=False, status="NOT_VALIDATED",
                reason="Hệ thống từ chối trả lời; trích dẫn kèm theo không chứng minh đã trả lời câu hỏi.",
                missing_aspects=["Cần câu trả lời trực tiếp có chứng cứ phù hợp."],
                suggested_queries=[question] if question else [],
                citation_accuracy=0.0, citation_completeness=0.0)

        # Nếu là câu trả lời từ chối trung thực ("Không đủ thông tin...") khi tài liệu không khớp
        if (is_refusal and not extract_article_refs(gen_text) and not extract_source_indices(gen_text)
                and not extract_doc_numbers(gen_text) and not extract_doc_codes(gen_text) and not money_amounts(gen_text)):
            return ValidationResult(
                is_valid=False,
                status="NOT_VALIDATED",
                reason="Hệ thống thừa nhận không đủ thông tin; chưa xác minh được trích dẫn.",
                unsupported_claims=[],
                citation_accuracy=0.0,
                citation_completeness=0.0,
            )

        # 1. Kiểm tra trích dẫn toàn cục ([Nguồn X], Điều luật, Mã văn bản, Số hiệu, Tên văn bản)
        invalid_citations: list[str] = []
        missing_aspects: list[str] = []
        suggested_queries: list[str] = []

        src_indices = extract_source_indices(gen_text)
        for idx in src_indices:
            if idx < 1 or idx > len(chunks):
                invalid_citations.append(f"[Nguồn {idx}] (vượt quá {len(chunks)} nguồn truy xuất)")

        # Chặn mọi thẻ [chunk_id] bịa đặt không nằm trong danh sách đoạn đã truy xuất
        retrieved_chunk_ids = {str(ch.chunk_id or "").strip().lower() for ch in chunks if ch.chunk_id}
        for cid_tag in extract_chunk_id_tags(gen_text):
            if cid_tag.lower() not in retrieved_chunk_ids:
                invalid_citations.append(f"[chunk_id: {cid_tag}] (không nằm trong các đoạn đã truy xuất)")

        all_articles = extract_article_refs(gen_text)
        for art in all_articles:
            if not any(_article_matches_chunk(art, ch) for ch in chunks):
                invalid_citations.append(f"{art} (không có trong tài liệu đã truy xuất)")
                if question:
                    suggested_queries.append(f"{question} {art}")

        all_doc_codes = extract_doc_codes(gen_text)
        retrieved_codes = {ch.doc_code for ch in chunks if ch.doc_code}
        retrieved_meta = [_chunk_doc_metadata_norm(ch) for ch in chunks]
        retrieved_searchable = [_chunk_searchable_norm(ch) for ch in chunks]
        for code in all_doc_codes:
            code_norm = f"[{code.lower()}]"
            if code not in retrieved_codes and not any(
                code_norm in text
                for ch, text in zip(chunks, retrieved_searchable)
                if _is_generic_metadata(ch)
            ):
                invalid_citations.append(f"[{code}] (không nằm trong các nguồn đã truy xuất)")

        all_doc_numbers = extract_doc_numbers(gen_text)
        for num in all_doc_numbers:
            num_norm = normalize_vi(num)
            if not any(num_norm in text for text in retrieved_searchable):
                invalid_citations.append(f"Số hiệu {num} (không có trong nguồn đã truy xuất)")

        # 2. Đối chiếu từng câu khẳng định pháp lý (claim-by-claim), bỏ qua tiêu đề Markdown/câu dẫn
        raw_lines = gen_text.splitlines()
        sentence_items: list[tuple[str, str]] = []
        active_lead_refs = ""
        bullet_blocks: list[tuple[str, str]] = []  # (block_text, lead_refs)

        for idx_line, raw_line in enumerate(raw_lines):
            stripped = raw_line.strip()
            if not stripped:
                continue

            if _is_heading_or_reset_line(stripped):
                plain_heading = strip_markdown(stripped)
                active_lead_refs = (plain_heading if extract_source_indices(plain_heading)
                                    and extract_article_refs(plain_heading) else "")
                continue

            # Bỏ qua dòng tiêu đề bảng Markdown đứng ngay trước dòng phân cách |---|
            if "|" in stripped:
                next_nonempty = next(
                    (ln.strip() for ln in raw_lines[idx_line + 1 :] if ln.strip()),
                    "",
                )
                if _is_table_separator(next_nonempty):
                    continue
            if _is_table_separator(stripped):
                continue

            if _is_non_claim_line(stripped):
                lead_cits = extract_citations_strings(stripped)
                if lead_cits and any(
                    r.startswith("[Nguồn") or r.startswith("Điều") or "/" in r for r in lead_cits
                ):
                    active_lead_refs = strip_markdown(stripped)
                continue

            is_new_bullet = bool(_LEADING_BULLET_RE.match(stripped) or _LEADING_SECTION_NUM_RE.match(stripped))
            is_table_row = stripped.startswith("|") and stripped.endswith("|")
            is_lettered_sub = bool(re.match(r"^[a-zđ]\)\s+", stripped, flags=re.IGNORECASE))

            if (
                is_lettered_sub
                and bullet_blocks
                and not is_new_bullet
                and not extract_source_indices(stripped)
            ):
                prev_text, prev_lead = bullet_blocks[-1]
                bullet_blocks[-1] = (f"{prev_text} {stripped}", prev_lead)
            else:
                lead_for_block = active_lead_refs if (is_new_bullet or is_table_row) else ""
                bullet_blocks.append((stripped, lead_for_block))

        for block_text, block_lead_refs in bullet_blocks:
            clean_block = _LEADING_BULLET_RE.sub("", block_text).strip()
            if clean_block.startswith("|") and clean_block.endswith("|"):
                clean_block = " ".join(
                    cell.strip() for cell in clean_block.strip("|").split("|") if cell.strip()
                )
            clean_block = re.sub(r"^\d+\.\s+", "", clean_block).strip()
            if not clean_block:
                continue

            parts = split_legal_sentences(clean_block) or [clean_block]
            # Chỉ kế thừa thẻ nguồn/tiêu đề trích dẫn (trước dấu ':') trong cùng gạch đầu dòng,
            # tránh kéo các Điều luật nhắc chéo trong nội dung trích nguyên văn sang câu sau.
            header_slice = parts[0].split(":", 1)[0] if ":" in parts[0] else ""
            header_cits = extract_citations_strings(header_slice) if header_slice else []
            block_cits = extract_citations_strings(clean_block)
            sibling_refs = ""
            if header_cits and any(
                r.startswith("[Nguồn") or r.startswith("Điều") or "/" in r for r in header_cits
            ):
                sibling_refs = strip_markdown(header_slice)
            else:
                tag_only_cits = [
                    r for r in block_cits if r.startswith("[Nguồn") or re.match(r"^\[[A-Z]{2}\d{2}\]$", r)
                ]
                if tag_only_cits:
                    sibling_refs = " ".join(tag_only_cits)
                elif block_cits and any(
                    r.startswith("Điều") or "/" in r for r in block_cits
                ):
                    sibling_refs = " ".join(block_cits)
            fallback_refs = sibling_refs or block_lead_refs

            for part in parts:
                if _is_intro_or_disclaimer_sentence(part):
                    continue
                part_cits = extract_citations_strings(part)
                inherited = fallback_refs if not part_cits else ""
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
        amendment_missing = self._check_missing_amendments(gen_text, question, chunks,
            **({"as_of_date": as_of_date} if as_of_date else {}))
        for miss in amendment_missing:
            missing_aspects.append(miss["reason"])
            suggested_queries.append(miss["query"])

        # Check that the question's requested result was actually supplied.
        missing_required_answer = False
        effective_q = (current_question or question or "").strip()
        effective_q_l = effective_q.lower()
        gen_l = gen_text.lower()
        if effective_q and requests_fine_amount(effective_q):
            if not set().union(*(money_amounts(c) for c in supported_claims)):
                missing_required_answer = True
                missing_aspects.append("Câu hỏi yêu cầu mức tiền phạt nhưng chưa có mức tiền được evidence hỗ trợ.")
                suggested_queries.append(question + " mức tiền phạt cụ thể")

        # 3a) Chặn nhầm "xe máy" (Điều 7 NĐ 168/2024) với "xe máy chuyên dùng" (Điều 8 NĐ 168/2024)
        asks_motorbike_only = (
            any(k in effective_q_l for k in ("xe máy", "xe gắn máy", "mô tô", "kẹp 3", "kep 3"))
            and "chuyên dùng" not in effective_q_l
        )
        if asks_motorbike_only and any("168/2024" in (ch.document_number or "") for ch in chunks):
            cites_dieu_8 = bool(re.search(r"\bđiều\s+8\b", gen_l))
            cites_dieu_7 = bool(re.search(r"\bđiều\s+7\b", gen_l))
            if cites_dieu_8 and (not cites_dieu_7 or "xe máy chuyên dùng" not in gen_l):
                invalid_citations.append(
                    "Nhầm Điều 8 (xe máy chuyên dùng) cho câu hỏi về xe máy (xe mô tô, xe gắn máy thuộc Điều 7 NĐ 168/2024/NĐ-CP)."
                )
                missing_aspects.append(
                    "Cần đối chiếu đúng Điều 7 Nghị định 168/2024/NĐ-CP dành cho xe mô tô, xe gắn máy (không lấy Điều 8 xe máy chuyên dùng)."
                )
                suggested_queries.append("Nghị định 168/2024/NĐ-CP Điều 7 xe mô tô xe gắn máy")

        # 3b) Chặn nhầm "chở theo 02 người" (tổng 3 người trên xe = Điểm g Khoản 2 Điều 7) với "từ 03 người trở lên"
        asks_carry_two = bool(
            re.search(r"(?:chở\s+theo\s+0?2\s+người|tổng\s+0?3\s+người|kẹp\s+3|kep\s+3)", effective_q_l)
        )
        if asks_carry_two and not re.search(r"chở\s+theo\s+(?:từ\s+)?0?3\s+người", effective_q_l):
            cites_three_plus = bool(re.search(r"(?:từ\s+0?3\s+người|điểm\s+b\s+khoản\s+3)", gen_l))
            has_400k = "400.000" in gen_l or "400 nghìn" in gen_l
            if cites_three_plus and not has_400k:
                invalid_citations.append(
                    "Nhầm mức phạt 'chở theo từ 03 người trở lên' (600.000-800.000 đồng) thay vì 'chở theo 02 người' (400.000-600.000 đồng, Điểm g Khoản 2 Điều 7)."
                )
                missing_aspects.append(
                    "Cần trích đúng Điểm g Khoản 2 Điều 7 NĐ 168/2024/NĐ-CP cho hành vi chở theo 02 người trên xe."
                )
                suggested_queries.append("Nghị định 168/2024/NĐ-CP Điều 7 Khoản 2 Điểm g chở theo 02 người trên xe")

        # 3c) Chặn tự bịa ngoại lệ ("trừ khi...", "mà không có...") không có trong đoạn nguồn
        chunk_by_id = {ch.chunk_id: ch for ch in chunks}
        for cv in claim_verifications:
            if not cv.supported:
                continue
            exc_match = re.search(r"\b(?:trừ\s+khi|mà\s+không\s+có)\s+([^.,;:\n]{6,80})", cv.claim, flags=re.IGNORECASE)
            if not exc_match:
                continue
            exc_tokens = [t for t in tokenize_vi(exc_match.group(1)) if len(t) >= 2]
            if len(exc_tokens) < 2:
                continue
            matched_texts = " ".join(
                _chunk_searchable_norm(chunk_by_id[cid])
                for cid in (cv.matched_chunk_ids or ([cv.matched_chunk_id] if cv.matched_chunk_id else []))
                if cid in chunk_by_id
            )
            if matched_texts:
                matched_tok_set = set(tokenize_vi(matched_texts))
                hit_ratio = sum(1 for t in exc_tokens if t in matched_tok_set) / len(exc_tokens)
                if hit_ratio < 0.5:
                    reason_exc = f"Tự thêm ngoại lệ '{exc_match.group(0).strip()}' không có trong văn bản nguồn."
                    unsupported_claims.append(cv.claim)
                    missing_aspects.append(reason_exc)

        # Coverage gates only reject incomplete current-law standalone answers.
        # They never grant VALID; normal semantic verification remains required.
        if not as_of_date and not current_question:
            education_gaps = education_missing(education_kind(question), claim_verifications, chunks)
            if education_gaps:
                missing_required_answer = True
                missing_aspects.extend(education_gaps)
                if question:
                    suggested_queries.append(question)

        # A missing/malformed semantic verdict is not a positive verdict.
        semantic_unavailable = False
        semantic_rejected = False
        rule_failed = bool(invalid_citations or unsupported_claims or amendment_missing
                           or missing_required_answer or not (src_indices or all_articles
                           or all_doc_codes or all_doc_numbers))
        if strict_llm and not rule_failed and not isinstance(self.llm, DeterministicLegalLLM):
            temporal_kwargs = {"as_of_date": as_of_date} if as_of_date else {}
            if current_question:
                temporal_kwargs["current_question"] = current_question
            llm_verdict = (self._run_llm_validation(gen_text, chunks, question=question, partial_answer=True, **temporal_kwargs)
                           if partial_answer else self._run_llm_validation(gen_text, chunks, question=question, **temporal_kwargs))
            # Require the same complete verdict schema for full and partial answers.
            # An isolated {"is_valid": true} is not a completed semantic review.
            if (not isinstance(llm_verdict, dict) or not isinstance(llm_verdict.get("is_valid"), bool)
                    or not isinstance(llm_verdict.get("reason"), str)
                    or not isinstance(llm_verdict.get("unsupported_claims"), list)
                    or any(not isinstance(c, str) for c in llm_verdict["unsupported_claims"])):
                semantic_unavailable = True
                missing_aspects.append("LLM Validator: không nhận được kết quả xác minh hợp lệ.")
            elif not llm_verdict["is_valid"] or llm_verdict.get("unsupported_claims"):
                semantic_rejected = True
                for bad_claim in llm_verdict.get("unsupported_claims") or []:
                    if bad_claim and bad_claim not in unsupported_claims:
                        unsupported_claims.append(str(bad_claim))
                llm_reason = str(llm_verdict.get("reason") or "Khẳng định chưa được nguồn hỗ trợ.").strip()
                missing_aspects.append(f"LLM Validator: {llm_reason}")

        # 5. Tổng hợp kết quả và trạng thái CitationStatus
        total_claims = max(len(claim_verifications), 1)
        completeness = round(len(supported_claims) / total_claims, 4)

        total_cited_items = max(len(src_indices) + len(all_articles) + len(all_doc_codes), 1)
        valid_cited_items = max(total_cited_items - len(invalid_citations), 0)
        accuracy = round(valid_cited_items / total_cited_items, 4)

        has_citations = bool(src_indices or all_articles or all_doc_codes or all_doc_numbers)
        has_errors = bool(invalid_citations or unsupported_claims or amendment_missing or not has_citations
                          or missing_required_answer or semantic_rejected or semantic_unavailable)

        if not has_errors:
            status: CitationStatus = "VALID"
            is_valid = True
            reason = (
                f"Hợp lệ: toàn bộ {len(supported_claims)}/{len(claim_verifications)} "
                f"khẳng định pháp lý được nguồn trích dẫn hỗ trợ chính xác."
            )
        elif semantic_unavailable and not (
            invalid_citations or unsupported_claims or amendment_missing or missing_required_answer or not has_citations
        ):
            status = "NOT_VALIDATED"
            is_valid = False
            reason = "Chưa hoàn thành kiểm chứng ngữ nghĩa."
        elif (supported_claims and not invalid_citations and len(unsupported_claims) < len(claim_verifications)
              and not semantic_rejected and not semantic_unavailable and not missing_required_answer):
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
        """Đối chiếu một câu khẳng định với các đoạn tài liệu đã truy xuất (đơn hoặc đa văn bản)."""
        sentence = strip_markdown(sentence)
        inherited_refs = strip_markdown(inherited_refs)
        ref_source = f"{sentence} {inherited_refs}".strip() if inherited_refs else sentence
        # Explicit attribution before colon, then quoted cross-references in body.
        # Never drop a second source tag, document number or unverified reference.
        if ":" in sentence:
            head, body = sentence.split(":", 1)
            head_indices = extract_source_indices(head)
            if (len(head_indices) == 1 and 1 <= head_indices[0] <= len(chunks)
                    and extract_article_refs(head) and not extract_source_indices(body)
                    and not extract_doc_numbers(body) and not extract_doc_codes(body)):
                bound = chunks[head_indices[0] - 1]
                body_pairs = article_clause_pairs(body)
                body_articles = extract_article_refs(body)
                content_norm = normalize_vi(bound.content)
                # All referenced article/clause phrases must occur in the source body.
                # Require a cross-reference introducer, not just a bare article number.
                cross_pattern = r"(?:quy dinh tai|theo|neu tai)\s+(?:khoan\s+\d+\s+)?dieu\s+\d+[a-z]?\b"
                body_norm = normalize_vi(body)
                cross_refs = re.findall(cross_pattern, body_norm)
                if (body_articles and cross_refs and body_norm.rstrip(". ") in content_norm
                        and all(ref in content_norm for ref in cross_refs)
                        and all(any(normalize_vi(a) in ref for ref in cross_refs) for a in body_articles)
                        and all(any(f"khoan {n} {normalize_vi(a)}" in ref for ref in cross_refs)
                                for a, n in body_pairs)):
                    ref_source = f"{head} {inherited_refs}".strip()
        cited_refs = extract_citations_strings(ref_source)
        src_indices = extract_source_indices(ref_source)
        art_refs = extract_article_refs(ref_source)
        doc_codes = extract_doc_codes(ref_source)
        doc_numbers = extract_doc_numbers(ref_source)
        doc_titles = extract_doc_title_mentions(sentence)

        # Câu tổng hợp liên văn bản ở cuối (kiểm tra tất cả doc_codes, doc_numbers, src_indices)
        norm_sentence = normalize_vi(strip_markdown(sentence))
        if norm_sentence.startswith("tong hop lien van ban:") and (
            doc_codes or doc_numbers or src_indices or doc_titles
        ):
            matched_ids: list[str] = []
            codes_ok = all(any(ch.doc_code == c for ch in chunks) for c in doc_codes)
            nums_ok = all(
                any(_single_doc_number_matches_chunk(n, ch) for ch in chunks) for n in doc_numbers
            )
            indices_ok = all(1 <= idx <= len(chunks) for idx in src_indices)
            if codes_ok and nums_ok and indices_ok:
                for ch in chunks:
                    if (
                        (ch.doc_code and ch.doc_code in doc_codes)
                        or any(_single_doc_number_matches_chunk(n, ch) for n in doc_numbers)
                    ):
                        if ch.chunk_id not in matched_ids:
                            matched_ids.append(ch.chunk_id)
                for idx in src_indices:
                    cid = chunks[idx - 1].chunk_id
                    if cid not in matched_ids:
                        matched_ids.append(cid)
                if not matched_ids and doc_titles:
                    for ch in chunks:
                        if any(_single_doc_title_matches_chunk(t, ch) for t in doc_titles):
                            matched_ids.append(ch.chunk_id)
                return ClaimVerification(
                    claim=sentence,
                    cited_refs=cited_refs,
                    supported=True,
                    matched_chunk_id=matched_ids[0] if matched_ids else chunks[0].chunk_id,
                    matched_chunk_ids=matched_ids,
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

        # Kiểm tra cặp cục bộ (vd: "Điều 169 Bộ luật Lao động [Nguồn 1]") để chặn gán chéo nguồn
        local_bindings = _extract_local_source_bindings(sentence)
        for src_idx, span in local_bindings:
            if src_idx < 1 or src_idx > len(chunks):
                return ClaimVerification(
                    claim=sentence,
                    cited_refs=cited_refs,
                    supported=False,
                    issue_type="OUT_OF_RANGE_SOURCE",
                    reason=f"Chỉ số [Nguồn {src_idx}] không tồn tại trong {len(chunks)} nguồn truy xuất.",
                )
            bound_chunk = chunks[src_idx - 1]
            span_arts = extract_article_refs(span)
            span_codes = extract_doc_codes(span)
            span_nums = extract_doc_numbers(span)
            span_titles = extract_doc_title_mentions(span)

            arts_ok = all(
                _article_matches_chunk_strict(art, bound_chunk, chunks) for art in span_arts
            ) if span_arts else True
            doc_ok = _doc_matches_chunk(span_codes, span_nums, span_titles, bound_chunk)
            phan_ok = _phan_matches_claim(span, bound_chunk)
            clauses_ok = all(_clause_is_covered(a, n, bound_chunk) for a, n in article_clause_pairs(span))
            if not (arts_ok and doc_ok and phan_ok and clauses_ok):
                return ClaimVerification(
                    claim=sentence,
                    cited_refs=cited_refs,
                    supported=False,
                    matched_chunk_id=bound_chunk.chunk_id,
                    matched_chunk_ids=[bound_chunk.chunk_id],
                    issue_type="WRONG_ARTICLE_OR_LAW",
                    reason=(
                        f"Nguồn [Nguồn {src_idx}] ({bound_chunk.document_name} {bound_chunk.article or ''}) "
                        f"không khớp với tham chiếu '{span[:60]}'."
                    ),
                )

        # Xác định luồng kiểm tra đơn nguồn hay tổng hợp đa nguồn
        is_multi_source = len(src_indices) >= 2 or (
            not src_indices
            and (
                len(art_refs) >= 2
                or len(doc_codes) >= 2
                or len(doc_numbers) >= 2
                or len(doc_titles) >= 2
            )
        )

        matched_chunks: list[LegalDocumentChunk] = []
        if is_multi_source:
            # Mọi Điều luật, mã, số hiệu và tên văn bản trích dẫn phải được ít nhất 1 nguồn ứng viên hỗ trợ
            uncovered_arts = [
                art
                for art in art_refs
                if not any(_article_matches_chunk_strict(art, ch, chunks) for ch in candidate_chunks)
            ]
            uncovered_codes = [
                code for code in doc_codes if not any(ch.doc_code == code for ch in candidate_chunks)
            ]
            uncovered_nums = [
                num
                for num in doc_numbers
                if not any(_single_doc_number_matches_chunk(num, ch) for ch in candidate_chunks)
            ]
            uncovered_titles = [
                title
                for title in doc_titles
                if not any(_single_doc_title_matches_chunk(title, ch) for ch in candidate_chunks)
            ]

            if uncovered_arts or uncovered_codes or uncovered_nums or uncovered_titles:
                any_exists_elsewhere = (
                    any(_article_matches_chunk(art, ch) for art in uncovered_arts for ch in chunks)
                    or any(ch.doc_code in uncovered_codes for ch in chunks)
                    or any(
                        _single_doc_number_matches_chunk(num, ch) for num in uncovered_nums for ch in chunks
                    )
                    or any(
                        _single_doc_title_matches_chunk(t, ch) for t in uncovered_titles for ch in chunks
                    )
                )
                missing_desc = ", ".join(
                    uncovered_arts + uncovered_codes + uncovered_nums + uncovered_titles
                )
                if any_exists_elsewhere:
                    return ClaimVerification(
                        claim=sentence,
                        cited_refs=cited_refs,
                        supported=False,
                        issue_type="WRONG_ARTICLE_OR_LAW",
                        reason=f"Một số tham chiếu ({missing_desc}) không khớp với các nguồn đã gắn trong câu.",
                    )
                return ClaimVerification(
                    claim=sentence,
                    cited_refs=cited_refs,
                    supported=False,
                    issue_type="FABRICATED_CITATION",
                    reason=f"Trích dẫn ({missing_desc}) không tồn tại trong kết quả truy xuất.",
                )

            has_explicit_named_refs = bool(art_refs or doc_codes or doc_numbers or doc_titles)
            claim_tokens_rank = set(tokenize_vi(sentence))
            scored_matches: list[tuple[tuple[int, int, float], LegalDocumentChunk]] = []
            for ch in candidate_chunks:
                if not _phan_matches_claim(sentence, ch):
                    continue
                exact_art_hits = sum(1 for art in art_refs if _article_match_strength(art, ch) == 2)
                body_art_hits = sum(
                    1 for art in art_refs if _article_matches_chunk_strict(art, ch, chunks)
                )
                doc_meta_hits = (
                    (1 if ch.doc_code and ch.doc_code in doc_codes else 0)
                    + sum(1 for num in doc_numbers if _single_doc_number_matches_chunk(num, ch))
                    + sum(1 for t in doc_titles if _single_doc_title_matches_chunk(t, ch))
                )
                if has_explicit_named_refs and exact_art_hits == 0 and body_art_hits == 0 and doc_meta_hits == 0:
                    continue
                ch_tokens = set(tokenize_vi(_chunk_searchable_norm(ch)))
                overlap_ratio = len(claim_tokens_rank & ch_tokens) / max(len(claim_tokens_rank), 1)
                scored_matches.append(((exact_art_hits, doc_meta_hits + body_art_hits, overlap_ratio), ch))

            scored_matches.sort(key=lambda pair: pair[0], reverse=True)
            matched_chunks = [ch for _, ch in scored_matches]
        else:
            # Nếu câu có cấu trúc "Theo Điều X, Văn bản Y [Nguồn k]: <nội dung trích dẫn nguyên văn>",
            # ưu tiên đối chiếu chặt phần đầu trích dẫn trước dấu ':' để không báo lỗi sai do
            # Điều luật nhắc chéo hợp lệ nằm bên trong nguyên văn của [Nguồn k].
            single_src_header_arts: list[str] | None = None
            single_src_header_codes: list[str] | None = None
            single_src_header_nums: list[str] | None = None
            single_src_header_titles: list[str] | None = None
            if len(src_indices) == 1 and ":" in sentence:
                lead_header, quoted_body = sentence.split(":", 1)
                h_src = extract_source_indices(lead_header)
                h_arts = extract_article_refs(lead_header)
                h_codes = extract_doc_codes(lead_header)
                h_nums = extract_doc_numbers(lead_header)
                h_titles = extract_doc_title_mentions(lead_header)
                if h_src == src_indices and (h_arts or h_codes or h_nums or h_titles):
                    bound_ch = candidate_chunks[0]
                    quoted_body_norm = normalize_vi(quoted_body)
                    body_arts_in_chunk = all(
                        _article_matches_chunk_strict(art, bound_ch, chunks)
                        or (
                            re.search(re.escape(normalize_vi(art)) + r"(?![0-9a-z])", quoted_body_norm)
                            and _article_match_strength(art, bound_ch) >= 1
                        )
                        for art in extract_article_refs(quoted_body)
                    )
                    if body_arts_in_chunk:
                        single_src_header_arts = h_arts
                        single_src_header_codes = h_codes
                        single_src_header_nums = h_nums
                        single_src_header_titles = h_titles
            elif len(src_indices) == 1 and inherited_refs and not extract_source_indices(sentence):
                # Câu tiếp nối trong cùng gạch đầu dòng trích nguyên văn từ 1 nguồn [Nguồn k]:
                # đối chiếu chặt thẻ kế thừa từ header, còn số hiệu/tên văn bản nhắc trong thân câu
                # hợp lệ nếu thực sự xuất hiện trong nội dung của chính [Nguồn k].
                bound_ch = candidate_chunks[0]
                bound_search = _chunk_searchable_norm(bound_ch)
                own_nums = extract_doc_numbers(sentence)
                own_titles = extract_doc_title_mentions(sentence)
                nums_in_body = all(normalize_vi(n) in bound_search for n in own_nums)
                titles_in_body = all(
                    (_clean_doc_title_for_match(t) or normalize_vi(t)) in bound_search
                    for t in own_titles
                )
                if nums_in_body and titles_in_body:
                    single_src_header_arts = extract_article_refs(inherited_refs)
                    single_src_header_codes = extract_doc_codes(inherited_refs)
                    single_src_header_nums = extract_doc_numbers(inherited_refs)
                    single_src_header_titles = extract_doc_title_mentions(inherited_refs)

            check_arts = single_src_header_arts if single_src_header_arts is not None else art_refs
            check_codes = single_src_header_codes if single_src_header_codes is not None else doc_codes
            check_nums = single_src_header_nums if single_src_header_nums is not None else doc_numbers
            check_titles = single_src_header_titles if single_src_header_titles is not None else doc_titles

            for ch in candidate_chunks:
                articles_ok = (
                    all(_article_matches_chunk_strict(art, ch, chunks) for art in check_arts)
                    if check_arts
                    else True
                )
                doc_ok = _doc_matches_chunk(check_codes, check_nums, check_titles, ch)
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
            if any_art_exists or any_doc_exists:
                if any_art_exists and (doc_codes or doc_numbers or doc_titles or src_indices):
                    return ClaimVerification(
                        claim=sentence,
                        cited_refs=cited_refs,
                        supported=False,
                        issue_type="WRONG_ARTICLE_OR_LAW",
                        reason="Điều luật và tên/số hiệu văn bản trong trích dẫn không khớp nhau trong nguồn.",
                    )
                if any_doc_exists and not any_art_exists and art_refs:
                    return ClaimVerification(
                        claim=sentence,
                        cited_refs=cited_refs,
                        supported=False,
                        issue_type="FABRICATED_CITATION",
                        reason="Trích dẫn Điều luật không có trong kết quả truy xuất.",
                    )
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

        # Verify explicit clause/article pairs against the same evidence chunk.
        attribution = ref_source
        if ":" in sentence:
            head = sentence.split(":", 1)[0]
            if extract_source_indices(head) and extract_article_refs(head):
                attribution = f"{head} {inherited_refs}"
        pairs = article_clause_pairs(attribution)
        if pairs:
            def _pair_supported(art_label: str, clause_num: int, ch: LegalDocumentChunk) -> bool:
                if _clause_is_covered(art_label, clause_num, ch):
                    return True
                # Chấp nhận dẫn chiếu nguyên văn nằm trong thân điều luật gốc (vd: "quy định tại khoản 2 Điều 16" trong Điều 36)
                art_num_m = re.search(r"(\d+[a-z]?)", normalize_vi(art_label))
                if art_num_m and ch.content:
                    art_num = art_num_m.group(1)
                    body_norm = normalize_vi(ch.content)
                    if re.search(
                        rf"quy dinh tai\s+(?:diem\s+[a-z]\s+)?khoan\s+{clause_num}\s+dieu\s+{re.escape(art_num)}(?![0-9a-z])",
                        body_norm,
                    ):
                        return True
                return False

            scoped = [ch for ch in matched_chunks if any(_pair_supported(a, n, ch) for a, n in pairs)]
            missing = [(a, n) for a, n in pairs if not any(_pair_supported(a, n, ch) for ch in scoped)]
            if missing:
                return ClaimVerification(
                    claim=sentence, cited_refs=cited_refs, supported=False,
                    matched_chunk_ids=[ch.chunk_id for ch in matched_chunks],
                    issue_type="WRONG_ARTICLE_OR_LAW",
                    reason="Không có evidence đúng Điều/Khoản: " + ", ".join(f"{a} khoản {n}" for a, n in missing),
                )
            paired_articles = {normalize_vi(a) for a, _ in pairs}
            matched_chunks = [ch for ch in matched_chunks if ch in scoped or not any(
                _article_match_strength(a, ch) == 2 for a in paired_articles)]

        if chunks and all((ch.metadata or {}).get("agent_exact_kind") for ch in chunks):
            scope_error = ""
            if len(src_indices) != 1:
                scope_error = "Mỗi khẳng định trong truy xuất chính xác phải gắn một nguồn cụ thể."
            else:
                scope_error = exact_claim_error(attribution, sentence, chunks[src_indices[0] - 1])
            if scope_error:
                return ClaimVerification(claim=sentence, cited_refs=cited_refs, supported=False,
                    matched_chunk_ids=[ch.chunk_id for ch in matched_chunks],
                    issue_type="MISATTRIBUTED_QUOTE", reason=scope_error)

        # Money amounts must occur in the actual source content, not metadata.
        claim_money = money_amounts(sentence)
        if claim_money:
            if is_multi_source:
                money_ok = claim_money <= set().union(*(money_amounts(ch.content) for ch in matched_chunks))
            else:
                matched_chunks = [ch for ch in matched_chunks if claim_money <= money_amounts(ch.content)]
                money_ok = bool(matched_chunks)
            if not money_ok:
                return ClaimVerification(
                    claim=sentence, cited_refs=cited_refs, supported=False,
                    issue_type="MISATTRIBUTED_QUOTE",
                    reason="Mức tiền trong câu trả lời không xuất hiện đầy đủ trong evidence.",
                )

        # Kiểm tra đối chiếu nội dung & con số pháp lý
        claim_tokens = set(tokenize_vi(sentence))
        claim_nums = _extract_numeric_claims(sentence)
        matched_ids = [ch.chunk_id for ch in matched_chunks]

        if is_multi_source and len(matched_chunks) >= 2:
            union_text_norm = " ".join(_chunk_searchable_norm(ch) for ch in matched_chunks)
            union_tokens = set(tokenize_vi(union_text_norm))
            overlap_ratio = len(claim_tokens & union_tokens) / max(len(claim_tokens), 1)

            missing_nums: list[str] = []
            for num in claim_nums:
                num_bare = num.split()[0].replace(",", ".")
                if num not in union_text_norm and num_bare not in union_text_norm.replace(",", "."):
                    missing_nums.append(num)

            if missing_nums and (any("%" in n for n in missing_nums) or overlap_ratio < 0.7):
                return ClaimVerification(
                    claim=sentence,
                    cited_refs=cited_refs,
                    supported=False,
                    matched_chunk_id=matched_chunks[0].chunk_id,
                    matched_chunk_ids=matched_ids,
                    issue_type="MISATTRIBUTED_QUOTE",
                    reason=(
                        f"Thông số '{', '.join(missing_nums)}' không xuất hiện trong các nguồn đã trích dẫn."
                    ),
                )

            if overlap_ratio < 0.12 and len(claim_tokens) >= 6:
                return ClaimVerification(
                    claim=sentence,
                    cited_refs=cited_refs,
                    supported=False,
                    matched_chunk_id=matched_chunks[0].chunk_id,
                    matched_chunk_ids=matched_ids,
                    issue_type="UNSUPPORTED_CLAIM",
                    reason="Nội dung khẳng định không khớp ngữ nghĩa với các đoạn văn bản được trích dẫn.",
                )

            return ClaimVerification(
                claim=sentence,
                cited_refs=cited_refs,
                supported=True,
                matched_chunk_id=matched_chunks[0].chunk_id,
                matched_chunk_ids=matched_ids,
                issue_type="NONE",
                reason="Khớp tổng hợp nhiều nguồn trích dẫn.",
            )

        best_chunk = matched_chunks[0]
        best_overlap = 0.0
        num_mismatch_reason = ""

        for ch in matched_chunks:
            ch_text_norm = _chunk_searchable_norm(ch)
            ch_tokens = set(tokenize_vi(ch_text_norm))
            overlap_count = len(claim_tokens & ch_tokens)
            overlap_ratio = overlap_count / max(len(claim_tokens), 1)

            # Kiểm tra mọi số liệu pháp lý quan trọng (vd 85%, 45 ngày) nếu xuất hiện trong câu trả lời
            missing_nums = []
            for num in claim_nums:
                num_bare = num.split()[0].replace(",", ".")
                if num not in ch_text_norm and num_bare not in ch_text_norm.replace(",", "."):
                    missing_nums.append(num)

            if missing_nums and (any("%" in n for n in missing_nums) or overlap_ratio < 0.7):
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
                matched_chunk_ids=[best_chunk.chunk_id],
                issue_type="MISATTRIBUTED_QUOTE",
                reason=num_mismatch_reason,
            )

        if best_overlap < 0.12 and len(claim_tokens) >= 6:
            return ClaimVerification(
                claim=sentence,
                cited_refs=cited_refs,
                supported=False,
                matched_chunk_id=best_chunk.chunk_id,
                matched_chunk_ids=[best_chunk.chunk_id],
                issue_type="UNSUPPORTED_CLAIM",
                reason="Nội dung khẳng định không khớp ngữ nghĩa với đoạn văn bản được trích dẫn.",
            )

        return ClaimVerification(
            claim=sentence,
            cited_refs=cited_refs,
            supported=True,
            matched_chunk_id=best_chunk.chunk_id,
            matched_chunk_ids=[best_chunk.chunk_id],
            issue_type="NONE",
            reason="Khớp nguồn trích dẫn.",
        )

    @staticmethod
    def _check_missing_amendments(
        generation: str,
        question: str,
        chunks: list[LegalDocumentChunk],
        *,
        as_of_date: str | None = None,
    ) -> list[dict[str, str]]:
        """Phát hiện trường hợp trích dẫn văn bản gốc nhưng bỏ sót văn bản sửa đổi năm 2026."""
        combined = normalize_vi(f"{question} {generation}")
        chunk_codes = {ch.doc_code for ch in chunks if ch.doc_code}
        gen_codes = set(extract_doc_codes(generation))
        gen_nums = {normalize_vi(n) for n in extract_doc_numbers(generation)}

        missing: list[dict[str, str]] = []
        for rule in _AMENDMENT_HINTS:
            # An amendment from a later issuance year cannot apply to the requested earlier year.
            # Within the same year keep the existing conservative rule: no guessed effective date.
            year = re.search(r"/((?:19|20)\d{2})/", rule["amending_name"])
            if as_of_date and year and int(year.group(1)) > int(as_of_date[:4]):
                continue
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
        question: str = "",
        partial_answer: bool = False,
        *,
        as_of_date: str | None = None,
        current_question: str | None = None,
    ) -> dict[str, Any] | None:
        """Gọi LLM kiểm tra đối chiếu ngữ nghĩa mức sâu (semantic entailment)."""
        docs_text = "\n\n".join(
            f"[Nguồn {i + 1}] ({ch.document_name} | {ch.document_number or ''} [{ch.doc_code}] - {ch.article or ''} {ch.clause or ''} {ch.point or ''} | phan={ch.phan}{(' | tên Điều=' + ch.topic) if ch.topic else ''}{(' | tên Phần=' + ch.ten_phan) if ch.phan and ch.ten_phan else ''}):\n{ch.content}"
            for i, ch in enumerate(chunks)
        )
        system_prompt = (
            "CITATION_VALIDATOR: Bạn là chuyên gia kiểm tra trích dẫn pháp luật.\n"
            "Đối chiếu câu trả lời với các tài liệu nguồn. Trả về JSON gồm:\n"
            '{"is_valid": bool, "reason": str, "unsupported_claims": [str]}.\n'
            "Chỉ đánh dấu is_valid=true khi mọi khẳng định pháp lý và Điều/Khoản "
            "đều được nguồn hỗ trợ chính xác. Câu trả lời phải giải quyết trực tiếp câu hỏi; "
            "kiểm tra mức tiền, điều kiện vi phạm và loại phương tiện nếu được hỏi. "
            "Nếu không đủ evidence hoặc câu trả lời chỉ nêu quy định chung thì is_valid=false. "
            "Dùng đúng số hiệu, tên Điều, Khoản, Điểm và Phần của từng nguồn; "
            "Điều luật được nhắc chéo trong nguyên văn không phải căn cứ trực tiếp riêng. "
            "Phân biệt điều kiện áp dụng, ngoại lệ, chủ thể và đơn vị ngày/ngày làm việc. "
            "Luôn trả đủ ba trường JSON; unsupported_claims là mảng chuỗi, không phải văn bản tự do."
        )
        if partial_answer:
            system_prompt = system_prompt.replace(
                "Câu trả lời phải giải quyết trực tiếp câu hỏi; ",
                "Phần được giữ phải giải quyết trực tiếp ít nhất một phần của câu hỏi; ",
            )
            system_prompt += (
                "\nCHẾ ĐỘ KIỂM CHỨNG PHẦN TRẢ LỜI: hệ thống sẽ hiển thị cảnh báo chưa trả lời đầy đủ. "
                "Không yêu cầu giải quyết mọi nhánh của câu hỏi, nhưng từng ý được giữ phải "
                "trực tiếp liên quan đến câu hỏi, đúng đối tượng, đầy đủ điều kiện/ngoại lệ cần thiết "
                "để không gây hiểu nhầm, và được chính nguồn đã gắn hỗ trợ. "
                "Nếu chỉ có quy định chung không trả lời được phần nào của câu hỏi, hoặc thiếu "
                "điều kiện quan trọng làm thay đổi ý nghĩa, trả is_valid=false."
            )
        if as_of_date:
            system_prompt += ("\nKiểm chứng theo as_of_date, chỉ chấp nhận chứng cứ và phiên bản có hiệu lực tại ngày đó. "
                              "Ngày ban hành không chứng minh ngày hiệu lực. Không áp dụng hồi tố.")
            docs_text += "\n\nMetadata thời điểm của từng nguồn:\n" + "\n".join(
                f"Nguồn {i}: {temporal_label(ch)}" for i, ch in enumerate(chunks, 1))
        if current_question:
            system_prompt += "\nChỉ đánh giá yêu cầu của câu hỏi hiện tại; bối cảnh câu hỏi trước chỉ giúp hiểu tham chiếu, không phải yêu cầu trả lời lại hoặc căn cứ pháp luật."
        user_prompt = (
            (("Thời điểm áp dụng pháp luật (as_of_date): " + as_of_date + "\n\n") if as_of_date else "")
            + (("Câu hỏi hiện tại: " + current_question + "\n\n") if current_question else "")
            + f"Câu hỏi cần giải quyết:\n{question}\n\n"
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
        allowed_domains: Sequence[str] | None = None,
    ) -> list[CitationItem]:
        """Tạo danh sách CitationItem chuẩn hóa tương thích backend/schemas.py."""
        if leading_refusal(generation):
            return []
        chunks = _coerce_chunks(documents)
        if not chunks:
            return []

        effective_domains: set[str] = set()
        if allowed_domains and "tong_hop" not in allowed_domains:
            effective_domains = {d for d in allowed_domains if d in _CONCRETE_DOMAINS}

        def _is_domain_allowed(ch: LegalDocumentChunk) -> bool:
            if not effective_domains:
                return True
            resolved = _resolve_chunk_domain_for_citation(ch)
            return resolved not in _CONCRETE_DOMAINS or resolved in effective_domains

        src_indices = extract_source_indices(generation)
        art_refs = extract_article_refs(generation)
        clause_refs = extract_clause_refs(generation)
        point_refs = extract_point_refs(generation)

        selected_chunks: list[tuple[int, LegalDocumentChunk]] = []
        chunk_idx_by_id = {ch.chunk_id: idx for idx, ch in enumerate(chunks, start=1)}

        if src_indices:
            for idx in src_indices:
                if 1 <= idx <= len(chunks):
                    ch = chunks[idx - 1]
                    if _is_domain_allowed(ch) and all(existing_idx != idx for existing_idx, _ in selected_chunks):
                        selected_chunks.append((idx, ch))

        # Bổ sung các chunk đã được xác minh qua claim_verifications (hỗ trợ trích dẫn không có [Nguồn X])
        for v in validation_result.claim_verifications:
            if not v.supported:
                continue
            verified_ids = list(v.matched_chunk_ids or [])
            if v.matched_chunk_id and v.matched_chunk_id not in verified_ids:
                verified_ids.insert(0, v.matched_chunk_id)
            for cid in verified_ids:
                idx = chunk_idx_by_id.get(cid)
                if (
                    idx is not None
                    and _is_domain_allowed(chunks[idx - 1])
                    and all(existing_idx != idx for existing_idx, _ in selected_chunks)
                ):
                    selected_chunks.append((idx, chunks[idx - 1]))

        if not selected_chunks and art_refs:
            for idx, ch in enumerate(chunks, start=1):
                if _is_domain_allowed(ch) and any(_article_match_strength(art, ch) == 2 for art in art_refs):
                    selected_chunks.append((idx, ch))
            if not selected_chunks:
                for idx, ch in enumerate(chunks, start=1):
                    if _is_domain_allowed(ch) and any(_article_matches_chunk(art, ch) for art in art_refs):
                        selected_chunks.append((idx, ch))

        items: list[CitationItem] = []
        for idx, ch in selected_chunks:
            bad_for_chunk = any(
                (
                    not v.supported
                    and (v.matched_chunk_id == ch.chunk_id or ch.chunk_id in v.matched_chunk_ids)
                )
                for v in validation_result.claim_verifications
            )
            good_for_chunk = any(v.supported and (v.matched_chunk_id == ch.chunk_id or ch.chunk_id in v.matched_chunk_ids)
                                 for v in validation_result.claim_verifications)
            item_status: CitationStatus = (
                "INVALID" if bad_for_chunk else "VALID" if good_for_chunk and validation_result.is_valid
                else "PARTIALLY_VALID" if good_for_chunk and validation_result.status == "PARTIALLY_VALID"
                else "NOT_VALIDATED"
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
                    clause=ch.clause,
                    point=ch.point,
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
