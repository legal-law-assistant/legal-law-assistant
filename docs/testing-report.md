# Báo cáo kiểm thử hệ thống

## 1. Thông tin chung

- Tên dự án: Legal Law Assistant
- Mục đích kiểm thử: Đánh giá hoạt động của các thành phần và khả năng tích hợp giữa chúng.
- Người thực hiện: Nguyễn Thị Nhi (tổng hợp, chạy lại bộ test tự động); số liệu TC-03 do Nguyễn Thanh Hiền đo (PR #25), không chạy lại.
- Ngày kiểm thử: 22/12/2026.
- Phiên bản/commit được kiểm thử: nhánh `develop`, commit `fcf8a18` (đã gồm PR #21, #23, #24, #25, #27, #28).
- Môi trường: Python 3.12, `APP_MODE=demo`, `LLM_PROVIDER=mock`, `QDRANT_URL` rỗng (kho mẫu trong bộ nhớ). Các ca TC-01, 02, 05, 06, 07 chưa kiểm thử với Qdrant, Gemini hoặc PostgreSQL thật.

## 2. Phạm vi kiểm thử

Các thành phần dự kiến được kiểm thử:

1. Backend API.
2. RAG và truy xuất tài liệu.
3. Agent.
4. Citation Validator.
5. Frontend.
6. Tích hợp toàn hệ thống.
7. Quy trình CI/CD, nếu đã cấu hình.

## 3. Danh sách kiểm thử

| Mã | Thành phần | Nội dung kiểm thử | Kết quả | Bằng chứng/Ghi chú |
|---|---|---|---|---|
| TC-01 | Backend | API tiếp nhận yêu cầu hợp lệ | PASS | `backend/tests/test_main.py::test_ask_returns_expected_response_structure`; tổng 37/37 test backend + agent đạt (pytest, khoảng 11 giây). |
| TC-02 | Backend | Xử lý đầu vào rỗng hoặc không hợp lệ | PASS | 4 test đạt: câu hỏi rỗng, thiếu trường `question`, quá 2000 ký tự, chỉ có khoảng trắng (`test_main.py::test_ask_rejects_*`). |
| TC-03 | RAG | Truy xuất tài liệu liên quan đến câu hỏi | PASS | Số liệu PR #25 (`rag/KET_QUA_DANH_GIA_loc_linh_vuc.md`), Qdrant thật 6.632 chunk, 62 câu, có lọc lĩnh vực. Chấm chặt (số dùng để báo cáo): Recall@1 75,8%; Recall@3 85,5%; Recall@5 88,7%; Recall@10 93,5%; MRR 0,809. Chấm theo Điều: Recall@5 90,3%; Recall@10 96,8%. Hai câu trượt top-10 (chấm theo Điều): Q22 (lao_dong), Q29 (giao_thong). Chưa chạy lại số liệu này. |
| TC-04 | RAG | Xử lý trường hợp không tìm thấy tài liệu | NOT RUN | Chưa kiểm thử trên Qdrant thật vì chưa chọn ngưỡng từ chối (điểm tương đồng cao nhất của 3 câu ngoài phạm vi là 0,54–0,62 theo PR #25). Mức Agent, kho mẫu: `test_agent_refuses_out_of_scope_question_without_hallucination` đạt. |
| TC-05 | Agent | Điều phối các bước xử lý theo thiết kế | PASS | 6 test `agent/tests/test_agent_graph.py` đạt: đa văn bản dân sự, lao động và bảo hiểm xã hội, vòng Self-correction, fallback an toàn, từ chối câu ngoài phạm vi, tương thích response backend. Chạy với LLM mock và kho mẫu. |
| TC-06 | Citation Validator | Kiểm tra trích dẫn có nguồn đối chiếu | PASS | `agent/tests/test_citation_validator.py`: trích xuất trích dẫn, PASS khi claim khớp nguồn, phân biệt `phan` 0 và 1, xử lý văn bản rỗng. |
| TC-07 | Citation Validator | Phát hiện trích dẫn không xác minh được | PASS | Phát hiện: chỉ số nguồn ngoài phạm vi, điều/luật bịa, gán sai văn bản, sai số liệu, nhận định không có trích dẫn, thiếu văn bản sửa đổi 2026, và LLM bắt được sai lệch tinh vi (`test_citation_validator.py`). LLM verifier chỉ thử với mock. |
| TC-08 | Frontend | Gửi câu hỏi và hiển thị kết quả | NOT RUN | Chưa có kiểm thử gửi câu hỏi và hiển thị kết quả trên giao diện. Đã có: Next.js `npx tsc --noEmit` sạch lỗi và `npm run build` thành công, CI job `Frontend TypeScript & Build` xanh. |
| TC-09 | Tích hợp | Frontend kết nối Backend | NOT RUN | Chưa kiểm trên bản chạy LIVE hay bản deploy. `BAO_CAO_AUDIT_FINAL.md` của Hân ghi 52/52 endpoint khớp OpenAPI trên máy local; chưa kiểm lại. |
| TC-10 | CI | Workflow chạy thành công trên Pull Request | PASS | PR #28 (`ci/extend-checks`): 4/4 job thành công (Repository structure check, Backend Pytest & Docker Build, Frontend TypeScript & Build, Secret Protection gitleaks). Có ảnh chụp tab Checks. |

## 4. Quy ước kết quả

- PASS: Đã thực hiện và đáp ứng tiêu chí kiểm thử.
- FAIL: Đã thực hiện nhưng không đáp ứng tiêu chí.
- BLOCKED: Chưa thể kiểm thử do thiếu thành phần, cấu hình hoặc điều kiện cần thiết.
- NOT RUN: Chưa thực hiện kiểm thử.

Mỗi kết quả PASS hoặc FAIL cần có bằng chứng phù hợp, chẳng hạn log, ảnh chụp màn hình, kết quả test hoặc liên kết workflow.

## 4b. Tổng hợp kết quả

PASS: 7 (TC-01, 02, 03, 05, 06, 07, 10). NOT RUN: 3 (TC-04, 08, 09). FAIL: 0.

Giới hạn: các ca chạy bằng test tự động dùng LLM mock và kho mẫu, chưa chứng minh chất lượng trên Gemini và Qdrant thật. Recall@K chỉ đo truy xuất, chưa đo độ đúng của câu trả lời.

## 5. Ghi nhận lỗi

Khi phát hiện lỗi, ghi nhận:
- Mã lỗi hoặc Issue liên quan.
- Bước tái hiện lỗi.
- Kết quả mong đợi.
- Kết quả thực tế.
- Mức độ ảnh hưởng.
- Người phụ trách xử lý.
- Trạng thái khắc phục.

## 6. Kết luận

Tại thời điểm 22/12/2026, Backend (API hỏi đáp), Agent và Citation Validator đạt kiểm thử tự động ở chế độ demo, CI trên Pull Request đạt 4/4 job, và truy xuất trên Qdrant thật đạt Recall@10 93,5% (chấm chặt). Hệ thống chưa được kiểm thử trên bản chạy LIVE hay bản deploy công khai, chưa kiểm thử giao diện với backend thật và chưa có ngưỡng từ chối câu ngoài phạm vi, nên chưa đủ cơ sở kết luận sẵn sàng vận hành.