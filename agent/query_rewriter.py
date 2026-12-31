"""Viết lại câu hỏi người dùng thành 3 truy vấn pháp lý chuẩn tiếng Việt bằng LLM.

- Hoàn toàn tổng quát, không dùng luật cứng theo từng câu hay từ khóa cụ thể.
- Nếu LLM lỗi / timeout / 429 / chế độ mock -> fallback an toàn về câu gốc `[question]`.
"""
from __future__ import annotations

import json
import logging
import os
import re
import time
from typing import Any

from agent.llm import BaseLLMClient, DeterministicLegalLLM, create_llm_client
from agent.config import AgentConfig

logger = logging.getLogger(__name__)

_REWRITE_CACHE: dict[str, tuple[float, list[str]]] = {}
_REWRITE_CACHE_TTL_SEC = 600.0
_REWRITE_CACHE_MAX = 256

_SYSTEM_PROMPT = (
    "Bạn là chuyên gia tra cứu pháp luật Việt Nam. "
    "Nhiệm vụ: chuyển đổi câu hỏi đời thường, câu cụt hoặc tình huống của người dùng thành đúng 3 truy vấn "
    "tìm kiếm ngắn gọn bằng thuật ngữ pháp lý chuẩn của Việt Nam (tên chế định, hành vi, quyền/nghĩa vụ, "
    "chủ thể, loại phương tiện, xử phạt, điều kiện...) để truy xuất văn bản quy phạm pháp luật.\n"
    "Quy tắc:\n"
    "- Chuyển khẩu ngữ sang thuật ngữ luật: VD 'nghe điện thoại' -> 'sử dụng điện thoại khi điều khiển xe', "
    "'kẹp 3 / chở 3 xe máy' -> 'xe mô tô xe gắn máy chở theo 02 người trên xe', "
    "'cưới / nghỉ cưới' -> 'kết hôn nghỉ việc riêng hưởng nguyên lương', "
    "'nghỉ không xin phép / bị đuổi' -> 'tự ý bỏ việc kỷ luật sa thải', "
    "'nhặt được cái ví / của rơi' -> 'tài sản do người khác đánh rơi bỏ quên', "
    "'vào lớp / trong lớp' -> 'học sinh sử dụng điện thoại trong giờ học', "
    "'đuổi học đại học' -> 'sinh viên buộc thôi học cảnh báo học tập tín chỉ niên chế'.\n"
    "- Khi người dùng nói 'xe máy', dịch thành 'xe mô tô, xe gắn máy' (KHÔNG viết 'xe máy chuyên dùng').\n"
    "- KHÔNG bịa số hiệu văn bản hay số Điều nếu người dùng không nêu.\n"
    "- Mỗi truy vấn dài 6–18 từ, tập trung vào các khía cạnh pháp lý khác nhau của câu hỏi.\n"
    "- Chỉ trả về JSON hợp lệ theo đúng mẫu: {\"queries\": [\"truy vấn 1\", \"truy vấn 2\", \"truy vấn 3\"]}"
)


def _get_default_llm() -> BaseLLMClient | None:
    try:
        cfg = AgentConfig.from_env()
        if cfg.resolve_provider() == "mock":
            return None
        # Timeout ngắn hơn cho bước rewrite để không ăn hết budget của cả request
        cfg.timeout_seconds = min(cfg.timeout_seconds, float(os.getenv("QUERY_REWRITE_TIMEOUT_SEC", "10")))
        client = create_llm_client(cfg)
        if isinstance(client, DeterministicLegalLLM):
            return None
        return client
    except Exception as exc:
        logger.debug("Không khởi tạo được LLM cho query rewriter: %s", type(exc).__name__)
        return None


def _parse_rewritten_queries(raw: str, max_n: int = 3) -> list[str]:
    text = (raw or "").strip()
    if not text:
        return []
    # 1) Thử parse JSON trực tiếp hoặc trích block {...}
    candidates: list[str] = []
    json_match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if json_match:
        try:
            obj = json.loads(json_match.group(0))
            if isinstance(obj, dict) and isinstance(obj.get("queries"), list):
                candidates = [str(x).strip() for x in obj["queries"] if str(x).strip()]
        except Exception:
            pass
    # 2) Fallback: parse từng dòng đánh số/gạch đầu dòng
    if not candidates:
        for line in text.splitlines():
            clean = re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", line).strip().strip('"\' ')
            if len(clean) >= 6 and not clean.lower().startswith(("{", "}", "queries")):
                candidates.append(clean)

    dedup: list[str] = []
    seen: set[str] = set()
    for q in candidates:
        norm = re.sub(r"\s+", " ", q).strip()
        key = norm.lower()
        if len(norm) >= 5 and key not in seen:
            seen.add(key)
            dedup.append(norm[:220])
        if len(dedup) >= max_n:
            break
    return dedup


def rewrite_legal_queries(
    question: str,
    llm: BaseLLMClient | None = None,
    *,
    num_queries: int = 3,
    include_original: bool = True,
) -> list[str]:
    """Viết lại câu hỏi thành tối đa `num_queries` truy vấn pháp lý bằng LLM.

    Khi LLM không khả dụng hoặc lỗi, luôn trả về `[question]` (không raise).
    """
    orig = re.sub(r"\s+", " ", (question or "").strip())
    if not orig:
        return []

    cache_key = f"{orig.lower()}|{num_queries}"
    now = time.monotonic()
    cached = _REWRITE_CACHE.get(cache_key)
    if cached is not None:
        ts, cached_rewrites = cached
        if (now - ts) <= _REWRITE_CACHE_TTL_SEC:
            return _merge_with_original(orig, cached_rewrites, include_original)
        _REWRITE_CACHE.pop(cache_key, None)

    active_llm = llm if (llm is not None and not isinstance(llm, DeterministicLegalLLM)) else _get_default_llm()
    if active_llm is None:
        return [orig] if include_original else []

    try:
        raw = active_llm.generate(
            _SYSTEM_PROMPT,
            f"Câu hỏi người dùng: {orig}\nHãy viết đúng {num_queries} truy vấn pháp lý dưới dạng JSON.",
        )
        rewritten = _parse_rewritten_queries(raw, max_n=num_queries)
        if rewritten:
            if len(_REWRITE_CACHE) >= _REWRITE_CACHE_MAX:
                _REWRITE_CACHE.clear()
            _REWRITE_CACHE[cache_key] = (now, rewritten)
            return _merge_with_original(orig, rewritten, include_original)
    except Exception as exc:
        logger.warning("Query rewrite LLM lỗi (%s) -> fallback câu gốc.", type(exc).__name__)

    return [orig] if include_original else []


def _merge_with_original(orig: str, rewritten: list[str], include_original: bool) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    items = ([orig] + rewritten) if include_original else list(rewritten)
    for item in items:
        k = item.strip().lower()
        if k and k not in seen:
            seen.add(k)
            out.append(item.strip())
    return out
