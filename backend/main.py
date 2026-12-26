"""
Legal Assistant Unified Backend Entrypoint (Đỗ Lê Hân — feature/backend).

Hỗ trợ đồng thời:
1. Hợp đồng API chuẩn nhóm (`feature/backend`, `feature/agent`, `feature/devops`):
   - `GET /health` -> `{"status": "ok", "service": "legal-assistant-backend"}`
   - `GET /` -> Thông tin trạng thái API + liên kết `/docs`, `/health`, `/world`, `/user`, `/admin`
   - `POST /api/v1/ask` -> Kết nối trực tiếp LangGraph Agent (Ánh) + RAG (Hiền) qua `team_bridge`
   - `GET /api/v1/integration-status` -> Kiểm tra trạng thái tích hợp RAG / Agent
2. Toàn bộ hệ thống Production FastAPI (`backend/app/`) khi đủ dependencies:
   - Auth/JWT/RBAC, Document Versioning, CRUD 20 văn bản pháp luật, Chat 7 bước, History, Saved,
     RAG Search, Agent Analyze, Citation Validator 6 tiêu chí, Evaluation, Admin Portal & 3D World UI.
"""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

try:
    from backend.schemas import AskRequest, AskResponse
    from backend.services.chat_service import answer_question
    from backend.services.team_bridge import (
        get_integration_status,
        get_qdrant_documents,
        get_team_catalog,
        get_team_data_summary,
        get_team_eval_questions,
    )
except ImportError:
    from schemas import AskRequest, AskResponse  # type: ignore
    from services.chat_service import answer_question  # type: ignore
    from services.team_bridge import (  # type: ignore
        get_integration_status,
        get_qdrant_documents,
        get_team_catalog,
        get_team_data_summary,
        get_team_eval_questions,
    )

logger = logging.getLogger(__name__)
BACKEND_DIR = Path(__file__).resolve().parent
STATIC_DIR = BACKEND_DIR / "static"

app = FastAPI(
    title="Legal Assistant API",
    description="Backend FastAPI cho Trợ lý Tra cứu Pháp luật (RAG + LangGraph Agent + Citation Validator + 3D World)",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

import os

_cors_raw = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:3000,http://127.0.0.1:3000,http://localhost:8000,http://127.0.0.1:8000",
)
_cors_origins = [o.strip() for o in _cors_raw.split(",") if o.strip() and o.strip() != "*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# 1. Kiểm tra trạng thái hoạt động của Backend (khớp test_main.py chuẩn nhóm)
@app.get("/health", tags=["System"], operation_id="core_health_check")
def health_check():
    return {
        "status": "ok",
        "service": "legal-assistant-backend",
    }


# 2. Trang gốc giới thiệu API (khớp test_main.py chuẩn nhóm)
@app.get("/", tags=["System"])
def home():
    return {
        "message": "Legal Assistant API is running",
        "docs": "/docs",
        "health": "/health",
        "world_3d": "/world",
        "portal": "/user",
        "admin": "/admin",
    }


# 3. API hỏi đáp pháp luật chuẩn nhóm (tích hợp LangGraph Agent + RAG)
@app.post("/api/v1/ask", response_model=AskResponse, tags=["Legal QA v1"])
def ask_question(request: AskRequest):
    return answer_question(request)


# 4. API kiểm tra trạng thái tích hợp & dữ liệu thật từ 2 nhánh RAG (Hiền) + Agent (Ánh)
@app.get("/api/v1/integration-status", tags=["System"])
def integration_status():
    return get_integration_status()


@app.get("/api/v1/team-data/summary", tags=["Team Real Data"])
def team_data_summary():
    return get_team_data_summary()


@app.get("/api/v1/team-data/catalog", tags=["Team Real Data"])
def team_data_catalog():
    return {"total": len(get_team_catalog()), "items": get_team_catalog()}


@app.get("/api/v1/team-data/eval-questions", tags=["Team Real Data"])
def team_data_eval_questions(category: str | None = None, domain: str | None = None):
    items = get_team_eval_questions(category=category, domain=domain)
    return {"total": len(items), "items": items}


@app.get("/api/v1/qdrant/documents", tags=["Team Real Data"])
def qdrant_documents(domain: str | None = None):
    from fastapi import HTTPException
    from backend.services.team_bridge import get_qdrant_documents_error

    items = get_qdrant_documents(domain=domain)
    if not items:
        err = get_qdrant_documents_error()
        if err:
            raise HTTPException(status_code=503, detail=err)
    return {"total": len(items), "domain": domain, "items": items}


# 5. Tự động gắn toàn bộ router Production từ backend/app/api/routes.py (Auth, CRUD, Chat, History, Saved, Admin...)
_FULL_ROUTER_LOADED = False
_FULL_ROUTER_ERROR: str | None = None
try:
    import threading
    from backend.app.api.routes import router as full_api_router

    app.include_router(full_api_router)
    _FULL_ROUTER_LOADED = True

    try:
        from backend.app.core.database import LegalDocumentORM, SessionLocal, init_db
        from backend.app.services.legal_ingestion_service import legal_ingestion_service

        init_db()

        def _auto_sync_bundled_real_docs() -> None:
            try:
                with SessionLocal() as db:
                    has_docs = db.query(LegalDocumentORM).first() is not None
                    if not has_docs and legal_ingestion_service._list_directory_files():
                        legal_ingestion_service.scan_directory(db, auto_ingest=True, allow_update=False)
            except Exception as exc:
                logger.warning("Bỏ qua auto-sync dữ liệu văn bản lúc khởi động: %s", exc)

        if not os.getenv("PYTEST_CURRENT_TEST") and os.getenv("AUTO_SCAN_ON_STARTUP", "true").lower() != "false":
            threading.Thread(target=_auto_sync_bundled_real_docs, daemon=True, name="sync-real-legal-docs").start()
    except Exception as db_exc:
        logger.warning("Khởi tạo DB/auto-sync gặp lỗi (router vẫn được gắn): %s", type(db_exc).__name__)
except Exception as exc:
    _FULL_ROUTER_ERROR = f"{type(exc).__name__}: {exc}"
    logger.exception("Lỗi import full_api_router (Auth/CRUD/Chat/History/Saved/Admin...): %s", exc)


# 6. Phục vụ giao diện LEGAL AI WORLD 3D (UI_06) & Portal tĩnh nếu có thư mục static/
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/world", include_in_schema=False)
    def serve_world():
        return FileResponse(STATIC_DIR / "world.html", media_type="text/html")

    @app.get("/user", include_in_schema=False)
    @app.get("/admin", include_in_schema=False)
    def serve_portal():
        return FileResponse(STATIC_DIR / "index.html", media_type="text/html")

    @app.get("/swagger", include_in_schema=False)
    def serve_swagger_explorer():
        return FileResponse(STATIC_DIR / "swagger.html", media_type="text/html")

    @app.get("/favicon.ico", include_in_schema=False)
    def serve_favicon():
        icon = STATIC_DIR / "assets" / "scales-gold.png"
        if icon.exists():
            return FileResponse(icon, media_type="image/png")
        return FileResponse(STATIC_DIR / "world.html", media_type="text/html")
