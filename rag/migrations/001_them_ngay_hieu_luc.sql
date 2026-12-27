-- CHƯA ĐƯỢC DUYỆT CHẠY TRÊN PRODUCTION. Đọc rag/migrations/README.md trước.
-- Chỉ thêm 5 cột, cho phép NULL, không DEFAULT, không đụng cột hay dữ liệu cũ. NULL = chưa có căn cứ.
ALTER TABLE public.phap_luat_chunks
    ADD COLUMN IF NOT EXISTS ngay_hieu_luc DATE,
    ADD COLUMN IF NOT EXISTS ngay_het_hieu_luc DATE,
    ADD COLUMN IF NOT EXISTS version_id TEXT,
    ADD COLUMN IF NOT EXISTS version_date DATE,
    ADD COLUMN IF NOT EXISTS ngay_hop_nhat DATE;
