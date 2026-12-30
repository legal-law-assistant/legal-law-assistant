"""Unit tests cho xem văn bản theo chương: >200 đoạn (phân trang), thứ tự Điều/Khoản/Điểm (2 < 10, 5a, đ) và lỗi Supabase."""
from __future__ import annotations

import logging
from typing import Any

import pytest

from backend.services import team_bridge
from backend.services.team_bridge import get_document_chunks_from_cloud, legal_chunk_sort_key


class _FakeCursor:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self._rows = rows

    def __enter__(self) -> "_FakeCursor":
        return self

    def __exit__(self, *args: Any) -> None:
        return None

    def execute(self, sql: str, params: Any = None) -> None:
        return None

    def fetchall(self) -> list[dict[str, Any]]:
        return list(self._rows)


class _FakeConn:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self._rows = rows

    def cursor(self, cursor_factory: Any = None) -> _FakeCursor:
        return _FakeCursor(self._rows)

    def close(self) -> None:
        return None


def test_legal_chunk_sort_key_orders_chapters_articles_clauses_and_vietnamese_points() -> None:
    sample = [
        {"chunk_id": "c_10", "chapter": "Chương X", "article": "Điều 10", "clause": "Khoản 10", "point": "Điểm e"},
        {"chunk_id": "c_2", "chapter": "Chương II", "article": "Điều 10", "clause": "Khoản 2", "point": "Điểm đ"},
        {"chunk_id": "c_1", "chapter": "Chương II", "article": "Điều 2", "clause": "Khoản 1", "point": "Điểm a"},
        {"chunk_id": "c_5b", "chapter": "Chương II", "article": "Điều 5b", "clause": "Khoản 1", "point": "Điểm a"},
        {"chunk_id": "c_5a", "chapter": "Chương II", "article": "Điều 5a", "clause": "Khoản 1", "point": "Điểm a"},
        {"chunk_id": "c_5", "chapter": "Chương II", "article": "Điều 5", "clause": "Khoản 1", "point": "Điểm a"},
        {"chunk_id": "c_2_d", "chapter": "Chương II", "article": "Điều 10", "clause": "Khoản 2", "point": "Điểm d"},
        {"chunk_id": "c_2_e", "chapter": "Chương II", "article": "Điều 10", "clause": "Khoản 2", "point": "Điểm e"},
        {"chunk_id": "c_10_2", "chapter": "Chương II", "article": "Điều 10", "clause": "Khoản 10", "point": "Điểm a"},
    ]
    ordered = sorted(sample, key=legal_chunk_sort_key)
    ids = [r["chunk_id"] for r in ordered]
    assert ids == [
        "c_1",     # Chương II, Điều 2
        "c_5",     # Chương II, Điều 5
        "c_5a",    # Chương II, Điều 5a
        "c_5b",    # Chương II, Điều 5b
        "c_2_d",   # Chương II, Điều 10, Khoản 2, Điểm d
        "c_2",     # Chương II, Điều 10, Khoản 2, Điểm đ (d < đ < e)
        "c_2_e",   # Chương II, Điều 10, Khoản 2, Điểm e
        "c_10_2",  # Chương II, Điều 10, Khoản 10, Điểm a (2 < 10)
        "c_10",    # Chương X, Điều 10
    ]


def test_document_over_200_chunks_paginates_completely_in_order(monkeypatch: pytest.MonkeyPatch) -> None:
    # Tạo 260 đoạn (> 200) theo thứ tự đảo ngược để kiểm tra vừa bỏ LIMIT 200 vừa sắp đúng thứ tự
    fake_rows = [
        {
            "chunk_id": f"doc_d{i}_c1",
            "ten_van_ban": "Bộ luật Giả lập 260 Điều",
            "so_hieu": "99/2026/QH16",
            "phan": 0,
            "chuong": "Chương I QUY ĐỊNH CHUNG" if i <= 130 else "Chương II QUY ĐỊNH CỤ THỂ",
            "dieu": str(i),
            "khoan": "1",
            "diem": None,
            "noi_dung": f"Nội dung Điều {i}",
            "file_goc": "bo_luat_260.docx",
        }
        for i in range(260, 0, -1)
    ]
    monkeypatch.setenv("SUPABASE_DB_URL", "postgresql://fake")
    monkeypatch.setattr(team_bridge, "_open_supabase_connection", lambda url, timeout=15: (_FakeConn(fake_rows), None))

    collected: list[dict[str, Any]] = []
    page = 1
    while True:
        res = get_document_chunks_from_cloud("99/2026/QH16", page=page, page_size=50)
        assert res is not None
        assert res["total_chunks"] == 260
        assert res["is_fallback"] is False
        assert res["data_source"] == "supabase"
        assert [c["name"] for c in res["chapters"]] == [
            "Chương I QUY ĐỊNH CHUNG",
            "Chương II QUY ĐỊNH CỤ THỂ",
        ]
        collected.extend(res["items"])
        if not res["has_more"]:
            break
        page += 1

    assert page == 6  # 50 * 5 + 10 = 260
    assert len(collected) == 260
    assert collected[0]["article"] == "Điều 1"
    assert collected[1]["article"] == "Điều 2"
    assert collected[9]["article"] == "Điều 10"
    assert collected[-1]["article"] == "Điều 260"


def test_supabase_error_logs_and_marks_fallback_clearly(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def _boom(url: str, timeout: int = 15) -> Any:
        raise ConnectionError("simulated supabase outage")

    monkeypatch.setenv("SUPABASE_DB_URL", "postgresql://fake")
    monkeypatch.setattr(team_bridge, "_open_supabase_connection", _boom)
    monkeypatch.setattr(
        team_bridge,
        "_load_agent_seed_chunks",
        lambda: [
            {
                "chunk_id": "seed_1",
                "document_name": "Bộ luật Lao động (dự phòng)",
                "document_number": "45/2019/QH14",
                "doc_code": "LD01",
                "chapter": None,
                "article": "Điều 36",
                "clause": "Khoản 2",
                "point": None,
                "content": "Nội dung dự phòng Điều 36",
            }
        ],
    )
    monkeypatch.setattr(team_bridge, "_load_hien_txt_chunks", lambda: [])

    with caplog.at_level(logging.ERROR):
        res = get_document_chunks_from_cloud("45/2019/QH14", page=1, page_size=50)

    assert res is not None
    assert res["is_fallback"] is True
    assert res["data_source"] == "fallback_repo"
    assert res["fallback_warning"] and "dự phòng" in res["fallback_warning"].lower()
    # Không tự đặt tên chương khi cột chuong trống
    assert res["chapters"] == []
    assert any("Supabase" in rec.message and "ConnectionError" in rec.message for rec in caplog.records)
