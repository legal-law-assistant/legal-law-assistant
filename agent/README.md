# Agent & Citation Validator Module

## 1. Giới thiệu

Module `agent/` do **Đặng Thị Ngọc Ánh (TV2)** phụ trách (Issues `#4` và `#5`), đảm nhiệm:
- **Agent điều phối (LangGraph)**: phân tích câu hỏi pháp luật, phân rã vấn đề pháp lý, lập kế hoạch và điều phối truy xuất đa văn bản (**Multi-document Retrieval**), tổng hợp câu trả lời có dẫn nguồn.
- **Citation Validator & Self-correction**: đối chiếu từng khẳng định pháp lý trong câu trả lời với tài liệu nguồn (kết hợp Rule-based và LLM Semantic Validation), phát hiện trích dẫn sai/bịa đặt/gán nhầm văn bản hoặc thiếu văn bản sửa đổi năm 2026, đồng thời kích hoạt vòng lặp tự điều chỉnh (**Self-correction**) trước khi trả kết quả.

## 2. Luồng xử lý LangGraph

```text
START
  └─> analyze (xác định lĩnh vực Dân sự / Giao thông / Giáo dục / Lao động & thực thể pháp lý)
        └─> decompose (phân rã thành 1..4 LegalIssue & sub-queries mục tiêu)
              └─> retrieve (Multi-document Retrieval + RRF + mở rộng văn bản sửa đổi 2026)
                    └─> generate (tổng hợp câu trả lời kèm [Nguồn X], Điều/Khoản/Điểm)
                          └─> validate (Citation Validator: Rule-based + LLM)
                                ├── VALID ──────────────> finalize ──> END
                                ├── FAIL & còn retry ───> retrieve (self-correction loop)
                                └── FAIL & hết retry ───> fallback ──> END
```

## 3. Cấu trúc thư mục

```text
agent/
├── __init__.py
├── config.py                   # Đọc cấu hình từ .env (Gemini / OpenAI / Mock, Qdrant)
├── schemas.py                  # Pydantic models khớp backend/schemas.py (Citation, AskResponse)
├── state.py                    # LangGraph AgentState
├── text_utils.py               # Chuẩn hóa tiếng Việt & trích xuất trích dẫn pháp luật VN
├── corpus.py                   # Loader cho catalog 27 văn bản & bộ eval từ DATA
├── llm.py                      # Gemini REST, OpenAI-compatible, LangChain adapter & Deterministic mock
├── retriever.py                # MultiDocumentRetriever, QdrantRAGRetriever, RagCallableAdapter, InMemoryLegalRetriever
├── citation_validator.py       # Citation Validator & trình tạo CitationItem có cấu trúc
├── nodes.py                    # Các node LangGraph (analyze, decompose, retrieve, generate, validate, finalize, fallback)
├── graph.py                    # StateGraph + conditional edges cho self-correction
├── runner.py                   # Facade LegalAssistantAgent & hàm answer_question() cho Backend
├── main.py                     # CLI Entry point chạy thử Agent
├── requirements.txt
├── data/
│   ├── legal_catalog.json      # Danh mục 65 văn bản thống nhất theo so_hieu (kèm alias DS01..LD04)
│   ├── legal_corpus_seed.json  # Tập 63 đoạn hạt giống gắn với DATA (offline/test)
│   └── eval_questions.json     # 60 câu hỏi kiểm thử 5 nhóm (Easy, Medium, Multi-document, Hard, Citation-focused)
├── eval/
│   └── evaluate.py             # Script so sánh 4 phiên bản (LLM, LLM+RAG, LLM+RAG+Agent, Full System)
├── tests/
│   ├── conftest.py
│   ├── test_citation_validator.py
│   ├── test_retriever.py
│   ├── test_agent_graph.py
│   └── test_evaluation.py
└── docs/
    └── report_tv2.md           # Nội dung báo cáo/slide phần Agent & Citation Validator + kiểm tra PR #18
```

## 4. Tích hợp với RAG và Backend

### 4.1. Tích hợp RAG (`rag/` & Qdrant `phap_luat`)
- `LegalAssistantAgent(retriever=...)` chấp nhận trực tiếp:
  1. `QdrantRAGRetriever` (mặc định collection **`phap_luat`**, model **`BAAI/bge-m3`**, hỗ trợ cả `qdrant_url` lẫn `qdrant_path="data/qdrant"` và đọc đủ `so_hieu`, `dieu`, `khoan`, `diem`, `phan`, `ten_phan`, `trich_dan`, `noi_dung`, `ngay_ban_hanh`).
  2. `RagCallableAdapter` (bọc trực tiếp hàm `rag.truy_xuat.tim_kiem(cau_hoi, k=..., linh_vuc=...)`, LangChain `VectorStore`, hoặc `BaseRetriever`).
  3. `InMemoryLegalRetriever` (mặc định khi chạy offline hoặc chạy unit test trên 63 đoạn hạt giống).

### 4.2. Tương thích Backend (`backend/schemas.py`)
Hàm `agent.main.answer_question(request)` và `LegalAssistantAgent.ask_backend(...)` trả về đúng cấu trúc `AskResponse`:
- `answer`: `str`
- `citations`: `list[dict]` gồm đầy đủ `document_name`, `document_number`, `article`, `clause`, `point`, `url`, `excerpt`, `validation_status`
- `citation_status`: `"VALID"` | `"PARTIALLY_VALID"` | `"INVALID"` | `"NOT_VALIDATED"`
- `request_id`: `str` (UUID)

## 5. Cài đặt và chạy thử

Cài dependencies từ thư mục gốc repository:

```bash
python -m pip install -r agent/requirements.txt
```

Chạy demo CLI (mặc định chạy offline với `DeterministicLegalLLM` nếu chưa đặt API key; đặt `LLM_API_KEY` hoặc `GOOGLE_API_KEY` / `OPENAI_API_KEY` trong `.env` để dùng LLM thực):

```bash
python -m agent.main --question "Một người mua căn hộ đang xây dựng muốn chuyển một khoản tiền trước nhưng không ghi rõ đặt cọc hay trả trước, đồng thời muốn dùng căn hộ này làm tài sản bảo đảm. Pháp luật quy định ra sao?"
```

Xuất định dạng JSON tương thích Backend:

```bash
python -m agent.main --json --question "Người lao động hợp đồng không xác định thời hạn nghỉ việc phải báo trước bao lâu?"
```

Chạy toàn bộ bộ kiểm thử `pytest`:

```bash
python -m pytest agent/tests -v
```

Chạy đánh giá 4 phiên bản trên 60 câu hỏi kiểm thử từ `DATA`:

```bash
python -m agent.eval.evaluate
```

## 6. Người phụ trách & Trạng thái

- **Phụ trách**: Đặng Thị Ngọc Ánh (TV2) — nhánh `feature/agent`
- **Trạng thái**: Đã hoàn thiện kiến trúc LangGraph Agent, Multi-document Retrieval, Citation Validator, Self-correction loop, adapter RAG/Backend, bộ test và đánh giá 4 phiên bản (đang chạy kiểm chứng trên seed corpus trích từ `DATA`; sẽ kết nối trực tiếp collection Qdrant đầy đủ sau khi hợp nhất module `rag/`).
