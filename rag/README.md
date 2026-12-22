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

Chưa làm:
- Chưa đo Recall@K chính thức. Mới có 10 câu hỏi thử (xem `chay_truy_van_mau.py`), chưa có bộ câu hỏi kèm đáp án đối chiếu tay.
- Chưa có reranker và chưa có tìm kiếm lai (hybrid).
- Chưa tự loại các văn bản đã bị sửa đổi hoặc thay thế. Cờ `la_vbhn` và `la_van_ban_sua_doi` có trong payload để phía Agent xử lý.
- Một số truy vấn vẫn trả đúng chunk ở thứ hạng thấp. Ví dụ câu về vượt đèn đỏ xe máy: chunk đúng (Nghị định 168/2024, Điều 7) nằm ở hạng 12.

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
| `notebooks/nhung_truy_xuat_colab.ipynb` | Nhúng và truy xuất trên Colab (cần GPU để nhanh) |
| `HUONG_DAN_QDRANT.md` | Hướng dẫn kết nối Qdrant cho Backend và Agent |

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
- Mỗi kết quả là payload của chunk cộng `diem_tuong_dong` (cosine). Các trường chính: `chunk_id`, `van_ban`, `so_hieu`, `ten_van_ban`, `loai_van_ban`, `linh_vuc`, `la_vbhn`, `la_van_ban_sua_doi`, `phan`, `chuong`, `dieu`, `ten_dieu`, `khoan`, `diem`, `trich_dan`, `noi_dung`, `text`.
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
- `diem_tuong_dong` là cosine, thường chỉ từ khoảng 0,6 đến 0,7 ở các câu thử; không nên đặt ngưỡng cố định khi chưa đo trên bộ câu hỏi có đáp án.
