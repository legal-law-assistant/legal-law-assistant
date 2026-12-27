# Báo cáo kiểm thử hệ thống

## 1. Thông tin chung

- Tên dự án: Legal Law Assistant
- Mục đích kiểm thử: Đánh giá hoạt động của các thành phần và khả năng tích hợp giữa chúng.
- Người thực hiện: Nguyễn Thị Nhi (tổng hợp, chạy lại bộ test tự động); số liệu TC-03 do Nguyễn Thanh Hiền đo (PR #25), không chạy lại.
- Ngày kiểm thử: 22/12/2026; chạy lại test tự động và kiểm tra bản deploy ngày 26/12/2026.
- Phiên bản/commit được kiểm thử: nhánh `main`, commit `22a3844` (đã gồm đến PR #48); 56/56 test tự động đạt (12 backend, 44 agent). Riêng TC-03 và TC-10 là số liệu của các phiên bản trước.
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
| TC-01 | Backend | API tiếp nhận yêu cầu hợp lệ | PASS | `backend/tests/test_main.py::test_ask_returns_expected_response_structure`; tổng 56/56 test đạt (12 backend, 44 agent). |
| TC-02 | Backend | Xử lý đầu vào rỗng hoặc không hợp lệ | PASS | 4 test đạt: câu hỏi rỗng, thiếu trường `question`, quá 2000 ký tự, chỉ có khoảng trắng (`test_main.py::test_ask_rejects_*`). |
| TC-03 | RAG | Truy xuất tài liệu liên quan đến câu hỏi | PASS | Số liệu PR #25 (`rag/KET_QUA_DANH_GIA_loc_linh_vuc.md`), Qdrant thật 6.632 chunk, 62 câu, có lọc lĩnh vực. Chấm chặt (số dùng để báo cáo): Recall@1 75,8%; Recall@3 85,5%; Recall@5 88,7%; Recall@10 93,5%; MRR 0,809. Chấm theo Điều: Recall@5 90,3%; Recall@10 96,8%. Hai câu trượt top-10 (chấm theo Điều): Q22 (lao_dong), Q29 (giao_thong). Chưa chạy lại số liệu này. |
| TC-04 | RAG | Xử lý trường hợp không tìm thấy tài liệu | PASS | Kiểm lại trên bản deploy sau PR #48: hỏi "Cách nấu phở bò ngon?", hệ thống từ chối, 0 nguồn. Có ảnh chụp. |
| TC-05 | Agent | Điều phối các bước xử lý theo thiết kế | PASS | 8 test `agent/tests/test_agent_graph.py` đạt, gồm: đa văn bản dân sự, lao động và bảo hiểm xã hội, vòng Self-correction, fallback an toàn, từ chối câu ngoài phạm vi, tương thích response backend. Chạy với LLM mock và kho mẫu. |
| TC-06 | Citation Validator | Kiểm tra trích dẫn có nguồn đối chiếu | PASS | `agent/tests/test_citation_validator.py`: trích xuất trích dẫn, PASS khi claim khớp nguồn, phân biệt `phan` 0 và 1, xử lý văn bản rỗng. |
| TC-07 | Citation Validator | Phát hiện trích dẫn không xác minh được | PASS | Phát hiện: chỉ số nguồn ngoài phạm vi, điều/luật bịa, gán sai văn bản, sai số liệu, nhận định không có trích dẫn, thiếu văn bản sửa đổi 2026, và LLM bắt được sai lệch tinh vi (`test_citation_validator.py`). LLM verifier chỉ thử với mock. |
| TC-08 | Frontend | Gửi câu hỏi và hiển thị kết quả | PASS | 26/12, trang `/chat` trên bản deploy: gửi câu hỏi và hiển thị câu trả lời, 4 nguồn, nhãn kiểm chứng. Có ảnh chụp. PASS chỉ đánh giá hiển thị, không đánh giá độ đúng. |
| TC-09 | Tích hợp | Frontend kết nối Backend | PASS | 26/12, giao diện deploy nhận được câu trả lời từ backend deploy. Cảnh báo "Không kết nối được Backend" trên trang là báo nhầm (BUG-06). |
| TC-10 | CI | Workflow chạy thành công trên Pull Request | PASS | PR #28 (`ci/extend-checks`): 4/4 job thành công (Repository structure check, Backend Pytest & Docker Build, Frontend TypeScript & Build, Secret Protection gitleaks). Có ảnh chụp tab Checks. |
| TC-11 | Deploy | API trạng thái trên Vercel báo kết nối dữ liệu và LLM | PASS | 26/12, `GET /api/v1/integration-status`: Supabase kết nối, 65 văn bản, 6.632 đoạn; `llm_configured=true`; chế độ truy xuất `supabase_fts`. |
| TC-12 | Deploy | `POST /api/v1/ask` chạy qua LangGraph Agent | PASS | Kiểm lại sau PR #45 và #48: câu hỏi thời hạn báo trước được sinh câu trả lời theo Điều 35 (45, 30, 03 ngày làm việc), 3 nguồn, nhãn PASS. Có ảnh chụp. |
| TC-13 | Deploy | Trả lời câu hỏi mức phạt trong phạm vi giao thông | FAIL | Hỏi "Uống rượu bia khi lái xe bị phạt bao nhiêu?", hệ thống từ chối là ngoài phạm vi (BUG-05). |

## 4. Quy ước kết quả

- PASS: Đã thực hiện và đáp ứng tiêu chí kiểm thử.
- FAIL: Đã thực hiện nhưng không đáp ứng tiêu chí.
- BLOCKED: Chưa thể kiểm thử do thiếu thành phần, cấu hình hoặc điều kiện cần thiết.
- NOT RUN: Chưa thực hiện kiểm thử.

Mỗi kết quả PASS hoặc FAIL cần có bằng chứng phù hợp, chẳng hạn log, ảnh chụp màn hình, kết quả test hoặc liên kết workflow.

## 4b. Tổng hợp kết quả

PASS: 12 (TC-01 đến TC-12). NOT RUN: 0. FAIL: 1 (TC-13).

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

| Mã | Bước tái hiện | Mong đợi | Thực tế | Ảnh hưởng | Phụ trách | Trạng thái |
|---|---|---|---|---|---|---|
| BUG-01 | Gọi `POST /api/v1/ask` trên Vercel với câu hỏi về thời hạn báo trước khi chấm dứt hợp đồng lao động | Agent sinh câu trả lời và kiểm tra trích dẫn | Trả về phương án dự phòng | Cao | Hân, Ánh | Đã sửa, kiểm lại đạt (TC-12) |
| BUG-02 | Như BUG-01 | Nhãn trích dẫn phản ánh câu trả lời có được nguồn hỗ trợ | Phương án dự phòng so đoạn luật với câu hỏi | Cao | Hân | Đã sửa trong PR #48, chưa kiểm lại riêng |
| BUG-03 | Chạy `agent/eval/evaluate.py` | Mỗi cấu hình chạy một lần cho mỗi câu | `full_system` chạy agent hai lần, làm sai latency | Trung bình | Nhi | Đã sửa |
| BUG-04 | Hỏi "Cách nấu phở bò ngon?" trên `/chat` | Từ chối, không dẫn nguồn | Trả các điều luật không liên quan | Cao | Hân, Ánh | Đã sửa, kiểm lại đạt (TC-04) |
| BUG-05 | Hỏi "Uống rượu bia khi lái xe bị phạt bao nhiêu?" | Nêu mức phạt kèm điều khoản | Bản đầu: không nêu mức phạt nhưng gắn PASS. Bản hiện tại: từ chối là ngoài phạm vi | Cao | Hân | Chưa sửa trên `main` |
| BUG-06 | Mở trang `/chat` | Không có cảnh báo khi backend hoạt động | Luôn báo không kết nối được backend | Thấp | Hân | Có bản vá, chưa merge |

## 6. Kết luận

Tại thời điểm kiểm lại sau PR #48, test tự động đạt 56/56; trên bản deploy, Agent trả lời được câu hỏi lao động và từ chối câu ngoài phạm vi. Câu hỏi mức phạt nồng độ cồn vẫn bị từ chối sai (TC-13), nên chưa đủ cơ sở kết luận hệ thống trả lời đúng cho mọi lĩnh vực đã công bố. Mới thử ba câu trên bản deploy.
