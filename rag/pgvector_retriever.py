#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
pgvector_retriever.py - Truy xuất semantic trực tiếp từ Supabase PostgreSQL + pgvector
(bảng `public.phap_luat_chunks`, 6.632 chunks / 65 văn bản, vector 1.024 chiều BAAI/bge-m3).

Không re-embed dữ liệu, giữ nguyên toàn bộ metadata (kể cả `ngay_ban_hanh`).
"""
from __future__ import annotations

import os
from typing import Any


def _vec_literal(vec: list[float]) -> str:
    return "[" + ",".join(f"{x:.7g}" for x in vec) + "]"


def get_pgvector_stats(db_url: str | None = None) -> dict[str, Any]:
    url = (db_url or os.getenv("SUPABASE_DB_URL") or "").strip()
    if not url:
        return {"connected": False, "error": "Missing SUPABASE_DB_URL"}
    import psycopg2

    conn = psycopg2.connect(url, connect_timeout=10)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*), COUNT(DISTINCT file_goc) FROM public.phap_luat_chunks;")
            total_chunks, total_docs = cur.fetchone()
            cur.execute(
                "SELECT linh_vuc, COUNT(DISTINCT file_goc), COUNT(*) "
                "FROM public.phap_luat_chunks GROUP BY linh_vuc ORDER BY linh_vuc;"
            )
            by_domain = {
                row[0]: {"documents_count": int(row[1]), "chunks_count": int(row[2])}
                for row in cur.fetchall()
            }
        return {
            "connected": True,
            "backend": "supabase_pgvector",
            "table": "public.phap_luat_chunks",
            "total_chunks": int(total_chunks),
            "total_documents": int(total_docs),
            "vector_dim": 1024,
            "by_domain": by_domain,
        }
    finally:
        conn.close()


def search_pgvector(
    query_vector: list[float],
    k: int = 5,
    linh_vuc: str | None = None,
    db_url: str | None = None,
) -> list[dict[str, Any]]:
    """Truy vấn cosine top-k từ bảng `public.phap_luat_chunks` (vector 1.024 chiều)."""
    url = (db_url or os.getenv("SUPABASE_DB_URL") or "").strip()
    if not url:
        raise RuntimeError("Thiếu biến môi trường SUPABASE_DB_URL")
    if len(query_vector) != 1024:
        raise ValueError(f"Vector truy vấn phải có 1024 chiều, nhận {len(query_vector)}")

    import psycopg2
    from psycopg2.extras import RealDictCursor

    vlit = _vec_literal(query_vector)
    conn = psycopg2.connect(url, connect_timeout=10)
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            if linh_vuc:
                cur.execute(
                    """
                    SELECT chunk_id, linh_vuc, file_goc, ten_van_ban, so_hieu,
                           loai_van_ban, ngay_ban_hanh, dieu, khoan, diem,
                           chuong, phan, ten_phan, trich_dan, noi_dung,
                           ROUND((1 - (embedding <=> %s::vector))::numeric, 4) AS diem_tuong_dong
                    FROM public.phap_luat_chunks
                    WHERE linh_vuc = %s
                    ORDER BY embedding <=> %s::vector
                    LIMIT %s;
                    """,
                    (vlit, linh_vuc, vlit, int(k)),
                )
            else:
                cur.execute(
                    """
                    SELECT chunk_id, linh_vuc, file_goc, ten_van_ban, so_hieu,
                           loai_van_ban, ngay_ban_hanh, dieu, khoan, diem,
                           chuong, phan, ten_phan, trich_dan, noi_dung,
                           ROUND((1 - (embedding <=> %s::vector))::numeric, 4) AS diem_tuong_dong
                    FROM public.phap_luat_chunks
                    ORDER BY embedding <=> %s::vector
                    LIMIT %s;
                    """,
                    (vlit, vlit, int(k)),
                )
            return [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()
