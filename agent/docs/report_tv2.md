# Nội dung Báo cáo & Slide — Phần TV2 (Agent & Citation Validator)

> Tài liệu phục vụ Chương **Agent và Citation Validator** trong báo cáo tổng kết và thuyết trình nhóm (Mục 7.2), đồng thời ghi nhận kết quả kiểm tra PR `#18` (`ci: add initial GitHub Actions workflow`).

---

## Phần A: Nội dung chuyên môn — Agent điều phối (Issue `#4`)

### 1. Mục tiêu và bài toán
Người dùng phổ thông và sinh viên thường đặt câu hỏi tình huống liên quan đồng thời nhiều quy định pháp luật (ví dụ: mua căn hộ đang xây dựng + đặt cọc/trả trước + tài sản bảo đảm liên quan cả **Bộ luật Dân sự 91/2015/QH13 `[DS01]`** và **Nghị định 21/2021/NĐ-CP `[DS04]`**; hoặc quy định giao thông 2026 liên quan cả **Luật Trật tự ATGT 36/2024/QH15 `[GT01]`**, **Nghị định 168/2024/NĐ-CP `[GT06]`** và **Nghị định sửa đổi 238/2026/NĐ-CP `[GT07]`**). Một lượt truy xuất RAG đơn lẻ dễ bỏ sót văn bản phụ trợ hoặc văn bản sửa đổi mới nhất.

### 2. Kiến trúc LangGraph Agent (`agent/graph.py`, `agent/nodes.py`)
Đồ thị trạng thái `StateGraph(AgentState)` gồm 7 node:
1. `analyze_question`: nhận diện lĩnh vực (`dan_su`, `giao_thong`, `giao_duc`, `lao_dong`), trích xuất thực thể điều luật/số hiệu và đánh dấu câu hỏi đa khía cạnh.
2. `decompose_issues`: phân rã câu hỏi thành 1–4 vấn đề pháp lý con (`LegalIssue`) kèm `sub_query` và nhóm mã văn bản mục tiêu (`target_doc_codes`).
3. `retrieve_documents` (`MultiDocumentRetriever`):
   - Truy xuất song song cho câu hỏi tổng thể và từng `sub_query`.
   - Tự động mở rộng văn bản sửa đổi/bổ sung theo danh mục 27 văn bản (`GT06 -> GT07`, `GD05 -> GD06`).
   - Hợp nhất bằng **Reciprocal Rank Fusion (RRF)** kết hợp cân bằng đa dạng nguồn (`doc_code`) để một văn bản không chiếm hết Top-K.
   - Tích hợp linh hoạt qua `QdrantRAGRetriever`, `RagCallableAdapter` (nối với `rag/`), và `InMemoryLegalRetriever` (offline/test).
4. `generate_answer`: tổng hợp câu trả lời chặt chẽ từ nhiều văn bản, bắt buộc gắn trích dẫn `[Nguồn X]` + Điều/Khoản + tên/mã văn bản, hoặc từ chối rõ ràng khi thiếu căn cứ.
5. `validate_citations`: gọi `CitationValidator`.
6. `finalize_response` (nhánh `VALID`) hoặc quay lại `retrieve_documents` (nhánh `re_retrieve` khi còn `max_retries`).
7. `fallback_response`: kích hoạt khi hết lượt thử lại để tránh trả về thông tin chưa được kiểm chứng.

---

## Phần B: Nội dung chuyên môn — Citation Validator & Self-correction (Issue `#5`)

### 1. Cơ chế kiểm tra lai (Hybrid Rule-based + LLM)
`CitationValidator` (`agent/citation_validator.py`) thực hiện kiểm tra theo 4 lớp:
1. **Trích xuất trích dẫn tiếng Việt đa định dạng**: hỗ trợ `[Nguồn X]`, `[DS01]`..`[LD04]`, `Điểm a khoản 2 Điều 6`, `Điều 309, 317`, số hiệu văn bản (`168/2024/NĐ-CP`, `45/2019/QH14`, `13/2026/TT-BGDĐT`, `74/2026/VBHN-TT-BXD`...).
2. **Kiểm tra cấu trúc & tồn tại nguồn**:
   - Phát hiện chỉ số `[Nguồn X]` vượt quá số tài liệu truy xuất (`OUT_OF_RANGE_SOURCE`).
   - Phát hiện Điều luật, mã văn bản hoặc số hiệu văn bản bịa đặt (`FABRICATED_CITATION`).
   - Phát hiện gán nhầm Điều luật của văn bản A sang văn bản B (`WRONG_ARTICLE_OR_LAW`).
3. **Đối chiếu khẳng định theo từng câu (`claim-by-claim`)**:
   - Kiểm tra mọi khẳng định pháp lý đều có nguồn trích dẫn và độ phủ từ khóa/thông số khớp với đoạn trích (`MISATTRIBUTED_QUOTE`, `UNSUPPORTED_CLAIM`).
   - Kiểm tra nhận thức văn bản sửa đổi năm 2026 (`GT07`, `GD06`) để không trích dẫn sót quy định cũ đã bị sửa.
4. **Kiểm tra ngữ nghĩa bằng LLM (`_run_llm_validation`)**: khi dùng LLM thực (Gemini/OpenAI), đối chiếu tính suy diễn (entailment); các lỗi rule-based không thể bị LLM ghi đè thành `VALID`.

### 2. Cơ chế Self-correction & Kiểm tra lại
- Khi trạng thái là `INVALID` hoặc `PARTIALLY_VALID` và `retry_count < max_retries`:
  - Validator tạo `suggested_queries` và `missing_aspects` cụ thể.
  - Agent tăng `retry_count`, giữ các tài liệu đã có, truy xuất bổ sung theo `suggested_queries`, đưa phản hồi lỗi vào prompt sinh câu trả lời mới (`Phản hồi kiểm tra trích dẫn lần trước`), rồi kiểm tra lại toàn bộ trích dẫn qua `validate_citations`.
  - Lịch sử từng vòng kiểm tra được lưu trong `validation_history`, đánh dấu `self_corrected = True` nếu sửa đạt `VALID`.

---

## Phần C: Kết quả kiểm thử & đánh giá thực nghiệm (60 câu hỏi từ `DATA`)

- **Kiểm thử tự động (`pytest`)**: `22/22` test cases đạt (`test_citation_validator.py`, `test_retriever.py`, `test_agent_graph.py`, `test_evaluation.py`), bao gồm test luồng đa văn bản, kịch bản Self-correction phục hồi từ trích dẫn bịa đặt ở vòng 1 sang hợp lệ ở vòng 2, fallback an toàn, từ chối ngoài phạm vi và tương thích hợp đồng `AskResponse` của Backend.
- **Đánh giá 4 phiên bản (`python -m agent.eval.evaluate`, chạy trên 60 câu hỏi trích từ `DATA`, chế độ offline `provider=mock` với tập hạt giống `legal_corpus_seed.json`)**:

| Phiên bản | Recall@K | Answer Accuracy | Citation Accuracy | Citation Completeness | Hallucination Rate | Latency (ms) | Self-correction Rate |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1. LLM | 6.67% | 0.00% | 0.00% | 0.00% | 100.00% | 0.00 | 0.00% |
| 2. LLM + RAG | 98.06% | 95.69% | 100.00% | 92.14% | 0.00% | 0.47 | 0.00% |
| 3. LLM + RAG + Agent | 99.44% | 96.53% | 100.00% | 93.31% | 1.67% | 0.90 | 0.00% |
| 4. LLM + RAG + Agent + Citation Validator | 99.44% | 96.53% | 100.00% | 93.31% | 0.00% | 6.72 | 1.67% |

> **Lưu ý trung thực về phạm vi số liệu**: Số liệu trên được đo tự động trên bộ `legal_corpus_seed.json` (tổng hợp tham chiếu từ `DATA`) với `DeterministicLegalLLM` để kiểm chứng cơ chế định tuyến, truy xuất đa văn bản và kiểm tra trích dẫn trong điều kiện offline. Khi tích hợp API LLM thực (Gemini/OpenAI) và dữ liệu toàn văn 27 văn bản trên Qdrant từ TV1, cần chạy lại `python -m agent.eval.evaluate` để cập nhật bảng số liệu thực nghiệm chính thức cho báo cáo cuối kỳ.

---

## Phần D: Kết quả kiểm tra PR `#18` (`.github/workflows/ci.yml` — Yêu cầu trên note)

Đã đối chiếu nhánh `origin/feature/devops` (commit `7a3b756` và `430683b`, tương ứng PR `#18: ci: add initial GitHub Actions workflow` đang ở trạng thái `review requested`):
1. **Vị trí file**: Đã có `.github/workflows/ci.yml` trên nhánh `feature/devops` (đồng thời có `.env.example`, `.github/workflows/README.md`, `.github/PULL_REQUEST_TEMPLATE.md`, `docs/*`).
2. **Trigger**: Cấu hình `pull_request` và `push` vào `develop` và `main` — đáp ứng yêu cầu tự động chạy khi có PR vào `develop` hoặc `main`.
3. **Kiểm tra file cơ bản**: Chạy `actions/checkout@v4` với quyền tối thiểu `permissions: contents: read`, kiểm tra `test -f README.md`, `test -f .gitignore`, `test -f .env.example`.
4. **Điểm lưu ý khi review/merge**:
   - Cần merge PR `#18` (`feature/devops` -> `develop`) **trước** khi tạo/merge các PR tính năng vào `develop`, hoặc cập nhật `develop` vào các nhánh khác, vì `.env.example` hiện đang nằm trên `feature/devops` (chưa có trên `develop`/`main`).
   - Trên nhánh `feature/agent` không sửa `.github/` để tuân thủ quy tắc phân công nhiệm vụ (`docs/github-workflow.md`), tránh xung đột khi merge PR `#18`.
