"""
Kiểm thử toàn diện các yêu cầu nâng cấp User & Admin Portal (Phần VIII):
- Câu hỏi từ Bộ câu hỏi pháp luật (questions_dataset.json)
- Câu hỏi đời thường & câu hỏi thiếu thông tin (clarification hint)
- Trạng thái Citation Validator & Self-Correction (không giả mạo PASS)
- Admin telemetry mới (/api/admin/dashboard, /api/admin/queries, /api/admin/queries/{id})
- Phân quyền RBAC chặt chẽ (Guest 401, USER 403, ADMIN 200) và không lộ API key
"""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from backend.app.core.config import get_settings
from backend.app.main import app
from backend.app.services.chat_service import runtime_state

client = TestClient(app)


def _login(identifier: str, password: str) -> dict:
    resp = client.post("/api/auth/login", json={"identifier": identifier, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_user_chat_everyday_and_underspecified_questions_from_dataset():
    runtime_state.app_mode = "demo"

    dataset_candidates = [
        Path("data/questions/questions_dataset.json"),
        Path("backend/data_bundle/questions_dataset.json"),
        Path("frontend/packaged_ui/data/questions_dataset.json"),
    ]
    dataset_path = next((p for p in dataset_candidates if p.exists()), None)
    assert dataset_path is not None, "Không tìm thấy tệp questions_dataset.json thật của dự án"
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    sample_q = dataset["questions"][0]["question"]

    # 1. Câu hỏi lấy từ Bộ câu hỏi pháp luật
    r_ds = client.post("/api/chat", json={"question": sample_q})
    assert r_ds.status_code == 200
    b_ds = r_ds.json()
    assert b_ds["answer"]
    assert b_ds["conclusion"]
    assert b_ds["citation_status"] == "UNVERIFIED"
    assert b_ds["is_mock"] is True

    # 2. Câu hỏi đời thường thiếu loại phương tiện -> gợi ý làm rõ, không bịa mức phạt
    r_alc = client.post("/api/chat", json={"question": "Uống rượu bia khi lái xe bị phạt bao nhiêu?"})
    assert r_alc.status_code == 200
    b_alc = r_alc.json()
    assert "phương tiện" in b_alc["explanation"].lower()
    assert b_alc["citation_status"] == "UNVERIFIED"

    # 3. Câu hỏi thiếu loại hợp đồng lao động -> gợi ý làm rõ
    r_resign = client.post("/api/chat", json={"question": "Nghỉ việc không báo trước có bị phạt không?"})
    assert r_resign.status_code == 200
    b_resign = r_resign.json()
    assert "hợp đồng" in b_resign["explanation"].lower()

    # Dọn dữ liệu test
    client.delete(f"/api/history/{b_ds['request_id']}")
    client.delete(f"/api/history/{b_alc['request_id']}")
    client.delete(f"/api/history/{b_resign['request_id']}")


def test_admin_telemetry_queries_detail_and_rbac():
    settings = get_settings()
    runtime_state.app_mode = "demo"

    # Tạo 1 phiên có self-correction để Admin kiểm tra
    chat_resp = client.post(
        "/api/chat",
        json={
            "question": "Công ty nợ lương thì tôi phải làm gì?",
            "simulate_self_correction": True,
        },
    )
    assert chat_resp.status_code == 200
    req_id = chat_resp.json()["request_id"]

    try:
        # Guest bị chặn 401
        assert client.get("/api/admin/queries").status_code == 401
        assert client.get(f"/api/admin/queries/{req_id}").status_code == 401

        # USER bị chặn 403
        u_auth = _login(settings.default_user_email, settings.default_user_password)
        u_headers = {"Authorization": f"Bearer {u_auth['access_token']}"}
        assert client.get("/api/admin/queries", headers=u_headers).status_code == 403
        assert client.get(f"/api/admin/queries/{req_id}", headers=u_headers).status_code == 403

        # ADMIN truy cập đầy đủ telemetry & chi tiết phiên xử lý
        a_auth = _login(settings.default_admin_email, settings.default_admin_password)
        a_headers = {"Authorization": f"Bearer {a_auth['access_token']}"}

        dash = client.get("/api/admin/dashboard", headers=a_headers)
        assert dash.status_code == 200
        d_body = dash.json()
        assert "avg_response_time_ms" in d_body
        assert "error_count" in d_body
        assert "successful_queries_count" in d_body
        assert "queries_over_time" in d_body

        q_list = client.get("/api/admin/queries?limit=50", headers=a_headers)
        assert q_list.status_code == 200
        assert any(item["id"] == req_id for item in q_list.json())

        q_det = client.get(f"/api/admin/queries/{req_id}", headers=a_headers)
        assert q_det.status_code == 200
        det_body = q_det.json()
        assert det_body["request_id"] == req_id
        assert det_body["llm_model"]
        assert det_body["chat"]["self_correction"]["performed"] is True
        assert "llm_api_key" not in json.dumps(det_body)
    finally:
        client.delete(f"/api/history/{req_id}")
