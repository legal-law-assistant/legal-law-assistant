#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
bo_sung_hieu_luc.py - Bổ sung ngay_hieu_luc, ngay_het_hieu_luc, version_id, version_date, ngay_hop_nhat
vào chunks.jsonl, payload Qdrant và Supabase. KHÔNG nhúng lại, KHÔNG sửa ngay_ban_hanh.

    python rag/bo_sung_hieu_luc.py                       # xem trước, chỉ ghi data/reports/hieu_luc.csv
    python rag/bo_sung_hieu_luc.py --cap-nhat-chunks     # ghi chunks.jsonl (sao lưu .bak)
    python rag/bo_sung_hieu_luc.py --cap-nhat-qdrant     # cập nhật payload Qdrant
    python rag/bo_sung_hieu_luc.py --cap-nhat-supabase   # CHƯA DUYỆT; xem rag/migrations/README.md

Ngày riêng của từng Điều/Khoản và ngày điền tay nằm ở rag/hieu_luc_thu_cong.csv, dòng nào cũng phải có can_cu.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import shutil
import uuid
from pathlib import Path

try:
    from .hieu_luc import FILE_THU_CONG, TRUONG_HIEU_LUC, doc_thu_cong, gan_metadata
    from .ket_noi_pg import ket_noi
except ImportError:
    from hieu_luc import FILE_THU_CONG, TRUONG_HIEU_LUC, doc_thu_cong, gan_metadata
    from ket_noi_pg import ket_noi

SQL_CAP_NHAT = """
UPDATE public.phap_luat_chunks SET
    ngay_hieu_luc = %s::date, ngay_het_hieu_luc = %s::date, version_id = %s,
    version_date = %s::date, ngay_hop_nhat = %s::date,
    payload = payload || %s::jsonb
WHERE chunk_id = %s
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


def cap_nhat_supabase(rows: list[dict], db_url: str, thu_cong: dict) -> list[dict]:
    """Một giao dịch duy nhất: lỗi ở bất kỳ bước nào thì không thay đổi gì. Trả về bảng căn cứ."""
    conn = ket_noi(db_url)
    try:
        with conn.cursor() as cur:
            kiem_tra_cot(cur)
            cur.execute("SELECT chunk_id, ngay_ban_hanh FROM public.phap_luat_chunks")
            trong_db = {cid: ngay or "" for cid, ngay in cur.fetchall()}
            if set(trong_db) != {r["chunk_id"] for r in rows}:
                raise RuntimeError(f"chunk_id trên Supabase ({len(trong_db)}) không khớp chunks.jsonl ({len(rows)}); dừng.")
            rows = [{**r, "ngay_ban_hanh": r.get("ngay_ban_hanh") or trong_db[r["chunk_id"]]} for r in rows]
            bang = gan_metadata(rows, thu_cong)
            cur.executemany(SQL_CAP_NHAT, [
                (r["ngay_hieu_luc"] or None, r["ngay_het_hieu_luc"] or None, r["version_id"],
                 r["version_date"] or None, r["ngay_hop_nhat"] or None,
                 json.dumps(_phan_moi(r), ensure_ascii=False), r["chunk_id"]) for r in rows])
            cur.execute("SELECT COUNT(*), COUNT(ngay_hieu_luc), COUNT(version_id) FROM public.phap_luat_chunks")
            tong, co_ngay, co_ma = cur.fetchone()
            can = sum(1 for r in rows if r["ngay_hieu_luc"])
            if (tong, co_ngay, co_ma) != (len(rows), can, len(rows)):
                raise RuntimeError(f"Kiểm tra sau cập nhật không khớp: {tong}/{co_ngay}/{co_ma}; đã hủy.")
        conn.commit()
        print(f"Supabase: {tong} chunk, {co_ngay} có ngay_hieu_luc.")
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
    ap.add_argument("--db-url", default=os.getenv("SUPABASE_TEST_DB_URL", ""))
    ap.add_argument("--cap-nhat-chunks", action="store_true")
    ap.add_argument("--cap-nhat-qdrant", action="store_true")
    ap.add_argument("--cap-nhat-supabase", action="store_true")
    a = ap.parse_args()
    if a.cap_nhat_supabase and not a.db_url:
        raise SystemExit("Thiếu SUPABASE_TEST_DB_URL hoặc --db-url (cố ý không đọc SUPABASE_DB_URL).")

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
        bang = cap_nhat_supabase(rows, a.db_url, thu_cong)

    ghi_bao_cao(bang, Path(a.bao_cao))
    can = [b for b in bang if b["can_bo_sung"]]
    print(f"{len(bang)} văn bản, {sum(1 for b in bang if b['ngay_hieu_luc'])} có ngay_hieu_luc; cần bổ sung: {len(can)}")
    for b in can:
        print(f"  {b['so_hieu']:<24} {b['can_bo_sung']}")
    print(f"Báo cáo: {a.bao_cao}")


if __name__ == "__main__":
    main()
