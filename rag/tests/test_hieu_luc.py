# -*- coding: utf-8 -*-
"""Kiểm thử metadata thời gian. Chạy: python -m pytest rag/tests -v

Không kết nối database. Test Qdrant dùng thư mục tạm và tự bỏ qua nếu máy chưa cài qdrant-client.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from rag import hieu_luc as hl

GOC = Path(__file__).resolve().parents[2]


def _chunk(cid="a_d1_c1", dieu="1", ten="Phạm vi", nd="Nội dung.", **kw):
    return {"chunk_id": cid, "so_hieu": "168/2024/NĐ-CP", "file_goc": "a.docx", "la_vbhn": False, "phan": 0,
            "ten_van_ban": "", "dieu": dieu, "ten_dieu": ten, "noi_dung": nd, **kw}


@pytest.fixture(scope="module")
def kho():
    rows = [json.loads(l) for l in (GOC / "data/chunks/chunks.jsonl").read_text(encoding="utf-8").splitlines()]
    goc = [dict(r) for r in rows]
    return goc, rows, hl.gan_metadata(rows)


def test_khong_nham_ngay_ban_hanh_voi_ngay_hieu_luc():
    rows = [_chunk(ngay_ban_hanh="2024-12-26"),
            _chunk("a_d53_c1", "53", "Hiệu lực thi hành",
                   "1. Nghị định này có hiệu lực thi hành từ ngày 01 tháng 01 năm 2025.", ngay_ban_hanh="2024-12-26")]
    hl.gan_metadata(rows, {})
    assert {(r["ngay_ban_hanh"], r["ngay_hieu_luc"]) for r in rows} == {("2024-12-26", "2025-01-01")}


def test_thieu_can_cu_thi_de_trong():
    rows = [_chunk(ngay_ban_hanh="2024-12-26")]
    bang = hl.gan_metadata(rows, {})
    assert rows[0]["ngay_hieu_luc"] == "" and "thiếu ngay_hieu_luc" in bang[0]["can_bo_sung"]


@pytest.mark.parametrize("ban_hanh, mong_doi", [("2026-03-30", "2026-03-30"), ("", "")])
def test_hieu_luc_tu_ngay_ky(ban_hanh, mong_doi):
    rows = [_chunk("a_d9_c1", "9", "Hiệu lực thi hành", "Nghị định này có hiệu lực thi hành từ ngày ký ban hành.",
                   ngay_ban_hanh=ban_hanh)]
    hl.gan_metadata(rows, {})
    assert rows[0]["ngay_hieu_luc"] == mong_doi


def test_bo_qua_ngay_trong_loi_trich_va_phan_dinh_kem():
    cau = "Nghị định này có hiệu lực thi hành từ ngày 01 tháng 01 năm 2020."
    rows = [_chunk("a_d5_c1", "5", "Hiệu lực thi hành", f"Sửa đổi như sau: “{cau}”"),
            _chunk("a_d6_c1", "6", "Hiệu lực thi hành", cau, phan=1)]
    hl.gan_metadata(rows, {})
    assert rows[0]["ngay_hieu_luc"] == ""


def test_toan_bo_kho(kho):
    goc, rows, bang = kho
    assert len(bang) == 65
    for cu, moi in zip(goc, rows):
        assert all(moi[k] == v for k, v in cu.items() if k not in hl.TRUONG_HIEU_LUC)
        assert moi["version_id"]
        assert all(moi[k] == hl.chuan_hoa_ngay(moi[k]) for k in hl.TRUONG_NGAY)
    assert len({r["version_id"] for r in rows}) == 65
    # Bản .docx là văn bản gốc nhưng bị gắn cờ VBHN: chưa có ngay_hop_nhat thì phải để trống
    assert next(b for b in bang if b["so_hieu"] == "52/2014/QH13")["ngay_hop_nhat"] == ""


def test_ngay_ban_hanh_khong_lay_tu_can_cu():
    from rag.bo_sung_ngay_ban_hanh import trich_ngay

    dau = "Hà Nội, ngày tháng 02 năm 2026\nTHÔNG TƯ\nCăn cứ Nghị định số 37/2025/NĐ-CP ngày 26 tháng 02 năm 2025;"
    assert trich_ngay(dau) == ""
    assert trich_ngay("Hà Nội, ngày 26 tháng 12 năm 2024\n" + dau) == "2024-12-26"


@pytest.mark.parametrize("cid, tu, den", [
    ("168_2024_nd_cp_d7_c1", "2025-01-01", ""),
    ("168_2024_nd_cp_d6_c7", "2026-01-01", ""),       # Điều 53 khoản 2
    ("168_2024_nd_cp_d32_c1", "", ""),                # không ghi ngày cụ thể
    ("188_2025_nd_cp_d69_c3", "2025-07-01", "2025-12-31"),
    ("135_2020_nd_cp_d7_c2", "2021-01-01", "2025-06-30"),
])
def test_dieu_khoan_co_ngay_rieng(kho, cid, tu, den):
    r = next(r for r in kho[1] if r["chunk_id"] == cid)
    assert (r["ngay_hieu_luc"], r["ngay_het_hieu_luc"]) == (tu, den)


def test_con_hieu_luc_bien_ngay():
    p = {"so_hieu": "1/2024/NĐ-CP", "ngay_hieu_luc": "2025-01-01", "ngay_het_hieu_luc": "2025-06-30"}
    assert [hl.con_hieu_luc(p, d) for d in ("2024-12-31", "2025-01-01", "30/06/2025", "2025-07-01")] == \
           [False, True, True, False]
    assert not hl.con_hieu_luc({"ngay_ban_hanh": "2020-01-01"}, "2026-01-01")
    assert hl.con_hieu_luc({}, None)
    with pytest.raises(ValueError):
        hl.con_hieu_luc(p, "2025-02-30")


def test_vbhn_can_ngay_hop_nhat():
    p = {"la_vbhn": True, "ngay_hieu_luc": "2021-01-01"}
    assert not hl.con_hieu_luc(p, "2026-12-01")
    p["ngay_hop_nhat"] = "2026-02-12"
    assert hl.con_hieu_luc(p, "2026-12-01") and not hl.con_hieu_luc(p, "2025-12-01")


def test_chia_chunk_giu_metadata():
    from rag.chia_chunk import make_chunks

    doc = {"so_hieu": "1/2024/NĐ-CP", "loai_van_ban": "Nghị định", "file_goc": "x.docx", "ngay_ban_hanh": "2024-01-05",
           "dieu": [{"id": "x_d1", "dieu": "1", "ten_dieu": "Hiệu lực thi hành", "khoan": [],
                     "mo_dau": "Nghị định này có hiệu lực thi hành từ ngày 01 tháng 3 năm 2024."}]}
    rows = list(make_chunks(doc, 1800))
    hl.gan_metadata(rows, {})
    assert (rows[0]["ngay_ban_hanh"], rows[0]["ngay_hieu_luc"]) == ("2024-01-05", "2024-03-01")


@pytest.mark.parametrize("linh_vuc", [None, "lao_dong"])
@pytest.mark.parametrize("ngay", [None, "2026-12-01"])
def test_cau_sql_du_tham_so(monkeypatch, linh_vuc, ngay):
    """Kết nối giả: chỉ kiểm tra số %s khớp số tham số, không thay cho chạy thử trên Supabase."""
    from rag import pgvector_retriever as pr

    da_goi = []

    class Cur:
        description = [("so_hieu",)]
        __enter__ = lambda self: self
        __exit__ = lambda self, *a: False
        execute = lambda self, sql, ts=(): da_goi.append((sql, ts))
        fetchall = lambda self: []

    class Conn:
        cursor = lambda self: Cur()
        close = lambda self: None

    monkeypatch.setattr(pr, "ket_noi", lambda url: Conn())
    pr.search_pgvector([0.0] * 1024, linh_vuc=linh_vuc, db_url="gia", as_of_date=ngay)
    sql, ts = da_goi[-1]
    assert sql.count("%s") == len(ts) and sql.count("%") == len(ts)
    assert ts.count(ngay) == (5 if ngay else 0)


def test_migration_chi_them_cot():
    import re

    def lenh(ten):
        s = (GOC / "rag/migrations" / ten).read_text(encoding="utf-8")
        return " ".join(re.sub(r"--.*", "", s).split())

    cot = {"ngay_hieu_luc": "DATE", "ngay_het_hieu_luc": "DATE", "version_id": "TEXT",
           "version_date": "DATE", "ngay_hop_nhat": "DATE"}
    assert set(cot) == set(hl.TRUONG_HIEU_LUC)
    dau = "ALTER TABLE public.phap_luat_chunks "
    assert lenh("001_them_ngay_hieu_luc.sql") == dau + ", ".join(
        f"ADD COLUMN IF NOT EXISTS {k} {v}" for k, v in cot.items()) + ";"
    assert lenh("001_them_ngay_hieu_luc_rollback.sql") == dau + ", ".join(
        f"DROP COLUMN IF EXISTS {k}" for k in cot) + ";"


def test_thieu_cot_thi_dung():
    from rag.bo_sung_hieu_luc import kiem_tra_cot

    class Cur:
        def __init__(self, cot): self.cot = cot
        def execute(self, sql): assert sql.startswith("SELECT")
        def fetchall(self): return [(c,) for c in self.cot]

    kiem_tra_cot(Cur(hl.TRUONG_HIEU_LUC))
    with pytest.raises(RuntimeError):
        kiem_tra_cot(Cur(["ngay_ban_hanh"]))


def test_supabase_chan_chay_nham(monkeypatch, tmp_path):
    import gzip

    from rag.sao_luu_supabase import doc_sao_luu, lay_url

    monkeypatch.setenv("SUPABASE_DB_URL", "postgresql://that")
    monkeypatch.delenv("SUPABASE_TEST_DB_URL", raising=False)
    with pytest.raises(SystemExit):
        lay_url(False)
    monkeypatch.setenv("SUPABASE_TEST_DB_URL", "postgresql://that")
    with pytest.raises(SystemExit):
        lay_url(False)
    monkeypatch.setenv("SUPABASE_TEST_DB_URL", "postgresql://thu")
    assert (lay_url(False), lay_url(True)) == ("postgresql://thu", "postgresql://that")
    f = tmp_path / "a.gz"
    with gzip.open(f, "wt", encoding="utf-8") as g:
        g.write('{"so_dong": 2}\n{"chunk_id": "a"}\n')
    with pytest.raises(RuntimeError):
        doc_sao_luu(f)


@pytest.mark.parametrize("co_v3", [True, False])
def test_ket_noi_psycopg_v3_va_v2(monkeypatch, co_v3):
    import types

    from rag.ket_noi_pg import ket_noi

    goi = {}
    def tao(ten):
        return types.SimpleNamespace(connect=lambda url, **k: goi.update(driver=ten, url=url, **k))
    monkeypatch.setitem(sys.modules, "psycopg", tao("v3") if co_v3 else None)
    monkeypatch.setitem(sys.modules, "psycopg2", tao("v2"))
    ket_noi("postgresql+psycopg://u@h/db")
    assert goi["driver"] == ("v3" if co_v3 else "v2") and goi["url"] == "postgresql://u@h/db"
    assert ("prepare_threshold" in goi) == co_v3


def test_qdrant_nap_va_truy_xuat(tmp_path, monkeypatch, kho):
    pytest.importorskip("qdrant_client")
    from rag import nhung_qdrant
    from rag.truy_xuat import tim_kiem

    rows = [r for r in kho[1] if r["linh_vuc"] == "giao_thong"]
    f = tmp_path / "chunks.jsonl"
    f.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["x", "--chunks", str(f), "--qdrant-path", str(tmp_path / "q"), "--thu-nghiem"])
    nhung_qdrant.main()
    cfg, theo_id = str(tmp_path / "qdrant_cau_hinh.json"), {r["chunk_id"]: r for r in rows}
    for ngay in (None, "2024-06-01", "2025-06-01", "2026-12-01"):
        kq = tim_kiem("vượt đèn đỏ xe mô tô", k=len(rows), cau_hinh=cfg, as_of_date=ngay)
        assert {r["chunk_id"] for r in kq} == {r["chunk_id"] for r in hl.loc_theo_ngay(rows, ngay)}
        assert all({**theo_id[r["chunk_id"]], "diem_tuong_dong": r["diem_tuong_dong"]} == r for r in kq)
