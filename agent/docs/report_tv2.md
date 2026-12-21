# CHƯƠNG AGENT ĐIỀU PHỐI VÀ CITATION VALIDATOR

> **Dự án:** Trợ lý tra cứu pháp luật sử dụng RAG, Agent và cơ chế tự kiểm tra trích dẫn (`legal-law-assistant`)  
> **Thành viên phụ trách (TV2):** Đặng Thị Ngọc Ánh — Nhánh `feature/agent` (Issues `#4`, `#5`, PR `#19`)  
> **Phạm vi tài liệu:** Nội dung chi tiết phục vụ Chương **Agent và Citation Validator** trong báo cáo tổng kết, phần cập nhật `docs/testing-report.md` (`TC-05`, `TC-06`, `TC-07`).

---

## 1. Tổng quan bài toán và mục tiêu phần TV2

Trong tra cứu pháp luật thực tế, câu hỏi của người dùng phổ thông và sinh viên thường không gói gọn trong một điều luật đơn lẻ mà gắn với **tình huống đa văn bản** hoặc **văn bản sửa đổi, bổ sung qua nhiều năm**. Từ bộ dữ liệu đầu vào gồm **400 câu hỏi/tình huống** và **27 văn bản pháp luật nguồn** thuộc 4 lĩnh vực (*Dân sự `DS01–DS08`*, *Giao thông `GT01–GT07`*, *Giáo dục `GD01–GD08`*, *Lao động `LD01–LD04`*), hai thách thức trọng tâm cần giải quyết ở tầng điều phối thông minh là:

1. **Điều phối truy xuất và tổng hợp đa văn bản (Issue `#4`):** Một truy vấn RAG đơn lẻ dễ bỏ sót văn bản hướng dẫn hoặc văn bản sửa đổi mới nhất (ví dụ: mua căn hộ đang xây dựng kèm đặt cọc/trả trước và bảo đảm nghĩa vụ liên quan đồng thời **Bộ luật Dân sự 91/2015/QH13 `[DS01]`** và **Nghị định 21/2021/NĐ-CP `[DS04]`**; hoặc hành vi che lấp biển số, rơi vãi vật liệu xây dựng liên quan **Nghị định 168/2024/NĐ-CP `[GT06]`** và **Nghị định sửa đổi 238/2026/NĐ-CP `[GT07]`**).
2. **Kiểm chứng trích dẫn và tự điều chỉnh (Issue `#5`):** LLM có nguy cơ suy diễn ngoài tài liệu, gán nhầm điều luật giữa các văn bản hoặc trích dẫn điều khoản không có trong nguồn. Hệ thống cần có **Citation Validator** đối chiếu câu trả lời với nguồn trước khi trả cho người dùng và kích hoạt cơ chế **Self-correction** nếu trích dẫn chưa đạt.

---

## 2. Thiết kế Agent điều phối đa văn bản (Issue `#4`)

### 2.1. Kiến trúc luồng xử lý LangGraph

Agent được cài đặt bằng **Python + LangGraph** (`StateGraph(AgentState)`) tại [agent/graph.py](file:///Users/ngocanh/.gemini/antigravity/scratch/legal-law-assistant/agent/graph.py) và [agent/nodes.py](file:///Users/ngocanh/.gemini/antigravity/scratch/legal-law-assistant/agent/nodes.py), tuân theo đúng luồng hỏi–đáp trực tuyến trong kiến trúc hệ thống:

```mermaid
flowchart TD
    S(["START: Câu hỏi người dùng"]) --> A["1. analyze_question<br/>Nhận diện miền & thực thể pháp lý"]
    A --> B["2. decompose_issues<br/>Phân rã 1..4 LegalIssue & sub-queries"]
    B --> C["3. retrieve_documents<br/>Multi-doc Retrieval + RRF + mở rộng sửa đổi 2026"]
    C --> D["4. generate_answer<br/>Tổng hợp nhiều văn bản + gắn [Nguồn X]"]
    D --> E["5. validate_citations<br/>Citation Validator (Rule-based + LLM)"]
    E -->|is_valid = True| F["6. finalize_response<br/>Tổng hợp giải thích & trích dẫn đạt chuẩn"]
    E -->|"is_valid = False & retry < max_retries"| C
    E -->|"is_valid = False & hết retry"| G["7. fallback_response<br/>Trả cảnh báo an toàn / từ chối có kiểm chứng"]
    F --> END(["END: AgentResponse / AskResponse"])
    G --> END
```

### 2.2. Trạng thái xử lý (`AgentState`) và chức năng từng node

| Bước | Thành phần / Hàm | Nhiệm vụ chi tiết |
|---|---|---|
| 1 | `analyze_question` | Phát hiện lĩnh vực (`dan_su`, `giao_thong`, `giao_duc`, `lao_dong`, hoặc `tong_hop`), trích xuất Điều luật, mã văn bản (`[DS01]`..`[LD04]`), số hiệu văn bản và đánh dấu tình huống đa khía cạnh (`is_multi_aspect`). |
| 2 | `decompose_issues` | Phân rã câu hỏi thành danh sách `LegalIssue` (tối đa 4 vấn đề con), mỗi vấn đề có `sub_query`, `target_doc_codes` và `target_articles` riêng (kết hợp quy tắc miền với phân rã JSON của LLM khi bật LLM thực). |
| 3 | `retrieve_documents` | Điều phối `MultiDocumentRetriever` truy xuất câu hỏi tổng thể, từng `sub_query`, và truy vấn bổ sung từ phản hồi của Validator (khi `needs_re_retrieval = True`). |
| 4 | `generate_answer` | Định dạng ngữ cảnh `[Nguồn 1]`, `[Nguồn 2]`... kèm tên văn bản, mã văn bản, Điều/Khoản/Điểm; ép mô hình chỉ bám sát nguồn, gắn trích dẫn cho mọi khẳng định, hoặc từ chối khi không đủ căn cứ. |
| 5 | `validate_citations` | Gọi `CitationValidator.validate(...)`, tạo danh sách `CitationItem`, lưu lịch sử vào `validation_history`, quyết định dừng (`finalize`), thử lại (`re_retrieve`), hay chuyển `fallback`. |
| 6 | `finalize_response` | Sinh lời giải thích tổng hợp số vấn đề pháp lý, số đoạn chứng cứ, các văn bản đã đối chiếu và ghi chú nếu hệ thống đã thực hiện self-correction. |
| 7 | `fallback_response` | Khi hết `max_retries` mà trích dẫn vẫn lỗi: chỉ giữ lại trích dẫn `VALID` ở trạng thái `PARTIALLY_VALID` (kèm cảnh báo) hoặc trả thông báo từ chối an toàn (`INVALID`) để tránh lọt ảo giác. |

### 2.3. Chiến lược truy xuất đa văn bản (`MultiDocumentRetriever`)

Được cài đặt tại [agent/retriever.py](file:///Users/ngocanh/.gemini/antigravity/scratch/legal-law-assistant/agent/retriever.py) với 4 cơ chế chính:
1. **Truy xuất đa truy vấn theo từng vấn đề con:** Truy vấn câu hỏi gốc (`top_k`) song song với từng `sub_query` (`per_issue_k = 3`), áp bộ lọc `doc_codes` mục tiêu (có cơ chế fallback bỏ bộ lọc nếu không có kết quả).
2. **Mở rộng văn bản sửa đổi/bổ sung năm 2026:** Dựa trên danh mục 27 văn bản (`legal_catalog.json`), khi truy xuất chạm văn bản gốc có bản sửa đổi (`GT06` → `GT07` Nghị định 238/2026/NĐ-CP; `GD05` → `GD06` Thông tư 13/2026/TT-BGDĐT), bộ điều phối tự động truy xuất bổ sung văn bản cập nhật.
3. **Hợp nhất Reciprocal Rank Fusion (RRF):** Tính điểm tổng hợp $RRF(d) = \sum \frac{w_i}{20 + \text{rank}_i(d)}$ và giữ lại các tài liệu hợp lệ từ vòng trước khi thực hiện self-correction.
4. **Cân bằng đa dạng nguồn (`doc_code` diversity):** Ưu tiên tối đa 2 đoạn trên mỗi mã văn bản ở vòng chọn đầu tiên để đảm bảo nhiều văn bản liên quan cùng xuất hiện trong Top-K thay vì bị một văn bản chi phối toàn bộ ngữ cảnh.

### 2.4. Tích hợp với hệ thống RAG và Backend FastAPI

- **Cầu nối với module `rag/` (TV1):** Chuẩn hóa giao diện `BaseRetriever.retrieve(query, top_k, filters) -> list[LegalDocumentChunk]`, hỗ trợ sẵn:
  - `QdrantRAGRetriever`: mặc định collection **`phap_luat`** (model **`BAAI/bge-m3`**, 1.024 chiều), hỗ trợ cả `qdrant_url` (Qdrant server) lẫn `qdrant_path` (`data/qdrant` nhúng), đọc đầy đủ các trường `so_hieu`, `dieu`, `khoan`, `diem`, `phan`, `ten_phan`, `trich_dan`, `noi_dung`, `ngay_ban_hanh` và bộ lọc `linh_vuc` / `so_hieu`.
  - `RagCallableAdapter`: bọc trực tiếp hàm `rag.truy_xuat.tim_kiem(cau_hoi, k=..., linh_vuc=...)`, `dict`, `LangChain Document` hay `VectorStore` từ module `rag/`.
  - `InMemoryLegalRetriever`: bộ tìm kiếm BM25 + khớp chính xác Điều/Mã/Số hiệu trên 63 đoạn hạt giống phục vụ chạy offline và kiểm thử tự động.
- **Tương thích hợp đồng Backend (TV3 — `backend/schemas.py`):** Lớp `LegalAssistantAgent` và hàm `agent.runner.answer_question(request)` trả về đúng cấu trúc `AskResponse` gồm `answer`, `citations` (mỗi phần tử đủ 8 trường `document_name`, `document_number`, `article`, `clause`, `point`, `url`, `excerpt`, `validation_status`), `citation_status` (`VALID`, `PARTIALLY_VALID`, `INVALID`, `NOT_VALIDATED`) và `request_id`.
- **Cấu hình LLM linh hoạt (`agent/llm.py`, `agent/config.py`):** Tự động nhận diện `GOOGLE_API_KEY` (`GeminiRESTClient`), `OPENAI_API_KEY` / `OPENAI_BASE_URL` (`OpenAICompatibleClient`), `LLM_API_KEY` (theo `.env.example`), hoặc `DeterministicLegalLLM` khi chạy không có API key.

---

## 3. Cơ chế Citation Validator và Self-correction (Issue `#5`)

### 3.1. Trích xuất trích dẫn tiếng Việt đa định dạng

Module `agent/text_utils.py` chuẩn hóa tiếng Việt (xử lý `đ/Đ`, bỏ dấu phục vụ đối chiếu bền vững) và nhận diện đầy đủ các dạng trích dẫn trong bộ `DATA`:
- Chỉ số nguồn ngữ cảnh: `[Nguồn 1]`, `[Nguồn 2]`...
- Mã văn bản Phụ lục: `[DS01]`–`[DS08]`, `[GT01]`–`[GT07]`, `[GD01]`–`[GD08]`, `[LD01]`–`[LD04]`.
- Cấu trúc điều khoản phân cấp & liệt kê: `Điểm a khoản 2 Điều 6`, `Khoản 1 Điều 4`, `Điều 309, 317`.
- Số hiệu văn bản quy phạm pháp luật: `91/2015/QH13`, `168/2024/NĐ-CP`, `238/2026/NĐ-CP`, `13/2026/TT-BGDĐT`, `74/2026/VBHN-TT-BXD`, `02/2022/NQ-HĐTP`...

### 3.2. Kiểm tra lai 4 lớp (Rule-based + LLM Semantic Validation)

`CitationValidator` (`agent/citation_validator.py`) thực hiện đối chiếu câu trả lời với các đoạn tài liệu đã truy xuất qua 4 lớp độc lập:

| Lớp kiểm tra | Cơ chế & điều kiện phát hiện | Mã lỗi (`IssueType`) |
|---|---|---|
| **Lớp 1: Tính hợp lệ toàn cục của nguồn** | Kiểm tra danh sách tài liệu rỗng; phát hiện `[Nguồn X]` vượt quá số lượng tài liệu truy xuất; phát hiện Điều luật, mã `[CODE]` hoặc số hiệu văn bản không xuất hiện trong tập nguồn đã truy xuất. | `NO_EVIDENCE`, `OUT_OF_RANGE_SOURCE`, `FABRICATED_CITATION` |
| **Lớp 2: Đối chiếu từng khẳng định (`claim-by-claim`)** | Tách câu trả lời thành từng khẳng định pháp lý; kiểm tra câu có kèm trích dẫn hay không; kiểm tra đồng thời `so_hieu`, `dieu` và **`phan`** (`0` vs `>0` cho Quy chế/điều khoản đính kèm) để tránh gán chéo văn bản hoặc nhầm Điều trùng số khác phần. | `UNSUPPORTED_CLAIM`, `WRONG_ARTICLE_OR_LAW` |
| **Lớp 3: Đối chiếu nội dung, thông số & cập nhật 2026** | Kiểm tra độ chồng lấp từ khóa pháp lý giữa khẳng định và đoạn trích; phát hiện sai lệch thông số định lượng (ví dụ tỷ lệ `%`, số ngày, số năm); phát hiện câu trả lời dẫn quy định cũ (`GT06`, `GD05`) ở chủ đề đã có văn bản sửa đổi năm 2026 (`GT07`, `GD06`) mà bỏ sót văn bản mới. | `MISATTRIBUTED_QUOTE`, `MISSING_AMENDMENT` |
| **Lớp 4: Kiểm tra ngữ nghĩa bằng LLM** | Khi sử dụng LLM thực, gửi cặp *(câu trả lời, tài liệu nguồn)* yêu cầu kiểm tra suy diễn (semantic entailment) để phát hiện trường hợp trích đúng nhãn nhưng suy diễn sai ý điều luật. **Nguyên tắc an toàn:** LLM không được phép ghi đè lỗi rule-based thành `VALID`. | `UNSUPPORTED_CLAIM` |

Ngoài ra, nếu nguồn không đủ thông tin và hệ thống trả lời trung thực (`"Không đủ thông tin trong tài liệu..."`, không bịa trích dẫn), `CitationValidator` xác nhận hợp lệ để khuyến khích từ chối an toàn thay vì bịa đặt.

### 3.3. Cơ chế Self-correction và kiểm tra lại (Re-validation)

Khi `CitationValidator` trả về `INVALID` hoặc `PARTIALLY_VALID` và `retry_count < max_retries`:
1. Validator sinh ra `missing_aspects` và `suggested_queries` (nhắm đúng Điều luật bị thiếu, từ khóa khẳng định chưa có nguồn, hoặc văn bản sửa đổi năm 2026 còn thiếu).
2. Graph chuyển cạnh điều kiện `should_continue` về nhánh `re_retrieve` → `retrieve_documents` giữ lại nguồn đúng cũ và truy xuất bổ sung theo `suggested_queries`.
3. `generate_answer` nhận khối **`Phản hồi kiểm tra trích dẫn lần trước (BẮT BUỘC KHẮC PHỤC)`** liệt kê `invalid_citations` và `unsupported_claims` để sinh lại câu trả lời chuẩn xác hơn.
4. `validate_citations` chạy **kiểm tra lại toàn bộ** trên bản chỉnh sửa; nếu đạt `VALID`, gắn `self_corrected = True` và lưu đầy đủ từng vòng vào `validation_history`.

---

## 4. Tổ chức mã nguồn module `agent/` (26 tệp)

```text
agent/
├── __init__.py                         # Exports chính của module agent
├── config.py                           # AgentConfig đọc từ .env / biến môi trường
├── schemas.py                          # Pydantic models tương thích backend/schemas.py
├── state.py                            # LangGraph AgentState
├── text_utils.py                       # Chuẩn hóa tiếng Việt & trích xuất trích dẫn đa dạng
├── corpus.py                           # Loader cho catalog 65 văn bản (theo so_hieu + alias DS01..LD04) & DATA
├── llm.py                              # Gemini REST, OpenAI-compatible, LangChain & Mock LLM
├── retriever.py                        # MultiDocumentRetriever, QdrantRAGRetriever (phap_luat), RagCallableAdapter, InMemory
├── citation_validator.py               # CitationValidator (so_hieu, dieu, phan; Rule-based + LLM)
├── nodes.py                            # 7 node xử lý trong LangGraph
├── graph.py                            # StateGraph & conditional edges cho self-correction
├── runner.py                           # Facade LegalAssistantAgent & answer_question() cho Backend
├── main.py                             # CLI demo (--question, --json)
├── requirements.txt                    # Dependencies của module Agent
├── README.md                           # Hướng dẫn cài đặt, chạy thử và tích hợp
├── data/
│   ├── legal_catalog.json              # Danh mục 65 văn bản thống nhất theo so_hieu (kèm alias DS01..LD04)
│   ├── legal_corpus_seed.json          # Tập 63 đoạn hạt giống gắn với DATA (chỉ dùng offline/test)
│   └── eval_questions.json             # 60 câu hỏi kiểm thử 5 nhóm (Easy..Citation-focused)
├── eval/
│   ├── __init__.py
│   └── evaluate.py                     # Đánh giá 4 phiên bản (--qdrant hoặc seed mock) với 7 chỉ số
├── tests/
│   ├── conftest.py
│   ├── test_citation_validator.py      # 11 unit tests cho Citation Validator (gồm kiểm tra trường phan)
│   ├── test_retriever.py               # 6 unit tests cho Multi-doc Retrieval, tim_kiem & QdrantRAGRetriever
│   ├── test_agent_graph.py             # 6 integration/e2e tests (đa văn bản, self-correction, fallback, Backend)
│   └── test_evaluation.py              # 2 tests kiểm tra catalog 65 văn bản, 60 câu & benchmark
└── docs/
    └── report_tv2.md                   # Báo cáo chi tiết phần TV2
```

---

## 5. Kết quả kiểm thử và đánh giá thực nghiệm

### 5.1. Kiểm thử tự động (`pytest`)

Chạy `.venv/bin/python -m pytest agent/tests -v` trên Python 3.15.1:
- **Kết quả:** **25/25 test cases đạt (`25 passed in 0.58s`)**, `pip check` không có xung đột thư viện.
- **Đối chiếu các ca kiểm thử trong `docs/testing-report.md`:**

| Mã TC | Thành phần | Nội dung kiểm thử | Kết quả | Bằng chứng thực tế |
|---|---|---|---|---|
| `TC-05` | Agent | Điều phối đa bước (`analyze → decompose → retrieve → generate → validate`) và tổng hợp đa văn bản (`DS01+DS04`, `LD01+LD02`, `GT01+GT07`, kết nối Qdrant `phap_luat`) | **PASS** | `test_agent_graph.py` (6/6 passed), `test_retriever.py` (6/6 passed), CLI & truy vấn trực tiếp trên Qdrant `phap_luat` trả về `VALID`. |
| `TC-06` | Citation Validator | Trích xuất đa định dạng (`[Nguồn X]`, `[DS01]`, `Điểm/Khoản/Điều`, `so_hieu`), đối chiếu `(so_hieu, dieu, phan)` và xác nhận câu trả lời khớp nguồn | **PASS** | `test_citation_validator.py` (`test_extract_citations...`, `test_validate_passes...`, `test_validate_distinguishes_phan_zero_vs_attached_phan_one`). |
| `TC-07` | Citation Validator | Phát hiện `[Nguồn X]` vượt phạm vi, Điều/luật bịa đặt, gán nhầm văn bản/phần, sai thông số, thiếu sửa đổi 2026; kích hoạt Self-correction phục hồi từ vòng 1 sang `VALID` ở vòng 2 và fallback an toàn khi hết retry | **PASS** | `test_validate_detects_*` & `test_agent_self_correction_loop_recovers_from_bad_citations` (`retry_count=1`, `self_corrected=True`), `test_agent_triggers_safe_fallback_when_retries_exhausted`. |

### 5.2. Đánh giá so sánh 4 phiên bản trên 60 câu hỏi từ `DATA`

#### A. Kết quả chạy kiểm chứng logic offline (`provider=mock` trên 63 đoạn hạt giống `legal_corpus_seed.json`)

> **Lưu ý phạm vi:** Bảng 1 và Bảng 2 dưới đây được đo bằng `DeterministicLegalLLM` (`provider=mock`) trên **63 đoạn hạt giống** trong `agent/data/legal_corpus_seed.json` (không phải dữ liệu Qdrant toàn văn 6.632 chunk), nhằm kiểm chứng logic phân rã vấn đề, điều phối đa văn bản và vòng lặp kiểm tra trích dẫn.

#### Bảng 1. Kết quả tổng hợp trên 60 câu hỏi (chế độ `mock` + 63 đoạn hạt giống)

| Phiên bản | Recall@K | Answer Accuracy | Citation Accuracy | Citation Completeness | Hallucination Rate | Latency (ms) | Self-correction Rate |
|---|---:|---:|---:|---:|---:|---:|---:|
| **1. LLM** | 6.67% | 0.00% | 0.00% | 0.00% | 100.00% | 0.00 | 0.00% |
| **2. LLM + RAG** | 98.06% | 95.69% | 100.00% | 92.14% | 0.00% | 0.46 | 0.00% |
| **3. LLM + RAG + Agent** | 99.44% | 96.53% | 100.00% | 93.31% | 1.67% | 0.89 | 0.00% |
| **4. LLM + RAG + Agent + Citation Validator** | **99.44%** | **96.53%** | **100.00%** | **93.31%** | **0.00%** | 6.75 | **1.67%** |

#### Bảng 2. Phân tích nhóm trọng tâm (chế độ `mock` + 63 đoạn hạt giống)

| Nhóm câu hỏi | Phiên bản | Recall@K | Answer Accuracy | Citation Completeness | Hallucination Rate |
|---|---|---:|---:|---:|---:|
| **Multi-document** (14 câu) | `LLM` | 0.00% | 0.00% | 0.00% | 100.00% |
| | `LLM + RAG` | 91.67% | 88.69% | 73.45% | 0.00% |
| | `LLM + RAG + Agent` | **97.62%** | **92.26%** | **78.45%** | 0.00% |
| | `LLM + RAG + Agent + Validator` | **97.62%** | **92.26%** | **78.45%** | **0.00%** |
| **Citation-focused** (8 câu) | `LLM` | 0.00% | 0.00% | 0.00% | 100.00% |
| | `LLM + RAG` | 100.00% | 100.00% | 100.00% | 0.00% |
| | `LLM + RAG + Agent` | 100.00% | 100.00% | 100.00% | 12.50% |
| | `LLM + RAG + Agent + Validator` | **100.00%** | **100.00%** | **100.00%** | **0.00%** |

#### B. Kết quả đo thực tế trên Qdrant thật (`phap_luat`, 6.632 chunk, `BAAI/bge-m3`)

Chạy `.venv/bin/python -m agent.eval.evaluate --qdrant` kết nối trực tiếp tới **Qdrant thật** (`data/qdrant`, collection `phap_luat`, 65 văn bản, 6.632 point, model nhúng `BAAI/bge-m3` qua `rag.truy_xuat.tim_kiem`, bộ sinh `provider=mock`):

#### Bảng 3. Kết quả thực nghiệm trên Qdrant thật (`phap_luat`, 60 câu hỏi `DATA`)

| Phiên bản | Recall@K | Answer Accuracy | Citation Accuracy | Citation Completeness | Hallucination Rate | Latency (ms) | Self-correction Rate |
|---|---:|---:|---:|---:|---:|---:|---:|
| **1. LLM** | 6.67% | 0.00% | 0.00% | 0.00% | 100.00% | 0.00 | 0.00% |
| **2. LLM + RAG (Qdrant `phap_luat`)** | 71.03% | 73.89% | 99.81% | 75.53% | 3.33% | 109.57 | 0.00% |
| **3. LLM + RAG + Agent (Qdrant `phap_luat`)** | **76.41%** | **81.81%** | 99.56% | **80.86%** | 3.33% | 172.20 | 0.00% |
| **4. LLM + RAG + Agent + Citation Validator** | **76.41%** | 79.58% | 98.33% | 79.19% | 3.33% | 408.27 | 0.00% |

#### Nhận xét thực nghiệm:
1. **Trên dữ liệu Qdrant thật (`phap_luat`, 6.632 chunk):** Agent điều phối đa văn bản giúp **Recall@K tăng từ 71.03% lên 76.41% (+5.38%)**, **Answer Accuracy tăng từ 73.89% lên 81.81% (+7.92%)** và **Citation Completeness tăng từ 75.53% lên 80.86% (+5.33%)** so với `LLM + RAG` truy vấn đơn lẻ.
2. **Độ trễ trên Qdrant thật:** Trung bình ~172 ms cho `LLM + RAG + Agent` và ~408 ms khi bật đầy đủ `Citation Validator` (gồm thời gian nhúng câu hỏi bằng `BAAI/bge-m3` trên CPU và truy xuất nhiều truy vấn con).
3. **Kế hoạch hoàn thiện thêm:** Khi gắn API key LLM thực (Gemini/OpenAI), chạy lại `.venv/bin/python -m agent.eval.evaluate --qdrant` để đo thêm hiệu năng tổng hợp ngôn ngữ tự nhiên của LLM thật trên tập chunk `phap_luat`.

---

