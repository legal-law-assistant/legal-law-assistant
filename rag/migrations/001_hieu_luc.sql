-- Tách ngày hiệu lực khỏi ngày ban hành. Chạy lại nhiều lần vẫn an toàn; không xóa hay sửa dữ liệu cũ.
-- NULL = chưa có căn cứ.
ALTER TABLE public.phap_luat_chunks
    ADD COLUMN IF NOT EXISTS ngay_hieu_luc DATE,
    ADD COLUMN IF NOT EXISTS ngay_het_hieu_luc DATE,
    ADD COLUMN IF NOT EXISTS version_id TEXT NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS version_date DATE,
    ADD COLUMN IF NOT EXISTS ngay_hop_nhat DATE;

COMMENT ON COLUMN public.phap_luat_chunks.ngay_hieu_luc IS 'Từ ngày này toàn bộ chunk có hiệu lực; không suy từ ngay_ban_hanh';
COMMENT ON COLUMN public.phap_luat_chunks.ngay_het_hieu_luc IS 'Ngày cuối cùng còn hiệu lực (tính cả ngày này)';

CREATE INDEX IF NOT EXISTS idx_phap_luat_hieu_luc
    ON public.phap_luat_chunks (ngay_hieu_luc, ngay_het_hieu_luc);
