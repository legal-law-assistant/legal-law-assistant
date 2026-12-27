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

try:
    from .hieu_luc import chuan_hoa_ngay, loc_theo_ngay
    from .ket_noi_pg import ket_noi, lay_dict
except ImportError:
    from hieu_luc import chuan_hoa_ngay, loc_theo_ngay
    from ket_noi_pg import ket_noi, lay_dict

# Ngày trả về dạng chuỗi YYYY-MM-DD ("" nếu chưa có) như payload Qdrant.
COT = """chunk_id, linh_vuc, file_goc, ten_van_ban, so_hieu, loai_van_ban, ngay_ban_hanh,
       COALESCE(ngay_hieu_luc::text, '') AS ngay_hieu_luc,
       COALESCE(ngay_het_hieu_luc::text, '') AS ngay_het_hieu_luc,
       COALESCE(version_id, '') AS version_id,
       COALESCE(version_date::text, '') AS version_date,
       COALESCE(ngay_hop_nhat::text, '') AS ngay_hop_nhat,
       COALESCE(payload->>'la_vbhn', 'false') = 'true' AS la_vbhn,
       dieu, khoan, diem, chuong, phan, ten_phan, trich_dan, noi_dung"""

# Cùng quy tắc với hieu_luc.con_hieu_luc; tham số: as_of_date lặp lại 5 lần.
DK_AS_OF = """ngay_hieu_luc <= %s::date
  AND (ngay_het_hieu_luc IS NULL OR ngay_het_hieu_luc >= %s::date)
  AND (version_date IS NULL OR version_date <= %s::date)
  AND (ngay_hop_nhat IS NULL OR ngay_hop_nhat <= %s::date)
  AND (ngay_ban_hanh = '' OR ngay_ban_hanh <= %s::text)
  AND (ngay_hop_nhat IS NOT NULL OR NOT (
        COALESCE(payload->>'la_vbhn', 'false') = 'true' OR position('vbhn' in lower(file_goc || so_hieu)) > 0))"""


def _vec_literal(vec: list[float]) -> str:
    return "[" + ",".join(f"{x:.7g}" for x in vec) + "]"


def get_pgvector_stats(db_url: str | None = None) -> dict[str, Any]:
    url = (db_url or os.getenv("SUPABASE_DB_URL") or "").strip()
    if not url:
        return {"connected": False, "error": "Missing SUPABASE_DB_URL"}
    conn = ket_noi(url)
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
    as_of_date: str | None = None,
) -> list[dict[str, Any]]:
    """Truy vấn cosine top-k từ `public.phap_luat_chunks`; as_of_date chỉ lấy chunk chắc chắn có hiệu lực tại ngày đó."""
    url = (db_url or os.getenv("SUPABASE_DB_URL") or "").strip()
    if not url:
        raise RuntimeError("Thiếu biến môi trường SUPABASE_DB_URL")
    if len(query_vector) != 1024:
        raise ValueError(f"Vector truy vấn phải có 1024 chiều, nhận {len(query_vector)}")

    ngay = chuan_hoa_ngay(as_of_date)
    vlit = _vec_literal(query_vector)
    dk, tham_so = [], [vlit]
    if linh_vuc:
        dk.append("linh_vuc = %s")
        tham_so.append(linh_vuc)
    if ngay:
        dk.append(DK_AS_OF)
        tham_so += [ngay] * 5
    where = "WHERE " + " AND ".join(dk) if dk else ""
    conn = ket_noi(url)
    try:
        with conn.cursor() as cur:
            if ngay:  # HNSW lọc sau khi quét: quét rộng hơn để còn đủ k kết quả
                cur.execute("SET LOCAL hnsw.ef_search = 400")
            cur.execute(
                f"""
                SELECT {COT},
                       ROUND((1 - (embedding <=> %s::vector))::numeric, 4) AS diem_tuong_dong
                FROM public.phap_luat_chunks
                {where}
                ORDER BY embedding <=> %s::vector
                LIMIT %s
                """,
                (*tham_so, vlit, int(k)),
            )
            return loc_theo_ngay(lay_dict(cur), ngay)
    finally:
        conn.close()
