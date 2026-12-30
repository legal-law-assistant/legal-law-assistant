"""Cấu hình cho Agent và Citation Validator của Legal Law Assistant."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv

load_dotenv()

ProviderType = Literal["auto", "gemini", "openai", "mock"]
PACKAGE_DIR = Path(__file__).resolve().parent
DATA_DIR = PACKAGE_DIR / "data"


def _parse_int(value: str | None, default: int) -> int:
    if value is None or not value.strip():
        return default
    try:
        return int(value)
    except ValueError:
        return default


def _parse_float(value: str | None, default: float) -> float:
    if value is None or not value.strip():
        return default
    try:
        return float(value)
    except ValueError:
        return default


@dataclass(slots=True)
class AgentConfig:
    """Cấu hình thống nhất cho Agent, Retrieval và Citation Validator."""

    llm_provider: ProviderType = "auto"
    llm_api_key: str | None = None
    google_api_key: str | None = None
    openai_api_key: str | None = None
    openai_base_url: str = "https://api.openai.com/v1"
    llm_model: str | None = None
    embedding_model: str | None = None
    temperature: float = 0.0
    timeout_seconds: float = 30.0

    qdrant_url: str | None = None
    qdrant_host: str | None = None
    qdrant_port: int = 6333
    qdrant_path: str | None = None
    qdrant_api_key: str | None = None
    qdrant_collection: str = "phap_luat"
    qdrant_config_path: Path = PACKAGE_DIR.parent / "data" / "chunks" / "qdrant_cau_hinh.json"

    top_k: int = 5
    per_issue_k: int = 3
    score_threshold: float = 0.12
    max_retries: int = 1
    enable_amendment_expansion: bool = True

    catalog_path: Path = DATA_DIR / "legal_catalog.json"
    seed_corpus_path: Path = DATA_DIR / "legal_corpus_seed.json"
    eval_dataset_path: Path = DATA_DIR / "eval_questions.json"

    @classmethod
    def from_env(cls) -> "AgentConfig":
        """Tạo cấu hình từ biến môi trường (tương thích .env.example)."""
        raw_provider = os.getenv("LLM_PROVIDER", "auto").strip().lower()
        provider: ProviderType = (
            raw_provider if raw_provider in {"auto", "gemini", "openai", "mock"} else "auto"
        )
        llm_api_key = (os.getenv("LLM_API_KEY") or "").strip() or None
        google_api_key = (os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY") or "").strip() or None
        openai_api_key = os.getenv("OPENAI_API_KEY") or None

        qdrant_url = os.getenv("QDRANT_URL") or None
        qdrant_host = os.getenv("QDRANT_HOST") or None
        qdrant_port = _parse_int(os.getenv("QDRANT_PORT"), 6333)
        qdrant_path = os.getenv("QDRANT_PATH") or None
        if not qdrant_url and qdrant_host:
            qdrant_url = f"http://{qdrant_host}:{qdrant_port}"

        return cls(
            llm_provider=provider,
            llm_api_key=llm_api_key,
            google_api_key=google_api_key,
            openai_api_key=openai_api_key,
            openai_base_url=(
                os.getenv("LLM_BASE_URL") or os.getenv("OPENAI_BASE_URL") or "https://api.openai.com/v1"
            ).rstrip("/"),
            llm_model=(os.getenv("LLM_MODEL") or "").strip() or None,
            embedding_model=os.getenv("EMBEDDING_MODEL") or None,
            temperature=_parse_float(os.getenv("LLM_TEMPERATURE"), 0.0),
            timeout_seconds=_parse_float(os.getenv("LLM_TIMEOUT_SECONDS"), 30.0),
            qdrant_url=qdrant_url,
            qdrant_host=qdrant_host,
            qdrant_port=qdrant_port,
            qdrant_path=qdrant_path,
            qdrant_api_key=os.getenv("QDRANT_API_KEY") or None,
            qdrant_collection=os.getenv("QDRANT_COLLECTION", "phap_luat") or "phap_luat",
            top_k=_parse_int(os.getenv("AGENT_TOP_K"), 5),
            per_issue_k=_parse_int(os.getenv("AGENT_PER_ISSUE_K"), 3),
            score_threshold=_parse_float(os.getenv("AGENT_SCORE_THRESHOLD"), 0.12),
            max_retries=max(0, min(1, _parse_int(os.getenv("AGENT_MAX_RETRIES"), 1))),
        )

    def resolve_provider(self) -> Literal["gemini", "openai", "mock"]:
        """Xác định nhà cung cấp LLM thực tế dựa trên cấu hình và API key."""
        if self.llm_provider == "mock":
            return "mock"
        if self.llm_provider == "gemini":
            return "gemini" if (self.google_api_key or self.llm_api_key) else "mock"
        if self.llm_provider == "openai":
            return "openai" if (self.openai_api_key or self.llm_api_key) else "mock"

        if self.google_api_key:
            return "gemini"
        if self.openai_api_key:
            return "openai"
        if self.llm_api_key:
            if self.llm_api_key.startswith("AIza"):
                return "gemini"
            return "openai"
        return "mock"

    def resolve_api_key(self, provider: Literal["gemini", "openai", "mock"]) -> str | None:
        if provider == "gemini":
            return self.google_api_key or self.llm_api_key
        if provider == "openai":
            return self.openai_api_key or self.llm_api_key
        return None

    def resolve_model_name(self, provider: Literal["gemini", "openai", "mock"]) -> str:
        if self.llm_model:
            return self.llm_model.strip().removeprefix("models/") if provider == "gemini" else self.llm_model.strip()
        if provider == "gemini":
            return "gemini-2.5-flash"
        if provider == "openai":
            return "gpt-4o-mini"
        return "deterministic-legal-mock"
