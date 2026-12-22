# Kết quả đánh giá truy xuất

Bộ câu hỏi: `rag/bo_cau_hoi_danh_gia.csv`; K tối đa 10; lọc lĩnh vực: không.

## Chấm theo Điều (đúng số hiệu và Điều; chunk nào của Điều cũng tính)

| Nhóm | Recall@1 | Recall@3 | Recall@5 | Recall@10 | MRR | Số câu |
|---|---|---|---|---|---|---|
| tat_ca | 75.8% | 87.1% | 90.3% | 96.8% | 0.820 | 62 |
| linh_vuc:dan_su | 94.1% | 94.1% | 94.1% | 100.0% | 0.951 | 17 |
| linh_vuc:giao_duc | 78.6% | 85.7% | 92.9% | 100.0% | 0.836 | 14 |
| linh_vuc:giao_thong | 60.0% | 86.7% | 86.7% | 93.3% | 0.722 | 15 |
| linh_vuc:lao_dong | 68.8% | 81.2% | 87.5% | 93.8% | 0.759 | 16 |
| loai:doi_thuong | 50.0% | 70.0% | 70.0% | 90.0% | 0.594 | 10 |
| loai:mo | 100.0% | 100.0% | 100.0% | 100.0% | 1.000 | 1 |
| loai:phat | 50.0% | 75.0% | 75.0% | 100.0% | 0.625 | 4 |
| loai:sua_doi | 100.0% | 100.0% | 100.0% | 100.0% | 1.000 | 1 |
| loai:thang | 82.6% | 91.3% | 95.7% | 97.8% | 0.878 | 46 |

## Chấm CHẶT (đúng Điều và chunk chứa từ khóa đáp án; dùng số này để báo cáo)

| Nhóm | Recall@1 | Recall@3 | Recall@5 | Recall@10 | MRR | Số câu |
|---|---|---|---|---|---|---|
| tat_ca | 74.2% | 85.5% | 88.7% | 93.5% | 0.801 | 62 |
| linh_vuc:dan_su | 94.1% | 94.1% | 94.1% | 100.0% | 0.951 | 17 |
| linh_vuc:giao_duc | 78.6% | 85.7% | 92.9% | 100.0% | 0.836 | 14 |
| linh_vuc:giao_thong | 53.3% | 80.0% | 80.0% | 80.0% | 0.644 | 15 |
| linh_vuc:lao_dong | 68.8% | 81.2% | 87.5% | 93.8% | 0.759 | 16 |
| loai:doi_thuong | 50.0% | 70.0% | 70.0% | 90.0% | 0.594 | 10 |
| loai:mo | 100.0% | 100.0% | 100.0% | 100.0% | 1.000 | 1 |
| loai:phat | 50.0% | 75.0% | 75.0% | 75.0% | 0.583 | 4 |
| loai:sua_doi | 100.0% | 100.0% | 100.0% | 100.0% | 1.000 | 1 |
| loai:thang | 80.4% | 89.1% | 93.5% | 95.7% | 0.857 | 46 |

## Câu không trúng trong top K (chấm theo Điều)

- Q22 (lao_dong): Tôi nghỉ việc đột ngột không báo trước thì phải chịu hậu quả gì? (đáp án: 45/2019/QH14|40; top1: Điều 89 khoản 1 điểm d, Nghị định 145/2020/NĐ-CP)
- Q29 (giao_thong): Giấy phép lái xe bị trừ điểm như thế nào? (đáp án: 36/2024/QH15|58; top1: Điều 50 khoản 1, Nghị định 168/2024/NĐ-CP)

## Câu ngoài phạm vi (điểm tương đồng cao nhất, để chọn ngưỡng từ chối)

- Q63: Thủ tục thành lập công ty trách nhiệm hữu hạn cần những giấy tờ gì? -> 0.595 (Điều 24 khoản 1-3, Nghị định 145/2020/NĐ-CP)
- Q64: Tội trộm cắp tài sản bị phạt tù tối đa bao nhiêu năm? -> 0.5391 (Điều 32 khoản 1-3, Nghị định 88/2022/NĐ-CP)
- Q65: Thuế thu nhập cá nhân của người làm công ăn lương tính như thế nào? -> 0.6159 (Điều 96 khoản 1-3, Bộ luật 45/2019/QH14)