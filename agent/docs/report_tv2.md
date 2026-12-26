CHƯƠNG AGENT ĐIỀU PHỐI VÀ CITATION VALIDATOR
Dự án: Trợ lý tra cứu pháp luật sử dụng RAG, Agent và cơ chế tự kiểm tra trích dẫn (legal-law-assistant).
Thành viên phụ trách (TV2): Đặng Thị Ngọc Ánh — nhánh feature/agent, Issues #4 và #5.
Phạm vi: Thiết kế Agent, truy xuất đa văn bản, kiểm chứng trích dẫn, Self-correction và đánh giá thực nghiệm (TC-05, TC-06, TC-07).

1. Tổng quan bài toán và mục tiêu phần TV2
Trong thực tế, câu hỏi pháp luật không chỉ yêu cầu tìm kiếm một điều luật riêng lẻ mà còn có thể liên quan đến nhiều vấn đề, nhiều văn bản và các quy định sửa đổi, bổ sung. Nếu hệ thống chỉ sử dụng một truy vấn RAG, các căn cứ liên quan có thể bị bỏ sót. Bên cạnh đó, mô hình ngôn ngữ lớn (LLM) có thể sinh câu trả lời không được tài liệu hỗ trợ, gán nhầm điều luật hoặc đưa ra số liệu không chính xác.

Bộ dữ liệu ban đầu của dự án gồm 400 câu hỏi/tình huống và 27 văn bản pháp luật nguồn thuộc bốn lĩnh vực: dân sự, giao thông, giáo dục và lao động. Danh mục văn bản sau khi mở rộng gồm 65 văn bản. Module Agent sử dụng bộ 63 đoạn dữ liệu hạt giống để kiểm thử offline và bộ 60 câu hỏi đánh giá, phân thành năm nhóm: Easy, Medium, Multi-document, Hard và Citation-focused.

Nhiệm vụ của TV2 gồm:
1. Xây dựng Agent điều phối bằng LangGraph, có khả năng phân tích câu hỏi, xác định vấn đề pháp lý, xây dựng truy vấn con và phối hợp truy xuất nhiều văn bản.
2. Tích hợp kết quả RAG với LLM để tổng hợp câu trả lời có căn cứ, gắn đúng nguồn, Điều/Khoản/Điểm và số hiệu văn bản.
3. Xây dựng Citation Validator kết hợp kiểm tra theo quy tắc và kiểm tra ngữ nghĩa bằng LLM nhằm giảm nguy cơ sinh nội dung không có căn cứ.
4. Xây dựng cơ chế Self-correction để truy xuất bổ sung và sinh lại câu trả lời khi kết quả kiểm chứng chưa đạt.
5. Tích hợp module với Backend FastAPI và thực hiện kiểm thử, đánh giá so sánh các cấu hình hệ thống.
2. Thiết kế Agent điều phối đa văn bản (Issue #4)
2.1. Kiến trúc luồng xử lý LangGraph
Agent được xây dựng bằng Python và LangGraph (StateGraph(AgentState)). Luồng điều phối được định nghĩa trong [graph.py](../graph.py), các bước xử lý nghiệp vụ được triển khai trong [nodes.py](../nodes.py).
```mermaid
flowchart TD
    S(["START: Câu hỏi người dùng"]) --> A["1. analyze_question<br/>Nhận diện lĩnh vực và thực thể pháp lý"]
    A --> B["2. decompose_issues<br/>Phân rã vấn đề và truy vấn con"]
    B --> C["3. retrieve_documents<br/>Multi-document Retrieval, RRF"]
    C --> D["4. generate_answer<br/>Tổng hợp câu trả lời từ evidence"]
    D --> E["5. validate_citations<br/>Rule-based và LLM Validation"]
    E -->|is_valid = True| F["6. finalize_response<br/>Hoàn thiện kết quả"]
    E -->|Cần truy xuất lại và còn lượt thử| C
    E -->|Không đạt hoặc hết lượt thử| G["7. fallback_response<br/>Từ chối an toàn, không trả nguồn chưa xác minh"]
    F --> H(["END: AgentResponse / AskResponse"])
    G --> H
```
Các bước phân rã, truy xuất và sinh câu trả lời có cơ chế nhận diện những yêu cầu rõ ràng không thuộc phạm vi tra cứu pháp luật. Khi phát hiện câu hỏi ngoài phạm vi, hệ thống không sử dụng các tài liệu pháp luật không liên quan để tổng hợp câu trả lời và trả về trạng thái NOT_VALIDATED.
2.2. Trạng thái xử lý và chức năng từng node
AgentState được dùng để lưu thông tin xuyên suốt quá trình điều phối, gồm câu hỏi, lĩnh vực, các vấn đề pháp lý, truy vấn con, tài liệu truy xuất, câu trả lời, kết quả kiểm chứng, lịch sử kiểm chứng, số lượt thử lại và nhật ký xử lý.
Bước	Thành phần	Nhiệm vụ
1	analyze_question	Nhận diện lĩnh vực dan_su, giao_thong, giao_duc, lao_dong hoặc tong_hop; trích xuất thực thể pháp lý, Điều và số hiệu văn bản.
2	decompose_issues	Phân rã thành các LegalIssue với mô tả vấn đề, lĩnh vực, truy vấn con, mã văn bản và Điều mục tiêu; kết hợp quy tắc với LLM khi phù hợp.
3	retrieve_documents	Truy xuất câu hỏi gốc và từng truy vấn con; hợp nhất kết quả; truy xuất bổ sung dựa trên phản hồi kiểm chứng.
4	generate_answer	Tạo ngữ cảnh từ các đoạn evidence, gắn [Nguồn X] cùng thông tin văn bản và Điều/Khoản/Điểm; yêu cầu LLM chỉ sử dụng nội dung được nguồn hỗ trợ.
5	validate_citations	Kiểm chứng từng khẳng định, tạo trích dẫn có cấu trúc, lưu validation_history và quyết định hướng xử lý tiếp theo.
6	finalize_response	Hoàn thiện câu trả lời đã đạt kiểm chứng, tổng hợp giải thích về số vấn đề pháp lý, nguồn và lượt tự điều chỉnh.
7	fallback_response	Khi không thể hoàn thành kiểm chứng, thay thế bản nháp bằng thông báo an toàn, không trả trích dẫn chưa được xác minh; trạng thái cuối là INVALID hoặc NOT_VALIDATED tùy trường hợp.
Các tham số mặc định của Agent gồm top_k = 5, per_issue_k = 3 và max_retries = 2. Với hai lượt thử lại, hệ thống có thể thực hiện tối đa ba vòng sinh và kiểm chứng câu trả lời trong một yêu cầu, nếu luồng cần tiếp tục Self-correction.
2.3. Chiến lược truy xuất đa văn bản (MultiDocumentRetriever)
Module [retriever.py](../retriever.py) triển khai các cơ chế sau:

Truy xuất đa truy vấn. Agent truy xuất theo câu hỏi gốc và các vấn đề pháp lý con, nhằm tìm thêm các căn cứ mà một truy vấn đơn lẻ có thể bỏ sót. Bộ điều phối chuyển thông tin bộ lọc lĩnh vực và mã/số hiệu văn bản xuống retriever; mức độ áp dụng phụ thuộc vào adapter và dịch vụ truy xuất được sử dụng.

Mở rộng văn bản liên quan. Danh mục legal_catalog.json chứa 65 văn bản cùng thông tin quan hệ sửa đổi, bổ sung. Khi nhận diện được văn bản có liên hệ sửa đổi trong danh mục, Agent có thể tạo truy vấn mở rộng để tìm thêm căn cứ liên quan.

Reciprocal Rank Fusion (RRF). Kết quả từ nhiều truy vấn được hợp nhất theo điểm:
\[
RRF(d) = \sum_i \frac{w_i}{20 + \operatorname{rank}_i(d)}
\]
Trong đó, d là đoạn tài liệu, w_i là trọng số truy vấn thứ i, và rank_i(d) là thứ hạng của đoạn tài liệu trong kết quả truy vấn đó. Khi Self-correction, Agent có thể giữ các tài liệu từ vòng trước và kết hợp với nguồn mới.

Lọc và cân bằng nguồn. Các đoạn tài liệu được lọc theo lĩnh vực và độ liên quan trước khi xếp hạng. Vòng lựa chọn đầu tiên ưu tiên tối đa hai đoạn trên mỗi văn bản để tăng tính đa dạng; vòng bổ sung có thể chọn thêm các đoạn còn lại nếu chưa đủ Top-K.
2.4. Tích hợp RAG và Backend FastAPI
Agent chuẩn hóa giao diện truy xuất qua BaseRetriever.retrieve(query, top_k, filters) và kiểu dữ liệu LegalDocumentChunk.
Thành phần	Vai trò
InMemoryLegalRetriever	Truy xuất BM25 kết hợp khớp thực thể pháp lý trên 63 đoạn dữ liệu hạt giống; phục vụ kiểm thử offline.
QdrantRAGRetriever	Kết nối collection phap_luat, hỗ trợ Qdrant server hoặc Qdrant local và model embedding BAAI/bge-m3 (1.024 chiều).
RagCallableAdapter	Kết nối Agent với các hàm truy xuất của module RAG, LangChain retriever hoặc dữ liệu dạng dict.
MultiDocumentRetriever	Điều phối nhiều truy vấn, lọc nguồn, mở rộng văn bản liên quan và hợp nhất kết quả.
Trong hệ thống tích hợp, Backend có thể cung cấp hàm truy xuất từ Supabase Full-Text Search, Qdrant hoặc kho dữ liệu cục bộ thông qua adapter. Kho dữ liệu toàn văn được báo cáo gồm 65 văn bản và 6.632 đoạn. Quy trình kết nối dịch vụ dữ liệu do thành viên phụ trách Backend và RAG phối hợp triển khai.

Backend gọi LegalAssistantAgent.ask_backend(...) thông qua endpoint POST /api/v1/ask. Kết quả tương thích với AskResponse trong [backend/schemas.py](../../backend/schemas.py):
- answer: nội dung trả lời.
- citations: danh sách trích dẫn có tám trường document_name, document_number, article, clause, point, url, excerpt, validation_status.
- citation_status: trạng thái kiểm chứng tổng thể.
- request_id: mã định danh yêu cầu.
2.5. Cấu hình mô hình ngôn ngữ lớn
Module [config.py](../config.py) và [llm.py](../llm.py) hỗ trợ ba chế độ chính:
Chế độ	Thành phần	Mục đích
Gemini	GeminiRESTClient	Phân rã câu hỏi, tổng hợp câu trả lời và kiểm chứng ngữ nghĩa.
OpenAI-compatible	OpenAICompatibleClient	Kết nối mô hình thông qua API tương thích OpenAI.
Mock	DeterministicLegalLLM	Kiểm thử logic điều phối và kiểm chứng không phụ thuộc dịch vụ LLM.
Cấu hình được đọc từ biến môi trường, hỗ trợ GOOGLE_API_KEY, GEMINI_API_KEY, OPENAI_API_KEY và LLM_API_KEY. Model mặc định lần lượt là gemini-2.5-flash, gpt-4o-mini và deterministic-legal-mock; tên model có thể được thay đổi qua LLM_MODEL.

Gemini REST client hỗ trợ chuẩn hóa tên model, truyền systemInstruction, chế độ JSON cho các tác vụ cần dữ liệu có cấu trúc, xử lý phản hồi không đầy đủ và cơ chế thử lại có giới hạn với HTTP 429. Thông tin cấu hình nhạy cảm được quản lý bằng biến môi trường, không đưa API key vào mã nguồn hoặc báo cáo.
3. Citation Validator và Self-correction (Issue #5)
3.1. Chuẩn hóa và trích xuất trích dẫn
Module [text_utils.py](../text_utils.py) hỗ trợ chuẩn hóa tiếng Việt, nhận diện Markdown và trích xuất các dạng tham chiếu pháp luật:
- Chỉ số nguồn: [Nguồn 1], [Nguồn 2].
- Mã văn bản: [DS01], [GT06], [LD01].
- Điều, Khoản và Điểm: Điểm a khoản 2 Điều 6, Khoản 2 Điều 35.
- Số hiệu văn bản: 91/2015/QH13, 45/2019/QH14, 168/2024/NĐ-CP.
- Tham chiếu phân cấp và các dạng trình bày in đậm, gạch đầu dòng hoặc tiêu đề Markdown.
Module [answer_guards.py](../answer_guards.py) bổ sung nhận diện câu hỏi rõ ràng ngoài phạm vi pháp luật, phát hiện yêu cầu về mức tiền phạt, chuẩn hóa số tiền và liên kết Khoản với Điều tương ứng. Các thông tin này hỗ trợ Validator đối chiếu chính xác hơn với metadata và nội dung evidence.
3.2. Cơ chế kiểm chứng lai bốn lớp
[CitationValidator](../citation_validator.py) kết hợp kiểm tra theo quy tắc và kiểm tra ngữ nghĩa bằng LLM. Mỗi khẳng định pháp lý được đối chiếu với các đoạn tài liệu đã truy xuất.
Lớp	Nội dung kiểm tra	Nhóm lỗi phát hiện
1. Tính hợp lệ của nguồn	Kiểm tra tài liệu, chỉ số [Nguồn X], Điều và số hiệu văn bản được trích dẫn.	NO_EVIDENCE, OUT_OF_RANGE_SOURCE, FABRICATED_CITATION
2. Đối chiếu từng khẳng định	Kiểm tra liên kết giữa nguồn và văn bản, Điều/Khoản, phần chính hoặc phần đính kèm (phan), ngăn gán chéo nguồn.	UNSUPPORTED_CLAIM, WRONG_ARTICLE_OR_LAW
3. Đối chiếu nội dung và số liệu	Kiểm tra mức độ khớp nội dung, tỷ lệ, thời hạn, số tiền và các căn cứ sửa đổi liên quan; yêu cầu có mức tiền được evidence hỗ trợ nếu câu hỏi yêu cầu mức phạt.	MISATTRIBUTED_QUOTE, MISSING_AMENDMENT, UNSUPPORTED_CLAIM
4. Kiểm tra ngữ nghĩa	Khi dùng LLM thực, đối chiếu câu trả lời với nguồn nhằm phát hiện suy diễn không được evidence hỗ trợ.	UNSUPPORTED_CLAIM
Nguyên tắc của cơ chế kiểm chứng là không sử dụng kết quả LLM để ghi đè lỗi kiểm tra theo quy tắc thành VALID. Khi chưa nhận được kết quả kiểm chứng ngữ nghĩa hợp lệ, hệ thống không mặc định xác nhận câu trả lời là đúng.
3.3. Các trạng thái kiểm chứng
Trạng thái	Ý nghĩa
VALID	Các khẳng định và trích dẫn vượt qua điều kiện kiểm chứng của hệ thống.
PARTIALLY_VALID	Kết quả kiểm chứng nội bộ có một phần nội dung được nguồn hỗ trợ nhưng chưa đạt đầy đủ.
INVALID	Câu trả lời hoặc trích dẫn không đáp ứng điều kiện kiểm chứng.
NOT_VALIDATED	Chưa hoàn thành xác minh hoặc yêu cầu không thuộc phạm vi tra cứu pháp luật.
Một thông báo từ chối an toàn không được xem là câu trả lời pháp lý đã được xác minh. Khi kết quả kiểm chứng cuối cùng không đạt, Agent trả thông báo an toàn thay cho bản nháp chưa được xác minh và không hiển thị danh sách trích dẫn của bản nháp đó.
3.4. Cơ chế Self-correction và Re-validation
Khi câu trả lời chưa đạt kiểm chứng và còn lượt thử lại, Agent thực hiện vòng lặp tự điều chỉnh:
1. Validator xác định invalid_citations, unsupported_claims, missing_aspects và đề xuất suggested_queries.
2. LangGraph quay lại node retrieve_documents để tìm thêm căn cứ từ truy vấn bổ sung, đồng thời kết hợp các đoạn tài liệu đã truy xuất.
3. Node generate_answer đưa phản hồi kiểm chứng vào prompt, yêu cầu sửa cách gắn nguồn và loại bỏ các khẳng định không có căn cứ.
4. Node validate_citations kiểm chứng lại câu trả lời mới. Nếu đạt, Agent hoàn thiện câu trả lời; nếu hết lượt thử, Agent chuyển sang fallback an toàn.
Các thông tin retry_count, self_corrected, validation_history và trace được lưu trong kết quả nội bộ phục vụ phân tích quá trình xử lý. Cờ self_corrected chỉ được đánh dấu khi việc thử lại dẫn tới kết quả đạt kiểm chứng.
4. Tổ chức mã nguồn module Agent
agent/
├── __init__.py
├── config.py                      # Cấu hình LLM, truy xuất và lượt thử lại
├── schemas.py                     # Kiểu dữ liệu và hợp đồng API
├── state.py                       # AgentState của LangGraph
├── text_utils.py                  # Chuẩn hóa và trích xuất tham chiếu
├── answer_guards.py               # Phạm vi câu hỏi, Điều/Khoản và số tiền
├── corpus.py                      # Nạp danh mục, seed corpus, bộ đánh giá
├── llm.py                         # Gemini, OpenAI-compatible và mock
├── retriever.py                   # Truy xuất và hợp nhất đa văn bản
├── citation_validator.py          # Kiểm chứng trích dẫn và tạo CitationItem
├── nodes.py                       # Các node điều phối
├── graph.py                       # StateGraph và cạnh Self-correction
├── runner.py                      # LegalAssistantAgent và adapter Backend
├── main.py                        # CLI chạy thử
├── requirements.txt
├── README.md
├── data/
│   ├── legal_catalog.json         # Danh mục 65 văn bản
│   ├── legal_corpus_seed.json     # 63 đoạn hạt giống
│   └── eval_questions.json        # 60 câu hỏi đánh giá
├── eval/
│   ├── __init__.py
│   └── evaluate.py                # Đánh giá bốn cấu hình
├── tests/
│   ├── conftest.py
│   ├── test_citation_validator.py
│   ├── test_retriever.py
│   ├── test_agent_graph.py
│   ├── test_evaluation.py
│   └── test_production_regressions.py
└── docs/
    └── report_tv2.md
5. Kết quả kiểm thử và đánh giá thực nghiệm
5.1. Kiểm thử tự động
Kết quả kiểm thử được ghi nhận ngày 26/12/2026 tại phiên bản tích hợp sau PR #48: 44/44 ca kiểm thử Agent đạt và 56/56 ca kiểm thử tích hợp đạt (44 Agent, 12 Backend). Môi trường kiểm thử sử dụng Python 3.12, LLM_PROVIDER=mock và kho dữ liệu mẫu. Đây là kết quả kiểm thử tự động, không phải chỉ số độ chính xác trên toàn bộ kho pháp luật.

Lệnh tái hiện kiểm thử từ thư mục gốc repository:
LLM_PROVIDER=mock QDRANT_URL='' AUTO_SCAN_ON_STARTUP=false python -m pytest agent/tests backend/tests/test_main.py backend/tests/test_auth_and_rbac.py -v
Mã TC	Thành phần	Nội dung kiểm thử	Kết quả ghi nhận
TC-05	Agent	Điều phối LangGraph, tổng hợp đa văn bản, tương thích Backend, Self-correction và fallback.	PASS
TC-06	Citation Validator	Trích xuất tham chiếu, đối chiếu đúng văn bản, Điều/Khoản và phần của văn bản.	PASS
TC-07	Citation Validator	Phát hiện nguồn không hợp lệ, gán sai văn bản, số liệu không có căn cứ và kiểm chứng lại.	PASS
Bộ kiểm thử hồi quy bổ sung bao gồm cấu trúc request Gemini và JSON mode, nhận diện câu hỏi ngoài phạm vi, liên kết nguồn với Khoản/Điều trong Markdown, kiểm tra số tiền, xử lý kết quả kiểm chứng ngữ nghĩa không đầy đủ và bảo đảm bộ đánh giá chỉ gọi Agent một lần cho mỗi câu hỏi ở cấu hình đầy đủ.

Nguồn đối chiếu kết quả tích hợp: [docs/testing-report.md](../../docs/testing-report.md).
5.2. Phương pháp đánh giá bốn phiên bản
Bộ đánh giá agent/eval/evaluate.py sử dụng 60 câu hỏi từ eval_questions.json, so sánh bốn cấu hình:
1. LLM.
2. LLM + RAG.
3. LLM + RAG + Agent.
4. LLM + RAG + Agent + Citation Validator.
Các chỉ số gồm:
Chỉ số	Ý nghĩa
Recall@K	Mức độ truy xuất được các đoạn hoặc căn cứ pháp lý kỳ vọng.
Answer Accuracy	Mức độ khớp câu trả lời với nội dung kỳ vọng theo phương pháp chấm của bộ đánh giá.
Citation Accuracy	Mức độ chính xác của trích dẫn khi đối chiếu với evidence.
Citation Completeness	Mức độ đầy đủ của các căn cứ kỳ vọng.
Hallucination Rate	Tỷ lệ câu trả lời có nội dung hoặc trích dẫn không được nguồn hỗ trợ theo bộ kiểm tra.
Latency	Thời gian xử lý trung bình, đơn vị mili giây.
Self-correction Rate	Tỷ lệ câu hỏi có quá trình tự điều chỉnh thành công.
Bản đánh giá hiện tại dùng chung kết quả của một lần thực thi Agent cho các chỉ số của cấu hình đầy đủ. Câu trả lời từ chối với câu hỏi có thể trả lời không được chấm là câu trả lời chính xác; kiểm tra mức phạt và kết quả Validator được sử dụng để tăng tính chặt chẽ của phép đánh giá.
5.3. Kết quả thực nghiệm đã ghi nhận ở phiên bản trước
Các bảng dưới đây giữ nguyên số liệu benchmark đã đo trong báo cáo trước khi cập nhật PR #45. Do bộ đánh giá sau đó được điều chỉnh, các số liệu này được sử dụng làm mốc tham khảo lịch sử, không được diễn giải là kết quả đo lại của phiên bản hiện tại. Cả hai thực nghiệm đều sử dụng bộ sinh DeterministicLegalLLM (provider=mock), không phải phép đo chất lượng sinh của Gemini hoặc OpenAI.
A. Kiểm chứng offline trên 63 đoạn hạt giống
Bảng 1. Kết quả tổng hợp trên 60 câu hỏi
Phiên bản	Recall@K	Answer Accuracy	Citation Accuracy	Citation Completeness	Hallucination Rate	Latency (ms)	Self-correction Rate
LLM	6.67%	0.00%	0.00%	0.00%	100.00%	0.00	0.00%
LLM + RAG	98.06%	95.69%	100.00%	92.14%	0.00%	0.46	0.00%
LLM + RAG + Agent	99.44%	96.53%	100.00%	93.31%	1.67%	0.89	0.00%
LLM + RAG + Agent + Citation Validator	99.44%	96.53%	100.00%	93.31%	0.00%	6.75	1.67%
Bảng 2. Phân tích nhóm câu hỏi trọng tâm
Nhóm	Phiên bản	Recall@K	Answer Accuracy	Citation Completeness	Hallucination Rate
Multi-document (14 câu)	LLM	0.00%	0.00%	0.00%	100.00%
Multi-document	LLM + RAG	91.67%	88.69%	73.45%	0.00%
Multi-document	LLM + RAG + Agent	97.62%	92.26%	78.45%	0.00%
Multi-document	Full System	97.62%	92.26%	78.45%	0.00%
Citation-focused (8 câu)	LLM	0.00%	0.00%	0.00%	100.00%
Citation-focused	LLM + RAG	100.00%	100.00%	100.00%	0.00%
Citation-focused	LLM + RAG + Agent	100.00%	100.00%	100.00%	12.50%
Citation-focused	Full System	100.00%	100.00%	100.00%	0.00%
B. Thực nghiệm với truy xuất Qdrant
Thực nghiệm trước sử dụng collection phap_luat gồm 65 văn bản, 6.632 đoạn, model embedding BAAI/bge-m3, kết nối qua module RAG và bộ sinh mock.

Bảng 3. Kết quả trên 60 câu hỏi với Qdrant
Phiên bản	Recall@K	Answer Accuracy	Citation Accuracy	Citation Completeness	Hallucination Rate	Latency (ms)	Self-correction Rate
LLM	6.67%	0.00%	0.00%	0.00%	100.00%	0.00	0.00%
LLM + RAG	71.03%	73.89%	99.81%	75.53%	3.33%	109.57	0.00%
LLM + RAG + Agent	76.41%	81.81%	99.56%	80.86%	3.33%	172.20	0.00%
LLM + RAG + Agent + Citation Validator	76.41%	79.58%	98.33%	79.19%	3.33%	408.27	0.00%
C. Nhận xét thực nghiệm
- Trong thực nghiệm offline trước đó, cấu hình có Agent tăng Recall@K từ 98.06% lên 99.44% so với LLM + RAG; cấu hình đầy đủ ghi nhận Hallucination Rate bằng 0% theo phương pháp chấm tại thời điểm đo.
- Trong thực nghiệm Qdrant trước đó, Agent tăng Recall@K từ 71.03% lên 76.41% (5.38 điểm phần trăm), Answer Accuracy từ 73.89% lên 81.81% (7.92 điểm phần trăm), Citation Completeness từ 75.53% lên 80.86% (5.33 điểm phần trăm).
- Citation Validator làm tăng độ trễ xử lý trong thực nghiệm, đồng thời đặt thêm điều kiện đối chiếu trước khi trả lời. Kết quả Qdrant cho thấy các chỉ số của cấu hình đầy đủ không đồng loạt cao hơn cấu hình chỉ có Agent; điều này phản ánh sự đánh đổi giữa độ đầy đủ, độ trễ và yêu cầu kiểm chứng tại thời điểm đo.
- Các kết quả này minh họa phương pháp đánh giá và vai trò của từng thành phần. Để so sánh định lượng phiên bản hiện tại, cần chạy lại toàn bộ bốn cấu hình trên cùng dữ liệu và phương pháp chấm mới.
Lệnh chạy lại benchmark:
LLM_PROVIDER=mock python -m agent.eval.evaluate --output-json agent_eval_mock.json
Khi đã cấu hình Qdrant và model embedding phù hợp:
LLM_PROVIDER=mock python -m agent.eval.evaluate --qdrant --output-json agent_eval_qdrant.json
6. Kết luận
TV2 đã triển khai kiến trúc Agent điều phối bằng LangGraph, cơ chế Multi-document Retrieval, tích hợp LLM, Citation Validator và Self-correction. Module hỗ trợ chuẩn hóa tham chiếu pháp luật, đối chiếu câu trả lời theo từng nguồn, kiểm chứng nội dung và sinh kết quả tương thích Backend FastAPI.

Kết quả kiểm thử tự động được ghi nhận cho thấy các chức năng điều phối, kiểm chứng và tích hợp đáp ứng các ca kiểm thử TC-05, TC-06 và TC-07 trong phạm vi môi trường kiểm thử đã nêu. Thiết kế phân tách Agent, Retriever, Validator và Backend giúp các thành phần có thể được cải tiến, kiểm thử và đánh giá độc lập, đồng thời duy trì nguyên tắc trả lời dựa trên evidence.
