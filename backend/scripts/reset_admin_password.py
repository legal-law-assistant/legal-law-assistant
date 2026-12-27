"""Script thủ công đặt lại mật khẩu tài khoản ADMIN theo ADMIN_EMAIL và ADMIN_PASSWORD trong .env.

Không in mật khẩu ra màn hình. Chỉ chạy thủ công một lần khi cần đồng bộ mật khẩu admin.
Cách chạy:
    python backend/scripts/reset_admin_password.py
"""
from __future__ import annotations

import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sqlalchemy import select
from backend.app.core.config import get_settings
from backend.app.core.database import SessionLocal, UserORM, init_db
from backend.app.core.security import hash_password


def main() -> int:
    settings = get_settings()
    email = settings.default_admin_email.strip().lower()
    password = settings.default_admin_password
    if not email or not password:
        print("[ERROR] Thiếu ADMIN_EMAIL hoặc ADMIN_PASSWORD trong .env / biến môi trường.")
        return 1

    db_kind = "PostgreSQL" if settings.database_url.startswith("postgres") else f"SQLite ({settings.database_url})"
    print(f"[INFO] Database đang thao tác: {db_kind}")

    init_db()
    with SessionLocal() as db:
        user = db.execute(select(UserORM).where(UserORM.email == email)).scalar_one_or_none()
        if user is None:
            admin_id = f"USR-ADMIN-{uuid.uuid5(uuid.NAMESPACE_DNS, email).hex[:6].upper()}"
            user = UserORM(
                id=admin_id,
                username="admin" if db.execute(select(UserORM).where(UserORM.username == "admin")).scalar_one_or_none() is None else email.split("@")[0],
                email=email,
                full_name="Quản trị viên hệ thống Legal AI",
                password_hash=hash_password(password),
                role="admin",
                is_active=True,
                created_at=datetime.now(timezone.utc),
            )
            db.add(user)
            db.commit()
            print(f"[OK] Đã tạo mới tài khoản ADMIN: {email}")
        else:
            user.password_hash = hash_password(password)
            user.role = "admin"
            user.is_active = True
            db.commit()
            print(f"[OK] Đã cập nhật mật khẩu & quyền ADMIN cho tài khoản: {email}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
