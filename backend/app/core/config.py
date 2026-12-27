from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env", override=False)


def resolve_database_url(
    *,
    app_env: str | None = None,
    database_url_env: str | None = None,
    supabase_db_url_env: str | None = None,
    is_vercel_prod: bool | None = None,
) -> str:
    """
    Phân biệt Database ứng dụng (`DATABASE_URL`) và Database truy xuất pháp luật (`SUPABASE_DB_URL`).
    - Production: BẮT BUỘC PostgreSQL bền vững (`DATABASE_URL` hoặc `SUPABASE_DB_URL`),
      TUYỆT ĐỐI KHÔNG fallback SQLite `/tmp`.
    - Local / Test: cho phép SQLite khi chưa cấu hình PostgreSQL.
    """
    env_name = (app_env if app_env is not None else os.getenv("APP_ENV", "development")).strip().lower()
    vercel_env = (os.getenv("VERCEL_ENV") or "").strip().lower()
    prod_mode = env_name == "production" or (is_vercel_prod if is_vercel_prod is not None else vercel_env == "production")

    raw_app = (database_url_env if database_url_env is not None else os.getenv("DATABASE_URL") or "").strip()
    raw_supa = (supabase_db_url_env if supabase_db_url_env is not None else os.getenv("SUPABASE_DB_URL") or "").strip()
    chosen = raw_app or raw_supa
    if chosen:
        if chosen.startswith("postgres://"):
            chosen = chosen.replace("postgres://", "postgresql://", 1)
        if prod_mode and chosen.startswith("sqlite"):
            raise RuntimeError(
                "Cấu hình Production không cho phép sử dụng SQLite. Vui lòng thiết lập DATABASE_URL (PostgreSQL)."
            )
        return chosen

    if prod_mode:
        raise RuntimeError(
            "Thiếu DATABASE_URL / SUPABASE_DB_URL trong môi trường Production. "
            "Hệ thống không tự fallback sang SQLite /tmp để tránh mất dữ liệu."
        )
    if os.getenv("VERCEL"):
        return "sqlite:////tmp/legal_assistant.db"
    return f"sqlite:///{(PROJECT_ROOT / 'data' / 'legal_assistant.db').as_posix()}"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "LEGAL ASSISTANT"
    app_full_name: str = "Trợ lý tra cứu pháp luật sử dụng RAG, Agent và cơ chế tự kiểm tra trích dẫn"
    app_env: str = os.getenv("APP_ENV", "development")  # development | production
    software_version: str = os.getenv("SOFTWARE_VERSION", "1.0.0")
    app_mode: str = (
        os.getenv("APP_MODE")
        or (
            "live"
            if (os.getenv("LLM_API_KEY") or os.getenv("GOOGLE_API_KEY"))
            and bool((os.getenv("QDRANT_URL") or "").strip())
            else "demo"
        )
    )  # demo | live
    app_host: str = "0.0.0.0"
    app_port: int = 8000

    # Authentication & RBAC (bắt buộc cấu hình qua env trong production)
    jwt_secret_key: str = os.getenv("JWT_SECRET_KEY") or os.getenv("SECRET_KEY") or ""
    jwt_expire_minutes: int = int(os.getenv("JWT_EXPIRE_MINUTES", "720"))
    default_admin_email: str = os.getenv("ADMIN_EMAIL") or os.getenv("DEFAULT_ADMIN_EMAIL") or "admin@legalai.vn"
    default_admin_password: str = os.getenv("ADMIN_PASSWORD") or os.getenv("DEFAULT_ADMIN_PASSWORD") or ""
    default_user_email: str = os.getenv("DEFAULT_USER_EMAIL", "user@legalai.vn")
    default_user_password: str = os.getenv("DEFAULT_USER_PASSWORD", "")

    # Database ứng dụng (users, history, saved, feedback, stats) tách biệt với Database truy xuất pháp luật
    database_url: str = resolve_database_url()
    legal_retrieval_db_url: str = (os.getenv("SUPABASE_DB_URL") or "").strip()

    # Vector DB (Qdrant): auto | remote | local (on Vercel use /tmp/qdrant_storage)
    qdrant_mode: str = os.getenv("QDRANT_MODE", "auto")
    qdrant_url: str = os.getenv("QDRANT_URL", "http://localhost:6333")
    qdrant_api_key: str = os.getenv("QDRANT_API_KEY", "")
    qdrant_collection: str = os.getenv("QDRANT_COLLECTION", "vietnam_legal_docs")
    qdrant_local_path: str = os.getenv(
        "QDRANT_LOCAL_PATH",
        "/tmp/qdrant_storage" if os.getenv("VERCEL") else str(PROJECT_ROOT / "data" / "qdrant_storage"),
    )

    # LLM & Embedding (never hardcode API keys)
    llm_provider: str = os.getenv("LLM_PROVIDER") or ("gemini" if os.getenv("GOOGLE_API_KEY") else "openai_compatible")
    llm_model: str = os.getenv("LLM_MODEL", "gemini-3.1-flash-lite")
    llm_base_url: str = os.getenv("LLM_BASE_URL", "")
    llm_api_key: str = os.getenv("LLM_API_KEY") or os.getenv("GOOGLE_API_KEY") or ""
    embedding_model: str = os.getenv(
        "EMBEDDING_MODEL",
        "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
    )

    # Upload validation limits
    max_upload_size_mb: int = int(os.getenv("MAX_UPLOAD_SIZE_MB", "50"))

    # Tự động quét thư mục văn bản pháp luật khi khởi động
    auto_scan_on_startup: bool = os.getenv("AUTO_SCAN_ON_STARTUP", "true").strip().lower() not in {"0", "false", "no"}

    # Agent self-correction limit
    max_self_correction_attempts: int = 2
    cors_origins: str = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000,http://localhost:8000,http://127.0.0.1:8000",
    )

    @property
    def data_dir(self) -> Path:
        return PROJECT_ROOT / "data"

    @property
    def questions_dir(self) -> Path:
        return self.data_dir / "questions"

    @property
    def legal_documents_dir(self) -> Path:
        root_docs = self.data_dir / "legal_documents"
        if root_docs.exists() and any(p.suffix.lower() in {".txt", ".json"} for p in root_docs.iterdir() if p.is_file()):
            return root_docs
        bundled = Path(__file__).resolve().parents[2] / "data_bundle" / "legal_documents"
        if bundled.exists() and any(p.suffix.lower() in {".txt", ".json"} for p in bundled.iterdir() if p.is_file()):
            return bundled
        return root_docs

    @property
    def legal_versions_dir(self) -> Path:
        return self.data_dir / "legal_document_versions"


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    if settings.app_env.lower() == "production":
        missing = [
            name
            for name, val in [
                ("JWT_SECRET_KEY", settings.jwt_secret_key),
                ("DEFAULT_ADMIN_PASSWORD", settings.default_admin_password),
                ("DEFAULT_USER_PASSWORD", settings.default_user_password),
            ]
            if not (val or "").strip()
        ]
        if missing:
            raise RuntimeError(f"Thiếu biến môi trường bắt buộc trong production: {', '.join(missing)}")
    else:
        if not settings.jwt_secret_key.strip():
            settings.jwt_secret_key = "dev-only-jwt-secret-not-for-production"
        if not settings.default_admin_password.strip():
            settings.default_admin_password = "Admin@123"
        if not settings.default_user_password.strip():
            settings.default_user_password = "User@123"
    for _dir in (settings.questions_dir, settings.legal_documents_dir, settings.legal_versions_dir):
        try:
            _dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
    return settings
