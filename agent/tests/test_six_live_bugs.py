"""Regression tests for the 6 live testing bugs assigned to TV2 (7c, 2a, 3a/3c, 10a, 8b/8c, 5b/7a)."""

from __future__ import annotations

from typing import Any

from agent.citation_validator import CitationValidator
from agent.llm import DeterministicLegalLLM
from agent.nodes import AgentNodes
from agent.retriever import BaseRetriever, MultiDocumentRetriever
from agent.schemas import LegalDocumentChunk


class _CaptureLLM(DeterministicLegalLLM):
    def __init__(self, reply: str = "Không đủ thông tin trong tài liệu để trả lời.") -> None:
        super().__init__()
        self.reply = reply
        self.last_system_prompt = ""
        self.last_user_prompt = ""

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        self.last_system_prompt = system_prompt
        self.last_user_prompt = user_prompt
        return self.reply


class _StubRetriever(BaseRetriever):
    def __init__(self, docs: list[LegalDocumentChunk]) -> None:
        self.docs = docs
        self.calls: list[tuple[str, dict[str, Any] | None]] = []

    def retrieve(
        self,
        query: str,
        top_k: int = 5,
        filters: dict[str, Any] | None = None,
    ) -> list[LegalDocumentChunk]:
        self.calls.append((query, filters))
        results = self.docs
        if filters:
            so_hieu = set(filters.get("so_hieu") or [])
            if so_hieu:
                results = [d for d in results if (d.document_number or "") in so_hieu]
        # Prefer chunks whose content matches query keywords to simulate retrieval ranking
        q_lower = query.lower()
        scored = sorted(
            results,
            key=lambda d: (
                -sum(1 for w in ("điều 7", "mô tô", "gắn máy", "ngược chiều") if w in f"{d.article} {d.topic} {d.content}".lower() and w in q_lower),
                -d.score,
            ),
        )
        return scored[:top_k]


def _chunk(
    chunk_id: str,
    *,
    doc_name: str,
    doc_number: str,
    doc_code: str,
    domain: str,
    article: str,
    clause: str = "",
    topic: str = "",
    content: str,
    score: float = 0.85,
) -> LegalDocumentChunk:
    return LegalDocumentChunk(
        chunk_id=chunk_id,
        document_name=doc_name,
        document_number=doc_number,
        doc_code=doc_code,
        domain=domain,
        article=article,
        clause=clause,
        topic=topic,
        content=content,
        score=score,
    )


def test_7c_long_chunk_not_truncated_at_1200() -> None:
    """7c: Source chunks up to 1.800 chars (e.g. Điều 230 BLDS = 1.540 chars) must not be truncated at 1.200."""
    tail_marker = "ĐOẠN_CUỐI_ĐIỀU_230_PHẢI_CÒN_NGUYÊN_VẸN."
    content = ("1. Người phát hiện tài sản do người khác đánh rơi, bỏ quên. " * 25) + tail_marker
    assert 1200 < len(content) <= 1800

    doc = _chunk(
        "91_2015_qh13_d230_c1",
        doc_name="Bộ luật Dân sự 2015",
        doc_number="91/2015/QH13",
        doc_code="DS01",
        domain="dan_su",
        article="Điều 230",
        clause="1-2",
        topic="Xác lập quyền sở hữu đối với tài sản do người khác đánh rơi, bỏ quên",
        content=content,
    )
    llm = _CaptureLLM(reply="Không đủ thông tin trong tài liệu để trả lời.")
    validator = CitationValidator(llm=DeterministicLegalLLM())
    nodes = AgentNodes(retriever=_StubRetriever([doc]), llm=llm, citation_validator=validator)
    nodes.generate_answer(
        {
            "question": "Nhặt được tài sản đánh rơi thì phải làm gì?",
            "documents": [doc],
            "issues": [],
            "retry_count": 0,
            "trace": [],
        }
    )
    assert tail_marker in llm.last_user_prompt
    assert "cắt cụt" in llm.last_system_prompt.lower()


def test_2a_passenger_count_mismatch_rejected() -> None:
    """2a: 'chở theo 2 người lớn (tổng 3 người trên xe)' must NOT validate 600k-800k / 'chở theo từ 03 người'."""
    d7_doc = _chunk(
        "168_2024_nd_cp_d7_c_multi",
        doc_name="Nghị định 168/2024/NĐ-CP",
        doc_number="168/2024/NĐ-CP",
        doc_code="GT06",
        domain="giao_thong",
        article="Điều 7",
        clause="2-3",
        topic="Xử phạt người điều khiển xe mô tô, xe gắn máy",
        content=(
            "2. Phạt tiền từ 400.000 đồng đến 600.000 đồng đối với hành vi:\n"
            "g) Chở theo 02 người trên xe, trừ trường hợp chở người bệnh đi cấp cứu.\n"
            "3. Phạt tiền từ 600.000 đồng đến 800.000 đồng đối với hành vi:\n"
            "b) Chở theo từ 03 người trở lên trên xe."
        ),
    )
    validator = CitationValidator(llm=DeterministicLegalLLM())
    question = "Xe máy chở theo 2 người lớn (tổng 3 người trên xe) bị phạt bao nhiêu tiền?"

    wrong = validator.validate(
        "- Theo Điểm b Khoản 3 Điều 7 Nghị định 168/2024/NĐ-CP [Nguồn 1]: "
        "Phạt tiền từ 600.000 đồng đến 800.000 đồng đối với hành vi chở theo từ 03 người trở lên trên xe.",
        [d7_doc],
        question=question,
    )
    assert not wrong.is_valid
    assert any("chở theo 02 người" in a.lower() for a in wrong.missing_aspects)

    right = validator.validate(
        "- Theo Điểm g Khoản 2 Điều 7 Nghị định 168/2024/NĐ-CP [Nguồn 1]: "
        "Phạt tiền từ 400.000 đồng đến 600.000 đồng đối với hành vi chở theo 02 người trên xe.",
        [d7_doc],
        question=question,
    )
    assert right.is_valid


def test_3a_3c_motorbike_disambiguates_dieu7_over_dieu8_dieu9() -> None:
    """3a, 3c: Motorbike queries prioritize Điều 7 and reject Điều 8 (xe máy chuyên dùng) / Điều 9 (xe đạp)."""
    d7 = _chunk(
        "168_d7",
        doc_name="Nghị định 168/2024/NĐ-CP",
        doc_number="168/2024/NĐ-CP",
        doc_code="GT06",
        domain="giao_thong",
        article="Điều 7",
        clause="7",
        topic="Xử phạt người điều khiển xe mô tô, xe gắn máy vi phạm quy tắc giao thông đường bộ",
        content="7. Phạt tiền từ 4.000.000 đồng đến 6.000.000 đồng đối với hành vi: a) Đi ngược chiều của đường một chiều.",
        score=0.72,
    )
    d8 = _chunk(
        "168_d8",
        doc_name="Nghị định 168/2024/NĐ-CP",
        doc_number="168/2024/NĐ-CP",
        doc_code="GT06",
        domain="giao_thong",
        article="Điều 8",
        clause="6",
        topic="Xử phạt người điều khiển xe máy chuyên dùng vi phạm quy tắc giao thông đường bộ",
        content="6. Phạt tiền từ 6.000.000 đồng đến 8.000.000 đồng đối với hành vi đi ngược chiều của đường một chiều.",
        score=0.91,
    )
    d9 = _chunk(
        "168_d9",
        doc_name="Nghị định 168/2024/NĐ-CP",
        doc_number="168/2024/NĐ-CP",
        doc_code="GT06",
        domain="giao_thong",
        article="Điều 9",
        clause="3",
        topic="Xử phạt người điều khiển xe đạp, xe đạp máy vi phạm quy tắc giao thông đường bộ",
        content="3. Phạt tiền từ 300.000 đồng đến 400.000 đồng đối với hành vi đi ngược chiều của đường một chiều.",
        score=0.89,
    )

    retriever = MultiDocumentRetriever(
        base_retriever=_StubRetriever([d8, d9, d7]),
        enable_amendment_expansion=False,
    )
    question = "Điều khiển xe máy đi ngược chiều trên đường một chiều bị xử phạt thế nào?"
    selected, _ = retriever.retrieve_for_issues(question, [], top_k=3)
    assert any(c.article == "Điều 7" for c in selected)
    assert all(c.article not in {"Điều 8", "Điều 9"} for c in selected)

    validator = CitationValidator(llm=DeterministicLegalLLM())
    bad_d8 = validator.validate(
        "- Theo Khoản 6 Điều 8 Nghị định 168/2024/NĐ-CP [Nguồn 1]: "
        "Phạt tiền từ 6.000.000 đồng đến 8.000.000 đồng đối với hành vi đi ngược chiều của đường một chiều.",
        [d8],
        question=question,
    )
    assert not bad_d8.is_valid
    assert any("xe máy chuyên dùng" in a.lower() for a in bad_d8.missing_aspects)

    bad_d9 = validator.validate(
        "- Theo Khoản 3 Điều 9 Nghị định 168/2024/NĐ-CP [Nguồn 1]: "
        "Phạt tiền từ 300.000 đồng đến 400.000 đồng đối với hành vi đi ngược chiều của đường một chiều.",
        [d9],
        question=question,
    )
    assert not bad_d9.is_valid

    good_d7 = validator.validate(
        "- Theo Khoản 7 Điều 7 Nghị định 168/2024/NĐ-CP [Nguồn 1]: "
        "Phạt tiền từ 4.000.000 đồng đến 6.000.000 đồng đối với hành vi đi ngược chiều của đường một chiều.",
        [d7],
        question=question,
    )
    assert good_d7.is_valid


def test_10a_internal_body_cross_reference_not_falsely_rejected() -> None:
    """10a: Verbatim internal cross-refs inside TT 56/2026 Điều 14 & 15 ('tại khoản 3 Điều 3 của Quy chế này') must pass."""
    d14 = _chunk(
        "56_2026_tt_bgddt_d14_p1_c1",
        doc_name="Thông tư 56/2026/TT-BGDĐT",
        doc_number="56/2026/TT-BGDĐT",
        doc_code="GD01",
        domain="giao_duc",
        article="Điều 14",
        clause="1-3",
        topic="Xử lý kết quả học tập theo tín chỉ",
        content=(
            "2. Sinh viên bị buộc thôi học khi vi phạm một trong các trường hợp sau:\n"
            "a) Số lần cảnh báo học tập hoặc mức cảnh báo học tập vượt quá giới hạn theo quy định của cơ sở đào tạo;\n"
            "b) Thời gian học tập vượt quá thời gian đào tạo tối đa theo quy định tại khoản 3 Điều 3 của Quy chế này."
        ),
    )
    validator = CitationValidator(llm=DeterministicLegalLLM())
    question = "Sinh viên đại học bị buộc thôi học trong những trường hợp nào?"

    # Tag [Nguồn 1] at the end of sentence (no colon header)
    ok = validator.validate(
        "- Theo Khoản 2 Điều 14 Thông tư 56/2026/TT-BGDĐT, sinh viên bị buộc thôi học khi thời gian học tập "
        "vượt quá thời gian đào tạo tối đa theo quy định tại khoản 3 Điều 3 của Quy chế này [Nguồn 1].",
        [d14],
        question=question,
    )
    assert ok.is_valid, ok.reason

    # Fabricated cross-reference NOT present in chunk content must STILL fail
    bad = validator.validate(
        "- Theo Khoản 2 Điều 14 Thông tư 56/2026/TT-BGDĐT, sinh viên bị buộc thôi học khi vi phạm "
        "theo quy định tại khoản 9 Điều 99 của Quy chế này [Nguồn 1].",
        [d14],
        question=question,
    )
    assert not bad.is_valid

    # Generic institutional phrase ("Quy chế của cơ sở đào tạo") must not be treated as a missing statute title
    d14_inst = _chunk(
        "56_2026_tt_bgddt_d14_p1_c1",
        doc_name="Thông tư 56/2026/TT-BGDĐT",
        doc_number="56/2026/TT-BGDĐT",
        doc_code="GD03",
        domain="giao_duc",
        article="Điều 14",
        clause="1-3",
        topic="Xử lý kết quả học tập theo tín chỉ",
        content=(
            d14.content
            + "\n3. Quy chế của cơ sở đào tạo quy định cụ thể số lần cảnh báo học tập và quy trình buộc thôi học."
        ),
    )
    ok_inst = validator.validate(
        "- Theo Khoản 3 Điều 14 Thông tư 56/2026/TT-BGDĐT [Nguồn 1]: "
        "Quy chế của cơ sở đào tạo quy định cụ thể số lần cảnh báo học tập và quy trình buộc thôi học.",
        [d14_inst],
        question=question,
    )
    assert ok_inst.is_valid, ok_inst.reason


def test_8b_8c_invented_exception_clauses_rejected() -> None:
    """8b, 8c: Reject invented exception clauses ('trừ khi đã được công chứng', 'mà không có hành động xác nhận lại')."""
    d629 = _chunk(
        "91_2015_qh13_d629_c1",
        doc_name="Bộ luật Dân sự 2015",
        doc_number="91/2015/QH13",
        doc_code="DS01",
        domain="dan_su",
        article="Điều 629",
        clause="1-2",
        topic="Di chúc miệng",
        content=(
            "1. Trường hợp tính mạng một người bị cái chết đe dọa và không thể lập di chúc bằng văn bản "
            "thì có thể lập di chúc miệng.\n"
            "2. Sau 03 tháng, kể từ thời điểm di chúc miệng mà người lập di chúc còn sống, minh mẫn, sáng suốt "
            "thì di chúc miệng mặc nhiên bị huỷ bỏ."
        ),
    )
    validator = CitationValidator(llm=DeterministicLegalLLM())
    question = "Di chúc miệng có hiệu lực không?"

    bad_notary = validator.validate(
        "- Theo Khoản 2 Điều 629 Bộ luật Dân sự 2015 [Nguồn 1]: Sau 03 tháng mà người lập còn sống, minh mẫn "
        "thì di chúc miệng mặc nhiên bị hủy bỏ, trừ khi đã được công chứng.",
        [d629],
        question=question,
    )
    assert not bad_notary.is_valid
    assert any("ngoại lệ" in a.lower() for a in bad_notary.missing_aspects)

    bad_confirm = validator.validate(
        "- Theo Khoản 2 Điều 629 Bộ luật Dân sự 2015 [Nguồn 1]: Sau 03 tháng mà người lập còn sống, minh mẫn "
        "thì di chúc miệng mặc nhiên bị hủy bỏ mà không có hành động xác nhận lại.",
        [d629],
        question=question,
    )
    assert not bad_confirm.is_valid

    # Real exception that IS present in source must pass
    src_with_exc = _chunk(
        "168_d7_g",
        doc_name="Nghị định 168/2024/NĐ-CP",
        doc_number="168/2024/NĐ-CP",
        doc_code="GT06",
        domain="giao_thong",
        article="Điều 7",
        clause="2",
        topic="Xử phạt người điều khiển xe mô tô",
        content=(
            "2. Phạt tiền từ 400.000 đồng đến 600.000 đồng đối với hành vi chở theo 02 người trên xe, "
            "trừ trường hợp chở người bệnh đi cấp cứu."
        ),
    )
    ok_real_exc = validator.validate(
        "- Theo Khoản 2 Điều 7 Nghị định 168/2024/NĐ-CP [Nguồn 1]: Phạt tiền từ 400.000 đồng đến 600.000 đồng "
        "đối với hành vi chở theo 02 người trên xe, trừ trường hợp chở người bệnh đi cấp cứu.",
        [src_with_exc],
    )
    assert ok_real_exc.is_valid, ok_real_exc.reason


def test_5b_7a_multi_clause_chunk_wrong_clause_number_rejected() -> None:
    """5b, 7a: Catch wrong clause number inside multi-clause chunks (Điều 230 BLDS, Điều 55 NĐ 145/2020)."""
    d230 = _chunk(
        "91_2015_qh13_d230_c1",
        doc_name="Bộ luật Dân sự 2015",
        doc_number="91/2015/QH13",
        doc_code="DS01",
        domain="dan_su",
        article="Điều 230",
        clause="1-2",
        topic="Xác lập quyền sở hữu đối với tài sản do người khác đánh rơi, bỏ quên",
        content=(
            "1. Người phát hiện tài sản do người khác đánh rơi, bỏ quên mà không biết địa chỉ của người đánh rơi "
            "thì phải thông báo hoặc giao nộp cho Uỷ ban nhân dân cấp xã hoặc công an cấp xã nơi gần nhất "
            "để thông báo công khai cho chủ sở hữu biết mà nhận lại.\n"
            "2. Sau 01 năm, kể từ ngày thông báo công khai về tài sản do người khác đánh rơi mà không xác định "
            "được chủ sở hữu thì tài sản có giá trị nhỏ hơn hoặc bằng mười lần mức lương cơ sở thuộc quyền sở hữu của người nhặt được."
        ),
    )
    d55 = _chunk(
        "145_2020_nd_cp_d55_c_all",
        doc_name="Nghị định 145/2020/NĐ-CP",
        doc_number="145/2020/NĐ-CP",
        doc_code="LD02",
        domain="lao_dong",
        article="Điều 55",
        clause="1-2",
        topic="Tiền lương làm thêm giờ",
        content=(
            "1. Đối với người lao động hưởng lương theo thời gian, được trả lương làm thêm giờ theo công thức "
            "tiền lương giờ thực trả nhân mức ít nhất 150% hoặc 200% hoặc 300% nhân số giờ làm thêm.\n"
            "2. Đối với người lao động hưởng lương theo sản phẩm, được trả lương làm thêm giờ bằng đơn giá "
            "tiền lương sản phẩm của ngày làm việc bình thường nhân mức ít nhất 150% hoặc 200% hoặc 300% nhân số sản phẩm làm thêm."
        ),
    )
    validator = CitationValidator(llm=DeterministicLegalLLM())

    # 7a wrong: cites Khoản 2 for UBND cấp xã handover (actually Khoản 1)
    bad_7a = validator.validate(
        "- Theo Khoản 2 Điều 230 Bộ luật Dân sự 2015 [Nguồn 1]: Người không biết địa chỉ người đánh rơi phải "
        "thông báo hoặc giao nộp cho Ủy ban nhân dân cấp xã hoặc công an cấp xã nơi gần nhất để thông báo công khai.",
        [d230],
    )
    assert not bad_7a.is_valid
    assert any("khoản 1" in a.lower() for a in bad_7a.missing_aspects)

    # 7a right: cites Khoản 1
    good_7a = validator.validate(
        "- Theo Khoản 1 Điều 230 Bộ luật Dân sự 2015 [Nguồn 1]: Người không biết địa chỉ người đánh rơi phải "
        "thông báo hoặc giao nộp cho Ủy ban nhân dân cấp xã hoặc công an cấp xã nơi gần nhất để thông báo công khai.",
        [d230],
    )
    assert good_7a.is_valid, good_7a.reason

    # 5b wrong: cites Khoản 1 for lương theo sản phẩm (actually Khoản 2)
    bad_5b = validator.validate(
        "- Theo Khoản 1 Điều 55 Nghị định 145/2020/NĐ-CP [Nguồn 1]: Người lao động hưởng lương theo sản phẩm "
        "được trả lương làm thêm giờ bằng đơn giá tiền lương sản phẩm nhân số sản phẩm làm thêm.",
        [d55],
    )
    assert not bad_5b.is_valid
    assert any("khoản 2" in a.lower() for a in bad_5b.missing_aspects)

    # 5b right: cites Khoản 2
    good_5b = validator.validate(
        "- Theo Khoản 2 Điều 55 Nghị định 145/2020/NĐ-CP [Nguồn 1]: Người lao động hưởng lương theo sản phẩm "
        "được trả lương làm thêm giờ bằng đơn giá tiền lương sản phẩm nhân số sản phẩm làm thêm.",
        [d55],
    )
    assert good_5b.is_valid, good_5b.reason
