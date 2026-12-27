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


def test_qa05_unified_ask_v1_persistence_dedup_and_user_isolation(tmp_path):
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import sessionmaker
    from backend.app.core.database import AgentRunLogORM, Base, QueryHistoryORM, UserORM
    from backend.app.core.security import hash_password
    from backend.app.services.chat_service import (
        find_existing_ask_v1_turn,
        list_conversations,
        persist_ask_v1_turn,
    )

    eng = create_engine(f"sqlite:///{(tmp_path / 'qa05.db').as_posix()}", future=True)
    Base.metadata.create_all(bind=eng)
    S = sessionmaker(bind=eng)
    with S() as db:
        user_a = UserORM(
            id="USR-QA05-A",
            username="user_a",
            email="a@qa05.local",
            full_name="User A",
            password_hash=hash_password("PassA123!"),
            role="user",
            is_active=True,
        )
        user_b = UserORM(
            id="USR-QA05-B",
            username="user_b",
            email="b@qa05.local",
            full_name="User B",
            password_hash=hash_password("PassB123!"),
            role="user",
            is_active=True,
        )
        db.add_all([user_a, user_b])
        db.commit()

        payload = {
            "request_id": "REQ-QA05-DEDUP-1",
            "answer": "Người lao động thử việc tối đa 60 ngày đối với công việc cần trình độ cao đẳng trở lên.",
            "citations": [
                {
                    "document_id": "45/2019/QH14",
                    "document_name": "Bộ luật Lao động 2019",
                    "document_number": "45/2019/QH14",
                    "article": "Điều 25",
                    "excerpt": "Không quá 60 ngày đối với công việc có chức danh nghề nghiệp cần trình độ chuyên môn, kỹ thuật từ cao đẳng trở lên.",
                    "validation_status": "VALID",
                }
            ],
            "citation_status": "VALID",
            "app_mode": "live",
            "is_mock": False,
        }
        saved = persist_ask_v1_turn(
            db,
            question="Thử việc tối đa bao nhiêu ngày?",
            ask_response=dict(payload),
            current_user=user_a,
            elapsed_ms=250,
            as_of_date="2025-01-01",
        )
        assert saved["conversation_id"] and saved["conversation_id"].startswith("CONV-")

        # Gửi trùng request_id -> tìm thấy bản ghi cũ cho user_a, không tạo trùng
        cached = find_existing_ask_v1_turn(db, "REQ-QA05-DEDUP-1", user_a)
        assert cached is not None
        assert cached["conversation_id"] == saved["conversation_id"]
        assert find_existing_ask_v1_turn(db, "REQ-QA05-DEDUP-1", user_b) is None

        # Persist lần 2 cùng request_id không được tạo duplicate row
        persist_ask_v1_turn(
            db,
            question="Thử việc tối đa bao nhiêu ngày?",
            ask_response=dict(saved),
            current_user=user_a,
            elapsed_ms=250,
        )
        assert db.query(QueryHistoryORM).count() == 1
        assert db.query(AgentRunLogORM).count() == 1

        # User isolation: A thấy hội thoại của mình, B KHÔNG thấy
        convs_a = list_conversations(db, current_user=user_a)
        convs_b = list_conversations(db, current_user=user_b)
        assert len(convs_a) == 1
        assert len(convs_b) == 0
    eng.dispose()


def test_qa06_evaluation_real_retrieval_and_honest_na(tmp_path):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from backend.app.core.database import Base
    from backend.app.schemas.legal import EvaluationRunRequest
    from backend.app.services.data_service import LegalDataService

    eng = create_engine(f"sqlite:///{(tmp_path / 'qa06.db').as_posix()}", future=True)
    Base.metadata.create_all(bind=eng)
    S = sessionmaker(bind=eng)
    svc = LegalDataService()
    with S() as db:
        # Trước khi chạy: has_results=False, execution_status='not_run'
        empty = svc.get_latest_evaluation(db, "live")
        assert empty.has_results is False
        assert empty.execution_status == "not_run"

        # Chạy thực tế trên 10 câu (bao gồm cả câu có đáp án + đối chiếu sample vs aggregate)
        res = svc.run_evaluation(
            db,
            payload=EvaluationRunRequest(sample_size=10, difficulty_splits=["Easy", "Hard"]),
            current_mode="live",
        )
        assert res.has_results is True
        assert res.execution_status == "partial_retrieval"
        assert res.dataset_size == len(res.samples) == 10

        rag_var = next(v for v in res.variants if "rag" in v.variant.lower() and "agent" not in v.variant.lower())
        # Chỉ số LLM chưa chạy phải giữ None (N/A), tuyệt đối không bịa 0% hay 100%
        assert rag_var.answer_accuracy is None
        assert rag_var.citation_accuracy is None
        assert rag_var.hallucination_rate is None

        # Đối chiếu công thức Recall@5 khớp đúng với danh sách sample có đáp án
        ans_samples = [s for s in res.samples if s.is_answerable]
        hits = sum(1 for s in ans_samples if s.hit_at_5)
        expected_recall = round(hits / len(ans_samples), 4) if ans_samples else None
        assert rag_var.recall_at_k == expected_recall
    eng.dispose()


def test_qa07_domain_detection_mandatory_eval_cases_and_multi_domain():
    import json
    from pathlib import Path
    from backend.services.team_bridge import _detect_legal_domain

    eval_path = Path(__file__).resolve().parents[2] / "agent" / "data" / "eval_questions.json"
    qs = {q["id"]: q for q in json.loads(eval_path.read_text(encoding="utf-8"))}

    assert _detect_legal_domain(qs["EV-002"]["question"]) == "dan_su"
    assert _detect_legal_domain(qs["EV-009"]["question"]) == "giao_thong"
    assert _detect_legal_domain(qs["EV-017"]["question"]) == "dan_su"
    assert _detect_legal_domain(qs["EV-027"]["question"]) == "giao_duc"
    assert _detect_legal_domain(qs["EV-039"]["question"]) == "giao_thong"

    # Toàn bộ 56 câu có đáp án: 0 câu bị phân sai sang lĩnh vực khác (exact hoặc multi-domain None)
    wrong = []
    for qid, q in qs.items():
        if not q.get("is_answerable"):
            continue
        pred = _detect_legal_domain(q["question"])
        if pred is not None and pred != q["domain"]:
            wrong.append((qid, q["domain"], pred))
    assert wrong == [], f"Misclassified domains: {wrong}"

    # Câu viết lại có 'trường hợp' hoặc 'xử phạt' không bị ép sai lĩnh vực
    assert _detect_legal_domain("Trong trường hợp người lao động bị nợ lương thì xử phạt công ty thế nào?") == "lao_dong"
    # Câu đa lĩnh vực (giao thông + lao động) -> trả None để truy xuất đa lĩnh vực
    assert _detect_legal_domain("Tài xế lái xe gây tai nạn giao thông khi đang đi làm có được hưởng tai nạn lao động không?") is None


def test_qa08_integration_status_ttl_cache_and_invalidation():
    import time
    from backend.services.team_bridge import get_integration_status, invalidate_retrieval_cache

    invalidate_retrieval_cache("v-qa08")
    t0 = time.perf_counter()
    s1 = get_integration_status(force_refresh=True)
    cold_ms = (time.perf_counter() - t0) * 1000.0

    t1 = time.perf_counter()
    s2 = get_integration_status()
    warm_ms = (time.perf_counter() - t1) * 1000.0

    assert s1["retrieval_mode"] == s2["retrieval_mode"]
    assert warm_ms < 20.0, f"Expected cached warm status <20ms, got {warm_ms:.2f}ms (cold={cold_ms:.2f}ms)"


def test_qa09_health_liveness_and_readiness_checks(monkeypatch):
    from fastapi.testclient import TestClient
    from backend.app.main import app
    from backend.app.services.chat_service import runtime_state
    import backend.services.team_bridge as tb

    client = TestClient(app)

    # 1. Liveness /health luôn 200 ok và không lộ secret
    live_resp = client.get("/health")
    assert live_resp.status_code == 200
    assert live_resp.json()["status"] == "ok"

    # 2. Readiness: Supabase hợp lệ (dù Qdrant tắt) + LLM cấu hình -> READY 200
    prev_mode = runtime_state.app_mode
    runtime_state.app_mode = "live"
    monkeypatch.setenv("GOOGLE_API_KEY", "test-only-dummy-key-not-secret")
    monkeypatch.setattr(
        tb,
        "get_integration_status",
        lambda force_refresh=False: {
            "supabase_connected": True,
            "qdrant_connected": False,
            "rag_module_connected": True,
            "agent_langgraph_connected": True,
        },
    )
    try:
        r_ok = client.get("/health/ready")
        assert r_ok.status_code == 200
        body = r_ok.json()
        assert body["status"] == "ready"
        assert body["checks"]["database"] == "ok"
        assert body["checks"]["supabase"] == "ok"
        assert body["checks"]["retrieval"] == "ok"
        # Không được lộ secret trong response
        assert "test-only-dummy-key" not in r_ok.text

        # 3. Readiness khi thiếu Retrieval -> 503 not_ready
        monkeypatch.setattr(
            tb,
            "get_integration_status",
            lambda force_refresh=False: {
                "supabase_connected": False,
                "qdrant_connected": False,
                "rag_module_connected": False,
                "agent_langgraph_connected": False,
            },
        )
        r_bad = client.get("/health/ready")
        assert r_bad.status_code == 503
        assert r_bad.json()["status"] == "not_ready"
    finally:
        runtime_state.app_mode = prev_mode


def test_qa11_api_contract_question_limit_and_invalid_date():
    from fastapi.testclient import TestClient
    from backend.app.main import app

    client = TestClient(app)

    # 1. Câu hỏi vượt quá 2000 ký tự -> HTTP 422
    too_long = client.post("/api/v1/ask", json={"question": "a" * 2001})
    assert too_long.status_code == 422

    # 2. Ngày hiệu lực sai định dạng -> HTTP 422
    bad_date = client.post(
        "/api/v1/ask",
        json={"question": "Thử việc tối đa bao nhiêu ngày?", "as_of_date": "31-02-2025"},
    )
    assert bad_date.status_code == 422

    # 3. Xem nguyên văn cho văn bản không tồn tại -> HTTP 404 (không bịa dữ liệu)
    not_found = client.get("/api/legal-documents/DOC-DOES-NOT-EXIST-999/chunks")
    assert not_found.status_code == 404

    # 4. Guest truy cập Admin / History / Conversations -> HTTP 401
    assert client.get("/api/admin/dashboard").status_code == 401
    assert client.get("/api/history").status_code == 401
    assert client.get("/api/chat/conversations").status_code == 401
