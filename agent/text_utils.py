"""Tiện ích chuẩn hóa tiếng Việt và trích xuất tham chiếu/trích dẫn pháp luật."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

_VI_STOPWORDS = frozenset(
    {
        "la",
        "va",
        "cua",
        "cho",
        "trong",
        "voi",
        "cac",
        "nhung",
        "mot",
        "duoc",
        "khong",
        "co",
        "khi",
        "nao",
        "the",
        "gi",
        "nhu",
        "nay",
        "do",
        "hay",
        "hoac",
        "theo",
        "ve",
        "tai",
        "den",
        "tu",
        "ma",
        "thi",
        "bi",
        "phai",
        "neu",
        "da",
        "se",
        "nguoi",
        "viec",
        "truong",
        "hop",
        "quy",
        "dinh",
        "phap",
        "luat",
    }
)

_ARTICLE_RE = re.compile(
    r"(?:Điểm\s+[a-zđ]\s+)?(?:Khoản\s+\d+\s+)?Điều\s+\d+[a-zđ]?(?:\s*,\s*\d+[a-zđ]?)*",
    flags=re.IGNORECASE,
)
_SINGLE_ARTICLE_RE = re.compile(r"Điều\s+(\d+[a-zđ]?)", flags=re.IGNORECASE)
_CLAUSE_RE = re.compile(r"Khoản\s+(\d+)", flags=re.IGNORECASE)
_POINT_RE = re.compile(r"Điểm\s+([a-zđ])", flags=re.IGNORECASE)
_SOURCE_TAG_RE = re.compile(r"\[Nguồn\s+(\d+)\]", flags=re.IGNORECASE)
_SOURCE_TAG_GROUP_RE = re.compile(
    r"\[\s*Nguồn\s+\d+(?:\s*(?:,|;|và|&|/)\s*(?:Nguồn\s+)?\d+)*\s*\]",
    flags=re.IGNORECASE,
)
_NUMERIC_BRACKET_RE = re.compile(r"\[(\d{1,2})\]")
_DOC_CODE_RE = re.compile(r"\[((?:DS|GT|GD|LD)0\d)\]")
_DOC_NUMBER_RE = re.compile(
    r"\b\d+/\d{4}/(?:QH\d+|NĐ-CP|ND-CP|TT-BGDĐT|TT-BGDDT|NQ-HĐTP|NQ-HDTP|VBHN-[A-ZĐ-]+)\b",
    flags=re.IGNORECASE,
)
_DOC_TITLE_RE = re.compile(
    r"(?:Bộ luật|Luật|Nghị định|Nghị quyết|Thông tư|Quy chế|VBHN)\s+[^.;:\n\[\]]{3,80}",
    flags=re.IGNORECASE,
)


_PAREN_SOURCE_RE = re.compile(
    r"\(\s*Nguồn\s+(\d+(?:\s*(?:,|;|và|&|/)\s*(?:Nguồn\s+)?\d+)*)\s*\)",
    flags=re.IGNORECASE,
)
_GROUPED_BRACKET_SOURCE_RE = re.compile(
    r"\[\s*Nguồn\s+(\d+(?:\s*(?:,|;|và|&|/)\s*(?:Nguồn\s+)?\d+)+)\s*\]",
    flags=re.IGNORECASE,
)


def sanitize_llm_output(text: str) -> str:
    """Chuẩn hóa ký tự ẩn/khoảng trắng đặc biệt và thẻ nguồn (Nguồn i) -> [Nguồn i] từ LLM."""
    if not text:
        return ""
    cleaned = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", text)
    cleaned = re.sub(r"[\u00a0\u202f\u2009\u2007\u2008]", " ", cleaned)
    cleaned = cleaned.replace("\u2011", "-").replace("\u2010", "-")

    def _expand_tags(match: re.Match[str]) -> str:
        nums = re.findall(r"\d+", match.group(1))
        return " ".join(f"[Nguồn {n}]" for n in nums) if nums else match.group(0)

    cleaned = _PAREN_SOURCE_RE.sub(_expand_tags, cleaned)
    cleaned = _GROUPED_BRACKET_SOURCE_RE.sub(_expand_tags, cleaned)
    return cleaned.strip()


@dataclass(frozen=True, slots=True)
class ParsedCitationRef:
    """Thông tin trích dẫn rút trích từ văn bản trả lời."""

    raw_text: str
    source_index: int | None = None
    doc_code: str | None = None
    document_number: str | None = None
    articles: tuple[str, ...] = ()
    clauses: tuple[str, ...] = ()
    points: tuple[str, ...] = ()


def normalize_vi(text: str) -> str:
    """Chuẩn hóa tiếng Việt về chữ thường, bỏ dấu để so khớp bền vững."""
    text = text.replace("đ", "d").replace("Đ", "D")
    nfkd = unicodedata.normalize("NFKD", text)
    stripped = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    stripped = stripped.lower()
    stripped = re.sub(r"\s+", " ", stripped).strip()
    return stripped


def tokenize_vi(text: str, keep_stopwords: bool = False) -> list[str]:
    """Tách token tiếng Việt không dấu, giữ số hiệu điều luật và phần trăm."""
    norm = normalize_vi(text)
    raw_tokens = re.findall(r"[a-z0-9]+(?:[/-][a-z0-9]+)*%?", norm)
    if keep_stopwords:
        return raw_tokens
    return [tok for tok in raw_tokens if len(tok) > 1 and tok not in _VI_STOPWORDS]


def extract_article_refs(text: str) -> list[str]:
    """Trích xuất danh sách Điều luật chuẩn hóa (vd: 'Điều 328', 'Điều 66a', 'Điều 66b')."""
    text = strip_markdown(text)
    articles: list[str] = []
    # Xử lý dạng liệt kê 'Điều 309, 317' hoặc 'Điều 66a, 66b'
    for match in re.finditer(
        r"Điều\s+(\d+[a-zđ]?(?:\s*,\s*\d+[a-zđ]?)*)",
        text,
        flags=re.IGNORECASE,
    ):
        nums = re.findall(r"\d+[a-zđ]?", match.group(1), flags=re.IGNORECASE)
        for num in nums:
            label = f"Điều {num.lower()}"
            if label not in articles:
                articles.append(label)
    return articles


def extract_clause_refs(text: str) -> list[str]:
    """Trích xuất danh sách Khoản (vd: 'Khoản 2')."""
    text = strip_markdown(text)
    clauses: list[str] = []
    for match in _CLAUSE_RE.finditer(text):
        label = f"Khoản {match.group(1)}"
        if label not in clauses:
            clauses.append(label)
    return clauses


def extract_point_refs(text: str) -> list[str]:
    """Trích xuất danh sách Điểm (vd: 'Điểm a')."""
    text = strip_markdown(text)
    points: list[str] = []
    for match in _POINT_RE.finditer(text):
        label = f"Điểm {match.group(1).lower()}"
        if label not in points:
            points.append(label)
    return points


def extract_doc_codes(text: str) -> list[str]:
    """Trích xuất mã văn bản [DS01], [GT06], [GD02], [LD01], ..."""
    text = strip_markdown(text)
    codes: list[str] = []
    for match in _DOC_CODE_RE.finditer(text):
        code = match.group(1).upper()
        if code not in codes:
            codes.append(code)
    return codes


def extract_doc_numbers(text: str) -> list[str]:
    """Trích xuất số hiệu văn bản như 91/2015/QH13, 168/2024/NĐ-CP."""
    text = strip_markdown(text)
    numbers: list[str] = []
    for match in _DOC_NUMBER_RE.finditer(text):
        num = match.group(0).upper()
        if num not in numbers:
            numbers.append(num)
    return numbers


_INVISIBLE_UNICODE_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060\ufeff]")
_UNICODE_SPACE_RE = re.compile(r"[\u00a0\u1680\u2000-\u200a\u202f\u205f\u3000]")


def sanitize_invisible_unicode(text: str) -> str:
    """Loại bỏ ký tự zero-width (\\u200b, \\ufeff...) và chuẩn hóa khoảng trắng Unicode (\\u202f, \\u00a0) từ LLM."""
    if not text:
        return ""
    cleaned = _INVISIBLE_UNICODE_RE.sub("", text)
    cleaned = _UNICODE_SPACE_RE.sub(" ", cleaned)
    return cleaned


def strip_markdown(text: str) -> str:
    """Loại bỏ ký hiệu định dạng Markdown cơ bản, giữ nguyên thẻ [Nguồn X] và [DS01]."""
    cleaned = sanitize_invisible_unicode(text)
    cleaned = re.sub(r"(?m)^\s*#{1,6}\s+", "", cleaned)
    cleaned = re.sub(r"\*\*(.+?)\*\*", r"\1", cleaned)
    cleaned = re.sub(r"__(.+?)__", r"\1", cleaned)
    cleaned = re.sub(r"(?<!\*)\*(?!\s)(.+?)(?<!\s)\*(?!\*)", r"\1", cleaned)
    cleaned = re.sub(r"(?<![\w])_(?!\s)(.+?)(?<!\s)_(?![\w])", r"\1", cleaned)
    cleaned = re.sub(r"`([^`]+)`", r"\1", cleaned)
    cleaned = cleaned.replace("**", "").replace("__", "")
    return cleaned.strip()


_CHUNK_ID_TAG_RE = re.compile(
    r"\[\s*(?:chunk_id\s*[:=]\s*)?([a-z0-9]{1,20}(?:_[a-z0-9-]+){2,})\s*\]",
    flags=re.IGNORECASE,
)


def extract_chunk_id_tags(text: str) -> list[str]:
    """Trích xuất các thẻ [chunk_id] hoặc [chunk_id: ...] xuất hiện trong câu trả lời."""
    cleaned = strip_markdown(text)
    found: list[str] = []
    for match in _CHUNK_ID_TAG_RE.finditer(cleaned):
        cid = match.group(1).strip()
        if cid and cid not in found:
            found.append(cid)
    return found


def normalize_chunk_id_tags_to_sources(text: str, documents: list) -> str:
    """Ánh xạ thẻ [chunk_id] hợp lệ (thuộc tập đã truy xuất) sang [Nguồn i].
    Giữ nguyên thẻ [chunk_id] không tồn tại để CitationValidator phát hiện & bác bỏ.
    """
    if not text or not documents:
        return text
    id_to_idx: dict[str, int] = {}
    for idx, doc in enumerate(documents, start=1):
        cid = str(getattr(doc, "chunk_id", "") or "").strip().lower()
        if cid and cid not in id_to_idx:
            id_to_idx[cid] = idx

    def _repl(match: re.Match[str]) -> str:
        raw_cid = match.group(1).strip().lower()
        idx = id_to_idx.get(raw_cid)
        if idx is not None:
            return f"[Nguồn {idx}]"
        return match.group(0)

    return _CHUNK_ID_TAG_RE.sub(_repl, text)


def extract_source_indices(text: str) -> list[int]:
    """Trích xuất chỉ số [Nguồn X], [Nguồn 1, 3], [Nguồn 1 và 3] hoặc [X] (1-2 chữ số)."""
    text = strip_markdown(text)
    indices: list[int] = []
    for match in _SOURCE_TAG_GROUP_RE.finditer(text):
        for num in re.findall(r"\d+", match.group(0)):
            idx = int(num)
            if idx not in indices:
                indices.append(idx)
    for match in _NUMERIC_BRACKET_RE.finditer(text):
        idx = int(match.group(1))
        if idx not in indices:
            indices.append(idx)
    return indices


def extract_citations_strings(text: str) -> list[str]:
    """Trích xuất toàn bộ chuỗi trích dẫn pháp luật xuất hiện trong câu trả lời."""
    text = strip_markdown(text)
    found: list[str] = []
    for match in _SOURCE_TAG_GROUP_RE.finditer(text):
        for num in re.findall(r"\d+", match.group(0)):
            label = f"[Nguồn {int(num)}]"
            if label not in found:
                found.append(label)
    patterns = [
        _DOC_CODE_RE,
        _ARTICLE_RE,
        _DOC_NUMBER_RE,
    ]
    for pattern in patterns:
        for match in pattern.finditer(text):
            val = match.group(0).strip()
            if val and val not in found:
                found.append(val)
    return found


def split_legal_sentences(text: str) -> list[str]:
    """Tách câu trả lời thành từng câu / ý khẳng định pháp lý để đối chiếu nguồn."""
    raw_lines = [line.strip() for line in text.splitlines() if line.strip()]
    sentences: list[str] = []
    for line in raw_lines:
        clean_line = re.sub(r"^[-*•]\s+", "", line).strip()
        if not clean_line:
            continue
        # Bỏ qua câu tiêu đề mở đầu hoặc câu từ chối trung thực
        norm = normalize_vi(clean_line)
        if norm.endswith(":") and len(clean_line.split()) <= 12:
            continue
        parts = re.split(r"(?<=[.!?])\s+(?=[A-ZĐÀ-Ỹ0-9])", clean_line)
        for part in parts:
            part = part.strip()
            if len(part) >= 12:
                sentences.append(part)
    return sentences


def extract_doc_title_mentions(text: str) -> list[str]:
    """Tìm tên văn bản được nhắc trong câu (vd: Bộ luật Hình sự, Luật Thuế...)."""
    text = strip_markdown(text)
    titles: list[str] = []
    for match in _DOC_TITLE_RE.finditer(text):
        title = match.group(0).strip(" ,.;:")
        if len(title) < 8 or title in titles:
            continue
        tail = re.sub(
            r"^(?:bộ luật|luật|nghị định|nghị quyết|thông tư|quy chế|vbhn)\s+",
            "",
            title,
            flags=re.IGNORECASE,
        )
        tail_norm = normalize_vi(tail)
        # Bỏ qua tham chiếu đại từ như "Luật này", "Nghị định này", "Quy chế đó"
        if re.match(r"^(?:nay|do|tren|day|nao|gi|sau|duoi|khac|moi|cu|nay,)\b", tail_norm):
            continue
        titles.append(title)
    return titles
