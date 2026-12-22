-- Migration: Supabase PostgreSQL + pgvector (1024-dim Cosine, BAAI/bge-m3)
-- Không yêu cầu re-embed: nạp nguyên vector 1024 chiều từ Qdrant `phap_luat` (6.632 chunks / 65 văn bản).

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS public.phap_luat_chunks (
    id UUID PRIMARY KEY,
    chunk_id TEXT UNIQUE NOT NULL,
    embedding vector(1024) NOT NULL,
    linh_vuc TEXT NOT NULL DEFAULT '',
    file_goc TEXT NOT NULL DEFAULT '',
    ten_van_ban TEXT NOT NULL DEFAULT '',
    so_hieu TEXT NOT NULL DEFAULT '',
    loai_van_ban TEXT NOT NULL DEFAULT '',
    ngay_ban_hanh TEXT NOT NULL DEFAULT '',
    dieu TEXT DEFAULT '',
    khoan TEXT DEFAULT '',
    diem TEXT DEFAULT '',
    chuong TEXT DEFAULT '',
    phan TEXT DEFAULT '',
    ten_phan TEXT DEFAULT '',
    trich_dan TEXT NOT NULL DEFAULT '',
    noi_dung TEXT NOT NULL DEFAULT '',
    payload JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS idx_phap_luat_linh_vuc ON public.phap_luat_chunks (linh_vuc);
CREATE INDEX IF NOT EXISTS idx_phap_luat_file_goc ON public.phap_luat_chunks (file_goc);
CREATE INDEX IF NOT EXISTS idx_phap_luat_embedding_hnsw
    ON public.phap_luat_chunks
    USING hnsw (embedding vector_cosine_ops);
