"""Regression test suite for Production QA Fixes (QA-01 through QA-11).

Isolated from Production DB using temporary SQLite database.
"""
from __future__ import annotations

import os
import tempfile
from datetime import date

import pytest
from pydantic import ValidationError

from backend.schemas import AskRequest
from backend.services.team_bridge import (
    invalidate_retrieval_cache,
    is_item_effective_on,
    resolve_item_dates,
    validate_as_of_date,
)


def test_qa01_as_of_date_schema_validation():
    assert AskRequest(question="Quy định nghỉ phép năm?").as_of_date is None
    assert AskRequest(question="Quy định nghỉ phép năm?", as_of_date="").as_of_date is None
    assert AskRequest(question="Quy định nghỉ phép năm?", as_of_date="2025-01-01").as_of_date == "2025-01-01"

    with pytest.raises(ValidationError):
        AskRequest(question="Quy định nghỉ phép năm?", as_of_date="2025-99-99")
    with pytest.raises(ValidationError):
        AskRequest(question="Quy định nghỉ phép năm?", as_of_date="01/01/2025")
    with pytest.raises(ValueError):
        validate_as_of_date("not-a-date")


def test_qa01_effective_date_vs_issue_date_boundaries():
    # Nghị định 168/2024/NĐ-CP: ban hành 2024-12-26, hiệu lực 2025-01-01
    doc168 = {"document_number": "168/2024/NĐ-CP", "ngay_ban_hanh": "2024-12-26"}
    issue_d, eff_d, exp_d = resolve_item_dates(doc168)
    assert issue_d == date(2024, 12, 26)
    assert eff_d == date(2025, 1, 1)
    assert exp_d is None

    # Trước ngày hiệu lực (kể cả sau ngày ban hành) -> KHÔNG có hiệu lực
    assert not is_item_effective_on(doc168, date(2024, 12, 27))
    assert not is_item_effective_on(doc168, date(2024, 12, 31))
    # Đúng ngày hiệu lực và sau ngày hiệu lực -> CÓ hiệu lực
    assert is_item_effective_on(doc168, date(2025, 1, 1))
    assert is_item_effective_on(doc168, date(2025, 6, 15))

    # Nghị định 100/2019/NĐ-CP: hiệu lực đến 2024-12-31
    doc100 = {"document_number": "100/2019/NĐ-CP"}
    assert is_item_effective_on(doc100, date(2024, 6, 1))
    assert is_item_effective_on(doc100, date(2024, 12, 31))
    assert not is_item_effective_on(doc100, date(2025, 1, 1))

    invalidate_retrieval_cache("v-test-qa01")


def test_qa03_exact_article_matching_no_substring_leak():
    from backend.services.team_bridge import _matches_exact_article_label, get_document_chunks_from_cloud

    # Điều 1 KHÔNG ĐƯỢC khớp Điều 10, 11, 100
    assert _matches_exact_article_label("Điều 1", "Điều 1")
    assert _matches_exact_article_label("Điều 1. Phạm vi điều chỉnh", "Điều 1")
    assert _matches_exact_article_label("1", "Điều 1")
    assert not _matches_exact_article_label("Điều 10", "Điều 1")
    assert not _matches_exact_article_label("Điều 11", "Điều 1")
    assert not _matches_exact_article_label("Điều 100", "Điều 1")
    assert _matches_exact_article_label("Điều 10a", "Điều 10a")
    assert not _matches_exact_article_label("Điều 10", "Điều 10a")

    # Văn bản không tồn tại phải trả None (không bịa ID/URL giả)
    assert get_document_chunks_from_cloud("NON-EXISTENT-DOC-999999") is None


def test_qa04_database_config_and_isolated_persistence(tmp_path):
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import sessionmaker
    from backend.app.core.config import resolve_database_url
    from backend.app.core.database import Base, QueryHistoryORM, UserORM
    from backend.app.core.security import hash_password

    # 1. Production thiếu Database -> BẮT BUỘC báo lỗi rõ ràng, KHÔNG fallback SQLite /tmp
    with pytest.raises(RuntimeError, match="SQLite /tmp"):
        resolve_database_url(app_env="production", database_url_env="", supabase_db_url_env="", is_vercel_prod=True)

    # 2. Production cấu hình SQLite -> BẮT BUỘC từ chối
    with pytest.raises(RuntimeError, match="SQLite"):
        resolve_database_url(
            app_env="production",
            database_url_env="sqlite:////tmp/bad.db",
            supabase_db_url_env="",
            is_vercel_prod=True,
        )

    # 3. Phân biệt DATABASE_URL (App DB) ưu tiên trước SUPABASE_DB_URL (Legal Corpus DB)
    app_url = resolve_database_url(
        app_env="production",
        database_url_env="postgres://app_user:pw@app-host:5432/appdb",
        supabase_db_url_env="postgresql://supa:pw@supa-host:5432/corpus",
        is_vercel_prod=True,
    )
    assert app_url == "postgresql://app_user:pw@app-host:5432/appdb"

    # 4. Kiểm tra persistence trên Database cô lập (tạo user + lịch sử -> đóng engine -> mở lại)
    db_file = tmp_path / "qa04_persist.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    eng1 = create_engine(db_url, future=True)
    Base.metadata.create_all(bind=eng1)
    S1 = sessionmaker(bind=eng1)
    with S1() as s:
        s.add(
            UserORM(
                id="USR-QA04-1",
                username="qa04_user",
                email="qa04@test.local",
                full_name="QA04 Tester",
                password_hash=hash_password("TestPass123!"),
                role="user",
                is_active=True,
            )
        )
        s.add(
            QueryHistoryORM(
                id="REQ-QA04-1",
                conversation_id="CONV-QA04-1",
                user_id="USR-QA04-1",
                question="Thử việc tối đa bao nhiêu ngày?",
                answer="Căn cứ Điều 25 Bộ luật Lao động 2019...",
                citation_status="PASS",
                is_mock=False,
                app_mode="live",
                processing_time_ms=120,
            )
        )
        s.commit()
    eng1.dispose()

    # Mô phỏng restart Backend: mở engine mới trỏ cùng file DB
    eng2 = create_engine(db_url, future=True)
    S2 = sessionmaker(bind=eng2)
    with S2() as s:
        u = s.execute(select(UserORM).where(UserORM.email == "qa04@test.local")).scalar_one_or_none()
        h = s.execute(select(QueryHistoryORM).where(QueryHistoryORM.id == "REQ-QA04-1")).scalar_one_or_none()
        assert u is not None and u.role == "user"
        assert h is not None and h.conversation_id == "CONV-QA04-1"
    eng2.dispose()
