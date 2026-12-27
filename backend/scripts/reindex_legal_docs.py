"""Script index lại văn bản pháp luật từ thư mục dữ liệu vào Database & Qdrant.

Cách chạy:
    python backend/scripts/reindex_legal_docs.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.core.database import SessionLocal, init_db
from backend.app.services.legal_ingestion_service import legal_ingestion_service


def main() -> int:
    init_db()
    with SessionLocal() as db:
        result = legal_ingestion_service.scan_directory(
            db,
            auto_ingest=True,
            allow_update=True,
            actor_username="reindex-script",
        )
        print("[REINDEX]", result.model_dump())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
