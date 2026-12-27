-- CHƯA ĐƯỢC DUYỆT CHẠY TRÊN PRODUCTION. Sửa dữ liệu của một văn bản, tách riêng khỏi 001.
-- 06/2026/TT-BGDĐT bị lấy nhầm ngày của Nghị định 37/2025/NĐ-CP nêu trong phần căn cứ.
-- PDF gốc trang 1: Số 06/2026/TT-BGDĐT, Hà Nội, ngày 15 tháng 02 năm 2026.
UPDATE public.phap_luat_chunks
SET ngay_ban_hanh = '2026-02-15',
    payload = payload || '{"ngay_ban_hanh": "2026-02-15"}'::jsonb
WHERE so_hieu = '06/2026/TT-BGDĐT' AND ngay_ban_hanh = '2025-02-26';
