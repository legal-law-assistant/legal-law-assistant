"""Unit tests cho Citation Validator (Issue #5)."""

from __future__ import annotations

from langchain_core.documents import Document

from agent.citation_validator import CitationValidator
from agent.llm import BaseLLMClient
from agent.schemas import LegalDocumentChunk


class _RejectingSemanticLLM(BaseLLMClient):
    """LLM giả lập phát hiện lỗi diễn giải ngữ nghĩa dù có gắn nhãn nguồn."""

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        return (
            '{"is_valid": false, '
            '"reason": "Câu trả lời suy diễn trái quy định: người 14 tuổi tự mua trả góp không hợp lệ nếu thiếu đồng ý.", '
            '"unsupported_claims": ["Giao dịch vẫn mặc nhiên có hiệu lực hoàn toàn."]}'
        )


def _sample_chunks() -> list[LegalDocumentChunk]:
    return [
        LegalDocumentChunk(
            chunk_id="DS01_Dieu21",
            doc_code="DS01",
            document_name="Bộ luật Dân sự 91/2015/QH13",
            document_number="91/2015/QH13",
            domain="dan_su",
            article="Điều 21",
            content=(
                "Điều 21 Bộ luật Dân sự 91/2015/QH13 quy định người từ đủ 6 tuổi đến chưa đủ 15 tuổi "
                "khi xác lập giao dịch dân sự phải được người đại diện theo pháp luật đồng ý."
            ),
        ),
        LegalDocumentChunk(
            chunk_id="GT06_Dieu6_K2_Da",
            doc_code="GT06",
            document_name="Nghị định 168/2024/NĐ-CP",
            document_number="168/2024/NĐ-CP",
            domain="giao_thong",
            article="Điều 6",
            clause="Khoản 2",
            point="Điểm a",
            content=(
                "Điểm a khoản 2 Điều 6 Nghị định 168/2024/NĐ-CP quy định xử phạt hành vi "
                "chuyển làn đường không đúng nơi cho phép hoặc không có tín hiệu báo trước."
            ),
        ),
        LegalDocumentChunk(
            chunk_id="LD01_Dieu26",
            doc_code="LD01",
            document_name="Bộ luật Lao động 45/2019/QH14 (VBHN 18/2026)",
            document_number="45/2019/QH14",
            domain="lao_dong",
            article="Điều 26",
            content=(
                "Điều 26 Bộ luật Lao động 45/2019/QH14 quy định tiền lương trong thời gian thử việc "
                "ít nhất phải bằng 85% mức lương của công việc đó."
            ),
        ),
    ]


def test_extract_citations_handles_vietnamese_legal_formats():
    text = (
        "Theo Điểm a khoản 2 Điều 6 Nghị định 168/2024/NĐ-CP [GT06] [Nguồn 1] "
        "và Điều 309, 317 Bộ luật Dân sự 91/2015/QH13 [DS01] [Nguồn 2]."
    )
    extracted = CitationValidator.extract_citations(text)
    assert "[Nguồn 1]" in extracted
    assert "[Nguồn 2]" in extracted
    assert "[GT06]" in extracted
    assert "[DS01]" in extracted
    assert any("Điều 6" in item for item in extracted)
    assert "168/2024/NĐ-CP" in extracted
    assert "91/2015/QH13" in extracted


def test_validate_passes_when_claims_and_citations_match_sources():
    validator = CitationValidator()
    chunks = _sample_chunks()
    generation = (
        "- Theo Điều 21 Bộ luật Dân sự 91/2015/QH13 [DS01] [Nguồn 1]: "
        "người từ đủ 6 tuổi đến chưa đủ 15 tuổi khi xác lập giao dịch dân sự "
        "phải được người đại diện theo pháp luật đồng ý."
    )

    result = validator.validate(generation, chunks)
    assert result.is_valid is True
    assert result.status == "VALID"
    assert result.unsupported_claims == []
    assert result.invalid_citations == []
    assert result.citation_accuracy == 1.0

    structured = validator.build_structured_citations(generation, chunks, result)
    assert len(structured) == 1
    assert structured[0].document_name == "Bộ luật Dân sự 91/2015/QH13"
    assert structured[0].validation_status == "VALID"
    backend_dict = structured[0].to_backend_citation()
    assert set(backend_dict.keys()) == {
        "document_name",
        "document_number",
        "article",
        "clause",
        "point",
        "url",
        "excerpt",
        "validation_status",
    }


def test_validate_detects_out_of_range_source_index():
    validator = CitationValidator()
    chunks = _sample_chunks()[:1]
    generation = "Theo Điều 21 Bộ luật Dân sự [Nguồn 5], giao dịch cần cha mẹ đồng ý."

    result = validator.validate(generation, chunks)
    assert result.is_valid is False
    assert result.status == "INVALID"
    assert any("[Nguồn 5]" in item for item in result.invalid_citations)


def test_validate_detects_fabricated_article_and_law():
    validator = CitationValidator()
    chunks = _sample_chunks()
    generation = (
        "Theo Điều 999 Bộ luật Hình sự 100/2015/QH13 [Nguồn 1], "
        "hành vi này bị xử phạt tù giam."
    )

    result = validator.validate(generation, chunks)
    assert result.is_valid is False
    assert result.status == "INVALID"
    assert any("Điều 999" in item for item in result.invalid_citations)
    assert len(result.suggested_queries) >= 1


def test_validate_detects_cross_document_misattribution():
    validator = CitationValidator()
    chunks = _sample_chunks()
    # Điều 21 thuộc DS01 (Dân sự), nhưng gán cho GT06 (Nghị định 168/2024/NĐ-CP)
    generation = (
        "Theo Điều 21 Nghị định 168/2024/NĐ-CP [GT06] [Nguồn 2], "
        "người chưa đủ 15 tuổi khi mua hàng phải có người đại diện đồng ý."
    )

    result = validator.validate(generation, chunks)
    assert result.is_valid is False
    assert result.status == "INVALID"
    assert any(v.issue_type == "WRONG_ARTICLE_OR_LAW" for v in result.claim_verifications)


def test_validate_detects_numeric_misattribution():
    validator = CitationValidator()
    chunks = _sample_chunks()
    # Nguồn LD01 Điều 26 ghi ít nhất 85%, câu trả lời bịa là 50%
    generation = (
        "Theo Điều 26 Bộ luật Lao động 45/2019/QH14 [LD01] [Nguồn 3]: "
        "tiền lương thử việc chỉ cần đạt 50% mức lương chính thức của công việc."
    )

    result = validator.validate(generation, chunks)
    assert result.is_valid is False
    assert result.status == "INVALID"
    assert any(v.issue_type == "MISATTRIBUTED_QUOTE" for v in result.claim_verifications)


def test_validate_detects_uncited_claim_and_partial_validity():
    validator = CitationValidator()
    chunks = _sample_chunks()
    generation = (
        "- Theo Điều 21 Bộ luật Dân sự 91/2015/QH13 [DS01] [Nguồn 1]: "
        "người chưa đủ 15 tuổi cần người đại diện theo pháp luật đồng ý.\n"
        "- Ngoài ra người bán điện thoại còn bị phạt tiền hành chính 50 triệu đồng."
    )

    result = validator.validate(generation, chunks)
    assert result.is_valid is False
    assert result.status == "PARTIALLY_VALID"
    assert len(result.supported_claims) == 1
    assert len(result.unsupported_claims) == 1


def test_validate_detects_missing_2026_amendment():
    validator = CitationValidator()
    gt06_chunk = LegalDocumentChunk(
        chunk_id="GT06_Dieu13",
        doc_code="GT06",
        document_name="Nghị định 168/2024/NĐ-CP",
        document_number="168/2024/NĐ-CP",
        domain="giao_thong",
        article="Điều 13",
        content="Điều 13 Nghị định 168/2024/NĐ-CP quy định xử phạt vi phạm về biển số xe.",
    )
    generation = (
        "Theo Điều 13 Nghị định 168/2024/NĐ-CP [GT06] [Nguồn 1], "
        "xe ô tô che lấp biển số bị xử phạt theo nghị định này."
    )

    result = validator.validate(
        generation,
        [gt06_chunk],
        question="Lưu hành xe có biển số bị che lấp bị xử phạt theo quy định sửa đổi 2026 nào?",
    )
    assert result.is_valid is False
    assert any("238/2026" in q for q in result.suggested_queries)


def test_validate_handles_empty_documents_and_langchain_documents():
    validator = CitationValidator()
    empty_res = validator.validate("Theo Điều 21, hợp đồng vô hiệu.", [])
    assert empty_res.is_valid is False
    assert empty_res.status == "INVALID"

    lc_doc = Document(
        page_content="Điều 21 Bộ luật Dân sự 91/2015/QH13 quy định người 14 tuổi cần người đại diện đồng ý.",
        metadata={
            "chunk_id": "DS01_Dieu21",
            "doc_code": "DS01",
            "source": "Bộ luật Dân sự 91/2015/QH13",
            "document_number": "91/2015/QH13",
            "article": "Điều 21",
        },
    )
    gen = "Theo Điều 21 Bộ luật Dân sự 91/2015/QH13 [DS01] [Nguồn 1], người 14 tuổi cần người đại diện đồng ý."
    res_lc = validator.validate(gen, [lc_doc])
    assert res_lc.is_valid is True


def test_llm_semantic_validator_can_reject_subtle_distortion():
    validator = CitationValidator(llm=_RejectingSemanticLLM())
    chunks = _sample_chunks()[:1]
    generation = (
        "Theo Điều 21 Bộ luật Dân sự 91/2015/QH13 [DS01] [Nguồn 1]: "
        "người từ đủ 6 tuổi đến chưa đủ 15 tuổi giao dịch cần người đại diện đồng ý."
    )
    result = validator.validate(generation, chunks, strict_llm=True)
    assert result.is_valid is False
    assert any("LLM Validator" in msg for msg in result.missing_aspects)


def test_validate_distinguishes_phan_zero_vs_attached_phan_one():
    validator = CitationValidator()
    chunk_main = LegalDocumentChunk(
        chunk_id="06_2026_tt_d4_p0",
        doc_code="GD02",
        document_name="Thông tư 06/2026/TT-BGDĐT",
        document_number="06/2026/TT-BGDĐT",
        domain="giao_duc",
        article="Điều 4",
        phan=0,
        ten_phan="",
        content="Điều 4 Thông tư 06/2026/TT-BGDĐT quy định trách nhiệm tổ chức thực hiện của các sở giáo dục.",
    )
    chunk_attached = LegalDocumentChunk(
        chunk_id="06_2026_tt_d4_p1",
        doc_code="GD02",
        document_name="Quy chế tuyển sinh kèm Thông tư 06/2026/TT-BGDĐT",
        document_number="06/2026/TT-BGDĐT",
        domain="giao_duc",
        article="Điều 4",
        phan=1,
        ten_phan="Quy chế tuyển sinh đại học",
        content="Điều 4 Quy chế kèm theo Thông tư 06/2026/TT-BGDĐT quy định yêu cầu chung đối với phương thức xét tuyển.",
    )

    bad_gen = (
        "Theo Điều 4 phần 1 Quy chế kèm theo Thông tư 06/2026/TT-BGDĐT [Nguồn 1]: "
        "trách nhiệm tổ chức thực hiện thuộc các sở giáo dục."
    )
    res_bad = validator.validate(bad_gen, [chunk_main, chunk_attached])
    assert res_bad.is_valid is False
    assert any(v.issue_type == "WRONG_ARTICLE_OR_LAW" for v in res_bad.claim_verifications)

    good_gen = (
        "Theo Điều 4 phần 1 Quy chế kèm theo Thông tư 06/2026/TT-BGDĐT [Nguồn 2]: "
        "yêu cầu chung đối với phương thức xét tuyển được quy định rõ."
    )
    res_good = validator.validate(good_gen, [chunk_main, chunk_attached])
    assert res_good.is_valid is True
    assert res_good.citations[0].phan == 1 if hasattr(res_good, "citations") else True
