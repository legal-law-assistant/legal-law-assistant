# Thêm ngày hiệu lực vào `public.phap_luat_chunks`

Luôn chạy trên database thử trước, đạt rồi mới chạy production.

## 5 cột mới

| Cột | Kiểu | Cho phép NULL | Mặc định | Nghĩa |
|---|---|---|---|---|
| `ngay_hieu_luc` | `DATE` | có | không có | Từ ngày này toàn bộ chunk có hiệu lực |
| `ngay_het_hieu_luc` | `DATE` | có | không có | Ngày cuối cùng còn hiệu lực, tính cả ngày đó |
| `version_id` | `TEXT` | có | không có | Mã ổn định của bản văn bản đang lưu |
| `version_date` | `DATE` | có | không có | Ngày của bản đang lưu |
| `ngay_hop_nhat` | `DATE` | có | không có | Ngày xác thực văn bản hợp nhất |

`ngay_ban_hanh` (TEXT) giữ nguyên.

## Các file

| File | Việc làm |
|---|---|
| `001_them_ngay_hieu_luc.sql` | Chỉ thêm 5 cột |
| `001_them_ngay_hieu_luc_rollback.sql` | Bỏ đúng 5 cột đó |
| `002_sua_ngay_ban_hanh_06_2026.sql` | Sửa ngày ban hành sai của 06/2026/TT-BGDĐT (53 chunk) |

Điền dữ liệu là bước riêng, bằng `rag/bo_sung_hieu_luc.py`. Script ghi vào **cả 5 cột lẫn `payload`**, vì `team_bridge.py` đọc ngày từ `payload`. Mọi thứ nằm trong một giao dịch; script so dấu vân tay của dữ liệu cũ (nội dung, embedding, `ngay_ban_hanh`, các khóa `payload` khác) trước và sau, lệch thì hủy.

## Kiểm tra trước (chỉ đọc)

Code trong repo không cho biết trong database có view, function hay trigger nào khác. Chạy trong SQL Editor để xem:

```sql
SELECT DISTINCT c.relkind, c.oid::regclass AS doi_tuong
FROM pg_depend d
JOIN pg_rewrite r ON r.oid = d.objid
JOIN pg_class c ON c.oid = r.ev_class
WHERE d.refobjid = 'public.phap_luat_chunks'::regclass;

SELECT tgname FROM pg_trigger
WHERE tgrelid = 'public.phap_luat_chunks'::regclass AND NOT tgisinternal;

SELECT oid::regprocedure FROM pg_proc
WHERE prosrc ILIKE '%phap_luat_chunks%';
```

## Các bước

Mặc định các script dùng `SUPABASE_TEST_DB_URL`. Chỉ khi có `--production` mới dùng `SUPABASE_DB_URL`.

1. Sao lưu production (chỉ đọc): `python rag/sao_luu_supabase.py --production`
2. Ở project Supabase thử, mở SQL Editor chạy `rag/supabase_pgvector_schema.sql`, rồi chép dữ liệu: `python rag/sao_luu_supabase.py --nap-ban-sao backups/<file>`
3. SQL Editor của project thử: chạy `001_them_ngay_hieu_luc.sql`.
4. `python rag/bo_sung_hieu_luc.py --cap-nhat-supabase --sao-luu backups/<file>`
5. SQL Editor: chạy `002_sua_ngay_ban_hanh_06_2026.sql`.
6. Kiểm tra: `SELECT COUNT(*), COUNT(ngay_hieu_luc), COUNT(version_id) FROM public.phap_luat_chunks;` phải ra `6632, 6618, 6632`.
7. Hân trỏ backend vào database thử, hỏi vài câu có và không có `as_of_date`.
8. Đạt thì làm lại bước 1, 3, 4, 5, 6 trên production, thêm `--production` ở bước 1 và 4.

## Quay lại trạng thái cũ

`python rag/sao_luu_supabase.py --khoi-phuc backups/<file>` (thêm `--production` nếu là production), rồi chạy `001_them_ngay_hieu_luc_rollback.sql`.

## Ảnh hưởng tới code đang đọc bảng

Rà `main` tại `03adfed`: `team_bridge.py` và `agent/exact_evidence.py` đều liệt kê tên cột, không có `SELECT *`, nên thêm cột không làm hỏng truy vấn.

`_search_supabase_fts` phải chuyển thêm `la_vbhn`, `ngay_hop_nhat`, `version_date`, `version_id` vào `metadata`. Thiếu các khóa này, Agent loại mọi văn bản hợp nhất khi có `as_of_date`, trong đó có Bộ luật Lao động.
