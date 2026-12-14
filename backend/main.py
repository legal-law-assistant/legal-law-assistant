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
    from backend.services.team_bridge import get_integration_status
except ImportError:
    from schemas import AskRequest, AskResponse  # type: ignore
    from services.chat_service import answer_question  # type: ignore
    from services.team_bridge import get_integration_status  # type: ignore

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

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# 1. Kiểm tra trạng thái hoạt động của Backend (khớp test_main.py chuẩn nhóm)
@app.get("/health", tags=["System"])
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


# 4. API kiểm tra trạng thái tích hợp giữa Backend <-> RAG <-> Agent
@app.get("/api/v1/integration-status", tags=["System"])
def integration_status():
    return get_integration_status()


# 5. Tự động gắn toàn bộ router Production từ backend/app/api/routes.py (Auth, CRUD, Chat, History, Saved, Admin...)
try:
    from backend.app.api.routes import router as full_api_router
    from backend.app.core.database import init_db

    init_db()
    app.include_router(full_api_router)
except Exception as exc:
    logger.info("Khởi chạy ở chế độ core API (/api/v1/ask); bỏ qua full router mở rộng: %s", exc)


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
