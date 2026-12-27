#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
chuyen_qdrant_sang_pgvector.py - Chuyển toàn bộ 6.632 points (vector 1.024 chiều + payload)
từ Qdrant (`data/qdrant` hoặc `http://localhost:6333`) sang Supabase PostgreSQL + pgvector
KHÔNG re-embed, giữ nguyên embedding BAAI/bge-m3 và Qdrant gốc làm bản dự phòng.

Cách chạy:
  set SUPABASE_DB_URL=postgresql://postgres.<ref>:<pass>@aws-0-<region>.pooler.supabase.com:5432/postgres
  python rag/chuyen_qdrant_sang_pgvector.py --nguon D:\Han_Integration\staging_qdrant_v2\data\qdrant
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

try:
    from .hieu_luc import TRUONG_NGAY
    from .ket_noi_pg import ket_noi
except ImportError:
    from hieu_luc import TRUONG_NGAY
    from ket_noi_pg import ket_noi


def _vec_literal(vec: list[float]) -> str:
    return "[" + ",".join(f"{x:.7g}" for x in vec) + "]"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--nguon", default="D:/Han_Integration/staging_qdrant_v2/data/qdrant", help="Thư mục Qdrant local hoặc URL")
    ap.add_argument("--collection", default="phap_luat")
    ap.add_argument("--db-url", default=os.getenv("SUPABASE_DB_URL", ""), help="PostgreSQL connection string (Supabase)")
    ap.add_argument("--batch", type=int, default=200)
    ap.add_argument("--expected-points", type=int, default=6632)
    a = ap.parse_args()

    if not a.db_url:
        raise SystemExit("Thiếu --db-url hoặc biến môi trường SUPABASE_DB_URL.")

    from qdrant_client import QdrantClient

    goc = Path(__file__).resolve().parent
    schema_sql = (goc / "supabase_pgvector_schema.sql").read_text(encoding="utf-8")
    migration_sql = (goc / "migrations" / "001_hieu_luc.sql").read_text(encoding="utf-8")
    src = QdrantClient(url=a.nguon) if a.nguon.startswith(("http://", "https://")) else QdrantClient(path=a.nguon)
    conn = ket_noi(a.db_url)
    try:
        with conn.cursor() as cur:
            cur.execute(schema_sql)
            cur.execute(migration_sql)
        conn.commit()

        sql = """
        INSERT INTO public.phap_luat_chunks (
            id, chunk_id, embedding, linh_vuc, file_goc, ten_van_ban, so_hieu,
            loai_van_ban, ngay_ban_hanh, dieu, khoan, diem, chuong, phan,
            ten_phan, trich_dan, noi_dung, payload,
            ngay_hieu_luc, ngay_het_hieu_luc, version_date, ngay_hop_nhat, version_id
        ) VALUES (%s::uuid, %s, %s::vector, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb,
                  %s::date, %s::date, %s::date, %s::date, %s)
        ON CONFLICT (id) DO UPDATE SET
            ngay_ban_hanh = EXCLUDED.ngay_ban_hanh,
            ngay_hieu_luc = EXCLUDED.ngay_hieu_luc,
            ngay_het_hieu_luc = EXCLUDED.ngay_het_hieu_luc,
            version_date = EXCLUDED.version_date,
            ngay_hop_nhat = EXCLUDED.ngay_hop_nhat,
            version_id = EXCLUDED.version_id,
            payload = EXCLUDED.payload
        """

        total = 0
        offset = None
        while True:
            pts, offset = src.scroll(
                a.collection,
                limit=a.batch,
                offset=offset,
                with_payload=True,
                with_vectors=True,
            )
            if not pts:
                break
            rows = []
            for p in pts:
                pl = p.payload or {}
                vec = p.vector if isinstance(p.vector, list) else list(p.vector)
                if len(vec) != 1024:
                    raise RuntimeError(f"Vector dim không hợp lệ ({len(vec)} != 1024) tại point {p.id}")
                rows.append(
                    (
                        str(p.id),
                        str(pl.get("chunk_id") or p.id),
                        _vec_literal(vec),
                        str(pl.get("linh_vuc") or ""),
                        str(pl.get("file_goc") or ""),
                        str(pl.get("ten_van_ban") or ""),
                        str(pl.get("so_hieu") or ""),
                        str(pl.get("loai_van_ban") or ""),
                        str(pl.get("ngay_ban_hanh") or ""),
                        str(pl.get("dieu") or ""),
                        str(pl.get("khoan") or ""),
                        str(pl.get("diem") or ""),
                        str(pl.get("chuong") or ""),
                        str(pl.get("phan") or ""),
                        str(pl.get("ten_phan") or ""),
                        str(pl.get("trich_dan") or ""),
                        str(pl.get("noi_dung") or ""),
                        json.dumps(pl, ensure_ascii=False),
                        *(pl.get(t) or None for t in TRUONG_NGAY),
                        str(pl.get("version_id") or ""),
                    )
                )
            with conn.cursor() as cur:
                cur.executemany(sql, rows)
            conn.commit()
            total += len(rows)
            print(f"  đã nạp {total}/{a.expected_points} points", end="\r")
            if offset is None:
                break

        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*), COUNT(DISTINCT file_goc) FROM public.phap_luat_chunks;")
            db_points, db_docs = cur.fetchone()
        print(f"\nXong: Supabase pgvector có {db_points} points / {db_docs} văn bản (expected={a.expected_points}).")
        if a.expected_points and db_points != a.expected_points:
            raise RuntimeError(f"Lệch số point: db={db_points} != expected={a.expected_points}")
    finally:
        src.close()
        conn.close()


if __name__ == "__main__":
    main()
