# Hướng dẫn kết nối Qdrant (dành cho Hân và Ánh)

Collection **`phap_luat`**: 6.632 point, vector 1.024 chiều, khoảng cách cosine, model **`BAAI/bge-m3`**.
Mỗi point là một đoạn luật (một Điều, hoặc một phần Khoản/Điểm nếu Điều dài), kèm metadata trong `payload`.

## 1. Cấu hình

File `data/chunks/qdrant_cau_hinh.json` (do `nhung_qdrant.py` tự ghi):

```json
{
  "collection": "phap_luat",
  "model": "BAAI/bge-m3",
  "dim": 1024,
  "qdrant_path": "data/qdrant",
  "qdrant_url": null
}
```

- `qdrant_path` có giá trị, `qdrant_url` là `null`: Qdrant **chạy nhúng** (đọc thẳng thư mục `data/qdrant`).
- `qdrant_url` có giá trị (ví dụ `http://localhost:6333`): Qdrant **server**.

Cùng một model phải dùng cho cả nạp lẫn truy vấn. Không đổi model nếu không nhúng lại toàn bộ.

## 2. Cách A: Qdrant nhúng (nhanh nhất để thử)

```bash
pip install sentence-transformers "qdrant-client==1.20.1"
unzip -o ketqua_qdrant.zip        # tạo data/qdrant và data/chunks/qdrant_cau_hinh.json
python rag/truy_xuat.py "Tuổi nghỉ hưu của lao động nữ" --k 3 --linh-vuc lao_dong
```

Hạn chế: thư mục `data/qdrant` **chỉ một tiến trình mở tại một thời điểm**. Chạy backend và script khác cùng lúc sẽ báo lỗi khóa. Phiên bản `qdrant-client` phải đúng như trên, nếu khác có thể không mở được.

## 3. Cách B: Qdrant server (nên dùng khi chạy backend / Docker Compose)

```bash
docker run -d -p 6333:6333 -v $(pwd)/qdrant_storage:/qdrant/storage qdrant/qdrant
python rag/chuyen_qdrant_server.py --nguon data/qdrant --dich http://localhost:6333
```

Lệnh thứ hai chép nguyên vector từ `data/qdrant` sang server (không nhúng lại), in `KHỚP` nếu đủ 6.632 point rồi tự đổi `qdrant_cau_hinh.json` sang `qdrant_url`. Kiểm tra: mở `http://localhost:6333/dashboard`.

Trong Docker Compose, dùng `qdrant_url: http://qdrant:6333` (tên service), không dùng `localhost`.

## 4. Gọi từ code của Agent

```python
from rag.truy_xuat import tim_kiem

kq = tim_kiem("Mức phạt khi không đội mũ bảo hiểm", k=5, linh_vuc="giao_thong")
for r in kq:
    print(r["diem_tuong_dong"], r["trich_dan"])
    print(r["noi_dung"][:200])
```

- `linh_vuc`: `giao_thong`, `giao_duc`, `lao_dong`, `dan_su`, hoặc `None` (tìm tất cả).
- Model chỉ nạp **một lần** ở lần gọi đầu (lần đầu tải khoảng 2,3 GB), các lần sau nhanh.
- Cần cài `sentence-transformers` ngay cả khi chỉ truy vấn, vì câu hỏi phải được nhúng bằng cùng model.

## 5. Các trường trả về

| Trường | Ý nghĩa |
|---|---|
| `trich_dan` | Chuỗi trích dẫn sẵn, ví dụ `Điều 7 khoản 2 điểm h-k, Nghị định 168/2024/NĐ-CP` |
| `noi_dung` | Nội dung đoạn luật (dùng làm Evidence) |
| `so_hieu`, `loai_van_ban`, `ten_van_ban` | Thông tin văn bản |
| `dieu`, `khoan`, `diem`, `chuong` | Vị trí trong văn bản (`khoan`, `diem` có thể là `None` hoặc khoảng `1-2`) |
| `phan`, `ten_phan` | `phan > 0` là phần đính kèm (Quy chế, Điều lệ, điều khoản thi hành của văn bản sửa đổi) |
| `la_vbhn`, `la_van_ban_sua_doi` | Cờ văn bản hợp nhất / văn bản sửa đổi |
| `linh_vuc`, `file_goc` | Lĩnh vực, tên file nguồn |
| `diem_tuong_dong` | Cosine similarity (càng cao càng gần) |

## 6. Lưu ý cho Citation Validator

- Khi đối chiếu trích dẫn, so cả `so_hieu`, `dieu` **và `phan`**: một văn bản có thể có hai "Điều 4" nếu một cái thuộc phần đính kèm.
- Hệ thống **chưa tự loại quy định đã bị sửa đổi** (ví dụ NĐ 168/2024 có NĐ 238/2026 sửa). Cần xử lý ở tầng Agent nếu muốn.
- Điểm tương đồng không phải xác suất đúng. Kết quả hạng thấp có thể lạc đề, nên giới hạn `k` hợp lý.
