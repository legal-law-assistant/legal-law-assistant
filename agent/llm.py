"""Tầng trừu tượng LLM hỗ trợ Gemini, OpenAI-compatible và chế độ Offline/Deterministic."""

from __future__ import annotations

from abc import ABC, abstractmethod
import json
import logging
import os
import re
import time
from typing import Any

import httpx

from agent.config import AgentConfig
from agent.llm_policy import (stage_budget, available_time, attempt_timeout,
                              retry_delay, can_retry, MIN_ATTEMPT)
from agent.text_utils import extract_article_refs, normalize_vi, sanitize_invisible_unicode, tokenize_vi


class BaseLLMClient(ABC):
    """Giao diện chung cho các mô hình LLM dùng trong Agent và Citation Validator."""

    @abstractmethod
    def generate(self, system_prompt: str, user_prompt: str) -> str:
        """Sinh câu trả lời dạng văn bản."""

    def generate_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        """Sinh phản hồi JSON có cấu trúc; mặc định parse JSON từ text."""
        raw = self.generate(system_prompt, user_prompt)
        return _parse_json_object(raw)


def _parse_json_object(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, flags=re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    else:
        brace_match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if brace_match:
            cleaned = brace_match.group(0)
    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        return {}


class GeminiAPIError(RuntimeError):
    """Provider failure with safe diagnostic metadata only."""


class GeminiRESTClient(BaseLLMClient):
    """Gemini Developer API: separate text/JSON requests and safe diagnostics."""

    def __init__(
        self,
        api_key: str,
        model: str = "gemini-2.5-flash",
        temperature: float = 0.0,
        timeout_seconds: float = 30.0,
    ) -> None:
        self.api_key = api_key.strip()
        self.model = model.strip().removeprefix("models/")
        if not re.fullmatch(r"gemini-[A-Za-z0-9.-]+", self.model):
            raise ValueError("Invalid Gemini model identifier")
        self.temperature = temperature
        self.timeout_seconds = timeout_seconds

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        return self._generate(system_prompt, user_prompt, json_mode=False)

    def generate_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        return _parse_json_object(self._generate(system_prompt, user_prompt, json_mode=True))

    def _generate(self, system_prompt: str, user_prompt: str, json_mode: bool) -> str:
        import time

        url = ("https://generativelanguage.googleapis.com/v1beta/"
               f"models/{self.model}:generateContent")
        payload: dict[str, Any] = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        }
        generation_config: dict[str, Any] = {}
        # Keep Gemini 3+ provider defaults instead of forcing temperature=0.
        if not re.match(r"gemini-(?:[3-9]|\d{2,})(?:[.-]|$)", self.model):
            generation_config["temperature"] = self.temperature
        if json_mode:
            generation_config["responseMimeType"] = "application/json"
        if generation_config:
            payload["generationConfig"] = generation_config
        headers = {"Content-Type": "application/json", "x-goog-api-key": self.api_key}
        import logging
        logger = logging.getLogger(__name__)
        stage = ("validate" if "CITATION_VALIDATOR" in system_prompt else
                 "decompose" if "phân rã câu hỏi" in system_prompt else "generate")
        # One HTTP retry at most, bounded by the stage and request budgets.
        # Generation cannot spend the time reserved for semantic verification.
        started = time.monotonic()
        from agent.request_budget import remaining_seconds
        budget = stage_budget(stage, self.timeout_seconds, remaining_seconds())
        transient_errors = (httpx.ReadTimeout, httpx.ConnectTimeout, httpx.ReadError,
                            httpx.ConnectError, httpx.RemoteProtocolError)
        for attempt in range(2):
            remaining = available_time(stage, budget, time.monotonic() - started, remaining_seconds())
            if remaining < MIN_ATTEMPT:
                raise GeminiAPIError(f"Gemini model={self.model}: request budget exhausted (stage={stage})")
            timeout = attempt_timeout(stage, attempt, remaining)
            call_started = time.monotonic()
            try:
                with httpx.Client(timeout=httpx.Timeout(timeout, connect=min(2.5, timeout))) as client:
                    resp = client.post(url, json=payload, headers=headers)
            except httpx.HTTPError as exc:
                left = available_time(stage, budget, time.monotonic() - started, remaining_seconds())
                retry = isinstance(exc, transient_errors) and can_retry(attempt, left, 0.15)
                logger.warning("agent_gemini stage=%s http_attempt=%d error=%s elapsed_ms=%.1f timeout_s=%.2f remaining_s=%.2f retry=%s",
                               stage, attempt + 1, type(exc).__name__, (time.monotonic()-call_started)*1000,
                               timeout, left, retry)
                if retry:
                    time.sleep(0.15)
                    continue
                raise GeminiAPIError(f"Gemini model={self.model}: {type(exc).__name__} (stage={stage})") from exc
            logger.info("agent_gemini stage=%s http_attempt=%d status=%d elapsed_ms=%.1f timeout_s=%.2f",
                        stage, attempt + 1, resp.status_code, (time.monotonic()-call_started)*1000, timeout)
            left = available_time(stage, budget, time.monotonic() - started, remaining_seconds())
            wait_s = retry_delay(resp.status_code, resp.headers.get("Retry-After"))
            if wait_s is not None and can_retry(attempt, left, wait_s):
                logger.info("agent_gemini_retry stage=%s http_status=%d remaining_s=%.2f backoff_s=%.2f",
                            stage, resp.status_code, left, wait_s)
                time.sleep(wait_s)
                continue
            if resp.is_error:
                try:
                    error = resp.json().get("error", {})
                    if not isinstance(error, dict):
                        error = {}
                except (ValueError, AttributeError):
                    error = {}
                status = str(error.get("status") or "UNKNOWN")
                if not re.fullmatch(r"[A-Z_]{1,80}", status):
                    status = "UNKNOWN"
                fields, reasons = [], []
                details = error.get("details")
                for detail in details if isinstance(details, list) else []:
                    if not isinstance(detail, dict):
                        continue
                    reason = str(detail.get("reason") or "")
                    if re.fullmatch(r"[A-Z_]{1,80}", reason):
                        reasons.append(reason)
                    violations = detail.get("fieldViolations")
                    for violation in violations if isinstance(violations, list) else []:
                        if isinstance(violation, dict):
                            field = str(violation.get("field") or "")
                            if re.fullmatch(r"[a-zA-Z0-9_.\[\]]{1,120}", field):
                                fields.append(field)
                raise GeminiAPIError(
                    f"Gemini model={self.model} HTTP {resp.status_code} status={status} "
                    f"fields={','.join(fields) or '-'} reasons={','.join(reasons) or '-'}"
                )
            try:
                data = resp.json()
            except ValueError as exc:
                raise GeminiAPIError(f"Gemini model={self.model}: malformed response (stage={stage})") from exc
            if not isinstance(data, dict):
                raise GeminiAPIError(f"Gemini model={self.model}: invalid response shape (stage={stage})")
            break
        candidates = data.get("candidates") or []
        if not isinstance(candidates, list) or not candidates or not isinstance(candidates[0], dict):
            raise GeminiAPIError(f"Gemini model={self.model}: no candidate returned")
        candidate = candidates[0]
        if candidate.get("finishReason") not in (None, "STOP"):
            raise GeminiAPIError(f"Gemini model={self.model}: incomplete response")
        content = candidate.get("content") or {}
        parts = content.get("parts") or [] if isinstance(content, dict) else []
        if not isinstance(parts, list) or any(not isinstance(part, dict) for part in parts):
            raise GeminiAPIError(f"Gemini model={self.model}: invalid content shape (stage={stage})")
        result = sanitize_invisible_unicode(
            "".join(str(part.get("text", "")) for part in parts if not part.get("thought", False))
        ).strip()
        if not result:
            raise GeminiAPIError(f"Gemini model={self.model}: empty response")
        return result


class OpenAICompatibleClient(BaseLLMClient):
    """Client gọi OpenAI hoặc endpoint tương thích chuẩn OpenAI Chat Completions."""

    def __init__(
        self,
        api_key: str,
        model: str = "gpt-4o-mini",
        base_url: str = "https://api.openai.com/v1",
        temperature: float = 0.0,
        timeout_seconds: float = 30.0,
        fail_fast_on_rate_limit: bool = False,
        extra_headers: dict[str, str] | None = None,
        max_tokens: int | None = None,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.temperature = temperature
        self.timeout_seconds = timeout_seconds
        self.fail_fast_on_rate_limit = fail_fast_on_rate_limit
        self.extra_headers = dict(extra_headers or {})
        self.max_tokens = max_tokens

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        url = f"{self.base_url}/chat/completions"
        payload: dict[str, Any] = {
            "model": self.model,
            "temperature": self.temperature,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        if self.max_tokens and self.max_tokens > 0:
            payload["max_tokens"] = self.max_tokens
        if "gpt-oss" in self.model.lower():
            effort = (os.getenv("LLM_REASONING_EFFORT") or "low").strip().lower()
            if effort in {"low", "medium", "high"}:
                payload["reasoning_effort"] = effort
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
            **self.extra_headers,
        }

        max_attempts = 1 if self.fail_fast_on_rate_limit else 4
        with httpx.Client(timeout=self.timeout_seconds) as client:
            last_exc: Exception | None = None
            for attempt in range(max_attempts):
                resp = client.post(url, json=payload, headers=headers)
                if resp.status_code == 429 and attempt < max_attempts - 1:
                    retry_after = resp.headers.get("Retry-After")
                    wait_s = float(retry_after) if (retry_after and retry_after.isdigit()) else float(2 ** (attempt + 1))
                    time.sleep(min(wait_s, 15.0))
                    continue
                try:
                    resp.raise_for_status()
                except httpx.HTTPStatusError as exc:
                    last_exc = exc
                    raise
                data = resp.json()
                break
            else:
                if last_exc:
                    raise last_exc
                data = {}

        choices = data.get("choices") or []
        if not choices:
            return ""
        return sanitize_invisible_unicode(str((choices[0].get("message") or {}).get("content", ""))).strip()


class MultiProviderFallbackLLM(BaseLLMClient):
    """Tự động xoay vòng qua nhiều model và nền tảng (Groq -> Gemini -> OpenRouter -> Cerebras).

    Khi một model bị 429 (rate limit), 404 (model không khả dụng), 503 hoặc timeout,
    client chuyển ngay sang model/nền tảng kế tiếp và đặt cooldown ngắn để tránh chờ lặp vô ích.
    """

    def __init__(self, entries: list[tuple[str, BaseLLMClient]]) -> None:
        if not entries:
            raise ValueError("MultiProviderFallbackLLM requires at least one backend")
        self.entries = entries
        self._cooldown_until: dict[str, float] = {}

    def _run_chain(
        self,
        call_fn_name: str,
        system_prompt: str,
        user_prompt: str,
        prefer_fast_models: bool = False,
    ) -> Any:
        logger = logging.getLogger(__name__)
        now = time.monotonic()
        last_exc: Exception | None = None

        # Thử trước các model không trong cooldown; nếu tất cả đang cooldown thì vẫn thử lại từ đầu.
        active = [(lbl, cli) for lbl, cli in self.entries if self._cooldown_until.get(lbl, 0.0) <= now]
        ordered = active if active else list(self.entries)
        if prefer_fast_models and len(ordered) > 1:
            fast = [e for e in ordered if ("-20b" in e[0].lower() or "-8b" in e[0].lower())]
            rest = [e for e in ordered if e not in fast]
            if fast:
                ordered = fast + rest

        for label, client in ordered:
            try:
                fn = getattr(client, call_fn_name)
                result = fn(system_prompt, user_prompt)
                if result:
                    return result
                raise GeminiAPIError(f"Empty response from {label}")
            except (GeminiAPIError, httpx.HTTPError, ValueError) as exc:
                last_exc = exc
                status_code = getattr(getattr(exc, "response", None), "status_code", None)
                msg = str(exc)
                if status_code == 404 or "HTTP 404" in msg:
                    self._cooldown_until[label] = time.monotonic() + 3600.0
                elif status_code in (429, 503) or "HTTP 429" in msg or "HTTP 503" in msg:
                    self._cooldown_until[label] = time.monotonic() + 30.0
                logger.warning("agent_llm_fallback failed=%s error=%s status=%s -> trying next", label, type(exc).__name__, status_code)
                continue

        if last_exc is not None:
            raise last_exc
        raise GeminiAPIError("All configured LLM fallback providers failed")

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        return str(self._run_chain("generate", system_prompt, user_prompt))

    def generate_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        is_light_stage = ("CITATION_VALIDATOR" in system_prompt or "phân rã câu hỏi" in system_prompt)
        res = self._run_chain("generate_json", system_prompt, user_prompt, prefer_fast_models=is_light_stage)
        return res if isinstance(res, dict) else _parse_json_object(str(res))


class LangChainLLMAdapter(BaseLLMClient):
    """Adapter cho các LangChain BaseChatModel được truyền từ bên ngoài."""

    def __init__(self, chat_model: Any) -> None:
        self.chat_model = chat_model

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        response = self.chat_model.invoke(
            [("system", system_prompt), ("human", user_prompt)]
        )
        content = getattr(response, "content", response)
        if isinstance(content, list):
            return " ".join(
                item.get("text", "") if isinstance(item, dict) else str(item)
                for item in content
            ).strip()
        return str(content).strip()


class DeterministicLegalLLM(BaseLLMClient):
    """LLM nội bộ tất định dùng cho kiểm thử, CI và chạy demo khi chưa có API key.

    Khi nhận ngữ cảnh RAG (`[Nguồn X]`), bộ sinh tổng hợp câu trả lời bám sát
    nguyên văn từng nguồn được cung cấp và từ chối nếu nguồn không liên quan.
    """

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        if "NO_RAG_BASELINE" in system_prompt:
            return (
                "Theo quy định pháp luật Việt Nam nói chung, tình huống này cần "
                "đối chiếu các quy định về dân sự, giao thông, giáo dục hoặc lao động "
                "tương ứng; tuy nhiên không có tài liệu trích xuất trực tiếp để dẫn "
                "Điều/Khoản chính xác."
            )

        if "CITATION_VALIDATOR" in system_prompt:
            return json.dumps(
                {
                    "is_valid": True,
                    "reason": "Các khẳng định pháp lý đã được đối chiếu với tài liệu nguồn.",
                    "unsupported_claims": [],
                },
                ensure_ascii=False,
            )

        sources = _parse_prompt_sources(user_prompt)
        question = _extract_question_from_prompt(user_prompt)
        if not sources:
            return (
                "Không đủ thông tin trong tài liệu để trả lời câu hỏi này "
                "do hệ thống chưa truy xuất được văn bản pháp luật phù hợp."
            )

        relevant_sources = _select_relevant_sources(question, sources)
        if not relevant_sources:
            return (
                "Không đủ thông tin trong tài liệu được cung cấp để trả lời câu hỏi này "
                "(các văn bản hiện có thuộc phạm vi Dân sự, Giao thông, Giáo dục và Lao động "
                "không chứa quy định trực tiếp cho nội dung được hỏi)."
            )

        lines: list[str] = ["Căn cứ vào các tài liệu pháp luật đã truy xuất:"]
        for idx, src in relevant_sources:
            doc_code = f" [{src['doc_code']}]" if src["doc_code"] else ""
            article_prefix = f"{src['article']}, " if src["article"] else ""
            body = re.sub(r"\s*\n+\s*", " ", src["content"]).strip()
            lines.append(
                f"- Theo {article_prefix}{src['document_name']}{doc_code} "
                f"[Nguồn {idx}]: {body}"
            )

        if len(relevant_sources) > 1:
            cited_labels = ", ".join(
                f"{src['document_name']}" + (f" [{src['doc_code']}]" if src["doc_code"] else "")
                for _, src in relevant_sources
            )
            lines.append(
                f"\nTổng hợp liên văn bản: Tình huống cần kết hợp đối chiếu đồng thời "
                f"{len(relevant_sources)} nguồn quy định ({cited_labels})."
            )

        return "\n".join(lines)


def _extract_question_from_prompt(user_prompt: str) -> str:
    match = re.search(
        r"Câu hỏi:\s*(.+?)(?:\n\s*(?:Các khía cạnh|Các tài liệu|Phản hồi kiểm tra|$))",
        user_prompt,
        flags=re.DOTALL,
    )
    if match:
        return match.group(1).strip()
    return user_prompt.strip()


def _parse_prompt_sources(user_prompt: str) -> list[tuple[int, dict[str, str]]]:
    pattern = re.compile(
        r"^\[Nguồn\s+(\d+)\]\s*(?:\(([^\n]+)\))?:\s*\n(.*?)"
        r"(?=^\[Nguồn\s+\d+\]|\n+Phản hồi kiểm tra|\n+Hãy trả lời|\Z)",
        flags=re.MULTILINE | re.DOTALL,
    )
    parsed: list[tuple[int, dict[str, str]]] = []
    for match in pattern.finditer(user_prompt):
        idx = int(match.group(1))
        meta_raw = match.group(2) or ""
        content = match.group(3).strip()

        doc_code_match = re.search(r"\[((?:DS|GT|GD|LD)0\d)\]", meta_raw)
        doc_code = doc_code_match.group(1) if doc_code_match else ""
        article_refs = extract_article_refs(meta_raw + " " + content)
        article = article_refs[0] if article_refs else ""

        doc_name = re.sub(r"Từ:\s*", "", meta_raw)
        doc_name = re.sub(r"\s*\|\s*.*$", "", doc_name).strip()
        if not doc_name:
            doc_name = "Văn bản pháp luật"

        parsed.append(
            (
                idx,
                {
                    "doc_code": doc_code,
                    "document_name": doc_name,
                    "article": article,
                    "content": content,
                },
            )
        )
    return parsed


def _select_relevant_sources(
    question: str,
    sources: list[tuple[int, dict[str, str]]],
) -> list[tuple[int, dict[str, str]]]:
    q_tokens = set(tokenize_vi(question))
    if not q_tokens:
        return sources

    # Nếu câu hỏi nhắc tên lĩnh vực/luật hoàn toàn ngoài 4 lĩnh vực dữ liệu -> từ chối
    q_norm = normalize_vi(question)
    out_of_scope_markers = (
        "thue thu nhap doanh nghiep",
        "phong chay chua chay",
        "thi thuc dau tu",
        "xuat nhap canh",
        "bo luat hinh su",
        "toi trom cap",
    )
    if any(marker in q_norm for marker in out_of_scope_markers):
        return []

    scored: list[tuple[float, tuple[int, dict[str, str]]]] = []
    for item in sources:
        src_idx, src = item
        src_tokens = set(
            tokenize_vi(f"{src['document_name']} {src['article']} {src['content']}")
        )
        overlap = len(q_tokens & src_tokens)
        ratio = overlap / max(len(q_tokens), 1)
        rank_bonus = 0.18 / max(src_idx, 1)
        score = ratio + (0.06 * overlap) + rank_bonus
        if overlap >= 2 or ratio >= 0.14:
            scored.append((score, item))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    if not scored:
        return []
    top_score = scored[0][0]
    min_keep = max(0.32, top_score * 0.55)
    selected = [item for sc, item in scored if sc >= min_keep][:4]
    return selected or [scored[0][1]]


def _csv_env_models(env_name: str, defaults: tuple[str, ...]) -> list[str]:
    raw = (os.getenv(env_name) or "").strip()
    if not raw:
        return list(defaults)
    return [m.strip() for m in raw.split(",") if m.strip()]


def create_llm_client(config: AgentConfig | None = None) -> BaseLLMClient:
    """Khởi tạo LLM client với chuỗi tự động fallback đa nền tảng:
    1. Groq (xoay model: LLM_MODEL -> llama-3.3-70b-versatile -> llama-3.1-8b-instant -> qwen/qwen3-32b)
    2. Google Gemini API (gemini-3.8-flash -> gemini-2.5-flash)
    3. OpenRouter (:free) nếu có OPENROUTER_API_KEY
    4. Cerebras nếu có CEREBRAS_API_KEY
    """
    cfg = config or AgentConfig.from_env()
    provider = cfg.resolve_provider()
    if provider == "mock":
        return DeterministicLegalLLM()

    enable_fallback = (os.getenv("LLM_ENABLE_FALLBACK", "1").strip().lower() not in {"0", "false", "no"})
    entries: list[tuple[str, BaseLLMClient]] = []
    seen_labels: set[str] = set()

    def _add(label: str, client: BaseLLMClient) -> None:
        if label not in seen_labels:
            seen_labels.add(label)
            entries.append((label, client))

    # 1. Groq / OpenAI-compatible primary + multi-key & model rotation
    raw_max_tok = (os.getenv("LLM_MAX_TOKENS") or "2048").strip()
    max_tokens = int(raw_max_tok) if raw_max_tok.isdigit() and int(raw_max_tok) > 0 else 2048

    openai_key = cfg.resolve_api_key("openai")
    groq_keys: list[str] = []
    for raw_val in (
        os.getenv("GROQ_API_KEYS") or "",
        os.getenv("GROQ_API_KEY") or "",
        openai_key if ("groq.com" in cfg.openai_base_url.lower() and openai_key) else "",
        os.getenv("GROQ_API_KEY_2") or "",
        os.getenv("GROQ_API_KEY_3") or "",
    ):
        for k in raw_val.split(","):
            k_clean = k.strip()
            if k_clean and k_clean not in groq_keys:
                groq_keys.append(k_clean)

    groq_base = "https://api.groq.com/openai/v1"
    if groq_keys:
        primary_model = cfg.resolve_model_name("openai") if provider == "openai" else None
        groq_models = _csv_env_models(
            "GROQ_FALLBACK_MODELS",
            ("openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b"),
        )
        if primary_model and not primary_model.startswith("gemini-"):
            groq_models = [primary_model, *[m for m in groq_models if m != primary_model]]
        # Xoay theo từng API key (Key 1 hết hạn mức -> tự chuyển sang Key 2, ...)
        for key_idx, gkey in enumerate(groq_keys, start=1):
            key_tag = f"groq#{key_idx}" if len(groq_keys) > 1 else "groq"
            for gm in groq_models:
                _add(
                    f"{key_tag}:{gm}",
                    OpenAICompatibleClient(
                        api_key=gkey,
                        model=gm,
                        base_url=groq_base,
                        temperature=cfg.temperature,
                        timeout_seconds=min(cfg.timeout_seconds, 18.0),
                        fail_fast_on_rate_limit=enable_fallback,
                        max_tokens=max_tokens,
                    ),
                )
    elif provider == "openai" and openai_key:
        primary_model = cfg.resolve_model_name("openai")
        _add(
            f"openai:{primary_model}",
            OpenAICompatibleClient(
                api_key=openai_key,
                model=primary_model,
                base_url=cfg.openai_base_url,
                temperature=cfg.temperature,
                timeout_seconds=cfg.timeout_seconds,
                fail_fast_on_rate_limit=enable_fallback,
                max_tokens=max_tokens,
            ),
        )

    # 2. Google Gemini API fallback
    gemini_key = cfg.resolve_api_key("gemini")
    if gemini_key:
        gemini_models = _csv_env_models(
            "GEMINI_FALLBACK_MODELS",
            ("gemini-3.8-flash", "gemini-2.5-flash"),
        )
        if provider == "gemini" and cfg.llm_model and cfg.llm_model.startswith("gemini-"):
            gemini_models = [cfg.llm_model, *[m for m in gemini_models if m != cfg.llm_model]]
        for gm in gemini_models:
            try:
                _add(
                    f"gemini:{gm}",
                    GeminiRESTClient(
                        api_key=gemini_key,
                        model=gm,
                        temperature=cfg.temperature,
                        timeout_seconds=min(cfg.timeout_seconds, 18.0),
                    ),
                )
            except ValueError:
                continue

    # 3. OpenRouter (:free) fallback (nếu có OPENROUTER_API_KEY)
    openrouter_key = (os.getenv("OPENROUTER_API_KEY") or "").strip()
    if openrouter_key:
        or_models = _csv_env_models(
            "OPENROUTER_FALLBACK_MODELS",
            ("meta-llama/llama-3.3-70b-instruct:free", "qwen/qwen3-32b:free"),
        )
        for om in or_models:
            _add(
                f"openrouter:{om}",
                OpenAICompatibleClient(
                    api_key=openrouter_key,
                    model=om,
                    base_url="https://openrouter.ai/api/v1",
                    temperature=cfg.temperature,
                    timeout_seconds=min(cfg.timeout_seconds, 18.0),
                    fail_fast_on_rate_limit=True,
                    extra_headers={"X-Title": "Legal AI Assistant"},
                ),
            )

    # 4. Cerebras fallback (nếu có CEREBRAS_API_KEY)
    cerebras_key = (os.getenv("CEREBRAS_API_KEY") or "").strip()
    if cerebras_key:
        cb_models = _csv_env_models(
            "CEREBRAS_FALLBACK_MODELS",
            ("llama-3.3-70b", "llama3.1-8b"),
        )
        for cm in cb_models:
            _add(
                f"cerebras:{cm}",
                OpenAICompatibleClient(
                    api_key=cerebras_key,
                    model=cm,
                    base_url="https://api.cerebras.ai/v1",
                    temperature=cfg.temperature,
                    timeout_seconds=min(cfg.timeout_seconds, 18.0),
                    fail_fast_on_rate_limit=True,
                ),
            )

    if not entries:
        return DeterministicLegalLLM()
    if len(entries) == 1 or not enable_fallback:
        return entries[0][1]
    return MultiProviderFallbackLLM(entries)
