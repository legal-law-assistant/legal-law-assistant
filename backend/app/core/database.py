from __future__ import annotations

import json
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Generator

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, create_engine, inspect, select, text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from backend.app.core.config import PROJECT_ROOT, get_settings


class Base(DeclarativeBase):
    pass


class UserORM(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), default="user", index=True)  # user | admin
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class RevokedTokenORM(Base):
    __tablename__ = "revoked_tokens"

    jti: Mapped[str] = mapped_column(String(64), primary_key=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )


class QueryHistoryORM(Base):
    __tablename__ = "query_history"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    conversation_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    user_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    answer: Mapped[str] = mapped_column(Text, nullable=False)
    analysis_json: Mapped[str] = mapped_column(Text, default="[]")
    citations_json: Mapped[str] = mapped_column(Text, default="[]")
    citation_status: Mapped[str] = mapped_column(String(32), default="UNVERIFIED", index=True)
    self_correction_json: Mapped[str] = mapped_column(Text, default="{}")
    pipeline_trace_json: Mapped[str] = mapped_column(Text, default="[]")
    structured_result_json: Mapped[str] = mapped_column(Text, default="{}")
    is_mock: Mapped[bool] = mapped_column(Boolean, default=True)
    app_mode: Mapped[str] = mapped_column(String(16), default="demo")
    processing_time_ms: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )


class CitationRecordORM(Base):
    __tablename__ = "citation_records"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    request_id: Mapped[str] = mapped_column(String(64), index=True)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    claim: Mapped[str] = mapped_column(Text, nullable=False)
    document_name: Mapped[str] = mapped_column(String(255), nullable=False)
    document_number: Mapped[str | None] = mapped_column(String(128), nullable=True)
    article: Mapped[str | None] = mapped_column(String(64), nullable=True)
    clause: Mapped[str | None] = mapped_column(String(64), nullable=True)
    point: Mapped[str | None] = mapped_column(String(64), nullable=True)
    evidence: Mapped[str] = mapped_column(Text, default="")
    validation_status: Mapped[str] = mapped_column(String(32), default="UNVERIFIED", index=True)
    validation_reason: Mapped[str] = mapped_column(Text, default="")
    relevance_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_mock: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )


class SavedItemORM(Base):
    """Lưu trữ văn bản yêu thích, điều khoản đã lưu, câu trả lời đã lưu cho User Portal."""

    __tablename__ = "saved_items"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    item_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # document | clause | answer
    target_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    subtitle: Mapped[str | None] = mapped_column(String(512), nullable=True)
    content: Mapped[str] = mapped_column(Text, default="")
    metadata_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )


class ChatFeedbackORM(Base):
    """Đánh giá chất lượng câu trả lời từ người dùng."""

    __tablename__ = "chat_feedback"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    request_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    user_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)  # 1..5
    helpful: Mapped[bool] = mapped_column(Boolean, default=True)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )


class AgentRunLogORM(Base):
    """Nhật ký thực thi từng bước của Agent phục vụ Admin Portal."""

    __tablename__ = "agent_run_logs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    request_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    conversation_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    user_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    stages_json: Mapped[str] = mapped_column(Text, default="[]")
    overall_status: Mapped[str] = mapped_column(String(32), default="UNVERIFIED", index=True)
    self_correction_attempts: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    is_mock: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )


class ActivityLogORM(Base):
    """Nhật ký hoạt động người dùng & quản trị viên (không tự ý xóa khi cập nhật dữ liệu)."""

    __tablename__ = "activity_logs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    username: Mapped[str] = mapped_column(String(128), default="anonymous")
    action: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    resource: Mapped[str] = mapped_column(String(128), default="system")
    target_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    result_status: Mapped[str] = mapped_column(String(32), default="success")
    detail: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )


class TestRunReportORM(Base):
    """Lưu kết quả chạy kiểm thử thực tế (Pytest / API / RAG / Agent / Citation / Versioning / E2E)."""

    __tablename__ = "test_run_reports"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    suite_name: Mapped[str] = mapped_column(String(128), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    total: Mapped[int] = mapped_column(Integer, default=0)
    passed: Mapped[int] = mapped_column(Integer, default=0)
    failed: Mapped[int] = mapped_column(Integer, default=0)
    skipped: Mapped[int] = mapped_column(Integer, default=0)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(32), default="passed")
    output_summary: Mapped[str] = mapped_column(Text, default="")
    results_json: Mapped[str] = mapped_column(Text, default="[]")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )


class EvaluationRunORM(Base):
    __tablename__ = "evaluation_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    run_mode: Mapped[str] = mapped_column(String(16), default="demo")
    is_mock: Mapped[bool] = mapped_column(Boolean, default=True)
    dataset_size: Mapped[int] = mapped_column(Integer, default=0)
    summary_note: Mapped[str] = mapped_column(Text, default="")
    results_json: Mapped[str] = mapped_column(Text, default="[]")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )


class LegalDocumentORM(Base):
    """
    Lưu trữ chuẩn hóa metadata văn bản pháp luật thật.
    Phân biệt rõ:
    - Phiên bản dữ liệu (current_version_id, current_version_number, version_count)
    - Hiệu lực pháp lý (issue_date, effective_date, expiry_date, status)
    """

    __tablename__ = "legal_documents"

    document_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    title: Mapped[str] = mapped_column(String(512), nullable=False, index=True)
    document_number: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    document_type: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    issuing_authority: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    issue_date: Mapped[str | None] = mapped_column(String(32), nullable=True)
    effective_date: Mapped[str | None] = mapped_column(String(32), nullable=True)
    expiry_date: Mapped[str | None] = mapped_column(String(32), nullable=True)
    status: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    source: Mapped[str | None] = mapped_column(String(512), nullable=True)
    file_path: Mapped[str] = mapped_column(String(1024), nullable=False, index=True)
    checksum: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    current_version_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    current_version_number: Mapped[int] = mapped_column(Integer, default=1)
    version_count: Mapped[int] = mapped_column(Integer, default=1)
    uploaded_by: Mapped[str] = mapped_column(String(128), default="system")
    chunk_count: Mapped[int] = mapped_column(Integer, default=0)
    qdrant_sync_status: Mapped[str] = mapped_column(String(32), default="pending", index=True)
    qdrant_synced_chunks: Mapped[int] = mapped_column(Integer, default=0)
    embedding_model: Mapped[str | None] = mapped_column(String(255), nullable=True)
    qdrant_collection: Mapped[str | None] = mapped_column(String(128), nullable=True)
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False)
    review_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    ingestion_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )


class DocumentVersionORM(Base):
    """
    Quản lý phiên bản dữ liệu bất biến cho từng văn bản pháp luật (Version 1, Version 2...).
    Trạng thái: PENDING | PROCESSING | ACTIVE | SUPERSEDED | FAILED | ARCHIVED
    Tuyệt đối không ghi đè file vật lý cũ hoặc xóa phiên bản cũ khi cập nhật / khôi phục.
    """

    __tablename__ = "document_versions"

    version_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    document_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("legal_documents.document_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    version_label: Mapped[str] = mapped_column(String(32), nullable=False)  # "Version 1", "Version 2"...
    status: Mapped[str] = mapped_column(String(32), default="PENDING", index=True)
    file_name: Mapped[str] = mapped_column(String(512), nullable=False)
    original_file_name: Mapped[str | None] = mapped_column(String(512), nullable=True)
    storage_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    original_storage_path: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    checksum: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    raw_file_checksum: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    document_number: Mapped[str | None] = mapped_column(String(128), nullable=True)
    document_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    issuing_authority: Mapped[str | None] = mapped_column(String(255), nullable=True)
    issue_date: Mapped[str | None] = mapped_column(String(32), nullable=True)
    effective_date: Mapped[str | None] = mapped_column(String(32), nullable=True)
    expiry_date: Mapped[str | None] = mapped_column(String(32), nullable=True)
    legal_status: Mapped[str | None] = mapped_column(String(128), nullable=True)
    source: Mapped[str | None] = mapped_column(String(512), nullable=True)
    change_note: Mapped[str] = mapped_column(Text, default="")
    change_summary_json: Mapped[str] = mapped_column(Text, default="{}")
    chunk_count: Mapped[int] = mapped_column(Integer, default=0)
    qdrant_sync_status: Mapped[str] = mapped_column(String(32), default="pending")
    qdrant_synced_chunks: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    uploaded_by_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    uploaded_by_name: Mapped[str] = mapped_column(String(128), default="system")
    restored_from_version_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )
    activated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class LegalChunkORM(Base):
    """Lưu trữ nguyên văn từng chunk theo cấu trúc Phần/Chương/Mục/Điều/Khoản/Điểm gắn với version_id."""

    __tablename__ = "legal_chunks"

    chunk_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    document_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("legal_documents.document_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    version_number: Mapped[int] = mapped_column(Integer, default=1, index=True)
    is_active_version: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    chunk_index: Mapped[int] = mapped_column(Integer, default=0, index=True)
    document_number: Mapped[str | None] = mapped_column(String(128), nullable=True)
    document_title: Mapped[str] = mapped_column(String(512), nullable=False)
    part: Mapped[str | None] = mapped_column(String(255), nullable=True)
    chapter: Mapped[str | None] = mapped_column(String(255), nullable=True)
    section: Mapped[str | None] = mapped_column(String(255), nullable=True)
    article: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    clause: Mapped[str | None] = mapped_column(String(64), nullable=True)
    point: Mapped[str | None] = mapped_column(String(64), nullable=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str | None] = mapped_column(String(512), nullable=True)
    page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    effective_date: Mapped[str | None] = mapped_column(String(32), nullable=True)
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False)


class IngestionLogORM(Base):
    """Nhật ký tiếp nhận, xử lý, tạo phiên bản, khôi phục, trùng lặp và lỗi khi nạp văn bản pháp luật."""

    __tablename__ = "ingestion_logs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    file_path: Mapped[str] = mapped_column(String(1024), nullable=False, index=True)
    document_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    version_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    actor_username: Mapped[str] = mapped_column(String(128), default="system")
    action: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    checksum: Mapped[str | None] = mapped_column(String(128), nullable=True)
    chunk_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )


class SoftwareReleaseORM(Base):
    """
    Quản lý phiên bản phần mềm (Software Version theo Semantic Versioning MAJOR.MINOR.PATCH).
    Tách biệt hoàn toàn với phiên bản dữ liệu văn bản pháp luật (Data Version).
    """

    __tablename__ = "software_releases"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    version: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    git_tag: Mapped[str] = mapped_column(String(64), nullable=False)
    release_date: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="")
    new_features_json: Mapped[str] = mapped_column(Text, default="[]")
    bug_fixes_json: Mapped[str] = mapped_column(Text, default="[]")
    breaking_changes_json: Mapped[str] = mapped_column(Text, default="[]")
    previous_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    is_current: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_by: Mapped[str] = mapped_column(String(128), default="system")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )


def _create_db_engine():
    settings = get_settings()
    if settings.database_url.startswith("sqlite"):
        from sqlalchemy import event

        eng = create_engine(
            settings.database_url,
            future=True,
            connect_args={"check_same_thread": False, "timeout": 30},
        )

        @event.listens_for(eng, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            try:
                cursor.execute("PRAGMA journal_mode=WAL")
                cursor.execute("PRAGMA synchronous=NORMAL")
                cursor.execute("PRAGMA busy_timeout=30000")
            finally:
                cursor.close()

        return eng
    import os
    from sqlalchemy.pool import NullPool

    is_serverless = bool(os.getenv("VERCEL") or os.getenv("AWS_LAMBDA_FUNCTION_NAME"))
    if is_serverless:
        # Tránh giữ connection nhàn rỗi trên serverless dẫn đến FATAL: EMAXCONNSESSION (limit 15 ở Supabase Session Pooler)
        return create_engine(
            settings.database_url,
            future=True,
            poolclass=NullPool,
        )
    return create_engine(
        settings.database_url,
        future=True,
        pool_size=2,
        max_overflow=3,
        pool_pre_ping=True,
        pool_recycle=300,
    )


engine = _create_db_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def _ensure_additive_columns(target_engine) -> None:
    """Bổ sung an toàn các cột mới cho bảng đã tồn tại trên SQLite/PostgreSQL mà không làm mất dữ liệu cũ."""
    insp = inspect(target_engine)
    table_names = set(insp.get_table_names())
    is_postgres = target_engine.dialect.name == "postgresql"
    bool_true = "TRUE" if is_postgres else "1"

    def _add_if_missing(conn, table: str, existing: set[str], col: str, ddl: str) -> None:
        if col not in existing:
            conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}"))

    with target_engine.begin() as conn:
        if "query_history" in table_names:
            cols = {c["name"] for c in insp.get_columns("query_history")}
            _add_if_missing(conn, "query_history", cols, "user_id", "VARCHAR(64)")
            _add_if_missing(conn, "query_history", cols, "structured_result_json", "TEXT DEFAULT '{}'")

        if "legal_documents" in table_names:
            cols = {c["name"] for c in insp.get_columns("legal_documents")}
            _add_if_missing(conn, "legal_documents", cols, "current_version_id", "VARCHAR(64)")
            _add_if_missing(conn, "legal_documents", cols, "current_version_number", "INTEGER DEFAULT 1")
            _add_if_missing(conn, "legal_documents", cols, "version_count", "INTEGER DEFAULT 1")
            _add_if_missing(conn, "legal_documents", cols, "uploaded_by", "VARCHAR(128) DEFAULT 'system'")

        if "legal_chunks" in table_names:
            cols = {c["name"] for c in insp.get_columns("legal_chunks")}
            _add_if_missing(conn, "legal_chunks", cols, "version_id", "VARCHAR(64)")
            _add_if_missing(conn, "legal_chunks", cols, "version_number", "INTEGER DEFAULT 1")
            _add_if_missing(conn, "legal_chunks", cols, "is_active_version", f"BOOLEAN DEFAULT {bool_true}")

        if "activity_logs" in table_names:
            cols = {c["name"] for c in insp.get_columns("activity_logs")}
            _add_if_missing(conn, "activity_logs", cols, "target_id", "VARCHAR(128)")
            _add_if_missing(conn, "activity_logs", cols, "result_status", "VARCHAR(32) DEFAULT 'success'")

        if "ingestion_logs" in table_names:
            cols = {c["name"] for c in insp.get_columns("ingestion_logs")}
            _add_if_missing(conn, "ingestion_logs", cols, "version_id", "VARCHAR(64)")
            _add_if_missing(conn, "ingestion_logs", cols, "actor_username", "VARCHAR(128) DEFAULT 'system'")


def seed_default_users(db: Session) -> None:
    """Khởi tạo tài khoản quản trị viên từ ADMIN_EMAIL/ADMIN_PASSWORD nếu chưa có (chạy nhiều lần không tạo trùng)."""
    from backend.app.core.security import hash_password

    settings = get_settings()
    now = datetime.now(timezone.utc)
    admin_email = settings.default_admin_email.lower()
    user_email = settings.default_user_email.lower()

    existing_admin = db.execute(select(UserORM).where(UserORM.email == admin_email)).scalar_one_or_none()
    if existing_admin is None:
        admin_id = f"USR-ADMIN-{uuid.uuid5(uuid.NAMESPACE_DNS, admin_email).hex[:6].upper()}"
        db.add(
            UserORM(
                id=admin_id,
                username="admin" if db.execute(select(UserORM).where(UserORM.username == "admin")).scalar_one_or_none() is None else admin_email.split("@")[0],
                email=admin_email,
                full_name="Quản trị viên hệ thống Legal AI",
                password_hash=hash_password(settings.default_admin_password),
                role="admin",
                is_active=True,
                created_at=now,
            )
        )

    existing_user = db.execute(select(UserORM).where(UserORM.email == user_email)).scalar_one_or_none()
    if existing_user is None and db.query(UserORM).count() == 0:
        user_id = f"USR-DEMO-{uuid.uuid5(uuid.NAMESPACE_DNS, user_email).hex[:6].upper()}"
        db.add(
            UserORM(
                id=user_id,
                username="sinhvien",
                email=user_email,
                full_name="Người dùng tra cứu (Sinh viên)",
                password_hash=hash_password(settings.default_user_password),
                role="user",
                is_active=True,
                created_at=now,
            )
        )
    db.commit()


def backfill_existing_document_versions(db: Session) -> None:
    """
    Khởi tạo an toàn bản ghi Version 1 (ACTIVE) cho các văn bản pháp luật đã tồn tại trong CSDL
    mà chưa có bản ghi trong bảng document_versions, đồng thời tạo bản sao lưu bất biến trên đĩa.
    Không xóa hay thay đổi bất kỳ tệp gốc nào trong data/legal_documents/.
    """
    settings = get_settings()
    docs = db.execute(select(LegalDocumentORM)).scalars().all()
    if not docs:
        return

    changed = False
    for doc in docs:
        existing_vers = db.execute(
            select(DocumentVersionORM)
            .where(DocumentVersionORM.document_id == doc.document_id)
            .order_by(DocumentVersionORM.version_number)
        ).scalars().all()

        if existing_vers:
            active_ver = next((v for v in existing_vers if v.status == "ACTIVE"), existing_vers[-1])
            if doc.current_version_id != active_ver.version_id or doc.version_count != len(existing_vers):
                doc.current_version_id = active_ver.version_id
                doc.current_version_number = active_ver.version_number
                doc.version_count = len(existing_vers)
                if not doc.version:
                    doc.version = active_ver.version_label
                changed = True
            continue

        ver_id = f"{doc.document_id}-V001"
        src_candidate = PROJECT_ROOT / doc.file_path
        storage_rel = doc.file_path
        file_size = 0
        file_name = Path(doc.file_path).name

        if src_candidate.exists() and src_candidate.is_file():
            file_size = src_candidate.stat().st_size
            ver_dir = settings.legal_versions_dir / doc.document_id
            ver_dir.mkdir(parents=True, exist_ok=True)
            snap_file = ver_dir / f"v1_{file_name}"
            if not snap_file.exists():
                shutil.copy2(src_candidate, snap_file)
            try:
                storage_rel = snap_file.resolve().relative_to(PROJECT_ROOT.resolve()).as_posix()
            except ValueError:
                storage_rel = snap_file.as_posix()

        ver_status = "ACTIVE" if doc.chunk_count > 0 else "FAILED"
        now = doc.ingestion_date or datetime.now(timezone.utc)
        ver_row = DocumentVersionORM(
            version_id=ver_id,
            document_id=doc.document_id,
            version_number=1,
            version_label="Version 1",
            status=ver_status,
            file_name=file_name,
            original_file_name=file_name,
            storage_path=storage_rel,
            original_storage_path=doc.file_path,
            checksum=doc.checksum,
            raw_file_checksum=doc.checksum,
            file_size_bytes=file_size,
            title=doc.title,
            document_number=doc.document_number,
            document_type=doc.document_type,
            issuing_authority=doc.issuing_authority,
            issue_date=doc.issue_date,
            effective_date=doc.effective_date,
            expiry_date=doc.expiry_date,
            legal_status=doc.status,
            source=doc.source,
            change_note="Khởi tạo Version 1 bất biến từ kho dữ liệu văn bản pháp luật gốc.",
            change_summary_json=json.dumps({"initial_chunks": doc.chunk_count}, ensure_ascii=False),
            chunk_count=doc.chunk_count,
            qdrant_sync_status=doc.qdrant_sync_status,
            qdrant_synced_chunks=doc.qdrant_synced_chunks,
            error_message=doc.last_error,
            uploaded_by_name=doc.uploaded_by or "system",
            created_at=now,
            activated_at=now if ver_status == "ACTIVE" else None,
        )
        db.add(ver_row)

        doc.current_version_id = ver_id
        doc.current_version_number = 1
        doc.version_count = 1
        doc.version = doc.version or "Version 1"
        if not doc.uploaded_by:
            doc.uploaded_by = "system"

        chunk_rows = db.execute(
            select(LegalChunkORM).where(LegalChunkORM.document_id == doc.document_id)
        ).scalars().all()
        for ch in chunk_rows:
            if not ch.version_id:
                ch.version_id = ver_id
                ch.version_number = 1
                ch.is_active_version = True
        changed = True

    if changed:
        db.commit()


def seed_default_software_releases(db: Session) -> None:
    """Khởi tạo lịch sử phát hành phần mềm chuẩn Semantic Versioning (1.0.0) nếu bảng đang trống."""
    if db.query(SoftwareReleaseORM).count() > 0:
        return

    releases = [
        SoftwareReleaseORM(
            id="REL-0.5.0",
            version="0.5.0",
            git_tag="v0.5.0",
            release_date="2026-11-20",
            title="Khởi tạo nền tảng RAG & Chia nhỏ văn bản pháp luật",
            summary="Xây dựng pipeline tiếp nhận văn bản pháp luật Việt Nam, chia chunk theo Phần/Chương/Mục/Điều/Khoản/Điểm và đồng bộ Qdrant.",
            new_features_json=json.dumps(
                [
                    "Bộ phân tích và chia nhỏ văn bản pháp luật bảo toàn 100% nội dung gốc.",
                    "Tích hợp mô hình embedding tiếng Việt đa ngôn ngữ và Qdrant Vector Database.",
                    "Tách biệt hoàn toàn bộ câu hỏi đánh giá (269 câu hỏi) khỏi kho vector Qdrant.",
                ],
                ensure_ascii=False,
            ),
            bug_fixes_json=json.dumps(["Loại bỏ các dòng mục lục (TOC) khi đọc tệp .docx bộ câu hỏi."], ensure_ascii=False),
            breaking_changes_json="[]",
            previous_version=None,
            is_current=False,
            created_by="Nhóm phát triển Legal AI",
        ),
        SoftwareReleaseORM(
            id="REL-0.9.0",
            version="0.9.0",
            git_tag="v0.9.0",
            release_date="2026-11-27",
            title="Bổ sung Multi-Agent, Citation Validator 6 tiêu chí & Hai cổng User/Admin",
            summary="Tích hợp điều phối LangGraph Agent, vòng lặp Self-Correction, xác thực JWT/RBAC và tách biệt giao diện User Portal / Admin Portal.",
            new_features_json=json.dumps(
                [
                    "Kiểm tra trích dẫn thực tế 6 tiêu chí kết hợp Rule-based và LLM hook.",
                    "Tự động chuyển đổi thư mục văn bản (.doc, .docx, .pdf) sang UTF-8 chuẩn RAG.",
                    "Xác thực người dùng JWT, thu hồi token và phân quyền RBAC USER/ADMIN.",
                ],
                ensure_ascii=False,
            ),
            bug_fixes_json=json.dumps(
                [
                    "Xử lý đồng bộ nền Qdrant khi khởi động và bật chế độ WAL cho SQLite.",
                    "Bổ sung endpoint đồng bộ lại các văn bản lỗi kết nối Qdrant.",
                ],
                ensure_ascii=False,
            ),
            breaking_changes_json="[]",
            previous_version="0.5.0",
            is_current=False,
            created_by="Nhóm phát triển Legal AI",
        ),
        SoftwareReleaseORM(
            id="REL-1.0.0",
            version="1.0.0",
            git_tag="v1.0.0",
            release_date="2026-12-01",
            title="Bản phát hành hoàn chỉnh đầu tiên (Production-Ready Release 1.0.0)",
            summary="Hoàn thiện hệ thống Quản lý Phiên bản Dữ liệu bất biến (Data Versioning), tích hợp RAG theo phiên bản & thời điểm hiệu lực, Quản lý Phiên bản Phần mềm và đủ 10 phân hệ quản trị Admin.",
            new_features_json=json.dumps(
                [
                    "Hệ thống Data Versioning bất biến (Version 1, Version 2...) với trạng thái PENDING/PROCESSING/ACTIVE/SUPERSEDED/FAILED/ARCHIVED.",
                    "So sánh khác biệt (Diff) giữa các phiên bản, tải xuống phiên bản cũ và khôi phục (Rollback) không xóa phiên bản mới.",
                    "Truy xuất RAG/Qdrant nhận biết phiên bản đang kích hoạt (ACTIVE) và lọc theo thời điểm hiệu lực pháp lý (as_of_date).",
                    "Câu trả lời pháp lý cấu trúc 6 phần chuẩn kèm trạng thái PASS / FAIL / NEEDS_REVIEW / UNVERIFIED.",
                    "Tách biệt hoàn toàn Quản lý Phiên bản Phần mềm (SemVer 1.0.0 + CHANGELOG.md) và Phiên bản Dữ liệu pháp luật.",
                ],
                ensure_ascii=False,
            ),
            bug_fixes_json=json.dumps(
                [
                    "Khắc phục việc ghi đè tệp vật lý gốc khi cập nhật văn bản pháp luật.",
                    "Khóa chặt phân quyền RBAC trên các API ghi dữ liệu và cô lập lịch sử cá nhân theo từng tài khoản.",
                ],
                ensure_ascii=False,
            ),
            breaking_changes_json="[]",
            previous_version="0.9.0",
            is_current=True,
            created_by="Nhóm phát triển Legal AI",
        ),
    ]
    for rel in releases:
        db.add(rel)
    db.commit()


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    _ensure_additive_columns(engine)
    with SessionLocal() as db:
        seed_default_users(db)
        backfill_existing_document_versions(db)
        seed_default_software_releases(db)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
