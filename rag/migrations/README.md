# Thêm ngày hiệu lực vào `public.phap_luat_chunks`

**Trạng thái: chờ Hân duyệt bằng văn bản. Chưa chạy ở bất kỳ đâu.** Sau khi duyệt, chạy trên bản sao trước.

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

Điền dữ liệu là bước riêng: `python rag/bo_sung_hieu_luc.py --cap-nhat-supabase`. Script không tự chạy migration, và chỉ nhận địa chỉ qua `--db-url` hoặc `SUPABASE_TEST_DB_URL`, không đọc `SUPABASE_DB_URL`.
Script ghi 5 cột mới và **gộp thêm 5 khóa vào cột `payload` của cả 6.632 dòng**.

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

## Sao lưu

Dùng kết nối trực tiếp hoặc session pooler (cổng 5432). `pg_dump` phải cùng phiên bản với server hoặc mới hơn. Thư mục `backups/` đã có trong `.gitignore`.

```bash
mkdir -p backups
pg_dump "$SUPABASE_DB_URL" --format=custom --no-owner --no-privileges \
  --table=public.phap_luat_chunks --file=backups/phap_luat_chunks_truoc_001.dump
pg_restore --list backups/phap_luat_chunks_truoc_001.dump
```

`pg_dump` chỉ đọc. Bản sao lưu này không gồm quyền truy cập (GRANT).

## Chạy trên bản sao, sau khi được duyệt

Database thử phải có extension `vector`, nằm cùng schema với production.

```bash
pg_restore --dbname="$SUPABASE_TEST_DB_URL" --no-owner --no-privileges backups/phap_luat_chunks_truoc_001.dump
psql "$SUPABASE_TEST_DB_URL" -v ON_ERROR_STOP=1 --single-transaction \
  -c "SET LOCAL lock_timeout = '3s'" -f rag/migrations/001_them_ngay_hieu_luc.sql
python rag/bo_sung_hieu_luc.py --cap-nhat-supabase
psql "$SUPABASE_TEST_DB_URL" -v ON_ERROR_STOP=1 -f rag/migrations/002_sua_ngay_ban_hanh_06_2026.sql
```

Kết quả mong đợi: `SELECT COUNT(*), COUNT(ngay_hieu_luc), COUNT(version_id) FROM public.phap_luat_chunks` trả về `6632, 6618, 6632`. Sau đó trỏ backend vào database thử và hỏi vài câu, rồi thử file rollback.

## Ảnh hưởng tới code đang đọc bảng

Rà `develop` (`d9b3873`), `main` (`a6ffe5d`) và `feature/agent` (`b6fad0a`):

| Nơi đọc | Cách đọc | Thêm cột có hỏng không |
|---|---|---|
| `team_bridge.py::_search_supabase_fts` | liệt kê tên cột, đọc theo tên | Không |
| `team_bridge.py`, danh sách văn bản | `MAX(...)`, `GROUP BY file_goc, linh_vuc` | Không |
| `team_bridge.py`, trạng thái kết nối | hai phép `COUNT`, đọc theo vị trí | Không |
| `agent/exact_evidence.py` (`main`, `feature/agent`) | liệt kê tên cột, đọc theo tên | Không |

Không có `SELECT *`, ORM hay frontend truy cập thẳng vào bảng.

Chiều ngược lại: thêm cột xong web vẫn **chưa dùng** ngày hiệu lực. `_search_supabase_fts` liệt kê cứng cả các cột trong SELECT lẫn các khóa trong `metadata`, nên Hân phải thêm ở cả hai chỗ, kèm `la_vbhn` lấy từ `payload`. `agent/exact_evidence.py` cũng cần thêm cột vào SELECT, việc này của Ánh.
