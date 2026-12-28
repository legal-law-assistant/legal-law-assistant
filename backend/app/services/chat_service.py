from __future__ import annotations

import hashlib
import json
import logging
import os
import threading
import time
import uuid
from collections import defaultdict
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


class IdempotencyConflictError(ValueError):
    """Cùng request_id nhưng khác người dùng hoặc khác nội dung câu hỏi / conversation_id / ngày hiệu lực."""


class IdempotencyInProgressError(RuntimeError):
    """Yêu cầu gốc cùng request_id vẫn đang chạy khi follower hết thời gian chờ."""


_INFLIGHT_LOCK = threading.Lock()
_INFLIGHT_SLOTS: dict[tuple[str, str], dict] = {}


def _request_fingerprint(
    question: str,
    as_of_date: str | None,
    conversation_id: str | None = None,
) -> str:
    norm = f"{(question or '').strip()}|{(as_of_date or '').strip()}|{(conversation_id or '').strip()}"
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


def resolve_principal_scope(
    current_user: UserORM | None,
    guest_session_header: str | None = None,
) -> str:
    """
    Trả về định danh scope duy nhất cho người dùng đăng nhập hoặc phiên khách:
    - Đã đăng nhập: `user:<user_id>` (chỉ tin JWT đã xác thực ở Backend).
    - Khách có `X-Guest-Session`: HMAC-SHA256 của token bằng `jwt_secret_key` -> không thể giả mạo scope của khách khác.
    - Khách không gửi header: scope tạm duy nhất theo request (`guest:anon:<uuid>`) -> không bao giờ dùng chung `"guest"`.
    """
    import hmac

    if current_user is not None:
        return f"user:{current_user.id}"
    raw_guest = (guest_session_header or "").strip()
    if raw_guest:
        secret = get_settings().jwt_secret_key.encode("utf-8")
        digest = hmac.new(secret, raw_guest.encode("utf-8"), hashlib.sha256).hexdigest()[:24]
        return f"guest:{digest}"
    return f"guest:anon:{uuid.uuid4().hex}"


def acquire_inflight_slot(
    request_id: str | None,
    current_user: UserORM | None,
    question: str,
    as_of_date: str | None,
    *,
    conversation_id: str | None = None,
    principal_scope: str | None = None,
    wait_timeout: float = 95.0,
) -> tuple[bool, dict | None]:
    """
    Single-flight coordinator chống gọi Agent/Gemini trùng khi nhiều request đồng thời gửi cùng request_id:
    - Trả `(True, slot)` cho leader (được phép gọi Agent 1 lần duy nhất).
    - Follower chờ leader hoàn tất rồi nhận lại kết quả `(False, result_dict)` mà không gọi Agent lần 2.
    - Nếu leader chưa xong khi hết timeout -> raise IdempotencyInProgressError (KHÔNG để follower tự thành leader mới).
    - Nếu cùng request_id nhưng khác nội dung câu hỏi / conversation_id / as_of_date -> raise IdempotencyConflictError (HTTP 409).
    - Lưu ý serverless đa instance: khóa RAM chỉ bảo vệ trong 1 worker process; chưa tự đổi schema Supabase
      để thêm bảng `idempotency_keys` (BLOCKED — chống trùng xuyên instance hiện dựa vào PK `QueryHistoryORM.id`).
    """
    rid = (request_id or "").strip()
    if not rid:
        return True, None
    user_scope = principal_scope or resolve_principal_scope(current_user)
    key = (user_scope, rid)
    fp = _request_fingerprint(question, as_of_date, conversation_id)

    with _INFLIGHT_LOCK:
        existing = _INFLIGHT_SLOTS.get(key)
        if existing is None:
            slot = {"event": threading.Event(), "fp": fp, "result": None, "error": None}
            _INFLIGHT_SLOTS[key] = slot
            return True, slot
        if existing["fp"] != fp:
            raise IdempotencyConflictError(
                "Trùng request_id nhưng nội dung câu hỏi, conversation_id hoặc ngày hiệu lực khác nhau."
            )
        wait_event = existing["event"]

    finished = wait_event.wait(timeout=wait_timeout)
    if not finished:
        raise IdempotencyInProgressError(
            "Yêu cầu cùng request_id vẫn đang được xử lý. Vui lòng thử lại sau."
        )
    if existing.get("error") is not None:
        raise existing["error"]
    if existing.get("result") is not None:
        return False, dict(existing["result"])
    raise IdempotencyInProgressError(
        "Yêu cầu cùng request_id đã kết thúc nhưng không có kết quả khả dụng."
    )


def release_inflight_slot(
    request_id: str | None,
    current_user: UserORM | None,
    slot: dict | None,
    *,
    principal_scope: str | None = None,
    result: dict | None = None,
    error: Exception | None = None,
) -> None:
    if slot is None:
        return
    rid = (request_id or "").strip()
    user_scope = principal_scope or resolve_principal_scope(current_user)
    slot["result"] = dict(result) if isinstance(result, dict) else result
    slot["error"] = error
    slot["event"].set()
    with _INFLIGHT_LOCK:
        if _INFLIGHT_SLOTS.get((user_scope, rid)) is slot:
            _INFLIGHT_SLOTS.pop((user_scope, rid), None)

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

try:
    from agent.graph import LegalAgentOrchestrator
    from agent.validator import CitationValidator
except ImportError:
    from backend.app._compat.agent_graph import LegalAgentOrchestrator
    from backend.app._compat.agent_validator import CitationValidator
from backend.app.core.config import get_settings
from backend.app.core.database import (
    AgentRunLogORM,
    ChatFeedbackORM,
    CitationRecordORM,
    QueryHistoryORM,
    UserORM,
)
from backend.app.schemas.legal import (
    AppMode,
    ChatFeedbackRequest,
    ChatFeedbackResponse,
    ChatRequest,
    ChatResponse,
    CitationItem,
    ConversationSummary,
    HistorySummary,
    LegalIssueItem,
    PipelineTraceStep,
    ProcessingStatusInfo,
    SelfCorrectionInfo,
    StructuredAnswerSections,
    ValidationDetailItem,
)
from backend.app.services.ai_integration import enrich_chat_response
from backend.app.services.legal_ingestion_service import legal_ingestion_service
from backend.app.services.mock_service import build_demo_chat_response


class RuntimeState:
    def __init__(self) -> None:
        settings = get_settings()
        self.app_mode: AppMode = "live" if settings.app_mode.lower() == "live" else "demo"
        self.llm_model: str = settings.llm_model
        self.max_self_correction_attempts: int = settings.max_self_correction_attempts


runtime_state = RuntimeState()


MAX_HISTORY_MESSAGES = 12
MAX_HISTORY_MESSAGE_CHARS = 1200
MAX_HISTORY_CONTEXT_CHARS = 3000


def sanitize_history_messages(
    raw_history: list[dict] | None,
    *,
    current_question: str | None = None,
) -> list[dict[str, str]]:
    """
    Chuẩn hóa lịch sử hội thoại theo đúng hợp đồng Agent b6fad0a:
    - Chỉ cho phép role 'user' và 'assistant' (từ chối system/developer/tool).
    - Giữ đúng thứ tự thời gian, tối đa 12 messages, 1.200 ký tự/message, 3.000 ký tự tổng context.
    - Không đưa câu hỏi hiện tại vào history hai lần.
    """
    if not raw_history:
        return []
    cleaned: list[dict[str, str]] = []
    for item in raw_history:
        if not isinstance(item, dict):
            continue
        role = str(item.get("role") or "").strip().lower()
        if role not in {"user", "assistant"}:
            continue
        content = str(item.get("content") or "").strip()
        if not content:
            continue
        cleaned.append({"role": role, "content": content[:MAX_HISTORY_MESSAGE_CHARS]})

    # Loại bỏ trường hợp câu hỏi hiện tại đã lỡ nằm ở cuối lịch sử
    cur_norm = (current_question or "").strip()
    if cur_norm and cleaned and cleaned[-1]["role"] == "user" and cleaned[-1]["content"].strip() == cur_norm:
        cleaned.pop()

    # Cắt từ cuối lên để giữ các lượt gần nhất trong giới hạn 12 messages & 3.000 ký tự
    bounded_rev: list[dict[str, str]] = []
    total_chars = 0
    for msg in reversed(cleaned[-MAX_HISTORY_MESSAGES:]):
        msg_len = len(msg["content"])
        if total_chars + msg_len > MAX_HISTORY_CONTEXT_CHARS:
            remaining = MAX_HISTORY_CONTEXT_CHARS - total_chars
            if remaining >= 40:
                bounded_rev.append({"role": msg["role"], "content": msg["content"][:remaining]})
            break
        bounded_rev.append(msg)
        total_chars += msg_len
    bounded_rev.reverse()
    return bounded_rev


def load_server_conversation_history(
    db: Session,
    *,
    conversation_id: str | None,
    current_user: UserORM | None,
    current_question: str | None = None,
) -> list[dict[str, str]]:
    """
    Lấy lịch sử hội thoại ĐÁNG TIN CẬY từ Database theo đúng (user_id, conversation_id):
    - Không bao giờ tin tưởng history client gửi lên.
    - Không bao giờ đọc chéo lịch sử giữa các tài khoản hoặc lịch sử của Guest chưa xác thực.
    - Sắp xếp tăng dần theo thời gian (created_at ASC).
    """
    if not conversation_id or not conversation_id.strip() or current_user is None:
        return []
    rows = (
        db.execute(
            select(QueryHistoryORM)
            .where(
                QueryHistoryORM.conversation_id == conversation_id.strip(),
                QueryHistoryORM.user_id == current_user.id,
            )
            .order_by(QueryHistoryORM.created_at.asc())
        )
        .scalars()
        .all()
    )
    turns: list[dict[str, str]] = []
    for row in rows:
        if row.question and row.question.strip():
            turns.append({"role": "user", "content": row.question.strip()})
        if row.answer and row.answer.strip():
            turns.append({"role": "assistant", "content": row.answer.strip()})
    return sanitize_history_messages(turns, current_question=current_question)


def _map_team_status_to_internal(status_val: str | None) -> str:
    up = str(status_val or "").upper()
    if up == "VALID":
        return "PASS"
    if up == "INVALID":
        return "FAIL"
    if up == "PARTIALLY_VALID":
        return "NEEDS_REVIEW"
    return "UNVERIFIED"


def _map_internal_status_to_team(status_val: str | None) -> str:
    up = str(status_val or "").upper()
    if up == "PASS":
        return "VALID"
    if up == "FAIL":
        return "INVALID"
    if up == "NEEDS_REVIEW":
        return "PARTIALLY_VALID"
    return "NOT_VALIDATED"


def verify_request_ownership_and_payload(
    row: QueryHistoryORM,
    *,
    current_user: UserORM | None,
    principal_scope: str | None = None,
    question: str | None = None,
    as_of_date: str | None = None,
    conversation_id: str | None = None,
) -> dict:
    """
    Kiểm tra quyền sở hữu và sự khớp nhau của payload khi retry theo `request_id`:
    - `user_id` khác -> raise IdempotencyConflictError (HTTP 409).
    - Nếu là khách (`user_id is None`): đối chiếu `structured_result_json.principal_scope` (HMAC).
      Fail-closed với bản ghi khách cũ thiếu `principal_scope` -> raise IdempotencyConflictError (HTTP 409).
    - Kiểm tra khớp `question`, `as_of_date`, và `conversation_id` (nếu client có gửi `conversation_id`).
    """
    uid = current_user.id if current_user else None
    if row.user_id != uid:
        raise IdempotencyConflictError("request_id đã được sử dụng bởi tài khoản hoặc phiên khác.")
    structured = json.loads(row.structured_result_json or "{}")
    if uid is None:
        stored_scope = str(structured.get("principal_scope") or "").strip()
        eff_scope = (principal_scope or "").strip()
        if not stored_scope or not eff_scope or stored_scope != eff_scope:
            raise IdempotencyConflictError("request_id đã được sử dụng bởi tài khoản hoặc phiên khách khác.")
    if question is not None:
        same_q = (row.question or "").strip() == question.strip()
        same_date = (structured.get("as_of_date") or "").strip() == (as_of_date or "").strip()
        if not same_q or not same_date:
            raise IdempotencyConflictError("Cùng request_id nhưng nội dung câu hỏi hoặc ngày hiệu lực khác nhau.")
    if conversation_id is not None and conversation_id.strip():
        if (row.conversation_id or "").strip() != conversation_id.strip():
            raise IdempotencyConflictError("Cùng request_id nhưng conversation_id khác nhau.")
    return structured


def find_existing_ask_v1_turn(
    db: Session,
    request_id: str | None,
    current_user: UserORM | None,
    *,
    principal_scope: str | None = None,
    question: str | None = None,
    as_of_date: str | None = None,
    conversation_id: str | None = None,
) -> dict | None:
    """
    Chống gọi Agent 2 lần và chống ghi trùng lịch sử nếu client gửi lại cùng request_id:
    - Không bao giờ trả kết quả của người dùng/khách khác (raise IdempotencyConflictError -> HTTP 409).
    - Phát hiện cùng request_id nhưng khác nội dung câu hỏi, conversation_id hoặc as_of_date (HTTP 409).
    """
    if not request_id or not request_id.strip():
        return None
    row = db.get(QueryHistoryORM, request_id.strip())
    if row is None:
        return None
    structured = verify_request_ownership_and_payload(
        row,
        current_user=current_user,
        principal_scope=principal_scope,
        question=question,
        as_of_date=as_of_date,
        conversation_id=conversation_id,
    )
    cits = json.loads(row.citations_json or "[]")
    return {
        "answer": row.answer,
        "citations": [
            {
                "document_id": c.get("document_id"),
                "version_id": c.get("version_id"),
                "chunk_id": c.get("chunk_id"),
                "document_name": c.get("document_name") or "Văn bản pháp luật",
                "document_number": c.get("document_number"),
                "article": c.get("article"),
                "clause": c.get("clause"),
                "point": c.get("point"),
                "url": c.get("source_url") or c.get("url"),
                "issue_date": c.get("issue_date"),
                "effective_date": c.get("effective_date"),
                "excerpt": c.get("evidence") or c.get("excerpt") or "",
                "validation_status": _map_internal_status_to_team(c.get("validation_status")),
            }
            for c in cits
        ],
        "citation_status": _map_internal_status_to_team(row.citation_status),
        "request_id": row.id,
        "conversation_id": row.conversation_id,
        "as_of_date": structured.get("as_of_date"),
        "app_mode": row.app_mode,
        "is_mock": bool(row.is_mock),
        "retry_count": int((json.loads(row.self_correction_json or "{}")).get("attempts") or 0),
        "self_correction_attempts": int((json.loads(row.self_correction_json or "{}")).get("attempts") or 0),
        "history_used": bool(structured.get("history_used", False)),
        "limitations": structured.get("limitations") or [],
    }


def persist_ask_v1_turn(
    db: Session,
    *,
    question: str,
    ask_response: dict,
    current_user: UserORM | None,
    elapsed_ms: int,
    as_of_date: str | None = None,
    principal_scope: str | None = None,
) -> dict:
    """
    Thống nhất lưu trữ lịch sử, hội thoại, citation logs và Admin telemetry cho `POST /api/v1/ask`
    cùng hệ bảng với `POST /api/chat` (chống trùng request_id, cách ly theo user_id).
    """
    settings = get_settings()
    req_id = str(ask_response.get("request_id") or f"REQ-{uuid.uuid4().hex[:10].upper()}")
    conv_id = str(ask_response.get("conversation_id") or f"CONV-{uuid.uuid4().hex[:10].upper()}")
    ask_response["request_id"] = req_id
    ask_response["conversation_id"] = conv_id

    # Chống ghi trùng request_id
    if db.get(QueryHistoryORM, req_id) is not None:
        return ask_response

    user_id = current_user.id if current_user else None
    internal_status = _map_team_status_to_internal(ask_response.get("citation_status"))
    now = datetime.now(timezone.utc)
    is_mock = bool(ask_response.get("is_mock", False))
    app_mode = str(ask_response.get("app_mode") or runtime_state.app_mode or "live")
    attempts = int(ask_response.get("self_correction_attempts") or 0)
    raw_citations = ask_response.get("citations") or []

    mapped_citations = []
    for c in raw_citations:
        cd = c.model_dump() if hasattr(c, "model_dump") else dict(c)
        mapped_citations.append(
            {
                "document_id": cd.get("document_id"),
                "version_id": cd.get("version_id"),
                "chunk_id": cd.get("chunk_id"),
                "document_name": cd.get("document_name") or "Văn bản pháp luật",
                "document_number": cd.get("document_number"),
                "article": cd.get("article"),
                "clause": cd.get("clause"),
                "point": cd.get("point"),
                "evidence": cd.get("excerpt") or "",
                "quoted_text": cd.get("excerpt") or "",
                "source_url": cd.get("url"),
                "issue_date": cd.get("issue_date"),
                "effective_date": cd.get("effective_date"),
                "validation_status": _map_team_status_to_internal(cd.get("validation_status")),
            }
        )

    eff_scope = principal_scope or resolve_principal_scope(current_user)
    structured_payload = {
        "as_of_date": as_of_date or ask_response.get("as_of_date"),
        "principal_scope": eff_scope,
        "llm_model": runtime_state.llm_model or settings.llm_model,
        "conclusion": ask_response.get("answer") or "",
        "explanation": "",
        "limitations": ask_response.get("limitations") or [],
        "verification_label": str(ask_response.get("citation_status") or "NOT_VALIDATED"),
        "history_used": bool(ask_response.get("history_used", False)),
    }

    db.add(
        QueryHistoryORM(
            id=req_id,
            conversation_id=conv_id,
            user_id=user_id,
            question=question,
            answer=str(ask_response.get("answer") or ""),
            analysis_json="[]",
            citations_json=json.dumps(mapped_citations, ensure_ascii=False),
            citation_status=internal_status,
            self_correction_json=json.dumps(
                {"attempts": attempts, "performed": attempts > 0, "max_attempts": attempts, "steps": []},
                ensure_ascii=False,
            ),
            pipeline_trace_json="[]",
            structured_result_json=json.dumps(structured_payload, ensure_ascii=False),
            is_mock=is_mock,
            app_mode=app_mode,
            processing_time_ms=max(0, int(elapsed_ms)),
            created_at=now,
        )
    )
    db.add(
        AgentRunLogORM(
            id=f"AGT-{uuid.uuid4().hex[:10].upper()}",
            request_id=req_id,
            conversation_id=conv_id,
            user_id=user_id,
            question=question,
            stages_json="[]",
            overall_status=internal_status,
            self_correction_attempts=attempts,
            error_message=None,
            latency_ms=max(0, int(elapsed_ms)),
            is_mock=is_mock,
            created_at=now,
        )
    )
    for mc in mapped_citations:
        db.add(
            CitationRecordORM(
                id=f"CIT-{uuid.uuid4().hex[:10].upper()}",
                request_id=req_id,
                question=question,
                claim=question[:240],
                document_name=mc["document_name"],
                document_number=mc.get("document_number"),
                article=mc.get("article"),
                clause=mc.get("clause"),
                point=mc.get("point"),
                evidence=mc.get("evidence") or "",
                validation_status=mc["validation_status"],
                validation_reason="Đồng bộ từ POST /api/v1/ask",
                relevance_score=None,
                is_mock=is_mock,
                created_at=now,
            )
        )
    from sqlalchemy.exc import IntegrityError
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
    return ask_response


def process_chat(
    db: Session,
    request: ChatRequest,
    current_user: UserORM | None = None,
    *,
    principal_scope: str | None = None,
) -> ChatResponse:
    from fastapi import HTTPException
    from backend.services.team_bridge import run_team_ask, validate_as_of_date

    # Kiểm tra chặt định dạng as_of_date (trả HTTP 422 nếu sai định dạng, không âm thầm bỏ qua)
    if request.as_of_date is not None and request.as_of_date.strip():
        try:
            normalized_as_of = validate_as_of_date(request.as_of_date)
            request.as_of_date = normalized_as_of.isoformat() if normalized_as_of else None
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    eff_scope = principal_scope or resolve_principal_scope(current_user)
    eff_req_id = (request.request_id or "").strip() or None
    if eff_req_id:
        existing_row = db.get(QueryHistoryORM, eff_req_id)
        if existing_row is not None:
            try:
                verify_request_ownership_and_payload(
                    existing_row,
                    current_user=current_user,
                    principal_scope=eff_scope,
                    question=request.question,
                    as_of_date=request.as_of_date,
                    conversation_id=request.conversation_id,
                )
            except IdempotencyConflictError as exc:
                raise HTTPException(status_code=409, detail=str(exc)) from exc
            return _row_to_chat_response(existing_row)

    # Single-flight lock dùng chung với POST /api/v1/ask
    slot: dict | None = None
    if eff_req_id:
        try:
            is_leader, slot_result = acquire_inflight_slot(
                eff_req_id,
                current_user,
                request.question,
                request.as_of_date,
                conversation_id=request.conversation_id,
                principal_scope=eff_scope,
            )
        except IdempotencyConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except IdempotencyInProgressError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        if not is_leader:
            existing_after = db.get(QueryHistoryORM, eff_req_id)
            if existing_after is not None:
                return _row_to_chat_response(existing_after)
            if isinstance(slot_result, dict) and "processing_status" in slot_result:
                return ChatResponse(**slot_result)
            raise HTTPException(
                status_code=409,
                detail="Yêu cầu cùng request_id đã được xử lý ở luồng khác nhưng không tìm thấy bản ghi lịch sử.",
            )
        slot = slot_result

    try:
        return _execute_and_persist_chat(
            db=db,
            request=request,
            current_user=current_user,
            eff_scope=eff_scope,
            eff_req_id=eff_req_id,
            slot=slot,
        )
    except Exception as exc:
        release_inflight_slot(eff_req_id, current_user, slot, principal_scope=eff_scope, error=exc)
        raise


def _execute_and_persist_chat(
    *,
    db: Session,
    request: ChatRequest,
    current_user: UserORM | None,
    eff_scope: str,
    eff_req_id: str | None,
    slot: dict | None,
) -> ChatResponse:
    from backend.services.team_bridge import run_team_ask

    settings = get_settings()
    mode = runtime_state.app_mode
    max_attempts = runtime_state.max_self_correction_attempts
    error_message: str | None = None

    if mode == "demo":
        response = build_demo_chat_response(
            request=request,
            max_attempts=max_attempts,
        )
        if eff_req_id:
            response.request_id = eff_req_id
        response.as_of_date = request.as_of_date
    else:
        retriever = legal_ingestion_service.get_retriever()
        local_qdrant_ready, _ = retriever.is_available()
        has_supabase_cloud = bool((os.getenv("SUPABASE_DB_URL") or "").strip())
        has_llm_key = bool((settings.llm_api_key or os.getenv("GOOGLE_API_KEY") or "").strip())
        try:
            import agent.runner  # type: ignore  # noqa: F401
            agent_ready = True
        except Exception:
            agent_ready = False
        if local_qdrant_ready or not (has_supabase_cloud and has_llm_key and agent_ready):
            orchestrator = LegalAgentOrchestrator(
                retriever=retriever,
                validator=CitationValidator(),
                llm_api_key=settings.llm_api_key,
                llm_model=runtime_state.llm_model or settings.llm_model,
                llm_base_url=settings.llm_base_url,
                max_attempts=max_attempts,
            )
            try:
                response = orchestrator.run_live(
                    question=request.question,
                    conversation_id=request.conversation_id,
                    as_of_date=request.as_of_date,
                )
                if eff_req_id:
                    response.request_id = eff_req_id
            except Exception as exc:
                error_message = str(exc)
                db.add(
                    AgentRunLogORM(
                        id=f"AGT-{uuid.uuid4().hex[:10].upper()}",
                        request_id=eff_req_id or f"ERR-{uuid.uuid4().hex[:10].upper()}",
                        conversation_id=request.conversation_id,
                        user_id=current_user.id if current_user else None,
                        question=request.question,
                        stages_json="[]",
                        overall_status="error",
                        self_correction_attempts=0,
                        error_message=error_message,
                        latency_ms=0,
                        is_mock=False,
                        created_at=datetime.now(timezone.utc),
                    )
                )
                db.commit()
                raise
        else:
            # Thống nhất luồng /api/chat và /api/v1/ask trên Cloud/Supabase với server-side history + Agent b6fad0a
            t0 = time.perf_counter()
            server_history = load_server_conversation_history(
                db,
                conversation_id=request.conversation_id,
                current_user=current_user,
                current_question=request.question,
            )
            ask_res = run_team_ask(
                question=request.question,
                conversation_id=request.conversation_id,
                as_of_date=request.as_of_date,
                request_id=eff_req_id,
                history=server_history,
            )
            elapsed_ms = int((time.perf_counter() - t0) * 1000)
            internal_status = _map_team_status_to_internal(ask_res.get("citation_status"))
            attempts = int(ask_res.get("retry_count") or ask_res.get("self_correction_attempts") or 0)
            mapped_cits = []
            for c in ask_res.get("citations") or []:
                cd = c.model_dump() if hasattr(c, "model_dump") else dict(c)
                c_status = _map_team_status_to_internal(cd.get("validation_status"))
                mapped_cits.append(
                    CitationItem(
                        claim=request.question[:240],
                        chunk_id=cd.get("chunk_id"),
                        document_id=cd.get("document_id"),
                        version_id=cd.get("version_id"),
                        document_name=cd.get("document_name") or "Văn bản pháp luật",
                        document_number=cd.get("document_number"),
                        article=cd.get("article"),
                        clause=cd.get("clause"),
                        point=cd.get("point"),
                        evidence=cd.get("excerpt") or "",
                        quoted_text=cd.get("excerpt") or "",
                        source_url=cd.get("url"),
                        issue_date=cd.get("issue_date"),
                        effective_date=cd.get("effective_date"),
                        validation_status=c_status,  # type: ignore[arg-type]
                        support_status="SUPPORTED" if c_status == "PASS" else ("UNSUPPORTED" if c_status == "FAIL" else "INSUFFICIENT_EVIDENCE"),
                    )
                )
            response = ChatResponse(
                request_id=str(ask_res.get("request_id") or eff_req_id or f"REQ-{uuid.uuid4().hex[:10].upper()}"),
                conversation_id=str(ask_res.get("conversation_id") or request.conversation_id or f"CONV-{uuid.uuid4().hex[:10].upper()}"),
                question=request.question,
                as_of_date=ask_res.get("as_of_date") or request.as_of_date,
                answer=str(ask_res.get("answer") or ""),
                conclusion=str(ask_res.get("answer") or ""),
                explanation="",
                limitations=list(ask_res.get("limitations") or []),
                citations=mapped_cits,
                citation_status=internal_status,  # type: ignore[arg-type]
                verification_label=str(ask_res.get("citation_status") or "NOT_VALIDATED"),
                self_correction=SelfCorrectionInfo(
                    attempts=attempts,
                    performed=attempts > 0,
                    max_attempts=max_attempts,
                    steps=[],
                ),
                is_mock=bool(ask_res.get("is_mock", False)),
                app_mode="live" if str(ask_res.get("app_mode") or "live") != "demo" else "demo",
                processing_time_ms=elapsed_ms,
                created_at=datetime.now(timezone.utc),
            )

    response = enrich_chat_response(db, response)

    used_llm_model = (
        f"{runtime_state.llm_model or settings.llm_model} (DEMO)"
        if response.is_mock
        else (runtime_state.llm_model or settings.llm_model)
    )

    structured_payload = {
        "as_of_date": response.as_of_date,
        "principal_scope": eff_scope,
        "llm_model": used_llm_model,
        "conclusion": response.conclusion,
        "explanation": response.explanation,
        "structured_sections": response.structured_sections.model_dump(),
        "limitations": response.limitations,
        "verification_label": response.verification_label,
        "validation_details": [v.model_dump() for v in response.validation_details],
        "processing_status": response.processing_status.model_dump(),
    }

    now = response.created_at or datetime.now(timezone.utc)
    user_id = current_user.id if current_user else None

    history_row = QueryHistoryORM(
        id=response.request_id,
        conversation_id=response.conversation_id,
        user_id=user_id,
        question=response.question,
        answer=response.answer,
        analysis_json=json.dumps([a.model_dump() for a in response.analysis], ensure_ascii=False),
        citations_json=json.dumps([c.model_dump() for c in response.citations], ensure_ascii=False),
        citation_status=response.citation_status,
        self_correction_json=json.dumps(response.self_correction.model_dump(), ensure_ascii=False),
        pipeline_trace_json=json.dumps([p.model_dump() for p in response.pipeline_trace], ensure_ascii=False),
        structured_result_json=json.dumps(structured_payload, ensure_ascii=False),
        is_mock=response.is_mock,
        app_mode=response.app_mode,
        processing_time_ms=response.processing_time_ms,
        created_at=now,
    )
    db.add(history_row)

    db.add(
        AgentRunLogORM(
            id=f"AGT-{uuid.uuid4().hex[:10].upper()}",
            request_id=response.request_id,
            conversation_id=response.conversation_id,
            user_id=user_id,
            question=response.question,
            stages_json=json.dumps([s.model_dump() for s in response.processing_status.steps], ensure_ascii=False),
            overall_status=response.citation_status,
            self_correction_attempts=response.self_correction.attempts,
            error_message=error_message,
            latency_ms=response.processing_time_ms,
            is_mock=response.is_mock,
            created_at=now,
        )
    )

    for cit in response.citations:
        db.add(
            CitationRecordORM(
                id=str(uuid.uuid4()),
                request_id=response.request_id,
                question=response.question,
                claim=cit.claim or response.question,
                document_name=cit.document_name,
                document_number=cit.document_number,
                article=cit.article,
                clause=cit.clause,
                point=cit.point,
                evidence=cit.evidence,
                validation_status=cit.validation_status,
                validation_reason=cit.validation_reason or "",
                relevance_score=cit.relevance_score,
                is_mock=response.is_mock,
                created_at=now,
            )
        )

    db.commit()
    release_inflight_slot(eff_req_id, current_user, slot, principal_scope=eff_scope, result=response.model_dump())
    return response


def _row_to_chat_response(row: QueryHistoryORM) -> ChatResponse:
    structured = json.loads(row.structured_result_json or "{}")
    sections_raw = structured.get("structured_sections") or {}
    resp = ChatResponse(
        request_id=row.id,
        conversation_id=row.conversation_id,
        question=row.question,
        as_of_date=structured.get("as_of_date"),
        answer=row.answer,
        conclusion=structured.get("conclusion", ""),
        explanation=structured.get("explanation", ""),
        structured_sections=StructuredAnswerSections(**sections_raw) if sections_raw else StructuredAnswerSections(),
        limitations=structured.get("limitations", []),
        verification_label=structured.get("verification_label", "Chưa đủ bằng chứng"),
        validation_details=[
            ValidationDetailItem(**v) for v in structured.get("validation_details", [])
        ],
        processing_status=ProcessingStatusInfo(**structured["processing_status"])
        if structured.get("processing_status")
        else ProcessingStatusInfo(),
        analysis=[LegalIssueItem(**x) for x in json.loads(row.analysis_json or "[]")],
        citations=[CitationItem(**x) for x in json.loads(row.citations_json or "[]")],
        citation_status=row.citation_status,  # type: ignore[arg-type]
        self_correction=SelfCorrectionInfo(**json.loads(row.self_correction_json or "{}")),
        pipeline_trace=[PipelineTraceStep(**x) for x in json.loads(row.pipeline_trace_json or "[]")],
        is_mock=row.is_mock,
        app_mode=row.app_mode,  # type: ignore[arg-type]
        processing_time_ms=row.processing_time_ms,
        created_at=row.created_at,
    )
    return resp


def _verify_row_ownership(row: QueryHistoryORM, current_user: UserORM | None) -> None:
    """
    Kiểm tra chặt quyền sở hữu lịch sử tra cứu (Mục 5.3 & Mục 10):
    - Bản ghi gắn với tài khoản (`row.user_id is not None`) chỉ được xem/xóa bởi chính chủ tài khoản đó hoặc Admin.
    - Người dùng đã đăng nhập (`role == 'user'`) cũng không được mở bản ghi của người dùng khác.
    """
    if current_user is not None and current_user.role == "admin":
        return
    if row.user_id is not None:
        if current_user is None or row.user_id != current_user.id:
            raise PermissionError("Bạn không có quyền truy cập lịch sử tra cứu của tài khoản khác.")


def list_history(
    db: Session,
    search: str | None = None,
    limit: int = 100,
    current_user: UserORM | None = None,
    all_users_for_admin: bool = False,
) -> list[HistorySummary]:
    if current_user is not None:
        if current_user.role == "admin" and all_users_for_admin:
            stmt = select(QueryHistoryORM).order_by(desc(QueryHistoryORM.created_at)).limit(limit)
        else:
            # Người dùng đã đăng nhập chỉ thấy đúng lịch sử của tài khoản mình
            stmt = (
                select(QueryHistoryORM)
                .where(QueryHistoryORM.user_id == current_user.id)
                .order_by(desc(QueryHistoryORM.created_at))
                .limit(limit)
            )
    else:
        stmt = (
            select(QueryHistoryORM)
            .where(QueryHistoryORM.user_id.is_(None))
            .order_by(desc(QueryHistoryORM.created_at))
            .limit(limit)
        )

    rows = db.execute(stmt).scalars().all()
    if search and search.strip():
        term = search.strip().lower()
        rows = [r for r in rows if term in r.question.lower() or term in r.answer.lower()]

    result: list[HistorySummary] = []
    for r in rows:
        citations = json.loads(r.citations_json or "[]")
        self_corr = json.loads(r.self_correction_json or "{}")
        preview = r.answer.replace("\n", " ").strip()
        if len(preview) > 160:
            preview = preview[:157] + "..."
        result.append(
            HistorySummary(
                id=r.id,
                conversation_id=r.conversation_id,
                question=r.question,
                answer_preview=preview,
                citation_status=r.citation_status,  # type: ignore[arg-type]
                citations_count=len(citations),
                self_correction_performed=bool(self_corr.get("performed", False)),
                is_mock=r.is_mock,
                app_mode=r.app_mode,
                processing_time_ms=r.processing_time_ms,
                created_at=r.created_at,
            )
        )
    return result


def list_conversations(
    db: Session,
    search: str | None = None,
    current_user: UserORM | None = None,
) -> list[ConversationSummary]:
    if current_user is not None:
        stmt = (
            select(QueryHistoryORM)
            .where(QueryHistoryORM.user_id == current_user.id)
            .order_by(desc(QueryHistoryORM.created_at))
        )
    else:
        stmt = (
            select(QueryHistoryORM)
            .where(QueryHistoryORM.user_id.is_(None))
            .order_by(desc(QueryHistoryORM.created_at))
        )
    rows = db.execute(stmt).scalars().all()

    grouped: dict[str, list[QueryHistoryORM]] = defaultdict(list)
    for r in rows:
        cid = r.conversation_id or r.id
        grouped[cid].append(r)

    summaries: list[ConversationSummary] = []
    for cid, msgs in grouped.items():
        msgs_sorted = sorted(msgs, key=lambda x: x.created_at)
        first = msgs_sorted[0]
        latest = msgs_sorted[-1]
        if search and search.strip():
            term = search.strip().lower()
            if not any(term in m.question.lower() or term in m.answer.lower() for m in msgs_sorted):
                continue
        preview = latest.answer.replace("\n", " ").strip()
        if len(preview) > 150:
            preview = preview[:147] + "..."
        summaries.append(
            ConversationSummary(
                conversation_id=cid,
                title=first.question[:90] + ("..." if len(first.question) > 90 else ""),
                last_question=latest.question,
                last_answer_preview=preview,
                message_count=len(msgs_sorted),
                latest_citation_status=latest.citation_status,  # type: ignore[arg-type]
                is_mock=latest.is_mock,
                updated_at=latest.created_at,
            )
        )
    summaries.sort(key=lambda s: s.updated_at, reverse=True)
    return summaries


def get_conversation_messages(
    db: Session,
    conversation_id: str,
    current_user: UserORM | None = None,
) -> list[ChatResponse]:
    rows = db.execute(
        select(QueryHistoryORM)
        .where((QueryHistoryORM.conversation_id == conversation_id) | (QueryHistoryORM.id == conversation_id))
        .order_by(QueryHistoryORM.created_at)
    ).scalars().all()
    for r in rows:
        _verify_row_ownership(r, current_user)
    return [_row_to_chat_response(r) for r in rows]


def delete_conversation(
    db: Session,
    conversation_id: str,
    current_user: UserORM | None = None,
) -> int:
    rows = db.execute(
        select(QueryHistoryORM).where(
            (QueryHistoryORM.conversation_id == conversation_id) | (QueryHistoryORM.id == conversation_id)
        )
    ).scalars().all()
    if not rows:
        return 0

    for r in rows:
        _verify_row_ownership(r, current_user)

    req_ids = [r.id for r in rows]
    db.query(CitationRecordORM).filter(CitationRecordORM.request_id.in_(req_ids)).delete(synchronize_session=False)
    db.query(AgentRunLogORM).filter(AgentRunLogORM.request_id.in_(req_ids)).delete(synchronize_session=False)
    db.query(ChatFeedbackORM).filter(ChatFeedbackORM.request_id.in_(req_ids)).delete(synchronize_session=False)
    for r in rows:
        db.delete(r)
    db.commit()
    return len(rows)


def get_history_detail(
    db: Session,
    item_id: str,
    current_user: UserORM | None = None,
) -> ChatResponse | None:
    row = db.get(QueryHistoryORM, item_id)
    if row is None:
        return None
    _verify_row_ownership(row, current_user)
    return _row_to_chat_response(row)


def delete_history_item(
    db: Session,
    item_id: str,
    current_user: UserORM | None = None,
) -> bool:
    row = db.get(QueryHistoryORM, item_id)
    if row is None:
        return False
    _verify_row_ownership(row, current_user)
    db.query(CitationRecordORM).filter(CitationRecordORM.request_id == item_id).delete()
    db.query(AgentRunLogORM).filter(AgentRunLogORM.request_id == item_id).delete()
    db.query(ChatFeedbackORM).filter(ChatFeedbackORM.request_id == item_id).delete()
    db.delete(row)
    db.commit()
    return True


def clear_all_history(db: Session, current_user: UserORM | None = None) -> int:
    if current_user is not None:
        rows = db.execute(
            select(QueryHistoryORM).where(QueryHistoryORM.user_id == current_user.id)
        ).scalars().all()
    else:
        rows = db.execute(
            select(QueryHistoryORM).where(QueryHistoryORM.user_id.is_(None))
        ).scalars().all()

    req_ids = [r.id for r in rows]
    if req_ids:
        db.query(CitationRecordORM).filter(CitationRecordORM.request_id.in_(req_ids)).delete(synchronize_session=False)
        db.query(AgentRunLogORM).filter(AgentRunLogORM.request_id.in_(req_ids)).delete(synchronize_session=False)
        db.query(ChatFeedbackORM).filter(ChatFeedbackORM.request_id.in_(req_ids)).delete(synchronize_session=False)
        for r in rows:
            db.delete(r)
        db.commit()
    return len(rows)


def submit_chat_feedback(
    db: Session,
    request_id: str,
    payload: ChatFeedbackRequest,
    current_user: UserORM | None = None,
) -> ChatFeedbackResponse | None:
    row = db.get(QueryHistoryORM, request_id)
    if row is None:
        return None
    fb = ChatFeedbackORM(
        id=f"FB-{uuid.uuid4().hex[:10].upper()}",
        request_id=request_id,
        user_id=current_user.id if current_user else None,
        rating=payload.rating,
        helpful=payload.helpful,
        comment=payload.comment,
        created_at=datetime.now(timezone.utc),
    )
    db.add(fb)
    db.commit()
    return ChatFeedbackResponse(
        id=fb.id,
        request_id=fb.request_id,
        rating=fb.rating,
        helpful=fb.helpful,
        comment=fb.comment,
        created_at=fb.created_at,
    )
