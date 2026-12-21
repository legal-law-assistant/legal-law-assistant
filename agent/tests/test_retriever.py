"""Unit tests cho Multi-document Retrieval và RAG integration (Issue #4)."""

from __future__ import annotations

from langchain_core.documents import Document

from agent.retriever import (
    InMemoryLegalRetriever,
    MultiDocumentRetriever,
    RagCallableAdapter,
)
from agent.schemas import LegalIssue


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
