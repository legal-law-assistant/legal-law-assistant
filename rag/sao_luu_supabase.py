#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sao_luu_supabase.py - Sao lưu toàn bộ public.phap_luat_chunks (chỉ đọc) và khôi phục khi cần.

    python rag/sao_luu_supabase.py                         # database thử, SUPABASE_TEST_DB_URL
    python rag/sao_luu_supabase.py --production            # production, SUPABASE_DB_URL (vẫn chỉ đọc)
    python rag/sao_luu_supabase.py --nap-ban-sao backups/<file>.jsonl.gz   # chép vào bảng RỖNG của database thử
    python rag/sao_luu_supabase.py --khoi-phuc backups/<file>.jsonl.gz

File nằm trong backups/ (đã có trong .gitignore). Không gửi file này lên Git.
"""
from __future__ import annotations

import argparse
import datetime as dt
import gzip
import json
import os
from pathlib import Path

try:
    from .ket_noi_pg import ket_noi
except ImportError:
    from ket_noi_pg import ket_noi

BANG = "public.phap_luat_chunks"
LO = 200


def lay_url(production: bool) -> str:
    ten = "SUPABASE_DB_URL" if production else "SUPABASE_TEST_DB_URL"
    url = (os.getenv(ten) or "").strip()
    if not url:
        raise SystemExit(f"Thiếu biến môi trường {ten}.")
    if not production and url == (os.getenv("SUPABASE_DB_URL") or "").strip():
        raise SystemExit("SUPABASE_TEST_DB_URL đang trùng SUPABASE_DB_URL; dừng để tránh chạy nhầm lên production.")
    return url


def doc_sao_luu(path: Path | str) -> dict[str, dict]:
    with gzip.open(path, "rt", encoding="utf-8") as f:
        dau = json.loads(f.readline())
        rows = {r["chunk_id"]: r for r in map(json.loads, f)}
    if len(rows) != dau["so_dong"]:
        raise RuntimeError(f"Bản sao lưu hỏng: ghi {dau['so_dong']} dòng, đọc được {len(rows)}.")
    return rows


def sao_luu(url: str, thu_muc: Path) -> Path:
    thu_muc.mkdir(parents=True, exist_ok=True)
    path = thu_muc / f"phap_luat_chunks_{dt.datetime.now():%Y%m%d_%H%M%S}.jsonl.gz"
    conn = ket_noi(url)
    try:
        with conn.cursor() as cur:
            cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            cur.execute(f"SELECT COUNT(*) FROM {BANG}")
            tong = cur.fetchone()[0]
            with gzip.open(path, "wt", encoding="utf-8") as f:
                f.write(json.dumps({"bang": BANG, "so_dong": tong}) + "\n")
                cuoi = ""
                while True:
                    cur.execute(f"SELECT chunk_id, to_jsonb(t)::text FROM {BANG} t WHERE chunk_id > %s"
                                " ORDER BY chunk_id LIMIT %s", (cuoi, LO))
                    lo = cur.fetchall()
                    if not lo:
                        break
                    f.writelines(d.replace("\n", " ") + "\n" for _, d in lo)
                    cuoi = lo[-1][0]
    finally:
        conn.rollback()
        conn.close()
    doc_sao_luu(path)  # đọc lại để chắc file dùng được
    print(f"Đã sao lưu {tong} dòng vào {path} ({path.stat().st_size / 1e6:.1f} MB)")
    return path


def khoi_phuc(url: str, path: Path) -> None:
    rows = list(doc_sao_luu(path).values())
    conn = ket_noi(url)
    try:
        n = 0
        with conn.cursor() as cur:
            for i in range(0, len(rows), LO):
                lo = [{k: r[k] for k in ("chunk_id", "ngay_ban_hanh", "payload")} for r in rows[i:i + LO]]
                cur.execute(f"UPDATE {BANG} c SET payload = x.payload, ngay_ban_hanh = x.ngay_ban_hanh"
                            " FROM jsonb_to_recordset(%s::jsonb) AS x(chunk_id text, ngay_ban_hanh text, payload jsonb)"
                            " WHERE c.chunk_id = x.chunk_id", (json.dumps(lo, ensure_ascii=False),))
                n += cur.rowcount
        if n != len(rows):
            raise RuntimeError(f"Chỉ khớp {n}/{len(rows)} dòng; đã hủy.")
        conn.commit()
        print(f"Đã khôi phục payload và ngay_ban_hanh của {n} dòng.")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def nap_ban_sao(url: str, path: Path) -> None:
    """Chép bản sao lưu vào database thử. Bảng phải có sẵn (rag/supabase_pgvector_schema.sql) và đang rỗng."""
    rows = list(doc_sao_luu(path).values())
    conn = ket_noi(url)
    try:
        with conn.cursor() as cur:
            cur.execute(f"SELECT COUNT(*) FROM {BANG}")
            if cur.fetchone()[0]:
                raise RuntimeError("Bảng ở database thử không rỗng; dừng, chưa thay đổi gì.")
            for i in range(0, len(rows), LO):
                cur.execute(f"INSERT INTO {BANG} SELECT * FROM jsonb_populate_recordset(NULL::{BANG}, %s::jsonb)",
                            (json.dumps(rows[i:i + LO], ensure_ascii=False),))
        conn.commit()
        print(f"Đã chép {len(rows)} dòng vào database thử.")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--production", action="store_true", help="dùng SUPABASE_DB_URL")
    ap.add_argument("--thu-muc", default="backups")
    ap.add_argument("--khoi-phuc", metavar="FILE")
    ap.add_argument("--nap-ban-sao", metavar="FILE")
    a = ap.parse_args()
    if a.nap_ban_sao and a.production:
        raise SystemExit("--nap-ban-sao chỉ dùng cho database thử.")
    url = lay_url(a.production)
    if a.nap_ban_sao:
        nap_ban_sao(url, Path(a.nap_ban_sao))
    elif a.khoi_phuc:
        khoi_phuc(url, Path(a.khoi_phuc))
    else:
        sao_luu(url, Path(a.thu_muc))


if __name__ == "__main__":
    main()
