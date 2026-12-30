"""Conservative checks for question scope and evidence-specific requirements."""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from agent.text_utils import normalize_vi, strip_markdown

OUT_OF_SCOPE_ANSWER = (
    "Câu hỏi này không thuộc phạm vi tra cứu pháp luật. "
    "Hệ thống chỉ hỗ trợ câu hỏi pháp lý dựa trên tài liệu nguồn."
)

GREETING_ANSWER = (
    "Xin chào! Tôi là Trợ lý Tra cứu Pháp luật Việt Nam (Legal AI Assistant).\n"
    "Tôi có thể hỗ trợ bạn tra cứu quy định, mức xử phạt, điều kiện và thủ tục pháp lý kèm trích dẫn Điều/Khoản được kiểm chứng trong các lĩnh vực:\n"
    "- Lao động & Bảo hiểm xã hội (thử việc, nghỉ việc, tiền lương, thai sản, nghỉ hưu)\n"
    "- Giao thông đường bộ (mức phạt nồng độ cồn, vượt đèn đỏ, trừ điểm GPLX)\n"
    "- Dân sự & Hôn nhân Gia đình (hợp đồng, đặt cọc, ly hôn, thừa kế, bồi thường)\n"
    "- Đất đai & Nhà ở (Luật Đất đai 2024, Luật Nhà ở 2023, sổ đỏ, thời hạn sử dụng đất)\n"
    "- Giáo dục (tuyển sinh, học phí, quy chế thi, chế độ nhà giáo)\n\n"
    "Bạn hãy đặt một câu hỏi pháp luật cụ thể để tôi tra cứu nhé!"
)


def is_greeting_or_capability_query(question: str) -> bool:
    """Detect simple Vietnamese/English greetings or capability questions with no legal query."""
    q = normalize_vi(question).strip(" !.?,;:")
    if not q:
        return False
    if re.search(
        r"\b(?:luat|phap ly|phap luat|quy dinh|xu phat|muc phat|vi pham|giay phep|"
        r"trach nhiem|boi thuong|hop dong|thue|ly hon|ket hon|dat dai|so do|nha o|"
        r"thu viec|nghi viec|luong|nong do con|den do|giao thong|hoc phi|bao hiem)\b",
        q,
    ):
        return False
    return bool(
        re.fullmatch(r"(?:xin chao|chao|chao ban|chao ad|chao bot|hello|hi|hey)(?:\s+(?:ban|bot|ad|tro ly|he thong))?", q)
        or re.search(
            r"^(?:xin chao|chao ban|chao|hello|hi)?[\s,]*(?:ban|em|he thong|tro ly|chatbot)\s+"
            r"(?:la ai|co the (?:ho tro|giup|lam)(?: duoc)? gi|ho tro(?: duoc)? gi|giup(?: duoc)? gi)",
            q,
        )
    )


def is_clearly_non_legal(question: str) -> bool:
    """Reject clear non-legal intents without excluding unknown legal topics."""
    if is_greeting_or_capability_query(question):
        return True
    q = normalize_vi(question)
    if re.search(r"\b(?:luat|phap ly|phap luat|quy dinh|xu phat|muc phat|vi pham|"
                 r"giay phep|an toan thuc pham|trach nhiem|boi thuong|hop dong|thue)\b", q):
        return False
    return bool(
        re.search(r"\b(?:cach|huong dan|cong thuc|lam sao de)\s+(?:nau|che bien|lam mon)\b", q)
        or re.search(r"^(?:nau|che bien)\s+(?:pho|bun|com|mon)\b", q)
        or re.search(r"^(?:du bao )?thoi tiet\b", q)
        or re.fullmatch(r"(?:xin chao|chao ban|hello|hi)[!.? ]*", q)
    )


def requests_fine_amount(question: str) -> bool:
    q = normalize_vi(question)
    return bool(re.search(r"\b(?:muc (?:tien )?phat|phat (?:tien )?bao nhieu|"
                          r"tien phat la bao nhieu)\b", q))


_NUM = r"(?:\d{1,3}(?:[.,]\d{3})+|\d+(?:[.,]\d+)?)"
_UNIT = r"(?:ty|trieu|nghin|ngan)(?:\s*(?:dong|vnd|d))?|(?:dong|vnd|d)"
_MONEY = re.compile(rf"(?<![\w.,])({_NUM})\s*({_UNIT})\b")
_RANGE = re.compile(rf"(?<![\w.,])({_NUM})\s*(?:den|[-–—])\s*({_NUM})\s*({_UNIT})\b")


def money_amounts(text: str) -> set[int]:
    """Explicit VND amounts only: not article numbers, BAC or penalty points."""
    plain = normalize_vi(strip_markdown(text))
    amounts: set[int] = set()

    def add(raw: str, unit: str) -> None:
        scale = {"ty": 10**9, "trieu": 10**6, "nghin": 10**3, "ngan": 10**3}.get(unit.split()[0], 1)
        if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", raw):
            raw = re.sub(r"[.,]", "", raw)
        else:
            raw = raw.replace(",", ".")
        try:
            value = Decimal(raw) * scale
        except InvalidOperation:
            return
        if value == value.to_integral_value():
            amounts.add(int(value))

    for m in _MONEY.finditer(plain):
        add(m.group(1), m.group(2))
    for m in _RANGE.finditer(plain):
        add(m.group(1), m.group(3))
        add(m.group(2), m.group(3))
    return amounts


def clause_numbers(label: str) -> set[int]:
    """Expand a clause label, not an arbitrary article number or body reference."""
    norm = normalize_vi(strip_markdown(label))
    result: set[int] = set()
    for m in re.finditer(r"(\d+)\s*[-–—]\s*(\d+)|(\d+)", norm):
        if m.group(3):
            result.add(int(m.group(3)))
        else:
            lo, hi = int(m.group(1)), int(m.group(2))
            if 0 < lo <= hi and hi - lo <= 100:
                result.update(range(lo, hi + 1))
    return result


_CLAUSE_LABEL = r"\d+(?:\s*[-–—]\s*\d+)?(?:\s*(?:,|va)\s*\d+(?:\s*[-–—]\s*\d+)?)*"


def article_clause_pairs(text: str) -> list[tuple[str, int]]:
    """Bind clause numbers to the adjacent article (including Markdown)."""
    norm = normalize_vi(strip_markdown(text))
    patterns = (
        (rf"\bkhoan\s+({_CLAUSE_LABEL})\s+(?:cua\s+)?\(?dieu\s+(\d+[a-z]?)\b", True),
        (rf"\bdieu\s+(\d+[a-z]?)(?:\s*[,;:(]\s*|\s+)khoan\s+({_CLAUSE_LABEL})\b", False),
    )
    pairs: list[tuple[str, int]] = []
    for pattern, reverse in patterns:
        for m in re.finditer(pattern, norm):
            article, label = (m.group(2), m.group(1)) if reverse else (m.group(1), m.group(2))
            for n in sorted(clause_numbers(label)):
                pair = (f"Điều {article}", n)
                if pair not in pairs:
                    pairs.append(pair)
    return pairs
OUTSIDE_CORPUS_ANSWER = (
    "Câu hỏi thuộc lĩnh vực pháp luật ngoài phạm vi dữ liệu hiện có của hệ thống "
    "(Dân sự, Giao thông, Giáo dục, Lao động, Đất đai & Nhà ở). Chưa đủ căn cứ để trả lời."
)


def is_clearly_outside_corpus(question: str) -> bool:
    """Block unambiguous criminal-law questions, not civil/labor consequences."""
    q = normalize_vi(question)
    if re.search(r"\b(?:boi thuong|sa thai|ky luat lao dong|hop dong|trach nhiem dan su|"
                 r"bao hiem|tien luong|giao thong|tai nan)\b", q):
        return False
    return bool(re.search(r"\b(?:bo luat hinh su|trach nhiem hinh su|phat tu|an tu|"
                          r"di tu|toi trom cap tai san|toi cuop tai san)\b", q))


def is_outside_supported_scope(question: str) -> bool:
    return is_clearly_non_legal(question) or is_clearly_outside_corpus(question)


def scope_refusal(question: str) -> str:
    if is_greeting_or_capability_query(question):
        return GREETING_ANSWER
    return OUTSIDE_CORPUS_ANSWER if is_clearly_outside_corpus(question) else OUT_OF_SCOPE_ANSWER
