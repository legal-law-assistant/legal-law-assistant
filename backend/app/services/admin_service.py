from __future__ import annotations

import json
import os
import uuid
from collections import defaultdict
from datetime import datetime, timezone

from sqlalchemy import desc, select, text
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.core.database import (
    ActivityLogORM,
    AgentRunLogORM,
    CitationRecordORM,
    DocumentVersionORM,
    IngestionLogORM,
    LegalDocumentORM,
    QueryHistoryORM,
    SoftwareReleaseORM,
    TestRunReportORM,
    UserORM,
)
from backend.app.schemas.legal import (
    ActivityLogItem,
    AdminDashboardResponse,
    AdminQueryDetailResponse,
    AdminQueryListItem,
    CitationLogItem,
    IngestionLogItem,
    ServiceHealthItem,
    SystemConfigResponse,
    TestRunReportItem,
    UserProfile,
)
from backend.app.services.chat_service import _row_to_chat_response, list_history, runtime_state
from backend.app.services.legal_ingestion_service import LegalIngestionService


def log_activity(
    db: Session,
    *,
    action: str,
    resource: str,
    detail: str,
    target_id: str | None = None,
    result_status: str = "success",
    user: UserORM | None = None,
    commit: bool = False,
) -> None:
    db.add(
        ActivityLogORM(
            id=f"ACT-{uuid.uuid4().hex[:10].upper()}",
            user_id=user.id if user else None,
            username=user.username if user else "anonymous",
            action=action,
            resource=resource,
            target_id=target_id,
            result_status=result_status,
            detail=detail,
            created_at=datetime.now(timezone.utc),
        )
    )
    if commit:
        db.commit()


def to_user_profile(user: UserORM) -> UserProfile:
    return UserProfile(
        id=user.id,
        username=user.username,
        email=user.email,
        full_name=user.full_name,
        role=user.role,  # type: ignore[arg-type]
        is_active=user.is_active,
        created_at=user.created_at,
        last_login_at=user.last_login_at,
    )


def mask_api_key(key: str) -> str:
    clean = (key or "").strip()
    if not clean:
        return "Chưa cấu hình"
    if len(clean) <= 8:
        return "*" * len(clean)
    return f"{clean[:4]}••••••••{clean[-4:]}"


def get_system_config_masked() -> SystemConfigResponse:
    settings = get_settings()
    supa_url = (os.getenv("SUPABASE_DB_URL") or "").strip()
    db_backend = (
        "Supabase PostgreSQL Cloud"
        if supa_url
        else ("PostgreSQL" if settings.database_url.startswith("postgres") else "SQLite (local fallback)")
    )
    effective_key = (settings.llm_api_key or os.getenv("GOOGLE_API_KEY") or "").strip()
    return SystemConfigResponse(
        app_mode=runtime_state.app_mode,
        software_version=settings.software_version,
        llm_provider=settings.llm_provider,
        llm_model=runtime_state.llm_model or settings.llm_model,
        llm_base_url=settings.llm_base_url or "(Mặc định theo nhà cung cấp)",
        llm_api_key_configured=bool(effective_key),
        llm_api_key_masked=mask_api_key(effective_key),
        embedding_model=settings.embedding_model,
        qdrant_mode="supabase_fts" if supa_url else settings.qdrant_mode,
        qdrant_url="Supabase Cloud (pgvector/FTS)" if supa_url else settings.qdrant_url,
        qdrant_collection=settings.qdrant_collection,
        database_backend=db_backend,
        max_self_correction_attempts=runtime_state.max_self_correction_attempts,
        auto_scan_on_startup=settings.auto_scan_on_startup,
    )


def build_admin_dashboard(db: Session, ingestion_service: LegalIngestionService) -> AdminDashboardResponse:
    settings = get_settings()
    mode = runtime_state.app_mode

    current_rel = db.execute(
        select(SoftwareReleaseORM).where(SoftwareReleaseORM.is_current.is_(True))
    ).scalar_one_or_none()
    sw_ver = current_rel.version if current_rel else settings.software_version

    supa_connected = False
    supa_docs = 0
    supa_chunks = 0
    try:
        from backend.services.team_bridge import get_integration_status as _get_int_status
        _int = _get_int_status()
        supa_connected = bool(_int.get("supabase_connected"))
        supa_docs = int(_int.get("supabase_documents") or 0)
        supa_chunks = int(_int.get("supabase_chunks") or 0)
    except Exception:
        pass

    # 1. Database health
    try:
        db.execute(text("SELECT 1"))
        if supa_connected:
            db_kind = f"Supabase PostgreSQL Cloud ({supa_docs} văn bản / {supa_chunks:,} chunks)"
        elif settings.database_url.startswith("postgres"):
            db_kind = "PostgreSQL"
        else:
            db_kind = "SQLite (local fallback)"
        db_status = ServiceHealthItem(name="PostgreSQL / Database", status="online", detail=f"Đang hoạt động ({db_kind})")
    except Exception as exc:
        db_status = ServiceHealthItem(name="PostgreSQL / Database", status="offline", detail=str(exc))

    # 2. Vector Store / Supabase health
    if supa_connected:
        q_conn = True
        q_avail = supa_chunks > 0
        qdrant_status = ServiceHealthItem(
            name="Supabase Vector / FTS",
            status="online",
            detail=f"Supabase Cloud FTS/pgvector: {supa_docs} văn bản / {supa_chunks:,} chunks sẵn sàng.",
        )
    else:
        retriever = ingestion_service.get_retriever()
        q_conn, q_conn_detail = retriever.check_connection()
        q_avail, q_avail_detail = retriever.is_available()
        qdrant_status = ServiceHealthItem(
            name="Qdrant Vector DB",
            status="online" if q_conn else ("demo" if mode == "demo" else "offline"),
            detail=q_avail_detail if q_avail else q_conn_detail,
        )

    # 3. LLM health (không báo online/LIVE chỉ vì có biến môi trường key)
    llm_ok = bool((settings.llm_api_key or os.getenv("GOOGLE_API_KEY") or "").strip())
    llm_rt = "unverified"
    llm_err = None
    try:
        from backend.services.team_bridge import get_llm_runtime_state as _get_llm_rt

        rt_info = _get_llm_rt()
        llm_rt = str(rt_info.get("status") or "unverified")
        llm_err = rt_info.get("last_error")
    except Exception:
        pass

    model_name = runtime_state.llm_model or settings.llm_model
    if not llm_ok:
        llm_st = "demo" if mode == "demo" else "not_configured"
        llm_det = "Chưa cấu hình GOOGLE_API_KEY / LLM_API_KEY trong biến môi trường"
    elif llm_rt == "live":
        llm_st = "online"
        llm_det = f"Đã xác thực gọi LLM thực tế thành công ({model_name})"
    elif llm_rt == "degraded":
        llm_st = "degraded"
        llm_det = f"Đã cấu hình {model_name} nhưng lượt gọi gần nhất lỗi ({llm_err or 'LLMError'})"
    else:
        llm_st = "configured"
        llm_det = f"Đã cấu hình khóa cho {model_name} (chưa xác thực cuộc gọi thực tế)"

    llm_status = ServiceHealthItem(name="LLM API", status=llm_st, detail=llm_det)  # type: ignore[arg-type]

    backend_status = ServiceHealthItem(
        name="FastAPI Backend",
        status="online",
        detail=f"Đang phục vụ API v{sw_ver} (APP_MODE={mode.upper()})",
    )

    agent_rag_status = ServiceHealthItem(
        name="Agent & RAG Pipeline",
        status="online" if (supa_connected or q_avail or q_conn) else "demo",
        detail=(
            f"Sẵn sàng truy xuất {supa_chunks:,} chunks từ {supa_docs} văn bản trên Supabase Cloud + Citation Validator 6 tiêu chí (Self-Correction tối đa {runtime_state.max_self_correction_attempts} lượt)."
            if supa_connected
            else f"Sẵn sàng truy xuất trên các phiên bản ACTIVE + Citation Validator 6 tiêu chí (Self-Correction tối đa {runtime_state.max_self_correction_attempts} lượt)."
            if q_conn
            else "Đang chạy chế độ mô phỏng DEMO."
        ),
    )

    # 4. Real DB counts — zero fake statistics
    docs = db.execute(select(LegalDocumentORM)).scalars().all()
    versions = db.execute(select(DocumentVersionORM)).scalars().all()
    total_documents = len(docs)
    total_versions = max(len(versions), total_documents)
    synced_documents = sum(1 for d in docs if d.qdrant_sync_status == "synced")
    active_documents = sum(
        1
        for d in docs
        if d.qdrant_sync_status == "synced" and "ngừng sử dụng" not in (d.status or "").lower()
    )
    processing_documents = (
        sum(1 for v in versions if v.status in {"PENDING", "PROCESSING"})
        if versions
        else sum(1 for d in docs if d.qdrant_sync_status == "pending")
    )
    failed_documents = sum(1 for d in docs if d.qdrant_sync_status == "failed") + sum(
        1 for v in versions if v.status == "FAILED" and v.version_number > 1
    )
    total_chunks = sum(d.chunk_count for d in docs)

    query_rows = db.execute(select(QueryHistoryORM).order_by(QueryHistoryORM.created_at)).scalars().all()
    total_queries = len(query_rows)
    total_users = db.query(UserORM).count()

    avg_response_time_ms: float | None = None
    if query_rows:
        avg_response_time_ms = round(
            sum(q.processing_time_ms or 0 for q in query_rows) / len(query_rows),
            1,
        )

    day_buckets: dict[str, dict[str, int]] = defaultdict(lambda: {"total": 0, "pass": 0, "fail": 0, "unverified": 0})
    for q in query_rows:
        day_key = q.created_at.strftime("%Y-%m-%d") if q.created_at else "unknown"
        day_buckets[day_key]["total"] += 1
        st = (q.citation_status or "").upper()
        if st == "PASS":
            day_buckets[day_key]["pass"] += 1
        elif st == "FAIL":
            day_buckets[day_key]["fail"] += 1
        else:
            day_buckets[day_key]["unverified"] += 1

    queries_over_time = [
        {"date": d_key, **counts} for d_key, counts in sorted(day_buckets.items())[-14:]
    ]

    agent_logs = db.execute(select(AgentRunLogORM)).scalars().all()
    error_count = sum(1 for a in agent_logs if a.error_message or a.overall_status == "error")
    successful_queries_count = max(0, total_queries - sum(1 for a in agent_logs if a.error_message))

    citations = db.execute(select(CitationRecordORM)).scalars().all()
    total_cit = len(citations)
    cit_pass = sum(1 for c in citations if c.validation_status == "PASS")
    cit_fail = sum(1 for c in citations if c.validation_status == "FAIL")
    cit_unv = sum(1 for c in citations if c.validation_status in {"UNVERIFIED", "NEEDS_REVIEW"})
    cit_decided = cit_pass + cit_fail
    citation_pass_rate = round((cit_pass / cit_decided) * 100, 1) if cit_decided > 0 else None

    self_corr_count = sum(1 for a in agent_logs if (a.self_correction_attempts or 0) > 0)

    recent_queries = list_history(
        db,
        limit=10,
        current_user=UserORM(id="admin", username="admin", email="admin@legalai.vn", full_name="Admin", password_hash="", role="admin"),
        all_users_for_admin=True,
    )
    recent_ing_rows = db.execute(
        select(IngestionLogORM).order_by(desc(IngestionLogORM.created_at)).limit(10)
    ).scalars().all()
    recent_ingestion_logs = [
        IngestionLogItem(
            id=lg.id,
            file_path=lg.file_path,
            document_id=lg.document_id,
            version_id=lg.version_id,
            actor_username=lg.actor_username or "system",
            action=lg.action,
            status=lg.status,
            message=lg.message,
            checksum=lg.checksum,
            chunk_count=lg.chunk_count,
            created_at=lg.created_at,
        )
        for lg in recent_ing_rows
    ]

    return AdminDashboardResponse(
        app_mode=mode,
        software_version=sw_ver,
        total_documents=total_documents,
        total_versions=total_versions,
        active_documents=active_documents,
        processing_documents=processing_documents,
        ingested_synced_documents=synced_documents,
        failed_documents=failed_documents,
        total_chunks=total_chunks,
        total_queries=total_queries,
        successful_queries_count=successful_queries_count,
        total_users=total_users,
        total_citations_checked=total_cit,
        citation_pass_count=cit_pass,
        citation_fail_count=cit_fail,
        citation_unverified_count=cit_unv,
        citation_pass_rate=citation_pass_rate,
        avg_response_time_ms=avg_response_time_ms,
        error_count=error_count,
        self_correction_count=self_corr_count,
        queries_over_time=queries_over_time,
        backend_status=backend_status,
        qdrant_status=qdrant_status,
        database_status=db_status,
        llm_status=llm_status,
        agent_rag_status=agent_rag_status,
        recent_queries=recent_queries,
        recent_ingestion_logs=recent_ingestion_logs,
    )


def list_activity_logs(
    db: Session,
    *,
    action: str | None = None,
    search: str | None = None,
    limit: int = 100,
) -> list[ActivityLogItem]:
    stmt = select(ActivityLogORM).order_by(desc(ActivityLogORM.created_at)).limit(limit)
    if action and action.strip():
        stmt = (
            select(ActivityLogORM)
            .where(ActivityLogORM.action == action.strip())
            .order_by(desc(ActivityLogORM.created_at))
            .limit(limit)
        )
    rows = db.execute(stmt).scalars().all()
    if search and search.strip():
        q = search.strip().lower()
        rows = [
            r
            for r in rows
            if q in (r.username or "").lower()
            or q in (r.action or "").lower()
            or q in (r.resource or "").lower()
            or q in (r.detail or "").lower()
        ]
    return [
        ActivityLogItem(
            id=r.id,
            user_id=r.user_id,
            username=r.username,
            action=r.action,
            resource=r.resource,
            target_id=r.target_id,
            result_status=r.result_status or "success",
            detail=r.detail,
            created_at=r.created_at,
        )
        for r in rows
    ]


def list_test_reports(db: Session, limit: int = 30) -> list[TestRunReportItem]:
    rows = db.execute(
        select(TestRunReportORM).order_by(desc(TestRunReportORM.created_at)).limit(limit)
    ).scalars().all()
    return [
        TestRunReportItem(
            id=r.id,
            suite_name=r.suite_name,
            category=r.category,
            total=r.total,
            passed=r.passed,
            failed=r.failed,
            skipped=r.skipped,
            duration_ms=r.duration_ms,
            status=r.status,
            output_summary=r.output_summary,
            results=json.loads(r.results_json or "[]"),
            created_at=r.created_at,
        )
        for r in rows
    ]


def save_test_report(
    db: Session,
    *,
    suite_name: str,
    category: str,
    total: int,
    passed: int,
    failed: int,
    skipped: int,
    duration_ms: int,
    output_summary: str,
    results: list[dict],
) -> TestRunReportItem:
    status_val = "passed" if failed == 0 and total > 0 else ("failed" if failed > 0 else "empty")
    row = TestRunReportORM(
        id=f"TST-{uuid.uuid4().hex[:10].upper()}",
        suite_name=suite_name,
        category=category,
        total=total,
        passed=passed,
        failed=failed,
        skipped=skipped,
        duration_ms=duration_ms,
        status=status_val,
        output_summary=output_summary,
        results_json=json.dumps(results, ensure_ascii=False),
        created_at=datetime.now(timezone.utc),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return TestRunReportItem(
        id=row.id,
        suite_name=row.suite_name,
        category=row.category,
        total=row.total,
        passed=row.passed,
        failed=row.failed,
        skipped=row.skipped,
        duration_ms=row.duration_ms,
        status=row.status,
        output_summary=row.output_summary,
        results=results,
        created_at=row.created_at,
    )


def list_admin_queries(
    db: Session,
    *,
    search: str | None = None,
    citation_status: str | None = None,
    limit: int = 100,
) -> list[AdminQueryListItem]:
    rows = db.execute(
        select(QueryHistoryORM).order_by(desc(QueryHistoryORM.created_at)).limit(limit)
    ).scalars().all()
    if citation_status and citation_status.strip():
        st_filter = citation_status.strip().upper()
        rows = [r for r in rows if (r.citation_status or "").upper() == st_filter]
    if search and search.strip():
        q = search.strip().lower()
        rows = [r for r in rows if q in r.question.lower() or q in r.answer.lower()]

    users_by_id = {u.id: u.username for u in db.execute(select(UserORM)).scalars().all()}
    agent_by_req = {
        a.request_id: a for a in db.execute(select(AgentRunLogORM)).scalars().all()
    }
    settings = get_settings()

    items: list[AdminQueryListItem] = []
    for r in rows:
        citations = json.loads(r.citations_json or "[]")
        self_corr = json.loads(r.self_correction_json or "{}")
        structured = json.loads(r.structured_result_json or "{}")
        agent_row = agent_by_req.get(r.id)
        preview = r.answer.replace("\n", " ").strip()
        if len(preview) > 160:
            preview = preview[:157] + "..."
        items.append(
            AdminQueryListItem(
                id=r.id,
                conversation_id=r.conversation_id,
                user_id=r.user_id,
                username=users_by_id.get(r.user_id, "Khách (Guest)") if r.user_id else "Khách (Guest)",
                question=r.question,
                answer_preview=preview,
                citation_status=r.citation_status,  # type: ignore[arg-type]
                citations_count=len(citations),
                self_correction_performed=bool(self_corr.get("performed", False)),
                self_correction_attempts=int(self_corr.get("attempts", 0)),
                overall_status=agent_row.overall_status if agent_row else r.citation_status,
                llm_model=structured.get("llm_model") or (f"{settings.llm_model} (DEMO)" if r.is_mock else settings.llm_model),
                error_message=agent_row.error_message if agent_row else None,
                is_mock=r.is_mock,
                app_mode=r.app_mode,
                processing_time_ms=r.processing_time_ms,
                created_at=r.created_at,
            )
        )
    return items


def get_admin_query_detail(db: Session, request_id: str) -> AdminQueryDetailResponse | None:
    row = db.get(QueryHistoryORM, request_id)
    if row is None:
        return None
    chat_resp = _row_to_chat_response(row)
    structured = json.loads(row.structured_result_json or "{}")
    settings = get_settings()
    user_row = db.get(UserORM, row.user_id) if row.user_id else None
    agent_row = db.execute(
        select(AgentRunLogORM).where(AgentRunLogORM.request_id == request_id)
    ).scalar_one_or_none()
    cit_rows = db.execute(
        select(CitationRecordORM).where(CitationRecordORM.request_id == request_id)
    ).scalars().all()

    cit_items = [
        CitationLogItem(
            id=c.id,
            request_id=c.request_id,
            question=c.question,
            claim=c.claim,
            document_name=c.document_name,
            document_number=c.document_number,
            article=c.article,
            clause=c.clause,
            point=c.point,
            evidence=c.evidence,
            validation_status=c.validation_status,  # type: ignore[arg-type]
            validation_reason=c.validation_reason,
            relevance_score=c.relevance_score,
            is_mock=c.is_mock,
            created_at=c.created_at,
        )
        for c in cit_rows
    ]

    llm_model = structured.get("llm_model") or (
        f"{runtime_state.llm_model or settings.llm_model} (DEMO)"
        if row.is_mock
        else (runtime_state.llm_model or settings.llm_model)
    )
    if agent_row and agent_row.error_message:
        llm_status = "error"
    elif row.is_mock:
        llm_status = "demo"
    elif settings.llm_api_key.strip():
        llm_status = "completed"
    else:
        llm_status = "evidence_synthesized_no_llm_key"

    return AdminQueryDetailResponse(
        request_id=request_id,
        user_id=row.user_id,
        username=user_row.username if user_row else "Khách (Guest)",
        llm_model=llm_model,
        llm_status=llm_status,
        error_message=agent_row.error_message if agent_row else None,
        agent_overall_status=agent_row.overall_status if agent_row else row.citation_status,
        chat=chat_resp,
        citation_records=cit_items,
    )
