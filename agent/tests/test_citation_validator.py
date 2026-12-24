"""Unit tests cho Citation Validator (Issue #5)."""

from __future__ import annotations

from langchain_core.documents import Document

from agent.citation_validator import CitationValidator
from agent.llm import BaseLLMClient
from agent.schemas import LegalDocumentChunk
from agent.text_utils import extract_article_refs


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


def _q5_chunks() -> list[LegalDocumentChunk]:
    return [
        LegalDocumentChunk(
            chunk_id="73_2025_qh15_d23_c1",
            document_name="Luật 73/2025/QH15",
            document_number="73/2025/QH15",
            domain="giao_duc",
            article="Điều 23",
            trich_dan="Điều 23 khoản 1-4, Luật 73/2025/QH15",
            metadata={
                "van_ban": "Luật 73/2025/QH15",
                "ten_van_ban": "LUẬT NHÀ GIÁO",
                "so_hieu": "73/2025/QH15",
            },
            content=(
                "1. Tiền lương và phụ cấp đối với nhà giáo ở cơ sở giáo dục công lập: "
                "a) Lương của nhà giáo được xếp cao nhất trong hệ thống thang bậc lương hành chính sự nghiệp; "
                "b) Phụ cấp ưu đãi nghề và phụ cấp khác theo tính chất công việc, theo vùng."
            ),
        ),
        LegalDocumentChunk(
            chunk_id="248_2025_qh15_d2_c2",
            doc_code="GD07",
            document_name="Nghị quyết 248/2025/QH15",
            document_number="248/2025/QH15",
            domain="giao_duc",
            article="Điều 2",
            clause="Khoản 2",
            trich_dan="Điều 2 khoản 2, Nghị quyết 248/2025/QH15",
            metadata={
                "van_ban": "Nghị quyết 248/2025/QH15",
                "ten_van_ban": "CƠ CHẾ, CHÍNH SÁCH ĐẶC THÙ PHÁT TRIỂN GIÁO DỤC",
                "so_hieu": "248/2025/QH15",
            },
            content=(
                "2. Phụ cấp ưu đãi nghề đối với cơ sở giáo dục mầm non, giáo dục phổ thông công lập "
                "với mức tối thiểu 70% đối với giáo viên, tối thiểu 30% đối với nhân viên và 100% đối với "
                "giáo viên công tác tại khu vực biên giới, hải đảo, vùng đồng bào dân tộc thiểu số và miền núi."
            ),
        ),
        LegalDocumentChunk(
            chunk_id="43_2019_qh14_d66a_c3",
            doc_code="GD01",
            document_name="Luật 43/2019/QH14",
            document_number="43/2019/QH14",
            domain="giao_duc",
            article="Điều 66a",
            trich_dan="Điều 66a khoản 2-3, Luật 43/2019/QH14",
            metadata={
                "van_ban": "Luật 43/2019/QH14",
                "ten_van_ban": "LUẬT GIÁO DỤC",
                "so_hieu": "43/2019/QH14",
            },
            content=(
                "2. d) Cán bộ quản lý cơ sở giáo dục công lập được hưởng chế độ phụ cấp ưu đãi nghề "
                "và các chế độ khác theo quy định của Chính phủ."
            ),
        ),
        LegalDocumentChunk(
            chunk_id="43_2019_qh14_d66b_c1",
            doc_code="GD01",
            document_name="Luật 43/2019/QH14",
            document_number="43/2019/QH14",
            domain="giao_duc",
            article="Điều 66b",
            trich_dan="Điều 66b khoản 1-4, Luật 43/2019/QH14",
            metadata={
                "van_ban": "Luật 43/2019/QH14",
                "ten_van_ban": "LUẬT GIÁO DỤC",
                "so_hieu": "43/2019/QH14",
            },
            content=(
                "1. Nhân sự hỗ trợ giáo dục trong cơ sở giáo dục công lập được hưởng phụ cấp ưu đãi nghề "
                "và các chế độ khác theo quy định của Chính phủ."
            ),
        ),
        LegalDocumentChunk(
            chunk_id="19_2023_qh15_d4",
            document_name="Luật Bảo vệ quyền lợi người tiêu dùng 19/2023/QH15",
            document_number="19/2023/QH15",
            domain="dan_su",
            article="Điều 4",
            content="Nguyên tắc bảo vệ quyền lợi người tiêu dùng trong giao dịch.",
        ),
    ]


def test_extract_and_validate_alphanumeric_articles_66a_66b():
    assert extract_article_refs("Điều 66a, 66b Luật Giáo dục 43/2019/QH14") == [
        "Điều 66a",
        "Điều 66b",
    ]
    assert extract_article_refs("Điều 66A") == ["Điều 66a"]

    validator = CitationValidator()
    chunks = _q5_chunks()[:4]
    # Tráo Điều 66a (cán bộ quản lý) sang [Nguồn 4] (Điều 66b - nhân sự hỗ trợ giáo dục)
    swapped = (
        "- Theo Điều 66a Luật Giáo dục 43/2019/QH14 [Nguồn 4], "
        "cán bộ quản lý cơ sở giáo dục công lập được hưởng phụ cấp ưu đãi nghề."
    )
    res_bad = validator.validate(swapped, chunks)
    assert res_bad.is_valid is False
    assert any(v.issue_type == "WRONG_ARTICLE_OR_LAW" for v in res_bad.claim_verifications)


def test_q5_validator_preserves_strict_rules_and_excludes_out_of_domain_citations():
    validator = CitationValidator()
    chunks = _q5_chunks()

    # 1. Không ép VALID khi có claim thiếu nguồn về định mức tiết dạy và chức danh nghề nghiệp
    gen_with_uncited = (
        "- Theo Điều 23 Luật Nhà giáo 73/2025/QH15 [Nguồn 1], lương nhà giáo được xếp cao nhất "
        "trong hệ thống thang bậc lương hành chính sự nghiệp.\n"
        "- Giáo viên trung học cơ sở có định mức tiết dạy là 19 tiết mỗi tuần.\n"
        "- Giáo viên phải đáp ứng tiêu chuẩn chức danh nghề nghiệp hạng II để hưởng hệ số lương cao hơn."
    )
    res_partial = validator.validate(gen_with_uncited, chunks[:4], question="Chế độ giáo viên trường phổ thông?")
    assert res_partial.is_valid is False
    assert res_partial.status == "PARTIALLY_VALID"
    assert len(res_partial.unsupported_claims) == 2

    # 2. Gán nhầm mức 30% của Nghị quyết 248/2025/QH15 cho Điều 66b Luật Giáo dục phải bị bắt lỗi
    wrong_pct = (
        "- Theo Điều 66b Luật Giáo dục 43/2019/QH14 [Nguồn 4], "
        "nhân sự hỗ trợ giáo dục được hưởng phụ cấp ưu đãi nghề tối thiểu 30%."
    )
    res_wrong_pct = validator.validate(wrong_pct, chunks[:4])
    assert res_wrong_pct.is_valid is False
    assert any(v.issue_type == "MISATTRIBUTED_QUOTE" for v in res_wrong_pct.claim_verifications)

    # 3. Câu trả lời tách rõ 3 đối tượng, đúng nguồn -> VALID
    good_q5 = (
        "- Đối với nhà giáo/giáo viên: theo Điều 23 Luật Nhà giáo 73/2025/QH15 [Nguồn 1], lương nhà giáo được xếp "
        "cao nhất trong hệ thống thang bậc lương hành chính sự nghiệp và hưởng phụ cấp ưu đãi nghề.\n"
        "- Đối với giáo viên và nhân viên tại cơ sở giáo dục phổ thông công lập: theo Khoản 2 Điều 2 "
        "Nghị quyết 248/2025/QH15 [Nguồn 2], mức phụ cấp ưu đãi nghề tối thiểu 70% đối với giáo viên, "
        "tối thiểu 30% đối với nhân viên và 100% đối với giáo viên vùng biên giới, hải đảo, miền núi.\n"
        "- Đối với cán bộ quản lý cơ sở giáo dục công lập: theo Điều 66a Luật Giáo dục 43/2019/QH14 [Nguồn 3], "
        "cán bộ quản lý được hưởng chế độ phụ cấp ưu đãi nghề theo quy định của Chính phủ.\n"
        "- Đối với nhân sự hỗ trợ giáo dục công lập: theo Điều 66b Luật Giáo dục 43/2019/QH14 [Nguồn 4], "
        "nhân sự hỗ trợ giáo dục được hưởng phụ cấp ưu đãi nghề theo quy định của Chính phủ."
    )
    res_good = validator.validate(good_q5, chunks, question="Chế độ giáo viên trường phổ thông?")
    assert res_good.is_valid is True
    assert res_good.status == "VALID"

    # 4. build_structured_citations với allowed_domains=["giao_duc"] không bao giờ đưa 19/2023/QH15 vào citations
    citations = validator.build_structured_citations(
        good_q5 + " [Nguồn 5]",
        chunks,
        res_good,
        allowed_domains=["giao_duc"],
    )
    doc_nums = {c.document_number for c in citations}
    assert "19/2023/QH15" not in doc_nums
    assert {"73/2025/QH15", "248/2025/QH15", "43/2019/QH14"} == doc_nums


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


def _retirement_chunks() -> list[LegalDocumentChunk]:
    return [
        LegalDocumentChunk(
            chunk_id="135_2020_nd_cp_d4_c1",
            doc_code="",
            document_name="Nghị định 135/2020/NĐ-CP",
            document_number="135/2020/NĐ-CP",
            domain="lao_dong",
            article="Điều 4",
            phan=0,
            trich_dan="Điều 4 khoản 1-2, Nghị định 135/2020/NĐ-CP",
            metadata={
                "van_ban": "Nghị định 135/2020/NĐ-CP",
                "ten_van_ban": "QUY ĐỊNH VỀ TUỔI NGHỈ HƯU",
                "so_hieu": "135/2020/NĐ-CP",
            },
            content=(
                "Tuổi nghỉ hưu của người lao động trong điều kiện lao động bình thường theo khoản 2 Điều 169 "
                "của Bộ luật Lao động được quy định cụ thể như sau: 1. Kể từ ngày 01 tháng 01 năm 2021, "
                "đủ 55 tuổi 04 tháng đối với lao động nữ; cứ mỗi năm tăng thêm 04 tháng đối với lao động nữ "
                "cho đến khi đủ 60 tuổi vào năm 2035. 2. Lộ trình điều chỉnh: 2026 | 57 tuổi."
            ),
        ),
        LegalDocumentChunk(
            chunk_id="135_2020_nd_cp_d5_c2",
            doc_code="",
            document_name="Nghị định 135/2020/NĐ-CP",
            document_number="135/2020/NĐ-CP",
            domain="lao_dong",
            article="Điều 5",
            phan=0,
            trich_dan="Điều 5 khoản 2, Nghị định 135/2020/NĐ-CP",
            metadata={
                "van_ban": "Nghị định 135/2020/NĐ-CP",
                "ten_van_ban": "QUY ĐỊNH VỀ TUỔI NGHỈ HƯU",
                "so_hieu": "135/2020/NĐ-CP",
            },
            content=(
                "2. Tuổi nghỉ hưu thấp nhất của người lao động quy định tại khoản 1 Điều này: "
                "lao động nữ năm 2026 | 52 tuổi."
            ),
        ),
        LegalDocumentChunk(
            chunk_id="45_2019_qh14_d169",
            doc_code="LD01",
            document_name="Bộ luật 45/2019/QH14",
            document_number="45/2019/QH14",
            domain="lao_dong",
            article="Điều 169",
            phan=0,
            trich_dan="Điều 169, Bộ luật 45/2019/QH14",
            metadata={
                "van_ban": "Bộ luật 45/2019/QH14",
                "ten_van_ban": "LAO ĐỘNG Bộ luật Lao động số 45/2019/QH14 ngày 20 tháng 11 năm 2019",
                "so_hieu": "45/2019/QH14",
            },
            content=(
                "1. Người lao động bảo đảm điều kiện về thời gian đóng bảo hiểm xã hội được hưởng lương hưu "
                "khi đủ tuổi nghỉ hưu. 2. Tuổi nghỉ hưu của người lao động trong điều kiện lao động bình thường "
                "được điều chỉnh theo lộ trình cho đến khi đủ 62 tuổi đối với lao động nam vào năm 2028 và đủ 60 tuổi "
                "đối với lao động nữ vào năm 2035."
            ),
        ),
    ]


def test_validate_ignores_markdown_headings_and_intro_sentences():
    validator = CitationValidator()
    chunks = _retirement_chunks()
    generation = (
        "### 1. Tuổi nghỉ hưu của lao động nữ năm 2026\n\n"
        "Dựa trên các tài liệu được cung cấp, dưới đây là quy định chi tiết:\n\n"
        "**Quy định chung**\n"
        "- Theo Điều 4 Nghị định 135/2020/NĐ-CP [Nguồn 1], trong điều kiện lao động bình thường, "
        "tuổi nghỉ hưu của lao động nữ năm 2026 là 57 tuổi.\n"
        "- Theo Khoản 2 Điều 5 Nghị định 135/2020/NĐ-CP [Nguồn 2], tuổi nghỉ hưu thấp nhất "
        "của lao động nữ năm 2026 là 52 tuổi.\n\n"
        "---\n"
        "*Lưu ý: Thông tin trên chỉ mang tính tham khảo.*"
    )
    result = validator.validate(generation, chunks, question="Tuổi nghỉ hưu của lao động nữ năm 2026?")
    assert result.is_valid is True
    assert result.status == "VALID"
    assert result.unsupported_claims == []
    assert len(result.supported_claims) == 2

    # Vẫn phải bắt được khẳng định pháp lý thiếu trích dẫn nằm trong câu trả lời Markdown
    with_uncited = (
        generation
        + "\n- Ngoài ra lao động nữ được thưởng thêm 50 triệu đồng khi nghỉ hưu đúng tuổi."
    )
    res_uncited = validator.validate(with_uncited, chunks)
    assert res_uncited.is_valid is False
    assert res_uncited.status == "PARTIALLY_VALID"
    assert len(res_uncited.unsupported_claims) == 1


def test_validate_handles_multi_doc_synthesis_and_grouped_source_tags():
    validator = CitationValidator()
    chunks = _retirement_chunks()

    # Tổng hợp đa văn bản với thẻ nguồn tách riêng ghép sát từng văn bản
    gen_paired = (
        "- Theo Khoản 2 Điều 169 Bộ luật Lao động 45/2019/QH14 [Nguồn 3] "
        "và Điều 4 Nghị định 135/2020/NĐ-CP [Nguồn 1], tuổi nghỉ hưu của lao động nữ "
        "trong điều kiện bình thường tăng đến đủ 60 tuổi vào năm 2035 và năm 2026 là 57 tuổi [2026]."
    )
    res_paired = validator.validate(gen_paired, chunks)
    assert res_paired.is_valid is True
    assert res_paired.status == "VALID"
    assert set(res_paired.claim_verifications[0].matched_chunk_ids) == {
        "45_2019_qh14_d169",
        "135_2020_nd_cp_d4_c1",
    }
    structured = validator.build_structured_citations(gen_paired, chunks, res_paired)
    assert {c.chunk_id for c in structured} == {
        "45_2019_qh14_d169",
        "135_2020_nd_cp_d4_c1",
    }

    # Hỗ trợ thẻ nguồn gộp [Nguồn 1, 3] do LLM sinh ra và bỏ qua năm [2026]
    gen_grouped = (
        "- Theo Điều 4 Nghị định 135/2020/NĐ-CP và Điều 169 Bộ luật Lao động 45/2019/QH14 [Nguồn 1, 3], "
        "tuổi nghỉ hưu lao động nữ năm [2026] là 57 tuổi và lộ trình đến đủ 60 tuổi vào năm 2035."
    )
    res_grouped = validator.validate(gen_grouped, chunks)
    assert res_grouped.is_valid is True
    assert res_grouped.status == "VALID"
    assert not any("2026" in item for item in res_grouped.invalid_citations)


def test_validate_prevents_cross_reference_source_misattribution():
    validator = CitationValidator()
    chunks = _retirement_chunks()

    # Đúng: Điều 169 Bộ luật Lao động không có [Nguồn X] phải khớp Nguồn 3 (45/2019/QH14), không khớp Nguồn 1 (NĐ 135)
    gen_no_idx = (
        "- Theo Khoản 2 Điều 169 Bộ luật Lao động, tuổi nghỉ hưu của lao động nữ "
        "được điều chỉnh đến đủ 60 tuổi vào năm 2035."
    )
    res_ok = validator.validate(gen_no_idx, chunks)
    assert res_ok.is_valid is True
    structured = validator.build_structured_citations(gen_no_idx, chunks, res_ok)
    assert [c.chunk_id for c in structured] == ["45_2019_qh14_d169"]

    # Sai: gán chéo [Nguồn 1] (NĐ 135 Điều 4) cho Điều 169 Bộ luật Lao động trong câu tổng hợp
    gen_swapped = (
        "- Theo Khoản 2 Điều 169 Bộ luật Lao động 45/2019/QH14 [Nguồn 1] "
        "và Điều 4 Nghị định 135/2020/NĐ-CP [Nguồn 3], tuổi nghỉ hưu của lao động nữ năm 2026 là 57 tuổi."
    )
    res_swapped = validator.validate(gen_swapped, chunks)
    assert res_swapped.is_valid is False
    assert any(v.issue_type == "WRONG_ARTICLE_OR_LAW" for v in res_swapped.claim_verifications)


def test_validate_does_not_merge_numbered_items_across_sources():
    validator = CitationValidator()
    chunks = _retirement_chunks()
    generation = (
        "1. Theo Điều 4 Nghị định 135/2020/NĐ-CP [Nguồn 1], tuổi nghỉ hưu lao động nữ năm 2026 là 57 tuổi.\n"
        "2. Lao động nữ làm việc trong điều kiện nặng nhọc năm 2026 được nghỉ hưu ở tuổi 52 tuổi."
    )
    result = validator.validate(generation, chunks)
    assert result.is_valid is False
    assert result.status == "PARTIALLY_VALID"
    assert len(result.supported_claims) == 1
    assert len(result.unsupported_claims) == 1


def _q5_chunks() -> list[LegalDocumentChunk]:
    return [
        LegalDocumentChunk(
            chunk_id="73_2025_qh15_d23_c1",
            document_name="Luật 73/2025/QH15",
            document_number="73/2025/QH15",
            domain="giao_duc",
            article="Điều 23",
            trich_dan="Điều 23 khoản 1-4, Luật 73/2025/QH15",
            metadata={
                "van_ban": "Luật 73/2025/QH15",
                "ten_van_ban": "LUẬT NHÀ GIÁO",
                "so_hieu": "73/2025/QH15",
            },
            content=(
                "1. Tiền lương và phụ cấp đối với nhà giáo ở cơ sở giáo dục công lập: "
                "a) Lương của nhà giáo được xếp cao nhất trong hệ thống thang bậc lương hành chính sự nghiệp; "
                "b) Phụ cấp ưu đãi nghề và phụ cấp khác theo tính chất công việc, theo vùng."
            ),
        ),
        LegalDocumentChunk(
            chunk_id="248_2025_qh15_d2_c2",
            doc_code="GD07",
            document_name="Nghị quyết 248/2025/QH15",
            document_number="248/2025/QH15",
            domain="giao_duc",
            article="Điều 2",
            clause="Khoản 2",
            trich_dan="Điều 2 khoản 2, Nghị quyết 248/2025/QH15",
            metadata={
                "van_ban": "Nghị quyết 248/2025/QH15",
                "ten_van_ban": "CƠ CHẾ, CHÍNH SÁCH ĐẶC THÙ PHÁT TRIỂN GIÁO DỤC",
                "so_hieu": "248/2025/QH15",
            },
            content=(
                "2. Phụ cấp ưu đãi nghề đối với cơ sở giáo dục mầm non, giáo dục phổ thông công lập "
                "với mức tối thiểu 70% đối với giáo viên, tối thiểu 30% đối với nhân viên và 100% đối với "
                "giáo viên công tác tại khu vực biên giới, hải đảo, vùng đồng bào dân tộc thiểu số và miền núi."
            ),
        ),
        LegalDocumentChunk(
            chunk_id="43_2019_qh14_d66a_c3",
            doc_code="GD01",
            document_name="Luật 43/2019/QH14",
            document_number="43/2019/QH14",
            domain="giao_duc",
            article="Điều 66a",
            trich_dan="Điều 66a khoản 2-3, Luật 43/2019/QH14",
            metadata={
                "van_ban": "Luật 43/2019/QH14",
                "ten_van_ban": "LUẬT GIÁO DỤC",
                "so_hieu": "43/2019/QH14",
            },
            content=(
                "2. d) Cán bộ quản lý cơ sở giáo dục công lập được hưởng chế độ phụ cấp ưu đãi nghề "
                "và các chế độ khác theo quy định của Chính phủ."
            ),
        ),
        LegalDocumentChunk(
            chunk_id="43_2019_qh14_d66b_c1",
            doc_code="GD01",
            document_name="Luật 43/2019/QH14",
            document_number="43/2019/QH14",
            domain="giao_duc",
            article="Điều 66b",
            trich_dan="Điều 66b khoản 1-4, Luật 43/2019/QH14",
            metadata={
                "van_ban": "Luật 43/2019/QH14",
                "ten_van_ban": "LUẬT GIÁO DỤC",
                "so_hieu": "43/2019/QH14",
            },
            content=(
                "1. Nhân sự hỗ trợ giáo dục trong cơ sở giáo dục công lập được hưởng phụ cấp ưu đãi nghề "
                "và các chế độ khác theo quy định của Chính phủ."
            ),
        ),
        LegalDocumentChunk(
            chunk_id="19_2023_qh15_d4",
            document_name="Luật Bảo vệ quyền lợi người tiêu dùng 19/2023/QH15",
            document_number="19/2023/QH15",
            domain="dan_su",
            article="Điều 4",
            content="Nguyên tắc bảo vệ quyền lợi người tiêu dùng trong giao dịch.",
        ),
    ]


def test_extract_and_validate_alphanumeric_articles_66a_66b():
    assert extract_article_refs("Điều 66a, 66b Luật Giáo dục 43/2019/QH14") == [
        "Điều 66a",
        "Điều 66b",
    ]
    assert extract_article_refs("Điều 66A") == ["Điều 66a"]

    validator = CitationValidator()
    chunks = _q5_chunks()[:4]
    # Tráo Điều 66a (cán bộ quản lý) sang [Nguồn 4] (Điều 66b - nhân sự hỗ trợ giáo dục)
    swapped = (
        "- Theo Điều 66a Luật Giáo dục 43/2019/QH14 [Nguồn 4], "
        "cán bộ quản lý cơ sở giáo dục công lập được hưởng phụ cấp ưu đãi nghề."
    )
    res_bad = validator.validate(swapped, chunks)
    assert res_bad.is_valid is False
    assert any(v.issue_type == "WRONG_ARTICLE_OR_LAW" for v in res_bad.claim_verifications)


def test_q5_validator_preserves_strict_rules_and_excludes_out_of_domain_citations():
    validator = CitationValidator()
    chunks = _q5_chunks()

    # 1. Không ép VALID khi có claim thiếu nguồn về định mức tiết dạy và chức danh nghề nghiệp
    gen_with_uncited = (
        "- Theo Điều 23 Luật Nhà giáo 73/2025/QH15 [Nguồn 1], lương nhà giáo được xếp cao nhất "
        "trong hệ thống thang bậc lương hành chính sự nghiệp.\n"
        "- Giáo viên trung học cơ sở có định mức tiết dạy là 19 tiết mỗi tuần.\n"
        "- Giáo viên phải đáp ứng tiêu chuẩn chức danh nghề nghiệp hạng II để hưởng hệ số lương cao hơn."
    )
    res_partial = validator.validate(gen_with_uncited, chunks[:4], question="Chế độ giáo viên trường phổ thông?")
    assert res_partial.is_valid is False
    assert res_partial.status == "PARTIALLY_VALID"
    assert len(res_partial.unsupported_claims) == 2

    # 2. Gán nhầm mức 30% của Nghị quyết 248/2025/QH15 cho Điều 66b Luật Giáo dục phải bị bắt lỗi
    wrong_pct = (
        "- Theo Điều 66b Luật Giáo dục 43/2019/QH14 [Nguồn 4], "
        "nhân sự hỗ trợ giáo dục được hưởng phụ cấp ưu đãi nghề tối thiểu 30%."
    )
    res_wrong_pct = validator.validate(wrong_pct, chunks[:4])
    assert res_wrong_pct.is_valid is False
    assert any(v.issue_type == "MISATTRIBUTED_QUOTE" for v in res_wrong_pct.claim_verifications)

    # 3. Câu trả lời tách rõ 3 đối tượng, đúng nguồn -> VALID
    good_q5 = (
        "- Đối với nhà giáo/giáo viên: theo Điều 23 Luật Nhà giáo 73/2025/QH15 [Nguồn 1], lương nhà giáo được xếp "
        "cao nhất trong hệ thống thang bậc lương hành chính sự nghiệp và hưởng phụ cấp ưu đãi nghề.\n"
        "- Đối với giáo viên và nhân viên tại cơ sở giáo dục phổ thông công lập: theo Khoản 2 Điều 2 "
        "Nghị quyết 248/2025/QH15 [Nguồn 2], mức phụ cấp ưu đãi nghề tối thiểu 70% đối với giáo viên, "
        "tối thiểu 30% đối với nhân viên và 100% đối với giáo viên vùng biên giới, hải đảo, miền núi.\n"
        "- Đối với cán bộ quản lý cơ sở giáo dục công lập: theo Điều 66a Luật Giáo dục 43/2019/QH14 [Nguồn 3], "
        "cán bộ quản lý được hưởng chế độ phụ cấp ưu đãi nghề theo quy định của Chính phủ.\n"
        "- Đối với nhân sự hỗ trợ giáo dục công lập: theo Điều 66b Luật Giáo dục 43/2019/QH14 [Nguồn 4], "
        "nhân sự hỗ trợ giáo dục được hưởng phụ cấp ưu đãi nghề theo quy định của Chính phủ."
    )
    res_good = validator.validate(good_q5, chunks, question="Chế độ giáo viên trường phổ thông?")
    assert res_good.is_valid is True
    assert res_good.status == "VALID"

    # 4. build_structured_citations với allowed_domains=["giao_duc"] không bao giờ đưa 19/2023/QH15 vào citations
    citations = validator.build_structured_citations(
        good_q5 + " [Nguồn 5]",
        chunks,
        res_good,
        allowed_domains=["giao_duc"],
    )
    doc_nums = {c.document_number for c in citations}
    assert "19/2023/QH15" not in doc_nums
    assert {"73/2025/QH15", "248/2025/QH15", "43/2019/QH14"} == doc_nums
