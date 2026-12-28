#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
bo_sung_hieu_luc.py - Bổ sung ngay_hieu_luc, ngay_het_hieu_luc, version_id, version_date, ngay_hop_nhat
vào chunks.jsonl, payload Qdrant và Supabase. KHÔNG nhúng lại, KHÔNG sửa ngay_ban_hanh.

    python rag/bo_sung_hieu_luc.py                       # xem trước, chỉ ghi data/reports/hieu_luc.csv
    python rag/bo_sung_hieu_luc.py --cap-nhat-chunks     # ghi chunks.jsonl (sao lưu .bak)
    python rag/bo_sung_hieu_luc.py --cap-nhat-qdrant     # cập nhật payload Qdrant
    python rag/bo_sung_hieu_luc.py --cap-nhat-supabase   # xem rag/migrations/README.md

Ngày riêng của từng Điều/Khoản và ngày điền tay nằm ở rag/hieu_luc_thu_cong.csv, dòng nào cũng phải có can_cu.
"""
from __future__ import annotations

import argparse
import csv
import json
import shutil
import uuid
from pathlib import Path

try:
    from .hieu_luc import FILE_THU_CONG, TRUONG_HIEU_LUC, doc_thu_cong, gan_metadata
    from .ket_noi_pg import ket_noi
    from .sao_luu_supabase import doc_sao_luu, lay_url
except ImportError:
    from hieu_luc import FILE_THU_CONG, TRUONG_HIEU_LUC, doc_thu_cong, gan_metadata
    from ket_noi_pg import ket_noi
    from sao_luu_supabase import doc_sao_luu, lay_url

# Cột để truy vấn SQL; payload vì backend/services/team_bridge.py đọc ngày từ payload.
SQL_CAP_NHAT = """
UPDATE public.phap_luat_chunks c SET
    ngay_hieu_luc = NULLIF(x.moi->>'ngay_hieu_luc', '')::date,
    ngay_het_hieu_luc = NULLIF(x.moi->>'ngay_het_hieu_luc', '')::date,
    version_id = NULLIF(x.moi->>'version_id', ''),
    version_date = NULLIF(x.moi->>'version_date', '')::date,
    ngay_hop_nhat = NULLIF(x.moi->>'ngay_hop_nhat', '')::date,
    payload = c.payload || x.moi
FROM jsonb_to_recordset(%s::jsonb) AS x(chunk_id text, moi jsonb)
WHERE c.chunk_id = x.chunk_id
"""
# Dấu vân tay của mọi thứ KHÔNG được phép đổi: cả dòng trừ 5 cột mới, và payload trừ 5 khóa mới.
SQL_VAN_TAY = """
SELECT md5(string_agg(md5(((to_jsonb(t) - 'payload' - %s::text[]) || jsonb_build_object('p', t.payload - %s::text[]))::text),
                      '' ORDER BY chunk_id))
FROM public.phap_luat_chunks t
"""


def _phan_moi(r: dict) -> dict:
    return {k: r[k] for k in TRUONG_HIEU_LUC}


def kiem_tra_cot(cur) -> None:
    """Chỉ đọc. Script không tự đổi cấu trúc bảng; thiếu cột thì dừng."""
    cur.execute("SELECT attname FROM pg_attribute WHERE attrelid = 'public.phap_luat_chunks'::regclass"
                " AND attnum > 0 AND NOT attisdropped")
    thieu = set(TRUONG_HIEU_LUC) - {r[0] for r in cur.fetchall()}
    if thieu:
        raise RuntimeError(f"Bảng chưa có cột {sorted(thieu)}; xem rag/migrations/README.md. Chưa thay đổi gì.")


def cap_nhat_supabase(rows: list[dict], db_url: str, thu_cong: dict, sao_luu: Path | str) -> list[dict]:
    """Một giao dịch duy nhất: lỗi ở bất kỳ bước nào thì không thay đổi gì. Trả về bảng căn cứ."""
    da_luu = doc_sao_luu(sao_luu)
    khoa = "{" + ",".join(TRUONG_HIEU_LUC) + "}"
    conn = ket_noi(db_url)
    try:
        with conn.cursor() as cur:
            kiem_tra_cot(cur)
            cur.execute("SELECT chunk_id, ngay_ban_hanh FROM public.phap_luat_chunks")
            trong_db = {cid: (ngay or "") for cid, ngay in cur.fetchall()}
            if set(trong_db) != {r["chunk_id"] for r in rows}:
                raise RuntimeError(f"chunk_id trên Supabase ({len(trong_db)}) không khớp chunks.jsonl ({len(rows)}); dừng.")
            if set(trong_db) != set(da_luu):
                raise RuntimeError("Bản sao lưu không khớp bảng hiện tại; hãy sao lưu lại. Chưa thay đổi gì.")
            rows = [{**r, "ngay_ban_hanh": r.get("ngay_ban_hanh") or trong_db[r["chunk_id"]]} for r in rows]
            bang = gan_metadata(rows, thu_cong)
            cur.execute(SQL_VAN_TAY, (khoa, khoa))
            truoc = cur.fetchone()[0]
            n = 0
            for i in range(0, len(rows), 200):
                cur.execute(SQL_CAP_NHAT, (json.dumps([{"chunk_id": r["chunk_id"], "moi": _phan_moi(r)}
                                                       for r in rows[i:i + 200]], ensure_ascii=False),))
                n += cur.rowcount
            cur.execute(SQL_VAN_TAY, (khoa, khoa))
            if cur.fetchone()[0] != truoc:
                raise RuntimeError("Dữ liệu cũ bị thay đổi ngoài ý muốn; đã hủy.")
            cur.execute("SELECT COUNT(ngay_hieu_luc), COUNT(NULLIF(payload->>'ngay_hieu_luc', '')) FROM public.phap_luat_chunks")
            cot, trong_payload = cur.fetchone()
            can = sum(1 for r in rows if r["ngay_hieu_luc"])
            if (n, cot, trong_payload) != (len(rows), can, can):
                raise RuntimeError(f"Kiểm tra sau cập nhật không khớp: {n}/{cot}/{trong_payload}; đã hủy.")
        conn.commit()
        print(f"Supabase: {n} chunk, {cot} có ngay_hieu_luc; dữ liệu cũ giữ nguyên.")
        return bang
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def cap_nhat_qdrant(rows: list[dict], cau_hinh: str) -> None:
    from qdrant_client import QdrantClient

    cfg = json.loads(Path(cau_hinh).read_text(encoding="utf-8"))
    client = QdrantClient(url=cfg["qdrant_url"]) if cfg.get("qdrant_url") else QdrantClient(path=cfg["qdrant_path"])
    try:
        n = client.count(cfg["collection"]).count
        if n != len(rows):
            raise RuntimeError(f"Qdrant có {n} point, chunks.jsonl có {len(rows)}; dừng.")
        nhom: dict[str, list[str]] = {}
        for r in rows:
            pid = str(uuid.uuid5(uuid.NAMESPACE_URL, r["chunk_id"]))  # giống nhung_qdrant.point_id
            nhom.setdefault(json.dumps(_phan_moi(r), ensure_ascii=False), []).append(pid)
        for payload, ids in nhom.items():
            for i in range(0, len(ids), 500):
                client.set_payload(cfg["collection"], payload=json.loads(payload), points=ids[i:i + 500])
        print(f"Qdrant: đã cập nhật payload {n} point.")
    finally:
        client.close()


def ghi_bao_cao(bang: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(bang[0]))
        w.writeheader()
        w.writerows(bang)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--chunks", default="data/chunks/chunks.jsonl")
    ap.add_argument("--cau-hinh", default="data/chunks/qdrant_cau_hinh.json")
    ap.add_argument("--thu-cong", default=str(FILE_THU_CONG))
    ap.add_argument("--bao-cao", default="data/reports/hieu_luc.csv")
    ap.add_argument("--cap-nhat-chunks", action="store_true")
    ap.add_argument("--cap-nhat-qdrant", action="store_true")
    ap.add_argument("--cap-nhat-supabase", action="store_true")
    ap.add_argument("--sao-luu", help="file do rag/sao_luu_supabase.py tạo ra; bắt buộc khi cập nhật Supabase")
    ap.add_argument("--production", action="store_true", help="dùng SUPABASE_DB_URL thay cho SUPABASE_TEST_DB_URL")
    a = ap.parse_args()
    if a.cap_nhat_supabase and not a.sao_luu:
        raise SystemExit("Phải sao lưu trước: python rag/sao_luu_supabase.py, rồi thêm --sao-luu <file>.")
    db_url = lay_url(a.production) if a.cap_nhat_supabase else ""

    rows = [json.loads(l) for l in Path(a.chunks).read_text(encoding="utf-8").splitlines() if l.strip()]
    if not rows or len({r["chunk_id"] for r in rows}) != len(rows):
        raise SystemExit("chunks.jsonl rỗng hoặc trùng chunk_id; dừng.")
    thu_cong = doc_thu_cong(a.thu_cong)
    bang = gan_metadata(rows, thu_cong)

    if a.cap_nhat_chunks:
        shutil.copyfile(a.chunks, a.chunks + ".bak")
        Path(a.chunks).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
        print(f"Đã ghi {a.chunks} (bản sao: {a.chunks}.bak)")
    if a.cap_nhat_qdrant:
        cap_nhat_qdrant(rows, a.cau_hinh)
    if a.cap_nhat_supabase:
        bang = cap_nhat_supabase(rows, db_url, thu_cong, a.sao_luu)

    ghi_bao_cao(bang, Path(a.bao_cao))
    can = [b for b in bang if b["can_bo_sung"]]
    print(f"{len(bang)} văn bản, {sum(1 for b in bang if b['ngay_hieu_luc'])} có ngay_hieu_luc; cần bổ sung: {len(can)}")
    for b in can:
        print(f"  {b['so_hieu']:<24} {b['can_bo_sung']}")
    print(f"Báo cáo: {a.bao_cao}")


if __name__ == "__main__":
    main()
