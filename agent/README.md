Agent & Citation Validator Module
Module agent/ thuộc dự án Legal Law Assistant, do Đặng Thị Ngọc Ánh (TV2) phụ trách (Issues #4, #5; nhánh feature/agent). Tài liệu mô tả phiên bản Agent đã tích hợp qua PR #45 và hệ thống sau PR #48.
1. Chức năng
- LangGraph Agent: phân tích câu hỏi, xác định lĩnh vực pháp luật, phân rã vấn đề, điều phối truy xuất và tổng hợp câu trả lời.
- Multi-document Retrieval: truy xuất theo nhiều truy vấn, hợp nhất bằng Reciprocal Rank Fusion (RRF), lọc và cân bằng nguồn, mở rộng văn bản liên quan theo danh mục.
- Citation Validator: kiểm chứng từng khẳng định với evidence, đối chiếu nguồn, văn bản, Điều/Khoản và số liệu bằng quy tắc kết hợp kiểm tra ngữ nghĩa.
- Self-correction: truy xuất bổ sung, sinh lại và kiểm chứng lại câu trả lời trong giới hạn số lượt thử.
- Answer guards: nhận diện câu hỏi rõ ràng ngoài phạm vi, nhận diện yêu cầu mức phạt, chuẩn hóa số tiền và đối chiếu Điều/Khoản.
- Safe fallback: không trả bản nháp hoặc trích dẫn chưa được kiểm chứng khi kết quả cuối cùng chưa đạt.
2. Luồng xử lý LangGraph
```mermaid
flowchart TD
    A([START]) --> B[Analyze question]
    B --> C[Decompose issues]
    C --> D[Retrieve documents]
    D --> E[Generate answer]
    E --> F[Validate citations]
    F -->|VALID| G[Finalize response]
    F -->|Can retry| D
    F -->|Cannot retry| H[Safe fallback]
    G --> I([END])
    H --> I
```
Các node phân rã, truy xuất và sinh câu trả lời có kiểm tra câu hỏi rõ ràng ngoài phạm vi. Câu hỏi như hướng dẫn nấu ăn không được đưa vào luồng tìm kiếm điều luật để tạo câu trả lời không liên quan.
3. Cấu trúc thư mục
agent/
├── __init__.py
├── config.py                    # Cấu hình LLM và retrieval
├── schemas.py                   # Pydantic models và AskResponse
├── state.py                     # LangGraph AgentState
├── text_utils.py                # Chuẩn hóa và trích xuất tham chiếu
├── answer_guards.py             # Scope, số tiền và Điều/Khoản
├── corpus.py                    # Danh mục và dữ liệu đánh giá
├── llm.py                       # Gemini REST, OpenAI-compatible, mock
├── retriever.py                 # Retrievers và MultiDocumentRetriever
├── citation_validator.py        # Kiểm chứng trích dẫn
├── nodes.py                     # Các node LangGraph
├── graph.py                     # Đồ thị xử lý và Self-correction
├── runner.py                    # LegalAssistantAgent
├── main.py                      # CLI
├── requirements.txt
├── data/
│   ├── legal_catalog.json       # 65 văn bản
│   ├── legal_corpus_seed.json   # 63 đoạn hạt giống
│   └── eval_questions.json      # 60 câu hỏi đánh giá
├── eval/
│   ├── __init__.py
│   └── evaluate.py
├── tests/
│   ├── conftest.py
│   ├── test_citation_validator.py
│   ├── test_retriever.py
│   ├── test_agent_graph.py
│   ├── test_evaluation.py
│   └── test_production_regressions.py
└── docs/
    └── report_tv2.md
4. Cài đặt và cấu hình
Khuyến nghị Python 3.12 để tái hiện môi trường kiểm thử tích hợp. Thực hiện từ thư mục gốc repository:
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r agent/requirements.txt
Nếu đã có môi trường ảo của dự án, chỉ cần kích hoạt môi trường đó và cài các thư viện còn thiếu.

Các biến môi trường chính:
Biến	Giá trị hoặc chức năng
LLM_PROVIDER	auto, gemini, openai, mock
LLM_MODEL	Tên model được cấu hình; mặc định Gemini gemini-2.5-flash, OpenAI gpt-4o-mini
GOOGLE_API_KEY / GEMINI_API_KEY	API key Gemini
OPENAI_API_KEY	API key OpenAI
LLM_API_KEY	API key dùng chung theo provider
OPENAI_BASE_URL	Endpoint tương thích OpenAI
LLM_TEMPERATURE	Mặc định 0.0
LLM_TIMEOUT_SECONDS	Mặc định 30 giây
QDRANT_URL / QDRANT_PATH	Cấu hình Qdrant server hoặc local
QDRANT_COLLECTION	Mặc định phap_luat
AGENT_TOP_K	Mặc định 5
AGENT_PER_ISSUE_K	Mặc định 3
AGENT_MAX_RETRIES	Mặc định 2
Không commit API key hoặc file .env chứa thông tin nhạy cảm. Chế độ mock cho phép kiểm thử logic Agent không cần dịch vụ LLM bên ngoài.
5. Tích hợp RAG và Backend
5.1. RAG
Agent sử dụng interface BaseRetriever.retrieve(query, top_k, filters) và chuẩn hóa dữ liệu theo LegalDocumentChunk.
- InMemoryLegalRetriever: BM25 và khớp thực thể pháp lý trên seed corpus.
- QdrantRAGRetriever: collection phap_luat, hỗ trợ embedding BAAI/bge-m3 (1.024 chiều).
- RagCallableAdapter: hỗ trợ hàm rag.truy_xuat.tim_kiem, các retriever tương thích LangChain và callable do Backend cung cấp.
- MultiDocumentRetriever: phân phối truy vấn, hợp nhất kết quả và mở rộng văn bản liên quan.
5.2. Backend FastAPI
Backend tích hợp qua LegalAssistantAgent.ask_backend(...) và hàm agent.runner.answer_question(request). Module agent.main cũng export hàm answer_question.

Ví dụ chạy Agent từ Python:
from agent.runner import LegalAssistantAgent

agent = LegalAssistantAgent()
result = agent.ask_backend(
    question="Nguoi lao dong hop dong khong xac dinh thoi han nghi viec phai bao truoc bao lau?"
)
print(result)
Kết quả trả về theo schema AskResponse gồm:
- answer: nội dung trả lời.
- citations: danh sách nguồn có cấu trúc (document_name, document_number, article, clause, point, url, excerpt, validation_status).
- citation_status: VALID, PARTIALLY_VALID, INVALID hoặc NOT_VALIDATED.
- request_id: mã định danh yêu cầu.
Khi Agent kết thúc với kết quả không đạt kiểm chứng, fallback thay thế bản nháp bằng thông báo an toàn và không trả danh sách trích dẫn chưa được xác minh. PARTIALLY_VALID có thể xuất hiện trong kết quả kiểm chứng nội bộ; nó không phải điều kiện để hoàn thiện bản nháp như một câu trả lời đã xác minh.
6. Chạy thử
Chạy CLI ở chế độ mock:
LLM_PROVIDER=mock QDRANT_URL='' python -m agent.main --question "Người lao động hợp đồng không xác định thời hạn nghỉ việc phải báo trước bao lâu?"
Xuất JSON tương thích Backend:
LLM_PROVIDER=mock QDRANT_URL='' python -m agent.main --json --question "Người lao động nghỉ việc phải báo trước bao lâu?"
Khi muốn sử dụng LLM thật, cấu hình provider, model và API key phù hợp trong biến môi trường trước khi chạy.
7. Kiểm thử và đánh giá
Chạy kiểm thử Agent:
LLM_PROVIDER=mock QDRANT_URL='' python -m pytest agent/tests -v
Chạy kiểm thử tích hợp sau khi cài dependencies của Agent và Backend:
LLM_PROVIDER=mock QDRANT_URL='' AUTO_SCAN_ON_STARTUP=false python -m pytest agent/tests backend/tests/test_main.py backend/tests/test_auth_and_rbac.py -v
Kết quả đã ghi nhận ngày 26/12/2026 tại phiên bản tích hợp sau PR #48:
Phạm vi	Kết quả
Agent	44/44 PASS
Backend	12/12 PASS
Tích hợp	56/56 PASS
Các kết quả trên được ghi nhận trong môi trường kiểm thử mock và kho mẫu; số ca thực tế phụ thuộc phiên bản đang chạy.

Đánh giá bốn cấu hình LLM, LLM + RAG, LLM + RAG + Agent và Full System trên 60 câu hỏi:
LLM_PROVIDER=mock python -m agent.eval.evaluate --output-json agent_eval_mock.json
Đánh giá với Qdrant khi đã cấu hình đầy đủ dịch vụ và model embedding:
LLM_PROVIDER=mock python -m agent.eval.evaluate --qdrant --output-json agent_eval_qdrant.json
Bộ đánh giá hiện tại sử dụng một lần thực thi Agent cho cấu hình đầy đủ trên mỗi câu hỏi và ghi nhận các chỉ số Recall@K, Answer Accuracy, Citation Accuracy, Citation Completeness, Hallucination Rate, Latency và Self-correction Rate.
8. Người phụ trách và tài liệu
- Thành viên: Đặng Thị Ngọc Ánh (TV2).
- Nhánh phát triển: feature/agent.
- Phạm vi: LangGraph Agent, Multi-document Retrieval, Citation Validator, Self-correction, tích hợp RAG/Backend và đánh giá thực nghiệm.
- Báo cáo chi tiết: [report_tv2.md](docs/report_tv2.md).
- Kết quả kiểm thử tích hợp: [docs/testing-report.md](../docs/testing-report.md).
- Pull Request tích hợp Agent: PR #45.

    
