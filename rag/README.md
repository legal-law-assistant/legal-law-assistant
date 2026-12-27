# RAG Module

Truy xuất đoạn luật liên quan đến câu hỏi người dùng. Đầu ra là các đoạn luật kèm trích dẫn (văn bản, Điều, Khoản, Điểm) để Agent trả lời và Citation Validator kiểm tra.

Người phụ trách: Hiền.

## Trạng thái

Đã hoàn thành đường ống, dữ liệu đã nạp vào Qdrant.

| Hạng mục | Giá trị |
| --- | --- |
| Collection Qdrant | `phap_luat` |
| Số văn bản | 65 (dân sự 13, giáo dục 25, giao thông 14, lao động 13) |
| Số Điều | 4.312 |
| Số point (chunk) | 6.632 |
| Model embedding | `BAAI/bge-m3`, 1.024 chiều, khoảng cách cosine |
| Độ dài chunk tối đa | 1.800 ký tự (chunk dài nhất 1.799, không chunk nào vượt) |
| Kiểm tra làm sạch | 58 ổn, 7 cảnh báo, 0 lỗi |

Đã đo (xem mục Đánh giá truy xuất): Recall@K và MRR trên bộ 65 câu hỏi có đáp án đối chiếu tay.

Chưa làm:
- Chưa có reranker và chưa có tìm kiếm lai (hybrid).
- Chưa tự loại các văn bản đã bị sửa đổi hoặc thay thế. Cờ `la_vbhn` và `la_van_ban_sua_doi` có trong payload để phía Agent xử lý.
- Đã có `ngay_hieu_luc` cho cả 65 văn bản; `ngay_het_hieu_luc` mới có ở vài điều khoản, để trống không có nghĩa là chắc chắn còn hiệu lực.
- Chưa chọn được ngưỡng từ chối câu ngoài phạm vi (bộ câu hỏi mới có 3 câu ngoài phạm vi).
- Giao thông là nhóm yếu nhất (Recall@10 = 80% khi chấm chặt): Điều dài bị chia nhiều chunk nên đôi khi đúng Điều nhưng sai chunk. Ví dụ câu vượt đèn đỏ: hạng 1 là Điều 7 khoản 1 (biển báo), chunk đúng nằm xa hơn.

## Đường ống

```
data/raw  ->  lam_sach_luat.py  ->  data/clean, data/processed (JSON Điều/Khoản/Điểm)
          ->  chia_chunk.py     ->  data/chunks/chunks.jsonl
          ->  nhung_qdrant.py   ->  Qdrant (collection phap_luat) + data/chunks/qdrant_cau_hinh.json
          ->  truy_xuat.py      ->  tim_kiem(...) cho Agent
```

| File | Vai trò |
| --- | --- |
| `lam_sach_luat.py` | Đọc PDF/DOC/DOCX, bỏ phần đầu và phần ký, tách Điều/Khoản/Điểm, ghi báo cáo kiểm tra |
| `chia_chunk.py` | Chia thành chunk, không gộp nhiều Điều vào một chunk; Điều dài tách theo Khoản, Điểm, rồi theo câu |
| `nhung_qdrant.py` | Tạo embedding và nạp Qdrant; ghi `qdrant_cau_hinh.json` |
| `truy_xuat.py` | Hàm `tim_kiem` (module) và dòng lệnh |
| `chuyen_qdrant_server.py` | Chép collection từ `data/qdrant` sang Qdrant server (Docker), không nhúng lại |
| `thong_ke_points.py` | Thống kê số point theo từng văn bản |
| `chay_truy_van_mau.py` | Chạy bộ câu hỏi thử, ghi `data/reports/truy_van_mau.md` và `.csv` |
| `bo_cau_hoi_danh_gia.csv` | Bộ 65 câu hỏi đánh giá (62 có đáp án, 3 ngoài phạm vi), có cột `tu_khoa` |
| `build_gold.py` | Tạo bộ câu hỏi và kiểm tra đáp án với `chunks.jsonl`; sửa câu hỏi trong script, không sửa tay file CSV |
| `danh_gia_recall.py` | Đo Recall@K và MRR, chấm theo Điều và chấm chặt |
| `KET_QUA_DANH_GIA_loc_linh_vuc.md`, `KET_QUA_DANH_GIA_khong_loc.md` | Kết quả đo ngày 22/12/2026 |
| `bo_sung_ngay_ban_hanh.py` | Lấy `ngay_ban_hanh` từ `header_raw`, ghi vào `chunks.jsonl` và payload Qdrant (không nhúng lại) |
| `notebooks/nhung_truy_xuat_colab.ipynb` | Nhúng và truy xuất trên Colab (cần GPU để nhanh) |
| `HUONG_DAN_QDRANT.md` | Hướng dẫn kết nối Qdrant cho Backend và Agent |

## Đánh giá truy xuất

Bộ câu hỏi `bo_cau_hoi_danh_gia.csv`: 62 câu có đáp án (dân sự 17, lao động 16, giao thông 15, giáo dục 14) và 3 câu ngoài phạm vi. Đáp án đối chiếu với nguyên văn điều luật bằng `build_gold.py`. Câu hỏi soạn có AI hỗ trợ.

Hai cách chấm:
- Theo Điều: đúng số hiệu và Điều, chunk nào của Điều cũng tính. Đây là cận trên.
- Chặt: đúng Điều và chunk trả về chứa từ khóa của đáp án. Dùng số này để báo cáo.

Kết quả chấm chặt (62 câu, `BAAI/bge-m3`, k tối đa 10):

| Chế độ | Recall@1 | Recall@3 | Recall@5 | Recall@10 | MRR |
| --- | --- | --- | --- | --- | --- |
| Có lọc `linh_vuc` | 75,8% | 85,5% | 88,7% | 93,5% | 0,809 |
| Không lọc | 74,2% | 85,5% | 88,7% | 93,5% | 0,801 |

Nhận xét:
- Lọc `linh_vuc` gần như không đổi kết quả.
- Mạnh nhất là dân sự (Recall@1 = 94,1%); yếu nhất là giao thông (Recall@1 = 53,3%, Recall@10 = 80%).
- Với 62 câu, sai số khoảng ±7 đến 8 điểm; chênh 1 đến 2 điểm giữa các nhóm không có ý nghĩa.
- Điểm cosine của 3 câu ngoài phạm vi là 0,54 đến 0,62, chồng với câu trong phạm vi, nên chưa chọn được ngưỡng từ chối.
- Chỉ đo truy xuất, không đo chất lượng câu trả lời cuối của chatbot.

Chạy lại (cần Qdrant ở `data/qdrant`, nên chạy trên Colab hoặc máy có GPU):

```bash
python rag/danh_gia_recall.py --cau-hoi rag/bo_cau_hoi_danh_gia.csv
python rag/danh_gia_recall.py --cau-hoi rag/bo_cau_hoi_danh_gia.csv --khong-loc-linh-vuc
```

Kết quả ghi vào `data/reports/danh_gia_recall.md` và `.csv`.

## Cài đặt

```bash
pip install pdfplumber python-docx sentence-transformers "qdrant-client==1.20.1"
```

Đọc `.doc` cũ cần LibreOffice. OCR file scan (tùy chọn) cần `pytesseract`, `pdf2image`, Tesseract có gói tiếng Việt và Poppler.

## Chạy lại từ đầu

Dữ liệu gốc (`data/raw`), `data/qdrant` và file zip kết quả không đưa lên Git.

```bash
python rag/lam_sach_luat.py --raw data/raw --out data
python rag/chia_chunk.py --processed data/processed --out data/chunks
python rag/nhung_qdrant.py --chunks data/chunks/chunks.jsonl --qdrant-path data/qdrant
```

Nhúng 6.632 chunk bằng bge-m3 nên chạy trên Colab; có thể thử nhanh bằng `--gioi-han 200`, hoặc `--thu-nghiem` để kiểm tra đường ống mà không tải model.

Thêm ngày ban hành (không cần nhúng lại): chạy `python rag/bo_sung_ngay_ban_hanh.py` để xem trước. 61 trên 65 văn bản lấy được ngày từ `header_raw`; 4 văn bản còn lại điền tay qua `data/chunks/ngay_ban_hanh_thu_cong.csv`. Thêm `--cap-nhat-chunks` để ghi vào `chunks.jsonl` (có sao lưu `.bak`) và `--cap-nhat-qdrant` để cập nhật payload Qdrant. Với văn bản hợp nhất (VBHN), `ngay_ban_hanh` đi theo `so_hieu` đang lưu: số hiệu luật gốc thì là ngày luật gốc, số VBHN thì là ngày hợp nhất. Muốn lấy ngày hợp nhất, dùng `ngay_hop_nhat`.

Thêm ngày hiệu lực (chạy sau bước ngày ban hành, không nhúng lại): `python rag/bo_sung_hieu_luc.py` để xem trước, rồi thêm `--cap-nhat-chunks` hoặc `--cap-nhat-qdrant` (Supabase: chờ duyệt, xem `rag/migrations/README.md`).

| Trường | Nghĩa |
|---|---|
| `ngay_hieu_luc` | Từ ngày này toàn bộ chunk có hiệu lực. Lấy từ điều khoản thi hành, không suy từ `ngay_ban_hanh` |
| `ngay_het_hieu_luc` | Ngày cuối cùng còn hiệu lực, tính cả ngày đó |
| `ngay_hop_nhat` | Ngày xác thực văn bản hợp nhất |
| `version_id`, `version_date` | Mã ổn định và ngày của bản đang lưu (VBHN: ngày hợp nhất; văn bản gốc: ngày ban hành) |

Trống nghĩa là chưa có căn cứ. Ngày riêng của từng Điều, Khoản và ngày điền tay ghi trong `rag/hieu_luc_thu_cong.csv`, kèm `can_cu`. Chunk chứa nhiều mốc lấy khoảng thời gian mà toàn bộ chunk cùng có hiệu lực.

## Truy xuất

```python
from rag.truy_xuat import tim_kiem

kq = tim_kiem("Tuổi nghỉ hưu của lao động nữ", k=5, linh_vuc="lao_dong")
for r in kq:
    print(r["diem_tuong_dong"], r["trich_dan"])
```

Dòng lệnh:

```bash
python rag/truy_xuat.py "Tuổi nghỉ hưu của lao động nữ" --k 5 --linh-vuc lao_dong
```

- `linh_vuc`: `giao_thong`, `giao_duc`, `lao_dong`, `dan_su`, hoặc `None` để tìm tất cả.
- Mỗi kết quả là payload của chunk cộng `diem_tuong_dong` (cosine). Các trường chính: `chunk_id`, `van_ban`, `so_hieu`, `ten_van_ban`, `loai_van_ban`, `linh_vuc`, `la_vbhn`, `la_van_ban_sua_doi`, `phan`, `chuong`, `dieu`, `ten_dieu`, `khoan`, `diem`, `trich_dan`, `noi_dung`, `text`, và `ngay_ban_hanh` (`YYYY-MM-DD`) nếu Qdrant đã nạp bản có ngày.
- `as_of_date="2025-06-01"`: chỉ lấy chunk chắc chắn có hiệu lực tại ngày đó. Chunk thiếu `ngay_hieu_luc` và VBHN thiếu `ngay_hop_nhat` bị loại.
- Model chỉ nạp một lần ở lần gọi đầu (lần đầu tải khoảng 2,3 GB).
- Cấu hình (model, collection, nơi đặt Qdrant) đọc từ `data/chunks/qdrant_cau_hinh.json`, file này do `nhung_qdrant.py` tạo, không có sẵn trên Git.

## Qdrant server (khi chạy backend hoặc Docker)

```bash
docker run -d -p 6333:6333 -v $(pwd)/qdrant_storage:/qdrant/storage qdrant/qdrant
python rag/chuyen_qdrant_server.py --nguon data/qdrant --dich http://localhost:6333
```

Chi tiết kết nối, lưu ý khóa thư mục khi dùng Qdrant nhúng và cách dùng trong Docker Compose: xem `HUONG_DAN_QDRANT.md`.

## Lưu ý khi tích hợp

- Backend và Agent phải dùng đúng collection `phap_luat` và cùng model `BAAI/bge-m3`.
- Payload có `so_hieu`, `la_vbhn`, `la_van_ban_sua_doi`: Agent có thể dùng để nhận biết văn bản sửa đổi.
- `diem_tuong_dong` là cosine. Câu trong phạm vi có điểm hạng 1 khoảng 0,59 đến 0,84 (trung vị 0,72); câu ngoài phạm vi 0,54 đến 0,62. Hai khoảng chồng nhau, nên chưa đặt ngưỡng cố định được.
- `ngay_ban_hanh` chỉ là ngày ban hành, không phải ngày có hiệu lực. Bản Qdrant có trường này là `ketqua_qdrant_v2.zip`; `chunks.jsonl` trên Git chưa cập nhật.
