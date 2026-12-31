from __future__ import annotations

from unittest.mock import MagicMock, patch

from agent.citation_validator import _CONCRETE_DOMAINS
from backend.app.schemas.legal import CitationValidateRequest
from backend.app.services.ai_integration import search_rag_corpus, validate_citation_against_corpus
from backend.services.team_bridge import _clean_display_document_name, _renumber_answer_citations


def test_concrete_domains_match_hien_anh_four_domains() -> None:
    assert _CONCRETE_DOMAINS == frozenset({"dan_su", "giao_thong", "giao_duc", "lao_dong"})


def test_renumber_answer_citations_eliminates_out_of_range_and_swaps() -> None:
    answer = (
        "- Phạt xe đạp [Nguồn 2].\n"
        "- Phạt xe máy [Nguồn 1].\n"
        "- Phạt ô tô [Nguồn 7]."
    )
    citations = [
        {"document_number": "168/2024/NĐ-CP", "article": "Điều 7", "source_index": 1},
        {"document_number": "168/2024/NĐ-CP", "article": "Điều 9", "source_index": 2},
        {"document_number": "168/2024/NĐ-CP", "article": "Điều 6", "source_index": 7},
    ]
    new_ans, new_cits = _renumber_answer_citations(answer, citations)
    assert "[Nguồn 7]" not in new_ans
    assert "[Nguồn 1]" in new_ans and "[Nguồn 2]" in new_ans and "[Nguồn 3]" in new_ans
    assert [c["source_index"] for c in new_cits] == [1, 2, 3]


def test_clean_display_document_name_fixes_truncation_and_duplicate() -> None:
    assert _clean_display_document_name(
        "Luật Giáo dục được sửa đổi, bổ sung bởi:"
    ) == "Luật Giáo dục"
    assert _clean_display_document_name(
        "Quy định quy định chi tiết thi hành Luật BHXH"
    ) == "Quy định chi tiết thi hành Luật BHXH"


def test_search_rag_corpus_falls_back_to_supabase_when_qdrant_empty() -> None:
    mock_retriever = MagicMock()
    mock_retriever.is_available.return_value = (
        False,
        "Collection 'vietnam_legal_docs' chưa có dữ liệu trên Qdrant [local (qdrant_storage)] (0 chunks).",
    )
    fake_hits = [
        {
            "chunk_id": "chunk-hn-8",
            "document_id": "52/2014/QH13",
            "document_name": "LUẬT HÔN NHÂN VÀ GIA ĐÌNH",
            "document_number": "52/2014/QH13",
            "article": "Điều 8",
            "content": "Nam từ đủ 20 tuổi trở lên, nữ từ đủ 18 tuổi trở lên.",
            "score": 0.91,
        }
    ]
    with patch("backend.services.team_bridge.retrieve_unified_real_evidence", return_value=fake_hits):
        res = search_rag_corpus(retriever=mock_retriever, query="điều kiện kết hôn", top_k=5)
    assert res.qdrant_available is True
    assert res.total_hits == 1
    assert res.hits[0].document_number == "52/2014/QH13"
    assert "Supabase" in res.detail


def test_validate_citation_rejects_mismatched_evidence_quote(tmp_path) -> None:
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from backend.app.core.database import Base, LegalChunkORM, LegalDocumentORM

    engine = create_engine(f"sqlite:///{tmp_path / 'val_test.db'}")
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)
    with SessionLocal() as db:
        doc = LegalDocumentORM(
            document_id="DOC-LD",
            title="BỘ LUẬT LAO ĐỘNG",
            document_number="45/2019/QH14",
            status="active",
            file_path="LD_VBHN_18-2026_Bo-luat-Lao-dong.pdf",
            checksum="test-checksum",
        )
        chunk = LegalChunkORM(
            chunk_id="DOC-LD-c1",
            document_id="DOC-LD",
            version_id="v1",
            chunk_index=1,
            document_number="45/2019/QH14",
            document_title="BỘ LUẬT LAO ĐỘNG",
            article="Điều 35",
            content="Người lao động có quyền đơn phương chấm dứt hợp đồng lao động nhưng phải báo trước 45 ngày.",
            is_active_version=True,
        )
        db.add(doc)
        db.add(chunk)
        db.commit()

        res = validate_citation_against_corpus(
            db,
            CitationValidateRequest(
                claim="Người lao động có quyền đơn phương chấm dứt hợp đồng lao động nhưng phải báo trước 45 ngày.",
                document_name="BỘ LUẬT LAO ĐỘNG",
                article="Điều 35",
                evidence="Số hiệu giả định không tồn tại trong văn bản.",
            ),
        )
        assert res.validation_status == "FAIL"
        assert res.checks.quote_matches is False


def test_colloquial_query_expansion_covers_everyday_table_cases() -> None:
    from backend.services.hybrid_retriever import _expand_colloquial_queries

    assert any("sử dụng điện thoại" in q for q in _expand_colloquial_queries("đi xe máy mà nghe điện thoại công an phạt nhiêu"))
    assert any("chở theo 02 người" in q for q in _expand_colloquial_queries("kẹp 3 đi xe máy phạt bao nhiêu"))
    assert any("kết hôn" in q for q in _expand_colloquial_queries("nghỉ cưới mấy ngày"))
    assert any("tự ý bỏ việc" in q for q in _expand_colloquial_queries("nghỉ làm không xin phép mấy hôm thì bị đuổi"))
    assert any("đánh rơi" in q for q in _expand_colloquial_queries("nhặt được cái ví ngoài đường có được giữ luôn không"))
    assert any("học sinh sử dụng điện thoại" in q for q in _expand_colloquial_queries("con mình mang điện thoại vào lớp dùng có bị cấm không"))
    assert any("buộc thôi học" in q for q in _expand_colloquial_queries("khi nào bị đuổi học đại học"))


def test_validator_blocks_xe_may_chuyen_dung_carry_two_and_fabricated_exception() -> None:
    from agent.citation_validator import CitationValidator
    from agent.schemas import LegalDocumentChunk

    validator = CitationValidator()

    # 3c: hỏi xe máy ngược chiều nhưng trả Điều 8 (xe máy chuyên dùng) -> KHÔNG được VALID
    chunk_d8 = LegalDocumentChunk(
        chunk_id="c-168-d8",
        document_name="Nghị định 168/2024/NĐ-CP",
        document_number="168/2024/NĐ-CP",
        domain="giao_thong",
        article="Điều 8",
        content="Phạt tiền từ 6.000.000 đồng đến 8.000.000 đồng đối với người điều khiển xe máy chuyên dùng đi ngược chiều.",
    )
    res_3c = validator.validate(
        "- Theo Điều 8 Nghị định 168/2024/NĐ-CP [Nguồn 1]: Phạt tiền từ 6.000.000 đồng đến 8.000.000 đồng khi đi ngược chiều.",
        [chunk_d8],
        question="xe máy đi ngược chiều phạt bao nhiêu?",
    )
    assert res_3c.is_valid is False

    # 2a: hỏi chở theo 2 người (tổng 3 người) nhưng trả mức từ 03 người (600-800k) -> KHÔNG được VALID
    chunk_d7 = LegalDocumentChunk(
        chunk_id="c-168-d7",
        document_name="Nghị định 168/2024/NĐ-CP",
        document_number="168/2024/NĐ-CP",
        domain="giao_thong",
        article="Điều 7",
        content="Điểm b khoản 3: Phạt tiền từ 600.000 đồng đến 800.000 đồng đối với hành vi chở theo từ 03 người trở lên trên xe.",
    )
    res_2a = validator.validate(
        "- Theo điểm b khoản 3 Điều 7 Nghị định 168/2024/NĐ-CP [Nguồn 1]: Phạt tiền từ 600.000 đồng đến 800.000 đồng đối với hành vi chở theo từ 03 người trở lên trên xe.",
        [chunk_d7],
        question="Xe máy chở theo 2 người lớn (tổng 3 người trên xe) bị phạt bao nhiêu tiền?",
    )
    assert res_2a.is_valid is False

    # 8b: tự thêm ngoại lệ "trừ khi đã được công chứng" không có trong Điều 629 -> KHÔNG được VALID
    chunk_629 = LegalDocumentChunk(
        chunk_id="c-91-629",
        document_name="Bộ luật Dân sự",
        document_number="91/2015/QH13",
        domain="dan_su",
        article="Điều 629",
        content="Sau 03 tháng, kể từ thời điểm di chúc miệng mà người lập di chúc còn sống, minh mẫn, sáng suốt thì di chúc miệng mặc nhiên bị hủy bỏ.",
    )
    res_8b = validator.validate(
        "- Theo Điều 629 Bộ luật Dân sự 91/2015/QH13 [Nguồn 1]: Sau 03 tháng người lập di chúc còn sống thì di chúc miệng bị hủy bỏ, trừ khi đã được công chứng.",
        [chunk_629],
        question="ông mình chỉ dặn miệng chia nhà trước khi mất thì có tính là di chúc không",
    )
    assert res_8b.is_valid is False

