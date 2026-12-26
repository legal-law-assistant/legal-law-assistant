"""Unit tests cho Multi-document Retrieval và RAG integration (Issue #4)."""

from __future__ import annotations

from types import SimpleNamespace

from langchain_core.documents import Document

from agent.config import AgentConfig
from agent.retriever import (
    BaseRetriever,
    InMemoryLegalRetriever,
    MultiDocumentRetriever,
    QdrantRAGRetriever,
    RagCallableAdapter,
)
from agent.schemas import LegalDocumentChunk, LegalIssue


def test_in_memory_retriever_finds_exact_article_across_domains():
    retriever = InMemoryLegalRetriever()

    ds_hits = retriever.retrieve("Điều 328 đặt cọc mua nhà từ chối giao kết", top_k=3)
    assert ds_hits
    assert ds_hits[0].doc_code == "DS01"
    assert "328" in (ds_hits[0].article or "")

    gt_hits = retriever.retrieve("Điểm a khoản 2 Điều 6 Nghị định 168/2024/NĐ-CP chuyển làn", top_k=3)
    assert gt_hits
    assert gt_hits[0].doc_code == "GT06"

    gd_hits = retriever.retrieve("sinh viên tích lũy đủ tín chỉ chưa đạt chuẩn đầu ra tốt nghiệp", top_k=3)
    assert gd_hits
    assert gd_hits[0].doc_code == "GD03"

    ld_hits = retriever.retrieve("mức lương thử việc 70% công việc có phù hợp không", top_k=3)
    assert ld_hits
    assert ld_hits[0].doc_code == "LD01"


def test_multi_document_retriever_gathers_multiple_sources_and_amendments():
    multi = MultiDocumentRetriever(top_k=6, per_issue_k=3, enable_amendment_expansion=True)

    issues = [
        LegalIssue(
            issue_id="issue_1",
            description="Căn hộ đang xây dựng là tài sản hình thành trong tương lai",
            domain="dan_su",
            sub_query="căn hộ đang xây dựng tài sản hình thành trong tương lai Điều 108",
            target_doc_codes=["DS01"],
        ),
        LegalIssue(
            issue_id="issue_2",
            description="Dùng căn hộ đang xây dựng bảo đảm và phân biệt tiền đặt cọc hay trả trước",
            domain="dan_su",
            sub_query="biện pháp bảo đảm tài sản hình thành trong tương lai tiền trả trước Nghị định 21/2021",
            target_doc_codes=["DS04"],
        ),
    ]
    question = (
        "Mua căn hộ đang xây dựng, chuyển tiền trước không ghi rõ đặt cọc hay trả trước "
        "và dùng căn hộ làm tài sản bảo đảm."
    )
    docs, evidence_by_issue = multi.retrieve_for_issues(question=question, issues=issues)

    doc_codes = {d.doc_code for d in docs}
    assert "DS01" in doc_codes
    assert "DS04" in doc_codes
    assert "issue_1" in evidence_by_issue
    assert "issue_2" in evidence_by_issue


def test_multi_document_retriever_expands_2026_amendment_automatically():
    multi = MultiDocumentRetriever(top_k=5, per_issue_k=3, enable_amendment_expansion=True)
    issues = [
        LegalIssue(
            issue_id="issue_1",
            description="Xử phạt che lấp biển số và rơi vãi đất đá",
            domain="giao_thong",
            sub_query="Nghị định 168/2024 biển số bị che lấp",
            target_doc_codes=["GT06"],
        )
    ]
    docs, _ = multi.retrieve_for_issues(
        question="Lưu hành xe ô tô có biển số bị che lấp bị xử phạt theo quy định nào?",
        issues=issues,
    )
    doc_codes = {d.doc_code for d in docs}
    assert "GT07" in doc_codes


def test_rag_callable_adapter_supports_dict_and_langchain_documents():
    def fake_rag_module(query: str, top_k: int = 5, filters=None):
        return [
            {
                "chunk_id": "custom_1",
                "doc_code": "LD01",
                "document_name": "Bộ luật Lao động 45/2019/QH14",
                "article": "Điều 35",
                "content": "Người lao động hợp đồng không xác định thời hạn báo trước ít nhất 45 ngày.",
                "score": 0.91,
            },
            (
                Document(
                    page_content="Điều 38 Luật Việc làm 74/2025/QH15 quy định điều kiện hưởng trợ cấp thất nghiệp.",
                    metadata={
                        "chunk_id": "custom_2",
                        "doc_code": "LD03",
                        "source": "Luật Việc làm 74/2025/QH15",
                        "article": "Điều 38",
                    },
                ),
                0.84,
            ),
        ]

    adapter = RagCallableAdapter(fake_rag_module)
    results = adapter.retrieve("nghỉ việc hưởng trợ cấp thất nghiệp", top_k=2)
    assert len(results) == 2
    assert results[0].doc_code == "LD01"
    assert results[1].doc_code == "LD03"
    assert results[1].score == 0.84


def test_rag_callable_adapter_supports_tim_kiem_vietnamese_schema():
    def fake_tim_kiem(cau_hoi: str, k: int = 5, linh_vuc: str | None = None):
        return [
            {
                "chunk_id": "168_2024_nd_cp_d7_c1",
                "van_ban": "Nghị định 168/2024/NĐ-CP",
                "so_hieu": "168/2024/NĐ-CP",
                "linh_vuc": linh_vuc or "giao_thong",
                "dieu": "7",
                "khoan": "2",
                "diem": "h-k",
                "phan": 0,
                "ten_phan": "",
                "trich_dan": "Điều 7 khoản 2 điểm h-k, Nghị định 168/2024/NĐ-CP",
                "noi_dung": "Phạt tiền từ 400.000 đồng đến 600.000 đồng đối với người không đội mũ bảo hiểm.",
                "ngay_ban_hanh": "2024-12-26",
                "diem_tuong_dong": 0.7123,
            }
        ]

    adapter = RagCallableAdapter(fake_tim_kiem)
    results = adapter.retrieve("không đội mũ bảo hiểm", top_k=3, filters={"domain": "giao_thong"})
    assert len(results) == 1
    chunk = results[0]
    assert chunk.document_number == "168/2024/NĐ-CP"
    assert chunk.doc_code == "GT06"
    assert chunk.article == "Điều 7"
    assert chunk.clause == "Khoản 2"
    assert chunk.point == "Điểm h-k"
    assert chunk.phan == 0
    assert chunk.trich_dan == "Điều 7 khoản 2 điểm h-k, Nghị định 168/2024/NĐ-CP"
    assert "400.000 đồng" in chunk.content
    assert chunk.ngay_ban_hanh == "2024-12-26"
    assert chunk.score == 0.7123


def test_qdrant_rag_retriever_maps_tim_kiem_payload_fields_and_phap_luat_default():
    assert AgentConfig().qdrant_collection == "phap_luat"

    retriever = QdrantRAGRetriever.__new__(QdrantRAGRetriever)
    retriever.collection_name = "phap_luat"
    retriever.embed_fn = lambda q: [0.1, 0.2, 0.3]

    fake_point = SimpleNamespace(
        id="uuid-1",
        score=0.815,
        payload={
            "chunk_id": "99_2022_nd_cp_d17_p1_c1",
            "van_ban": "Điều khoản thi hành (phần 1) (kèm theo Nghị định 99/2022/NĐ-CP)",
            "so_hieu": "99/2022/NĐ-CP",
            "linh_vuc": "dan_su",
            "dieu": "17",
            "khoan": "1",
            "diem": None,
            "phan": 1,
            "ten_phan": "Điều khoản thi hành của văn bản sửa đổi, bổ sung (phần 1)",
            "trich_dan": "Điều 17 khoản 1, Điều khoản thi hành (phần 1)",
            "noi_dung": "1. Nghị định này có hiệu lực thi hành kể từ ngày 15 tháng 01 năm 2026.",
            "ngay_ban_hanh": "2026-01-15",
        },
    )
    retriever.client = SimpleNamespace(
        query_points=lambda **kwargs: SimpleNamespace(points=[fake_point])
    )

    chunks = retriever.retrieve("hiệu lực nghị định 99/2022", top_k=3, filters={"domain": "dan_su"})
    assert len(chunks) == 1
    ch = chunks[0]
    assert ch.document_number == "99/2022/NĐ-CP"
    assert ch.article == "Điều 17"
    assert ch.clause == "Khoản 1"
    assert ch.phan == 1
    assert ch.ten_phan is not None and "phần 1" in ch.ten_phan
    assert ch.trich_dan is not None and "Điều 17" in ch.trich_dan
    assert "15 tháng 01 năm 2026" in ch.content
    assert ch.score == 0.815


class _NoisyQ5Retriever(BaseRetriever):
    def __init__(self, chunks: list[LegalDocumentChunk]) -> None:
        self._chunks = chunks

    def retrieve(self, query: str, top_k: int = 5, filters=None) -> list[LegalDocumentChunk]:
        # Cố tình bỏ qua filters để kiểm tra lớp lọc nghiêm ngặt trong MultiDocumentRetriever
        return list(self._chunks[:top_k])


def test_multi_document_retriever_excludes_out_of_domain_irrelevant_sources():
    chunks = [
        LegalDocumentChunk(
            chunk_id="73_2025_qh15_d23_c1",
            document_name="Luật 73/2025/QH15",
            document_number="73/2025/QH15",
            domain="giao_duc",
            article="Điều 23",
            content="Tiền lương của nhà giáo được xếp cao nhất trong hệ thống thang bậc lương hành chính sự nghiệp.",
            score=0.72,
        ),
        LegalDocumentChunk(
            chunk_id="248_2025_qh15_d2_c2",
            doc_code="GD07",
            document_name="Nghị quyết 248/2025/QH15",
            document_number="248/2025/QH15",
            domain="giao_duc",
            article="Điều 2",
            clause="Khoản 2",
            content="Phụ cấp ưu đãi nghề tối thiểu 70% đối với giáo viên, tối thiểu 30% đối với nhân viên.",
            score=0.70,
        ),
        LegalDocumentChunk(
            chunk_id="43_2019_qh14_d66a",
            doc_code="GD01",
            document_name="Luật 43/2019/QH14",
            document_number="43/2019/QH14",
            domain="giao_duc",
            article="Điều 66a",
            content="Cán bộ quản lý cơ sở giáo dục công lập được hưởng chế độ phụ cấp ưu đãi nghề.",
            score=0.66,
        ),
        LegalDocumentChunk(
            chunk_id="19_2023_qh15_dan_su",
            document_name="Luật Bảo vệ quyền lợi người tiêu dùng 19/2023/QH15",
            document_number="19/2023/QH15",
            domain="dan_su",
            article="Điều 4",
            content="Nguyên tắc bảo vệ quyền lợi người tiêu dùng trong giao dịch thương mại.",
            score=0.80,
        ),
        LegalDocumentChunk(
            chunk_id="19_2023_qh15_tong_hop",
            document_name="Luật 19/2023/QH15",
            document_number="19/2023/QH15",
            domain="tong_hop",
            article="Điều 5",
            content="Chính sách của Nhà nước về bảo vệ quyền lợi người tiêu dùng.",
            score=0.79,
        ),
    ]
    multi = MultiDocumentRetriever(
        base_retriever=_NoisyQ5Retriever(chunks),
        top_k=5,
        per_issue_k=5,
        enable_amendment_expansion=False,
    )
    issues = [
        LegalIssue(
            issue_id="issue_1",
            description="Chế độ giáo viên trường phổ thông",
            domain="giao_duc",
            sub_query="tiền lương phụ cấp ưu đãi nghề giáo viên",
        )
    ]
    docs, _ = multi.retrieve_for_issues(
        question="Chế độ giáo viên trường phổ thông?",
        issues=issues,
        allowed_domains=["giao_duc"],
        top_k=5,
    )
    doc_numbers = {d.document_number for d in docs}
    assert "19/2023/QH15" not in doc_numbers
    assert {"73/2025/QH15", "248/2025/QH15", "43/2019/QH14"}.issubset(doc_numbers)
