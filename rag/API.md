# API RAG đang dùng thực tế

Rà trên `develop` tại `d9b3873`. `rag/__init__.py` để trống: nhập thẳng từ module con, không nhập từ `rag`.

## Trong `rag/`

| Nhập từ | Hàm | Nơi đang gọi |
|---|---|---|
| `rag.truy_xuat` | `tim_kiem(cau_hoi, k=5, linh_vuc=None, cau_hinh=..., as_of_date=None) -> list[dict]` | `backend/services/team_bridge.py`, `agent/eval/evaluate.py` |
| `rag.pgvector_retriever` | `get_pgvector_stats(db_url=None) -> dict` | `backend/services/team_bridge.py` |
| `rag.pgvector_retriever` | `search_pgvector(query_vector, k=5, linh_vuc=None, db_url=None, as_of_date=None) -> list[dict]` | chưa có nơi nào gọi |
| `rag.chia_chunk` | `make_chunks(doc, max_chars) -> Iterator[dict]` | nội bộ `rag/` |
| `rag.nhung_qdrant` | `load_embedder(model_name, thu_nghiem)`, `open_client(path, url)`, `point_id(chunk_id)` | nội bộ `rag/` |
| `rag.hieu_luc` | `gan_metadata(rows, thu_cong=None)`, `con_hieu_luc(payload, as_of_date) -> bool`, `loc_theo_ngay(rows, as_of_date)`, `chuan_hoa_ngay(value)` | nội bộ `rag/` (mới) |

`rag/` không có class công khai. `rag.pipeline` và `rag.retriever` không tồn tại, nên các `try: from rag.pipeline ...` trong backend luôn rơi xuống `_compat`.

## Trong `backend/app/_compat/`

`_compat/__init__.py` rỗng, nên phải nhập từ đúng file con:

| Nhập từ | Tên |
|---|---|
| `backend.app._compat.rag_pipeline` | `LegalDocumentChunk`, `ParsedLegalDocument`, `LegalDocumentParseError`, `parse_legal_document_file`, `chunk_legal_document`, `validate_chunks`, `normalize_date_str`, `evaluate_document_validity` |
| `backend.app._compat.rag_retriever` | `QdrantLegalRetriever`, `RetrievedEvidence`, `LegalRetrieverProtocol`, `QdrantConnectionError`, `EmbeddingError` |

## 12 tên cũ trong `backend/tests/test_rag_branch_pipeline.py`

| Tên cũ | Dùng thay |
|---|---|
| `tim_kiem` | `rag.truy_xuat.tim_kiem` |
| `make_chunks` | `rag.chia_chunk.make_chunks` |
| `VietnameseLegalRetriever` | `QdrantLegalRetriever` (tham số khởi tạo khác) |
| `clean_and_parse_document` | `parse_legal_document_file` (trả `ParsedLegalDocument`, không phải bộ ba) |
| `chunk_processed_directory` | `chunk_legal_document`, xử lý từng văn bản |
| `validate_chunk_list` | `validate_chunks(original_cleaned_text, chunks)` |
| `index_chunks_to_qdrant` | `QdrantLegalRetriever.upsert_document_chunks` |
| `hit_to_retrieved_evidence` | `QdrantLegalRetriever.search` đã trả `RetrievedEvidence` |
| `to_legal_document_chunk`, `build_unified_payload`, `build_backend_legal_json`, `dong_ket_noi` | không có hàm tương đương; bỏ phần test đó |

Hai luồng dùng schema khác nhau (`rag/` trả dict tiếng Việt, `_compat` dùng dataclass tiếng Anh), nên chỉ đổi dòng import là chưa đủ.
