from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Body, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import desc, select, text
from sqlalchemy.orm import Session

from backend.app.api.routers.admin import router as admin_router
from backend.app.api.routers.auth import router as auth_router
from backend.app.api.routers.saved import router as saved_router
from backend.app.api.routers.version import router as version_router
from backend.app.core.config import get_settings
from backend.app.core.database import AgentRunLogORM, CitationRecordORM, UserORM, get_db
from backend.app.core.security import get_current_user, get_current_user_optional, require_admin
from backend.app.schemas.legal import (
    AgentAnalyzeRequest,
    AgentAnalyzeResponse,
    AgentRunLogItem,
    ChatFeedbackRequest,
    ChatFeedbackResponse,
    ChatRequest,
    ChatResponse,
    CitationLogItem,
    CitationReportResponse,
    CitationValidateRequest,
    CitationValidateResponse,
    ConversationSummary,
    DocumentsResponse,
    DocumentVersionCompareResponse,
    DocumentVersionListResponse,
    DocumentVersionRestoreRequest,
    DocumentVersionRestoreResponse,
    EvaluationResultsResponse,
    EvaluationRunRequest,
    FolderUploadFileItem,
    FolderUploadResponse,
    HistorySummary,
    IngestionFileResult,
    IngestRequest,
    LegalDocumentChunksResponse,
    LegalDocumentCreateTextRequest,
    LegalDocumentDetailResponse,
    LegalDocumentListResponse,
    LegalDocumentsStatsResponse,
    LegalDocumentSummary,
    LegalDocumentUpdateRequest,
    LegalStatusUpdateRequest,
    ModeUpdateRequest,
    ProcessingStepItem,
    QuestionCategory,
    QuestionsResponse,
    RagSearchRequest,
    RagSearchResponse,
    ScanAndIngestResponse,
    ScanRequest,
    ServiceHealthItem,
    StatisticsResponse,
    SystemStatusResponse,
)
from backend.app.services.admin_service import log_activity
from backend.app.services.ai_integration import (
    analyze_question_structured,
    search_rag_corpus,
    validate_citation_against_corpus,
)
from backend.app.services.chat_service import (
    clear_all_history,
    delete_conversation,
    delete_history_item,
    get_conversation_messages,
    get_history_detail,
    list_conversations,
    list_history,
    process_chat,
    runtime_state,
    submit_chat_feedback,
)
from backend.app.services.data_service import data_service
from backend.app.services.document_converter import (
    DocumentConversionError,
    convert_uploaded_document,
    should_ignore_folder_file,
)
from backend.app.services.legal_ingestion_service import legal_ingestion_service
try:
    from rag.pipeline import LegalDocumentParseError
    from rag.retriever import QdrantConnectionError
except ImportError:
    from backend.app._compat.rag_pipeline import LegalDocumentParseError
    from backend.app._compat.rag_retriever import QdrantConnectionError

router = APIRouter()
router.include_router(auth_router)
router.include_router(saved_router)
router.include_router(admin_router)
router.include_router(version_router)


def _guard_write_access(current_user: UserORM | None) -> None:
    """
    Chặn guest (401) và tài khoản USER thường (403) gọi các API quản trị/ghi dữ liệu.
    Chỉ tài khoản vai trò ADMIN mới được phép thực hiện thao tác ghi/xóa/upload/đổi mode.
    """
    if current_user is None:
        raise HTTPException(
            status_code=401,
            detail="Yêu cầu đăng nhập bằng tài khoản ADMIN để thực hiện thao tác quản trị/ghi dữ liệu.",
        )
    if current_user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="Quyền truy cập bị từ chối: Tài khoản USER không được phép thực hiện thao tác quản trị dữ liệu.",
        )


@router.get("/health", tags=["System"])
def health_check() -> dict[str, str]:
    """Liveness probe — tương thích ngược với kiểm tra tiến trình FastAPI."""
    return {"status": "ok", "service": "legal-assistant-backend"}


@router.get("/health/ready", tags=["System"])
def readiness_check(db: Session = Depends(get_db)) -> JSONResponse:
    """
    Readiness probe — kiểm tra thực tế Database ứng dụng, kho truy xuất (Supabase / Qdrant),
    RAG, Agent và cấu hình LLM. Không bao giờ tiết lộ secret, URL hay thông tin nhạy cảm.
    Không đánh lỗi toàn hệ thống khi Qdrant tắt nhưng Supabase Cloud hoạt động hợp lệ.
    """
    settings = get_settings()
    checks: dict[str, str] = {}

    # 1. Database ứng dụng
    try:
        db.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception:
        checks["database"] = "unavailable"

    # 2. Tích hợp Retrieval (Supabase hoặc Qdrant), RAG, Agent, trạng thái gọi LLM thực tế
    supa_ok = False
    qdrant_ok = False
    rag_ok = False
    agent_ok = False
    llm_runtime_status = "unverified"
    try:
        from backend.services.team_bridge import get_integration_status as _get_int_status
        import inspect as _inspect

        info = (
            _get_int_status(lightweight=True)
            if "lightweight" in _inspect.signature(_get_int_status).parameters
            else _get_int_status()
        )
        supa_ok = bool(info.get("supabase_connected"))
        qdrant_ok = bool(info.get("qdrant_connected"))
        rag_ok = bool(info.get("rag_module_connected") or supa_ok or qdrant_ok)
        agent_ok = bool(info.get("agent_langgraph_connected"))
        llm_runtime_status = str(info.get("llm_runtime_status") or "unverified")
    except Exception:
        pass

    checks["supabase"] = "ok" if supa_ok else ("not_configured" if not (os.getenv("SUPABASE_DB_URL") or "").strip() else "unavailable")
    # Chỉ báo retrieval=ok khi có nguồn dữ liệu thực tế (Supabase hoặc Qdrant), không dựa vào import module rag
    checks["retrieval"] = "ok" if (supa_ok or qdrant_ok) else "unavailable"
    checks["rag"] = "ok" if rag_ok else "unavailable"
    checks["agent"] = "ok" if agent_ok else "degraded"

    llm_has_key = bool((settings.llm_api_key or os.getenv("GOOGLE_API_KEY") or "").strip())
    if not llm_has_key:
        checks["llm"] = "not_configured"
    elif llm_runtime_status == "live":
        checks["llm"] = "ok"
    elif llm_runtime_status == "degraded":
        checks["llm"] = "degraded"
    else:
        # Không báo ok/LIVE chỉ vì tồn tại API key khi chưa xác thực cuộc gọi thực tế
        checks["llm"] = "configured"

    is_live_mode = runtime_state.app_mode == "live"
    if checks["database"] != "ok":
        overall = "offline"
        http_code = 503
    elif checks["retrieval"] != "ok" or (is_live_mode and checks["llm"] == "not_configured"):
        overall = "not_ready"
        http_code = 503
    elif is_live_mode and (checks["llm"] != "ok" or checks["agent"] != "ok"):
        overall = "degraded"
        http_code = 200
    else:
        overall = "ready"
        http_code = 200

    payload = {
        "status": overall,
        "mode": runtime_state.app_mode,
        "checks": checks,
    }
    return JSONResponse(status_code=http_code, content=payload)


@router.get("/api/status", response_model=SystemStatusResponse, tags=["System"])
def get_system_status(db: Session = Depends(get_db)) -> SystemStatusResponse:
    settings = get_settings()
    mode = runtime_state.app_mode

    # Check Supabase Cloud integration status (never touch read-only local Qdrant on Vercel)
    supa_connected = False
    supa_docs = 0
    supa_chunks = 0
    agent_connected = False
    llm_runtime_status = "unverified"
    llm_last_error: str | None = None
    try:
        from backend.services.team_bridge import get_integration_status as _get_int_status
        import inspect as _inspect

        _int = (
            _get_int_status(lightweight=True)
            if "lightweight" in _inspect.signature(_get_int_status).parameters
            else _get_int_status()
        )
        supa_connected = bool(_int.get("supabase_connected"))
        supa_docs = int(_int.get("supabase_documents") or 0)
        supa_chunks = int(_int.get("supabase_chunks") or 0)
        agent_connected = bool(_int.get("agent_langgraph_connected"))
        llm_runtime_status = str(_int.get("llm_runtime_status") or "unverified")
        llm_last_error = _int.get("llm_last_error")
    except Exception:
        pass

    try:
        db.execute(text("SELECT 1"))
        if supa_connected:
            db_kind = f"Supabase PostgreSQL Cloud ({supa_docs} văn bản / {supa_chunks:,} chunks)"
        elif settings.database_url.startswith("postgres"):
            db_kind = "PostgreSQL"
        else:
            db_kind = "SQLite (local fallback)"
        db_item = ServiceHealthItem(name="Database", status="online", detail=f"Đang hoạt động ({db_kind})")
    except Exception as exc:
        db_item = ServiceHealthItem(name="Database", status="offline", detail=str(exc))

    if supa_connected:
        qdrant_connected = True
        qdrant_has_vectors = supa_chunks > 0
        qdrant_item = ServiceHealthItem(
            name="Supabase Vector / FTS",
            status="online",
            detail=f"Supabase Cloud FTS/pgvector: {supa_docs} văn bản / {supa_chunks:,} chunks sẵn sàng.",
        )
    else:
        retriever = legal_ingestion_service.get_retriever()
        qdrant_connected, qdrant_conn_detail = retriever.check_connection()
        qdrant_has_vectors, qdrant_vec_detail = retriever.is_available()
        qdrant_item = ServiceHealthItem(
            name="Qdrant Vector DB",
            status="online" if qdrant_connected else ("demo" if mode == "demo" else "offline"),
            detail=qdrant_vec_detail if qdrant_has_vectors else qdrant_conn_detail,
        )

    llm_configured = bool((settings.llm_api_key or os.getenv("GOOGLE_API_KEY") or "").strip())
    model_label = runtime_state.llm_model or settings.llm_model
    if not llm_configured:
        llm_st = "demo" if mode == "demo" else "not_configured"
        llm_det = "Chưa cấu hình GOOGLE_API_KEY / LLM_API_KEY trong biến môi trường"
    elif llm_runtime_status == "live":
        llm_st = "online"
        llm_det = f"Đã xác thực gọi LLM thực tế thành công ({model_label})"
    elif llm_runtime_status == "degraded":
        llm_st = "degraded"
        llm_det = f"Đã cấu hình {model_label} nhưng lượt gọi gần nhất lỗi ({llm_last_error or 'LLMError'})"
    else:
        llm_st = "configured"
        llm_det = f"Đã cấu hình khóa cho {model_label} (chưa xác thực cuộc gọi thực tế — chưa kết luận LIVE)"

    llm_item = ServiceHealthItem(name="LLM Tiếng Việt", status=llm_st, detail=llm_det)  # type: ignore[arg-type]

    loaded_q, _, _ = data_service.get_categories()
    docs = legal_ingestion_service.list_documents(db)

    if mode != "live":
        agent_st = "demo"
    elif not agent_connected:
        agent_st = "degraded"
    elif llm_st == "online" and (supa_connected or qdrant_has_vectors):
        agent_st = "online"
    elif llm_st == "degraded":
        agent_st = "degraded"
    elif llm_configured and (supa_connected or qdrant_has_vectors):
        agent_st = "configured"
    else:
        agent_st = "degraded"

    return SystemStatusResponse(
        app_name=settings.app_name,
        software_version=settings.software_version,
        app_mode=mode,
        database=db_item,
        qdrant=qdrant_item,
        llm=llm_item,
        rag=ServiceHealthItem(
            name="RAG Pipeline",
            status="online" if (supa_connected or qdrant_has_vectors or qdrant_connected) else "demo",
            detail=(
                f"Sẵn sàng truy xuất {supa_chunks:,} chunks từ {supa_docs} văn bản trên Supabase Cloud."
                if supa_connected
                else (
                    "Sẵn sàng truy xuất chunk pháp luật từ các phiên bản ACTIVE trên Qdrant."
                    if qdrant_has_vectors
                    else "Pipeline nạp & embedding đã sẵn sàng; cần nạp văn bản thật từ data/legal_documents/."
                )
            ),
        ),
        agent=ServiceHealthItem(
            name="LangGraph Agent",
            status=agent_st,  # type: ignore[arg-type]
            detail=f"Luồng phân rã đa vấn đề + self-correction (tối đa {runtime_state.max_self_correction_attempts} lượt).",
        ),
        citation_validator=ServiceHealthItem(
            name="Citation Validator",
            status="online",
            detail="Rule-based 6 tiêu chí + LLM hook đã sẵn sàng (không tự gán PASS cho nguồn giả lập).",
        ),
        question_bank_loaded=loaded_q,
        legal_corpus_loaded=bool(docs.loaded or supa_docs > 0),
    )


@router.put("/api/settings/mode", tags=["System"])
def update_app_mode(
    payload: ModeUpdateRequest,
    current_user: UserORM | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    _guard_write_access(current_user)
    runtime_state.app_mode = payload.app_mode
    log_activity(
        db,
        user=current_user,
        action="update_mode",
        resource="system",
        detail=f"Chuyển chế độ sang {runtime_state.app_mode.upper()}",
        commit=True,
    )
    return {
        "app_mode": runtime_state.app_mode,
        "message": f"Đã chuyển chế độ hệ thống sang {runtime_state.app_mode.upper()}.",
    }


# ---------------------------------------------------------------------------
# Chat, Multi-turn Conversations & History (Strict Ownership Checked)
# ---------------------------------------------------------------------------
@router.post("/api/chat", response_model=ChatResponse, tags=["Legal Chat"])
def chat_endpoint(
    http_request: Request,
    payload: ChatRequest,
    current_user: UserORM | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> ChatResponse:
    from backend.app.services.chat_service import resolve_principal_scope

    guest_header = http_request.headers.get("X-Guest-Session") if http_request is not None else None
    principal_scope = resolve_principal_scope(current_user, guest_header)
    return process_chat(db, payload, current_user=current_user, principal_scope=principal_scope)


@router.post("/api/v1/ask", tags=["Legal Chat"])
def ask_v1_endpoint(
    http_request: Request,
    request: dict[str, Any] = Body(...),
    current_user: UserORM | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    """
    Hợp đồng API chuẩn nhóm `POST /api/v1/ask` thống nhất lưu trữ lịch sử, hội thoại,
    chống ghi trùng `request_id` và đồng bộ Admin Dashboard (không gọi Agent 2 lần).
    """
    import time as _time
    from pydantic import ValidationError as _PydanticValidationError
    from backend.schemas import AskRequest, AskResponse
    from backend.services.chat_service import answer_question
    from backend.app.services.chat_service import (
        IdempotencyConflictError,
        IdempotencyInProgressError,
        acquire_inflight_slot,
        find_existing_ask_v1_turn,
        load_server_conversation_history,
        persist_ask_v1_turn,
        release_inflight_slot,
        resolve_principal_scope,
    )
    import logging as _logging

    _log = _logging.getLogger(__name__)

    try:
        req = AskRequest.model_validate(request)
    except _PydanticValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail=[{"loc": list(e.get("loc", ())), "msg": e.get("msg", "Dữ liệu không hợp lệ")} for e in exc.errors()],
        ) from exc

    guest_header = http_request.headers.get("X-Guest-Session") if http_request is not None else None
    principal_scope = resolve_principal_scope(current_user, guest_header)

    # 1. Chống gửi trùng request_id trong DB (kiểm tra user_id, principal_scope, question, conversation_id, as_of_date)
    if req.request_id:
        try:
            existing = find_existing_ask_v1_turn(
                db,
                req.request_id,
                current_user,
                principal_scope=principal_scope,
                question=req.question,
                as_of_date=req.as_of_date,
                conversation_id=req.conversation_id,
            )
        except IdempotencyConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        if existing is not None:
            return AskResponse(**existing)

    # 1b. Single-flight lock cho các request ĐỒNG THỜI cùng request_id -> chỉ gọi Agent/Gemini đúng 1 lần
    try:
        is_leader, slot = acquire_inflight_slot(
            req.request_id,
            current_user,
            req.question,
            req.as_of_date,
            conversation_id=req.conversation_id,
            principal_scope=principal_scope,
        )
    except (IdempotencyConflictError, IdempotencyInProgressError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if not is_leader and slot is not None:
        if req.request_id:
            existing_after = find_existing_ask_v1_turn(
                db,
                req.request_id,
                current_user,
                principal_scope=principal_scope,
                question=req.question,
                as_of_date=req.as_of_date,
                conversation_id=req.conversation_id,
            )
            if existing_after is not None:
                return AskResponse(**existing_after)
        return AskResponse(**slot)

    try:
        # 2. Nạp lịch sử hội thoại từ Database theo đúng (current_user.id, conversation_id)
        server_history = load_server_conversation_history(
            db,
            conversation_id=req.conversation_id,
            current_user=current_user,
            current_question=req.question,
        )

        # 3. Thực thi truy vấn 1 lần duy nhất
        t0 = _time.perf_counter()
        resp = answer_question(req, server_history=server_history)
        elapsed_ms = int(round((_time.perf_counter() - t0) * 1000.0))

        resp_dict = resp.model_dump()
        if req.request_id:
            resp_dict["request_id"] = req.request_id
        if req.conversation_id:
            resp_dict["conversation_id"] = req.conversation_id

        # 4. Lưu thống nhất vào DB; nếu DB lỗi -> log rõ ràng + rollback + giữ nguyên câu trả lời + báo history_saved=False
        try:
            resp_dict = persist_ask_v1_turn(
                db,
                question=req.question,
                ask_response=resp_dict,
                current_user=current_user,
                elapsed_ms=elapsed_ms,
                as_of_date=req.as_of_date,
                principal_scope=principal_scope,
            )
            resp_dict["history_saved"] = True
            resp_dict["history_save_error"] = None
        except Exception:
            _log.exception("Không thể lưu lịch sử hội thoại cho request_id=%s", resp_dict.get("request_id"))
            db.rollback()
            resp_dict["history_saved"] = False
            resp_dict["history_save_error"] = "Không thể lưu lịch sử vào cơ sở dữ liệu; câu trả lời hiện tại vẫn được giữ nguyên."

        release_inflight_slot(req.request_id, current_user, slot, principal_scope=principal_scope, result=resp_dict)
        return AskResponse(**resp_dict)
    except Exception as exc:
        release_inflight_slot(req.request_id, current_user, slot, principal_scope=principal_scope, error=exc)
        raise


@router.get("/api/chat/conversations", response_model=list[ConversationSummary], tags=["Legal Chat"])
def get_conversations(
    search: str | None = Query(default=None),
    current_user: UserORM = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ConversationSummary]:
    return list_conversations(db, search=search, current_user=current_user)


@router.get("/api/chat/conversations/{conversation_id}", response_model=list[ChatResponse], tags=["Legal Chat"])
def get_conversation_detail(
    conversation_id: str,
    current_user: UserORM = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ChatResponse]:
    try:
        items = get_conversation_messages(db, conversation_id, current_user=current_user)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if not items:
        raise HTTPException(status_code=404, detail="Không tìm thấy cuộc hội thoại.")
    return items


@router.delete("/api/chat/conversations/{conversation_id}", tags=["Legal Chat"])
def remove_conversation(
    conversation_id: str,
    current_user: UserORM = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, int | str]:
    try:
        deleted = delete_conversation(db, conversation_id, current_user=current_user)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if deleted == 0:
        raise HTTPException(status_code=404, detail="Không tìm thấy cuộc hội thoại cần xóa.")
    return {"status": "deleted", "conversation_id": conversation_id, "deleted_messages": deleted}


@router.post("/api/chat/{request_id}/feedback", response_model=ChatFeedbackResponse, tags=["Legal Chat"])
def submit_feedback_endpoint(
    request_id: str,
    payload: ChatFeedbackRequest,
    current_user: UserORM | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> ChatFeedbackResponse:
    res = submit_chat_feedback(db, request_id, payload, current_user=current_user)
    if res is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy lượt hỏi đáp cần đánh giá.")
    return res


@router.get("/api/history", response_model=list[HistorySummary], tags=["History"])
def get_history_list(
    search: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    current_user: UserORM = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[HistorySummary]:
    return list_history(db, search=search, limit=limit, current_user=current_user)


@router.get("/api/history/{history_id}", response_model=ChatResponse, tags=["History"])
def get_history_item(
    history_id: str,
    current_user: UserORM = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChatResponse:
    try:
        item = get_history_detail(db, history_id, current_user=current_user)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if item is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy bản ghi lịch sử tra cứu.")
    return item


@router.delete("/api/history/{history_id}", tags=["History"])
def remove_history_item(
    history_id: str,
    current_user: UserORM = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    try:
        deleted = delete_history_item(db, history_id, current_user=current_user)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if not deleted:
        raise HTTPException(status_code=404, detail="Không tìm thấy bản ghi cần xóa.")
    return {"status": "deleted", "id": history_id}


@router.delete("/api/history", tags=["History"])
def remove_all_history(
    current_user: UserORM = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, int | str]:
    count = clear_all_history(db, current_user=current_user)
    return {"status": "cleared", "deleted_count": count}


# ---------------------------------------------------------------------------
# Questions Bank (QUESTION DATASET — never indexed into Qdrant)
# ---------------------------------------------------------------------------
@router.get("/api/questions", response_model=QuestionsResponse, tags=["Questions"])
def get_questions(
    search: str | None = Query(default=None),
    category_id: int | None = Query(default=None),
    domain: str | None = Query(default=None),
    difficulty: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=5, le=100),
) -> QuestionsResponse:
    return data_service.get_questions(
        search=search,
        category_id=category_id,
        domain=domain,
        difficulty=difficulty,
        page=page,
        page_size=page_size,
    )


@router.get("/api/questions/categories", tags=["Questions"])
def get_question_categories() -> dict:
    loaded, categories, source_file = data_service.get_categories()
    domains = sorted({c.domain for c in categories})
    return {
        "loaded": loaded,
        "source_file": source_file,
        "expected_categories": len(categories) if loaded else 17,
        "total_domains": len(domains),
        "domains": domains,
        "total_categories": len(categories),
        "items": [QuestionCategory.model_validate(c).model_dump() for c in categories],
    }


@router.post("/api/questions/upload", response_model=QuestionsResponse, tags=["Questions"])
async def upload_question_docx(
    file: UploadFile = File(...),
    current_user: UserORM | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> QuestionsResponse:
    _guard_write_access(current_user)
    try:
        content = await file.read()
        res = data_service.save_uploaded_question_docx(file.filename or "Bo_cau_hoi_phap_luat.docx", content)
        log_activity(
            db,
            user=current_user,
            action="upload_question_bank",
            resource="question_dataset",
            detail=f"Tải lên tệp bộ câu hỏi kiểm thử: {file.filename}",
            commit=True,
        )
        return res
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# ---------------------------------------------------------------------------
# Legal Documents Management, Immutable Versioning & Ingestion (Sections 6, 7, 8)
# ---------------------------------------------------------------------------
@router.get("/api/legal-documents", response_model=LegalDocumentListResponse, tags=["Legal Documents"])
def list_legal_documents(
    search: str | None = Query(default=None),
    document_type: str | None = Query(default=None),
    issuing_authority: str | None = Query(default=None),
    status: str | None = Query(default=None),
    qdrant_sync_status: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> LegalDocumentListResponse:
    res = legal_ingestion_service.list_documents(
        db,
        search=search,
        document_type=document_type,
        issuing_authority=issuing_authority,
        status=status,
        qdrant_sync_status=qdrant_sync_status,
    )
    if res.total_documents > 0:
        return res

    # Fallback to Supabase Cloud corpus (65 docs / 6.632 chunks) on Vercel serverless
    try:
        from datetime import datetime, timezone
        from backend.services.team_bridge import list_qdrant_documents as _list_cloud_docs

        cloud = _list_cloud_docs(limit=200)
        raw_docs = cloud.get("documents") or []
        if not raw_docs:
            return res

        now = datetime.now(timezone.utc)
        all_items: list[LegalDocumentSummary] = []
        doc_types: set[str] = set()
        authorities: set[str] = set()
        statuses: set[str] = set()
        total_chunks = 0

        for idx, d in enumerate(raw_docs):
            doc_id = str(d.get("doc_id") or d.get("id") or f"SUPA-DOC-{idx+1:03d}")
            title = str(d.get("title") or d.get("doc_name") or doc_id)
            doc_num = d.get("doc_number") or d.get("so_hieu") or None
            d_type = d.get("doc_type") or d.get("domain") or "Văn bản pháp luật"
            auth = d.get("issuing_authority") or d.get("co_quan") or "Cơ quan Nhà nước"
            st = d.get("status") or "Còn hiệu lực"
            chunks = int(d.get("chunks_count") or d.get("chunk_count") or 0)
            total_chunks += chunks
            doc_types.add(str(d_type))
            authorities.add(str(auth))
            statuses.add(str(st))

            all_items.append(
                LegalDocumentSummary(
                    document_id=doc_id,
                    title=title,
                    document_number=str(doc_num) if doc_num else None,
                    document_type=str(d_type),
                    issuing_authority=str(auth),
                    status=str(st),
                    source="Supabase Cloud",
                    file_path=f"supabase://legal_documents/{doc_id}",
                    checksum="supabase-cloud",
                    ingestion_date=now,
                    updated_at=now,
                    version="1.0",
                    current_version_number=1,
                    version_count=1,
                    uploaded_by="supabase-sync",
                    chunk_count=chunks,
                    qdrant_sync_status="synced",
                    qdrant_synced_chunks=chunks,
                    qdrant_collection="supabase_fts",
                )
            )

        filtered = all_items
        if search:
            q_low = search.strip().lower()
            filtered = [
                it for it in filtered
                if q_low in it.title.lower()
                or (it.document_number and q_low in it.document_number.lower())
                or (it.document_type and q_low in it.document_type.lower())
            ]
        if document_type:
            filtered = [it for it in filtered if (it.document_type or "").lower() == document_type.strip().lower()]
        if issuing_authority:
            filtered = [it for it in filtered if (it.issuing_authority or "").lower() == issuing_authority.strip().lower()]
        if status:
            filtered = [it for it in filtered if (it.status or "").lower() == status.strip().lower()]

        return LegalDocumentListResponse(
            loaded=True,
            total_documents=len(all_items),
            total_versions=len(all_items),
            total_chunks=int(cloud.get("total_points") or total_chunks),
            synced_documents=len(all_items),
            failed_documents=0,
            pending_files_in_dir=0,
            document_types=sorted(doc_types),
            issuing_authorities=sorted(authorities),
            statuses=sorted(statuses),
            items=filtered,
            note=f"Đang đồng bộ trực tiếp từ Supabase PostgreSQL Cloud ({len(all_items)} văn bản / {int(cloud.get('total_points') or total_chunks):,} chunks).",
        )
    except Exception:
        return res


@router.get("/api/legal-documents/stats", response_model=LegalDocumentsStatsResponse, tags=["Legal Documents"])
def get_legal_documents_stats(db: Session = Depends(get_db)) -> LegalDocumentsStatsResponse:
    return legal_ingestion_service.get_stats(db)


@router.post("/api/legal-documents/scan", response_model=ScanAndIngestResponse, tags=["Legal Documents"])
def scan_legal_documents_dir(
    payload: ScanRequest | None = Body(default=None),
    current_user: UserORM | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> ScanAndIngestResponse:
    _guard_write_access(current_user)
    req = payload or ScanRequest()
    actor = current_user.username if current_user else "system"
    res = legal_ingestion_service.scan_directory(
        db,
        auto_ingest=req.auto_ingest,
        allow_update=req.allow_update,
        actor_username=actor,
    )
    if current_user:
        log_activity(
            db,
            user=current_user,
            action="scan_legal_documents",
            resource="legal_documents",
            detail=res.message,
            commit=True,
        )
    return res


@router.post("/api/legal-documents/ingest", response_model=ScanAndIngestResponse, tags=["Legal Documents"])
def ingest_legal_documents(
    payload: IngestRequest | None = Body(default=None),
    current_user: UserORM | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> ScanAndIngestResponse:
    _guard_write_access(current_user)
    req = payload or IngestRequest()
    actor = current_user.username if current_user else "system"
    if req.file_path:
        try:
            target = legal_ingestion_service.resolve_target_file(req.file_path)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        res = legal_ingestion_service.ingest_file(
            db,
            target,
            allow_update=req.allow_update,
            actor_user_id=current_user.id if current_user else None,
            actor_username=actor,
        )
        return ScanAndIngestResponse(
            directory=legal_ingestion_service._normalize_rel_path(legal_ingestion_service.documents_dir),
            total_files_found=1,
            ingested_count=1 if res.action == "ingested" else 0,
            updated_count=1 if res.action == "updated" else 0,
            skipped_duplicate_count=1 if res.action == "skipped_duplicate" else 0,
            conflict_count=1 if res.action == "conflict_requires_update" else 0,
            error_count=1 if res.status == "error" else 0,
            results=[res],
            message=res.message,
        )

    return legal_ingestion_service.scan_directory(
        db,
        auto_ingest=True,
        allow_update=req.allow_update,
        actor_username=actor,
    )


@router.post("/api/legal-documents/upload", response_model=IngestionFileResult, tags=["Legal Documents"])
async def upload_legal_document_file(
    file: UploadFile = File(...),
    allow_update: bool = Query(default=False),
    target_document_id: str | None = Form(default=None),
    title: str | None = Form(default=None),
    document_number: str | None = Form(default=None),
    document_type: str | None = Form(default=None),
    issuing_authority: str | None = Form(default=None),
    issue_date: str | None = Form(default=None),
    effective_date: str | None = Form(default=None),
    expiry_date: str | None = Form(default=None),
    status: str | None = Form(default=None),
    source: str | None = Form(default=None),
    change_note: str | None = Form(default=None),
    current_user: UserORM | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> IngestionFileResult:
    """
    Tải lên một tệp văn bản pháp luật (.doc, .docx, .pdf, .txt, .json) kèm xác nhận metadata pháp lý.
    - Tự động chuyển đổi .doc/.docx/.pdf sang UTF-8 .txt chuẩn hóa.
    - Tạo Version 1 (nếu tài liệu mới) hoặc tạo Version N+1 bất biến (nếu cập nhật tài liệu đã có).
    - Không bao giờ ghi đè tệp vật lý cũ.
    """
    _guard_write_access(current_user)
    actor_name = current_user.username if current_user else "system"
    actor_id = current_user.id if current_user else None

    overrides: dict[str, Any] = {
        k: v
        for k, v in {
            "title": title,
            "document_number": document_number,
            "document_type": document_type,
            "issuing_authority": issuing_authority,
            "issue_date": issue_date,
            "effective_date": effective_date,
            "expiry_date": expiry_date,
            "status": status,
            "source": source,
        }.items()
        if v is not None and str(v).strip()
    }

    try:
        raw_bytes = await file.read()
        raw_name = file.filename or "legal_document.txt"
        converted = convert_uploaded_document(raw_name, raw_bytes)
        res = legal_ingestion_service.save_uploaded_legal_file(
            db,
            filename=converted.target_filename,
            content=converted.target_bytes,
            allow_update=allow_update or bool(target_document_id),
            target_document_id=target_document_id.strip() if target_document_id and target_document_id.strip() else None,
            metadata_overrides=overrides or None,
            change_note=(change_note or "").strip(),
            actor_user_id=actor_id,
            actor_username=actor_name,
            original_filename=raw_name,
            original_bytes=raw_bytes,
        )
        if converted.converted and res.status == "success":
            res.message = f"[Đã tự chuyển đổi {converted.original_ext} → .txt] {res.message}"

        log_activity(
            db,
            user=current_user,
            action="create_version" if res.action == "updated" else "upload_document",
            resource="legal_document",
            target_id=res.document_id,
            result_status=res.status,
            detail=res.message,
            commit=True,
        )
        return res
    except (DocumentConversionError, LegalDocumentParseError) as exc:
        log_activity(
            db,
            user=current_user,
            action="upload_document",
            resource="legal_document",
            target_id=target_document_id,
            result_status="error",
            detail=f"Lỗi tải tệp '{file.filename}': {exc}",
            commit=True,
        )
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/api/legal-documents/{document_id}/versions",
    response_model=IngestionFileResult,
    tags=["Data Versioning"],
)
async def upload_new_document_version(
    document_id: str,
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    document_number: str | None = Form(default=None),
    document_type: str | None = Form(default=None),
    issuing_authority: str | None = Form(default=None),
    issue_date: str | None = Form(default=None),
    effective_date: str | None = Form(default=None),
    expiry_date: str | None = Form(default=None),
    status: str | None = Form(default=None),
    source: str | None = Form(default=None),
    change_note: str | None = Form(default=None),
    current_user: UserORM | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> IngestionFileResult:
    """Tải lên bản cập nhật cho một tài liệu đã tồn tại -> tự động tạo Version N+1 bất biến, giữ nguyên Version cũ."""
    return await upload_legal_document_file(
        file=file,
        allow_update=True,
        target_document_id=document_id,
        title=title,
        document_number=document_number,
        document_type=document_type,
        issuing_authority=issuing_authority,
        issue_date=issue_date,
        effective_date=effective_date,
        expiry_date=expiry_date,
        status=status,
        source=source,
        change_note=change_note or "Cập nhật phiên bản tài liệu mới",
        current_user=current_user,
        db=db,
    )


@router.post("/api/legal-documents/upload-folder", response_model=FolderUploadResponse, tags=["Legal Documents"])
async def upload_legal_documents_folder(
    files: list[UploadFile] = File(...),
    allow_update: bool = Query(default=False),
    current_user: UserORM | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> FolderUploadResponse:
    _guard_write_access(current_user)
    actor_name = current_user.username if current_user else "system"
    actor_id = current_user.id if current_user else None

    items: list[FolderUploadFileItem] = []
    supported_count = 0
    filtered_out_count = 0
    converted_count = 0
    ingested_count = 0
    updated_count = 0
    skipped_dup_count = 0
    conflict_count = 0
    error_count = 0

    for up in files:
        raw_name = up.filename or "unknown"
        ext = Path(raw_name.replace("\\", "/")).suffix.lower()

        ignore, ignore_reason = should_ignore_folder_file(raw_name)
        if ignore:
            filtered_out_count += 1
            items.append(
                FolderUploadFileItem(
                    original_filename=raw_name,
                    original_ext=ext,
                    action="filtered_out",
                    status="skipped",
                    message=ignore_reason,
                )
            )
            continue

        supported_count += 1
        try:
            content = await up.read()
            conv = convert_uploaded_document(raw_name, content)
            if conv.converted:
                converted_count += 1

            ing = legal_ingestion_service.save_uploaded_legal_file(
                db,
                filename=conv.target_filename,
                content=conv.target_bytes,
                allow_update=allow_update,
                actor_user_id=actor_id,
                actor_username=actor_name,
                original_filename=raw_name,
                original_bytes=content,
            )

            if ing.action == "ingested":
                ingested_count += 1
            elif ing.action == "updated":
                updated_count += 1
            elif ing.action == "skipped_duplicate":
                skipped_dup_count += 1
            elif ing.action == "conflict_requires_update":
                conflict_count += 1
            elif ing.status == "error":
                error_count += 1

            prefix = f"[Tự chuyển {conv.original_ext} → .txt] " if conv.converted else ""
            items.append(
                FolderUploadFileItem(
                    original_filename=raw_name,
                    target_filename=conv.target_filename,
                    original_ext=conv.original_ext,
                    converter_used=conv.converter_used,
                    converted=conv.converted,
                    document_id=ing.document_id,
                    version_id=ing.version_id,
                    version_number=ing.version_number,
                    title=ing.title,
                    action=ing.action if ing.action != "detected_new" else "ingested",  # type: ignore[arg-type]
                    status=ing.status,
                    message=f"{prefix}{ing.message}",
                    chunk_count=ing.chunk_count,
                    qdrant_sync_status=ing.qdrant_sync_status,
                )
            )
        except (DocumentConversionError, LegalDocumentParseError, Exception) as exc:
            error_count += 1
            items.append(
                FolderUploadFileItem(
                    original_filename=raw_name,
                    original_ext=ext,
                    action="error",
                    status="error",
                    message=str(exc),
                )
            )

    summary = (
        f"Đã xử lý {len(files)} tệp trong thư mục: "
        f"lọc hợp lệ {supported_count} (tự chuyển đổi {converted_count} tệp .doc/.docx/.pdf), "
        f"tự bỏ qua {filtered_out_count} tệp không phải văn bản | "
        f"Nạp mới {ingested_count}, phiên bản mới {updated_count}, trùng lặp {skipped_dup_count}, "
        f"xung đột {conflict_count}, lỗi {error_count}."
    )
    if current_user:
        log_activity(
            db,
            user=current_user,
            action="upload_folder",
            resource="legal_documents",
            detail=summary,
            commit=True,
        )
    return FolderUploadResponse(
        total_received=len(files),
        supported_count=supported_count,
        filtered_out_count=filtered_out_count,
        converted_count=converted_count,
        ingested_count=ingested_count,
        updated_count=updated_count,
        skipped_duplicate_count=skipped_dup_count,
        conflict_count=conflict_count,
        error_count=error_count,
        items=items,
        message=summary,
    )


@router.post("/api/legal-documents/create", response_model=IngestionFileResult, tags=["Legal Documents"])
def create_legal_document_json(
    payload: LegalDocumentCreateTextRequest,
    current_user: UserORM | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> IngestionFileResult:
    _guard_write_access(current_user)
    safe_stem = Path(payload.filename).stem
    target_filename = f"{safe_stem}.json"
    doc_json = {
        "title": payload.title,
        "document_number": payload.document_number,
        "document_type": payload.document_type,
        "issuing_authority": payload.issuing_authority,
        "issue_date": payload.issue_date,
        "effective_date": payload.effective_date,
        "expiry_date": payload.expiry_date,
        "status": payload.status,
        "source": payload.source,
        "content": payload.content,
    }
    raw_bytes = json.dumps(doc_json, ensure_ascii=False, indent=2).encode("utf-8")
    try:
        res = legal_ingestion_service.save_uploaded_legal_file(
            db,
            filename=target_filename,
            content=raw_bytes,
            allow_update=payload.allow_update or bool(payload.target_document_id),
            target_document_id=payload.target_document_id,
            change_note=payload.change_note or "",
            actor_user_id=current_user.id if current_user else None,
            actor_username=current_user.username if current_user else "system",
        )
        if current_user:
            log_activity(
                db,
                user=current_user,
                action="create_version" if res.action == "updated" else "create_document",
                resource="legal_document",
                target_id=res.document_id,
                result_status=res.status,
                detail=res.message,
                commit=True,
            )
        return res
    except LegalDocumentParseError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/api/legal-documents/resync-failed", response_model=ScanAndIngestResponse, tags=["Legal Documents"])
def resync_failed_legal_documents(
    current_user: UserORM | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> ScanAndIngestResponse:
    _guard_write_access(current_user)
    actor = current_user.username if current_user else "admin"
    res = legal_ingestion_service.resync_failed_documents(db, actor_username=actor)
    if current_user:
        log_activity(
            db,
            user=current_user,
            action="resync_failed_documents",
            resource="legal_documents",
            detail=res.message,
            commit=True,
        )
    return res


@router.get(
    "/api/legal-documents/chunks",
    response_model=LegalDocumentChunksResponse,
    tags=["Legal Documents"],
)
def get_legal_document_chunks_by_query(
    document_id: str = Query(..., min_length=1),
    version_id: str | None = Query(default=None),
    search: str | None = Query(default=None),
    article: str | None = Query(default=None),
    chapter: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> LegalDocumentChunksResponse:
    """Query-param endpoint an toàn cho mọi document_id chứa dấu '/' (vd: 135/2020/NĐ-CP) trên Vercel/proxy."""
    return get_legal_document_chunks(
        document_id=document_id,
        version_id=version_id,
        search=search,
        article=article,
        chapter=chapter,
        page=page,
        page_size=page_size,
        db=db,
    )


@router.get("/api/legal-documents/{document_id}", response_model=LegalDocumentDetailResponse, tags=["Legal Documents"])
def get_legal_document_detail(
    document_id: str,
    version_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> LegalDocumentDetailResponse:
    detail = legal_ingestion_service.get_document_detail(db, document_id, version_id=version_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy văn bản pháp luật.")
    return detail


@router.get(
    "/api/legal-documents/{document_id}/versions",
    response_model=DocumentVersionListResponse,
    tags=["Data Versioning"],
)
def get_legal_document_versions(
    document_id: str,
    db: Session = Depends(get_db),
) -> DocumentVersionListResponse:
    res = legal_ingestion_service.list_document_versions(db, document_id)
    if res is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy văn bản pháp luật.")
    return res


@router.get(
    "/api/legal-documents/{document_id}/versions/compare",
    response_model=DocumentVersionCompareResponse,
    tags=["Data Versioning"],
)
def compare_legal_document_versions(
    document_id: str,
    base_version_id: str = Query(..., description="Mã phiên bản gốc (vd: DOC-xxx-V001)"),
    target_version_id: str = Query(..., description="Mã phiên bản đối chiếu (vd: DOC-xxx-V002)"),
    db: Session = Depends(get_db),
) -> DocumentVersionCompareResponse:
    try:
        res = legal_ingestion_service.compare_versions(db, document_id, base_version_id, target_version_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if res is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy văn bản pháp luật.")
    return res


@router.post(
    "/api/legal-documents/{document_id}/versions/{version_id}/restore",
    response_model=DocumentVersionRestoreResponse,
    tags=["Data Versioning"],
)
def restore_legal_document_version(
    document_id: str,
    version_id: str,
    payload: DocumentVersionRestoreRequest | None = Body(default=None),
    current_user: UserORM | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> DocumentVersionRestoreResponse:
    _guard_write_access(current_user)
    req = payload or DocumentVersionRestoreRequest()
    actor = current_user.username if current_user else "admin"
    try:
        res = legal_ingestion_service.restore_version(
            db,
            document_id=document_id,
            target_version_id=version_id,
            reason=req.reason,
            actor_username=actor,
        )
        log_activity(
            db,
            user=current_user,
            action="restore_version",
            resource="document_version",
            target_id=version_id,
            detail=res.message,
            commit=True,
        )
        return res
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (ValueError, QdrantConnectionError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/api/legal-documents/{document_id}/versions/{version_id}/retry",
    response_model=IngestionFileResult,
    tags=["Data Versioning"],
)
def retry_failed_document_version(
    document_id: str,
    version_id: str,
    current_user: UserORM | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> IngestionFileResult:
    _guard_write_access(current_user)
    actor = current_user.username if current_user else "admin"
    try:
        res = legal_ingestion_service.retry_failed_version(
            db,
            document_id=document_id,
            version_id=version_id,
            actor_username=actor,
        )
        log_activity(
            db,
            user=current_user,
            action="retry_version",
            resource="document_version",
            target_id=version_id,
            result_status=res.status,
            detail=res.message,
            commit=True,
        )
        return res
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (LegalDocumentParseError, ValueError, QdrantConnectionError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/api/legal-documents/{document_id}/download", tags=["Data Versioning"])
def download_current_document_file(
    document_id: str,
    db: Session = Depends(get_db),
):
    resolved = legal_ingestion_service.resolve_version_download_path(db, document_id, version_id=None)
    if resolved is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy tệp văn bản để tải xuống.")
    fpath, dl_name = resolved
    return FileResponse(path=str(fpath), filename=dl_name, media_type="application/octet-stream")


@router.get("/api/legal-documents/{document_id}/versions/{version_id}/download", tags=["Data Versioning"])
def download_specific_version_file(
    document_id: str,
    version_id: str,
    db: Session = Depends(get_db),
):
    resolved = legal_ingestion_service.resolve_version_download_path(db, document_id, version_id=version_id)
    if resolved is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy tệp của phiên bản yêu cầu.")
    fpath, dl_name = resolved
    return FileResponse(path=str(fpath), filename=dl_name, media_type="application/octet-stream")


@router.put("/api/legal-documents/{document_id}/legal-status", response_model=LegalDocumentSummary, tags=["Legal Documents"])
def update_legal_document_validity_status(
    document_id: str,
    payload: LegalStatusUpdateRequest,
    current_user: UserORM | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> LegalDocumentSummary:
    _guard_write_access(current_user)
    actor = current_user.username if current_user else "admin"
    try:
        updated = legal_ingestion_service.update_legal_status(
            db,
            document_id,
            legal_status=payload.legal_status,
            effective_date=payload.effective_date,
            expiry_date=payload.expiry_date,
            note=payload.note,
            actor_username=actor,
        )
    except LegalDocumentParseError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if updated is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy văn bản pháp luật.")
    log_activity(
        db,
        user=current_user,
        action="update_legal_status",
        resource="legal_document",
        target_id=document_id,
        detail=f"Đổi trạng thái pháp lý của '{updated.title}' sang '{payload.legal_status}' ({payload.note}).",
        commit=True,
    )
    return updated


@router.put("/api/legal-documents/{document_id}", response_model=LegalDocumentSummary, tags=["Legal Documents"])
def update_legal_document_metadata(
    document_id: str,
    payload: LegalDocumentUpdateRequest,
    current_user: UserORM | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> LegalDocumentSummary:
    _guard_write_access(current_user)
    actor = current_user.username if current_user else "admin"
    updated = legal_ingestion_service.update_document_metadata(
        db,
        document_id,
        payload.model_dump(exclude_none=True),
        actor_username=actor,
    )
    if updated is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy văn bản pháp luật.")
    if current_user:
        log_activity(
            db,
            user=current_user,
            action="update_document_metadata",
            resource="legal_document",
            target_id=document_id,
            detail=f"Cập nhật metadata văn bản '{updated.title}'.",
            commit=True,
        )
    return updated


@router.post("/api/legal-documents/{document_id}/reingest", response_model=IngestionFileResult, tags=["Legal Documents"])
def reingest_legal_document(
    document_id: str,
    current_user: UserORM | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> IngestionFileResult:
    _guard_write_access(current_user)
    actor = current_user.username if current_user else "admin"
    res = legal_ingestion_service.reingest_document(db, document_id, actor_username=actor)
    if res is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy văn bản pháp luật.")
    return res


@router.get(
    "/api/legal-documents/{document_id:path}/chunks",
    response_model=LegalDocumentChunksResponse,
    tags=["Legal Documents"],
)
def get_legal_document_chunks(
    document_id: str,
    version_id: str | None = Query(default=None),
    search: str | None = Query(default=None),
    article: str | None = Query(default=None),
    chapter: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> LegalDocumentChunksResponse:
    res = legal_ingestion_service.get_document_chunks(
        db,
        document_id,
        version_id=version_id,
        search=search,
        article=article,
    )
    if res is not None:
        from backend.app.schemas.legal import ChapterSummary
        from backend.services.team_bridge import legal_chunk_sort_key

        all_items = sorted(
            res.items,
            key=lambda ch: legal_chunk_sort_key(
                {
                    "chapter": ch.chapter,
                    "article": ch.article,
                    "clause": ch.clause,
                    "point": ch.point,
                    "chunk_id": ch.chunk_id,
                }
            ),
        )
        chapter_counts: dict[str, int] = {}
        for ch in all_items:
            cname = (ch.chapter or "").strip()
            if cname:
                chapter_counts[cname] = chapter_counts.get(cname, 0) + 1
        if chapter and chapter.strip():
            ch_low = chapter.strip().lower()
            all_items = [c for c in all_items if (c.chapter or "").strip().lower() == ch_low]
        total = len(all_items)
        start = (page - 1) * page_size
        paged = all_items[start : start + page_size]
        return LegalDocumentChunksResponse(
            document_id=res.document_id,
            version_id=res.version_id,
            version_number=res.version_number,
            document_title=res.document_title,
            document_number=res.document_number,
            total_chunks=total,
            page=page,
            page_size=page_size,
            has_more=(start + len(paged)) < total,
            chapters=[ChapterSummary(name=k, chunk_count=v) for k, v in chapter_counts.items()],
            data_source="local_db",
            is_fallback=False,
            fallback_warning=None,
            needs_review=res.needs_review,
            items=paged,
        )

    # Fallback: tra cứu văn bản thật từ Supabase Cloud / kho tích hợp theo đúng document_id / so_hieu (không tạo giả)
    from backend.app.schemas.legal import ChapterSummary, LegalChunk
    from backend.services.team_bridge import get_document_chunks_from_cloud

    cloud_res = get_document_chunks_from_cloud(
        document_id=document_id,
        article=article,
        search=search,
        chapter=chapter,
        page=page,
        page_size=page_size,
    )
    if cloud_res is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy văn bản pháp luật.")
    return LegalDocumentChunksResponse(
        document_id=cloud_res["document_id"],
        version_id=cloud_res.get("version_id"),
        version_number=int(cloud_res.get("version_number") or 1),
        document_title=cloud_res["document_title"],
        document_number=cloud_res.get("document_number"),
        total_chunks=int(cloud_res.get("total_chunks", len(cloud_res["items"]))),
        page=int(cloud_res.get("page") or page),
        page_size=int(cloud_res.get("page_size") or page_size),
        has_more=bool(cloud_res.get("has_more", False)),
        chapters=[ChapterSummary(**c) for c in (cloud_res.get("chapters") or [])],
        data_source=str(cloud_res.get("data_source") or "supabase"),
        is_fallback=bool(cloud_res.get("is_fallback", False)),
        fallback_warning=cloud_res.get("fallback_warning"),
        needs_review=False,
        items=[LegalChunk(**item) for item in cloud_res["items"]],
    )


@router.delete("/api/legal-documents/{document_id}", tags=["Legal Documents"])
def delete_legal_document(
    document_id: str,
    delete_source_file: bool = Query(default=False),
    current_user: UserORM | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> dict:
    _guard_write_access(current_user)
    actor = current_user.username if current_user else "admin"
    try:
        res = legal_ingestion_service.delete_document(
            db,
            document_id,
            delete_source_file=delete_source_file,
            actor_username=actor,
        )
    except QdrantConnectionError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    if res is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy văn bản pháp luật cần xóa.")
    if current_user:
        log_activity(
            db,
            user=current_user,
            action="delete_document",
            resource="legal_document",
            target_id=document_id,
            detail=f"Xóa văn bản '{res.get('title', document_id)}'.",
            commit=True,
        )
    return res


# Endpoint cũ giữ nguyên tương thích ngược
@router.get("/api/documents", response_model=DocumentsResponse, tags=["Documents"])
def get_documents(
    search: str | None = Query(default=None),
    doc_type: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> DocumentsResponse:
    return data_service.get_documents(db=db, search=search, doc_type=doc_type)


# ---------------------------------------------------------------------------
# RAG Endpoints
# ---------------------------------------------------------------------------
@router.post("/api/rag/search", response_model=RagSearchResponse, tags=["RAG"])
def rag_search(payload: RagSearchRequest) -> RagSearchResponse:
    retriever = legal_ingestion_service.get_retriever()
    return search_rag_corpus(
        retriever=retriever,
        query=payload.query,
        top_k=payload.top_k,
        score_threshold=payload.score_threshold,
        as_of_date=payload.as_of_date,
        version_id=payload.version_id,
    )


@router.post("/api/rag/ingest", response_model=ScanAndIngestResponse, tags=["RAG"])
def rag_ingest(
    payload: IngestRequest | None = Body(default=None),
    current_user: UserORM | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> ScanAndIngestResponse:
    return ingest_legal_documents(payload=payload, current_user=current_user, db=db)


@router.get("/api/rag/status", response_model=LegalDocumentsStatsResponse, tags=["RAG"])
def rag_status(db: Session = Depends(get_db)) -> LegalDocumentsStatsResponse:
    return legal_ingestion_service.get_stats(db)


# ---------------------------------------------------------------------------
# Agent Endpoints
# ---------------------------------------------------------------------------
@router.post("/api/agent/analyze", response_model=AgentAnalyzeResponse, tags=["Agent"])
def agent_analyze(payload: AgentAnalyzeRequest) -> AgentAnalyzeResponse:
    return analyze_question_structured(payload.question)


@router.get("/api/agent/status", tags=["Agent"])
def agent_status(db: Session = Depends(get_db)) -> dict:
    total_runs = db.query(AgentRunLogORM).count()
    self_corr_runs = db.query(AgentRunLogORM).filter(AgentRunLogORM.self_correction_attempts > 0).count()
    error_runs = db.query(AgentRunLogORM).filter(AgentRunLogORM.error_message.is_not(None)).count()
    retriever = legal_ingestion_service.get_retriever()
    q_avail, q_detail = retriever.is_available()
    return {
        "status": "online" if (runtime_state.app_mode == "live" and q_avail) else "demo",
        "app_mode": runtime_state.app_mode,
        "max_self_correction_attempts": runtime_state.max_self_correction_attempts,
        "qdrant_ready": q_avail,
        "qdrant_detail": q_detail,
        "total_runs": total_runs,
        "self_correction_runs": self_corr_runs,
        "error_runs": error_runs,
        "pipeline_stages": [
            "Query Analysis",
            "Legal Issue Decomposition",
            "Retrieval (Active Versions)",
            "Legal Analysis",
            "Citation Validation",
            "Self-Correction",
        ],
    }


@router.get("/api/agent/logs", response_model=list[AgentRunLogItem], tags=["Agent"])
def agent_logs(
    limit: int = Query(default=50, ge=1, le=200),
    current_user: UserORM = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[AgentRunLogItem]:
    rows = db.execute(select(AgentRunLogORM).order_by(desc(AgentRunLogORM.created_at)).limit(limit)).scalars().all()
    items: list[AgentRunLogItem] = []
    for r in rows:
        raw_stages = json.loads(r.stages_json or "[]")
        items.append(
            AgentRunLogItem(
                id=r.id,
                request_id=r.request_id,
                conversation_id=r.conversation_id,
                question=r.question,
                overall_status=r.overall_status,
                self_correction_attempts=r.self_correction_attempts,
                error_message=r.error_message,
                latency_ms=r.latency_ms,
                is_mock=r.is_mock,
                stages=[ProcessingStepItem(**s) for s in raw_stages],
                created_at=r.created_at,
            )
        )
    return items


# ---------------------------------------------------------------------------
# Citation Validator Endpoints
# ---------------------------------------------------------------------------
@router.post("/api/citations/validate", response_model=CitationValidateResponse, tags=["Citations"])
def validate_citation_endpoint(
    payload: CitationValidateRequest,
    db: Session = Depends(get_db),
) -> CitationValidateResponse:
    return validate_citation_against_corpus(db, payload)


@router.get("/api/citations/report", response_model=CitationReportResponse, tags=["Citations"])
def get_citation_report(db: Session = Depends(get_db)) -> CitationReportResponse:
    rows = db.execute(select(CitationRecordORM)).scalars().all()
    total = len(rows)
    valid = sum(1 for r in rows if r.validation_status == "PASS")
    invalid = sum(1 for r in rows if r.validation_status == "FAIL")
    insufficient = sum(1 for r in rows if r.validation_status == "UNVERIFIED")
    needs_rev = sum(1 for r in rows if r.validation_status == "NEEDS_REVIEW")
    mock_cnt = sum(1 for r in rows if r.is_mock)
    live_cnt = total - mock_cnt

    agent_rows = db.execute(select(AgentRunLogORM)).scalars().all()
    sc_runs = sum(1 for a in agent_rows if a.self_correction_attempts > 0)
    sc_total = sum(a.self_correction_attempts for a in agent_rows)

    checked_decided = valid + invalid
    pass_rate = round((valid / checked_decided) * 100, 1) if checked_decided > 0 else None
    return CitationReportResponse(
        total_checked=total,
        valid_count=valid,
        invalid_count=invalid,
        insufficient_count=insufficient,
        needs_review_count=needs_rev,
        self_correction_runs=sc_runs,
        total_self_correction_attempts=sc_total,
        pass_rate=pass_rate,
        mock_count=mock_cnt,
        live_count=live_cnt,
    )


@router.get("/api/citations", response_model=list[CitationLogItem], tags=["Citations"])
def get_citations(
    status: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> list[CitationLogItem]:
    return data_service.get_citations(db, status=status, limit=limit)


@router.get("/api/citations/{citation_id}", response_model=CitationLogItem, tags=["Citations"])
def get_citation_detail(
    citation_id: str,
    db: Session = Depends(get_db),
) -> CitationLogItem:
    row = db.get(CitationRecordORM, citation_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy bản ghi trích dẫn.")
    return CitationLogItem(
        id=row.id,
        request_id=row.request_id,
        question=row.question,
        claim=row.claim,
        document_name=row.document_name,
        document_number=row.document_number,
        article=row.article,
        clause=row.clause,
        point=row.point,
        evidence=row.evidence,
        validation_status=row.validation_status,  # type: ignore[arg-type]
        validation_reason=row.validation_reason,
        relevance_score=row.relevance_score,
        is_mock=row.is_mock,
        created_at=row.created_at,
    )


# ---------------------------------------------------------------------------
# Statistics & Evaluation
# ---------------------------------------------------------------------------
@router.get("/api/statistics", response_model=StatisticsResponse, tags=["Statistics"])
def get_statistics(db: Session = Depends(get_db)) -> StatisticsResponse:
    return data_service.get_statistics(db, current_mode=runtime_state.app_mode)


@router.post("/api/evaluation/run", response_model=EvaluationResultsResponse, tags=["Evaluation"])
def run_evaluation(
    payload: EvaluationRunRequest,
    db: Session = Depends(get_db),
) -> EvaluationResultsResponse:
    return data_service.run_evaluation(db, payload=payload, current_mode=runtime_state.app_mode)


@router.get("/api/evaluation/results", response_model=EvaluationResultsResponse, tags=["Evaluation"])
def get_evaluation_results(db: Session = Depends(get_db)) -> EvaluationResultsResponse:
    return data_service.get_latest_evaluation(db, current_mode=runtime_state.app_mode)
