-- CHƯA ĐƯỢC DUYỆT CHẠY. Hoàn tác 001_them_ngay_hieu_luc.sql: bỏ đúng 5 cột mới và dữ liệu trong 5 cột đó.
-- Phải đưa code đọc 5 cột này về bản cũ TRƯỚC khi chạy, nếu không truy vấn sẽ lỗi.
-- Không hoàn tác dữ liệu đã ghi vào cột payload; muốn về nguyên trạng thì khôi phục từ bản sao lưu.
ALTER TABLE public.phap_luat_chunks
    DROP COLUMN IF EXISTS ngay_hieu_luc,
    DROP COLUMN IF EXISTS ngay_het_hieu_luc,
    DROP COLUMN IF EXISTS version_id,
    DROP COLUMN IF EXISTS version_date,
    DROP COLUMN IF EXISTS ngay_hop_nhat;
