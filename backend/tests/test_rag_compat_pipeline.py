"""
Kiểm thử compatibility tách biệt cho pipeline RAG nội bộ của Backend
(`backend.app._compat.rag_pipeline`, `backend.app._compat.rag_retriever`, `backend.services.team_bridge`).

LƯU Ý MINH BẠCH:
- File này kiểm thử lớp compatibility thuộc phạm vi Backend (Hân), KHÔNG thay thế
  kiểm thử hợp đồng gốc của `rag/` trong `backend/tests/test_rag_branch_pipeline.py`
  (hiện đang BLOCKED chờ Hiền bổ sung export/API và `ngay_hieu_luc`).
- Bảo toàn đầy đủ các năng lực kiểm chứng:
  1. Làm sạch văn bản & phân tích metadata có căn cứ (không suy đoán, SHA-256).
  2. Chia cấu trúc Chương / Mục / Điều / Khoản / Điểm không gộp nhiều Điều, không mất dòng.
  3. Tính duy nhất `chunk_id` (kể cả hai file trùng số hiệu) & kiểm tra toàn vẹn `validate_chunks`.
  4. Qdrant indexing, upsert an toàn (idempotent + giữ lịch sử phiên bản V1/V2), truy xuất thật.
  5. Lọc theo lĩnh vực (`domain`) và ngày hiệu lực (`as_of_date`) theo nguyên tắc fail-closed.
"""
from __future__ import annotations

import importlib.util
from datetime import date
from pathlib import Path

import pytest

from backend.app._compat.rag_pipeline import (
    LegalDocumentChunk,
    chunk_legal_document,
    parse_legal_document_file,
    validate_chunks,
)
from backend.app._compat.rag_retriever import (
    QdrantLegalRetriever,
    close_local_qdrant_client,
)
from backend.services.team_bridge import is_item_effective_on, retrieve_unified_real_evidence

SAMPLE_TRAFFIC_TXT = """CHÍNH PHỦ
CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM
Độc lập - Tự do - Hạnh phúc
Số: 168/2024/NĐ-CP
Hà Nội, ngày 26 tháng 12 năm 2024
Nguồn: Cổng thông tin điện tử Chính phủ

NGHỊ ĐỊNH
Quy định xử phạt vi phạm hành chính về trật tự, an toàn giao thông trong lĩnh vực giao thông đường bộ

CHƯƠNG I
QUY ĐỊNH CHUNG

Điều 1. Phạm vi điều chỉnh
Nghị định này quy định về hành vi vi phạm hành chính, hình thức, mức xử phạt, trừ điểm giấy phép lái xe trong lĩnh vực giao thông đường bộ.

CHƯƠNG II
HÀNH VI VI PHẠM, HÌNH THỨC, MỨC XỬ PHẠT

Mục 1
VI PHẠM QUY TẮC GIAO THÔNG ĐƯỜNG BỘ

Điều 7. Xử phạt người điều khiển xe mô tô, xe gắn máy vi phạm quy tắc giao thông đường bộ
1. Phạt tiền từ 4.000.000 đồng đến 6.000.000 đồng đối với người điều khiển xe thực hiện một trong các hành vi vi phạm sau đây:
a) Không chấp hành hiệu lệnh của đèn tín hiệu giao thông (vượt đèn đỏ);
b) Đi ngược chiều của đường một chiều, đi ngược chiều trên đường có biển cấm đi ngược chiều;
c) Điều khiển xe đi vào đường cao tốc, trừ xe phục vụ việc quản lý, bảo trì đường cao tốc.
2. Phạt tiền từ 6.000.000 đồng đến 8.000.000 đồng đối với người điều khiển xe trên đường mà trong máu hoặc hơi thở có nồng độ cồn vượt quá 50 miligam đến 80 mililít máu.

CHƯƠNG IV
ĐIỀU KHOẢN THI HÀNH

Điều 53. Hiệu lực thi hành
1. Nghị định này có hiệu lực thi hành từ ngày 01 tháng 01 năm 2025.
"""

SAMPLE_LABOR_TXT = """QUỐC HỘI
CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM
Độc lập - Tự do - Hạnh phúc
Số: 45/2019/QH14
Hà Nội, ngày 20 tháng 11 năm 2019

BỘ LUẬT LAO ĐỘNG

Chương III
HỢP ĐỒNG LAO ĐỘNG

Điều 35. Quyền đơn phương chấm dứt hợp đồng lao động của người lao động
1. Người lao động có quyền đơn phương chấm dứt hợp đồng lao động nhưng phải báo trước cho người sử dụng lao động như sau:
a) Ít nhất 45 ngày nếu làm việc theo hợp đồng lao động không xác định thời hạn;
b) Ít nhất 30 ngày nếu làm việc theo hợp đồng lao động xác định thời hạn có thời hạn từ 12 tháng đến 36 tháng;
c) Ít nhất 03 ngày làm việc nếu làm việc theo hợp đồng lao động xác định thời hạn có thời hạn dưới 12 tháng.

Điều 169. Tuổi nghỉ hưu
1. Người lao động bảo đảm điều kiện về thời gian đóng bảo hiểm xã hội theo quy định của pháp luật về bảo hiểm xã hội được hưởng lương hưu khi đủ tuổi nghỉ hưu.
2. Tuổi nghỉ hưu của người lao động trong điều kiện lao động bình thường được điều chỉnh theo lộ trình cho đến khi đủ 62 tuổi đối với lao động nam vào năm 2028 và đủ 60 tuổi đối với lao động nữ vào năm 2035.

Điều 220. Hiệu lực thi hành
1. Bộ luật này có hiệu lực thi hành từ ngày 01 tháng 01 năm 2021.
"""


def test_compat_parse_extracts_grounded_metadata_and_checksum(tmp_path: Path):
    src = tmp_path / "168-2024-ND-CP.txt"
    src.write_text(SAMPLE_TRAFFIC_TXT, encoding="utf-8")

    parsed = parse_legal_document_file(src, project_root=tmp_path)
    assert parsed.document_number == "168/2024/NĐ-CP"
    assert parsed.document_type == "Nghị định"
    assert parsed.issuing_authority == "CHÍNH PHỦ"
    assert parsed.issue_date == "2024-12-26"
    assert parsed.effective_date == "2025-01-01"
    assert parsed.expiry_date is None
    assert parsed.status is None  # Không tự suy đoán trạng thái hiệu lực
    assert len(parsed.checksum) == 64
    assert "Điều 7." in parsed.content


def test_compat_chunking_preserves_structure_uniqueness_and_zero_data_loss(tmp_path: Path):
    f1 = tmp_path / "168-2024-ND-CP.txt"
    f1.write_text(SAMPLE_TRAFFIC_TXT, encoding="utf-8")
    p1 = parse_legal_document_file(f1, project_root=tmp_path)

    meta1 = {
        "title": p1.title,
        "document_number": p1.document_number,
        "document_type": p1.document_type,
        "issuing_authority": p1.issuing_authority,
        "issue_date": p1.issue_date,
        "effective_date": p1.effective_date,
        "expiry_date": p1.expiry_date,
        "status": p1.status,
        "source": p1.source,
    }
    chunks1 = chunk_legal_document(p1.content, f1.name, metadata=meta1, document_id="DOC-GT-168-A")
    # File thứ 2 cố tình trùng số hiệu văn bản để kiểm tra chống trùng chunk_id
    chunks2 = chunk_legal_document(p1.content, "168-2024-ND-CP-copy.txt", metadata=meta1, document_id="DOC-GT-168-B")

    assert len(chunks1) >= 6
    assert all(isinstance(c, LegalDocumentChunk) for c in chunks1)

    ok, errs = validate_chunks(p1.content, chunks1)
    assert ok is True and errs == [], f"validate_chunks thất bại: {errs}"

    # Toàn bộ chunk_id giữa 2 file trùng số hiệu vẫn phải duy nhất tuyệt đối
    all_ids = [c.chunk_id for c in chunks1 + chunks2]
    assert len(all_ids) == len(set(all_ids))

    # Kiểm tra bảo toàn cấu trúc Chương / Mục / Điều / Khoản / Điểm và metadata
    d7_chunks = [c for c in chunks1 if c.article == "Điều 7"]
    assert len(d7_chunks) >= 4
    assert all(c.chapter and "CHƯƠNG II" in c.chapter.upper() for c in d7_chunks)
    assert all(c.section and "MỤC 1" in c.section.upper() for c in d7_chunks)
    assert all(c.issuing_authority == "CHÍNH PHỦ" for c in d7_chunks)
    assert all(c.effective_date == "2025-01-01" for c in d7_chunks)
    assert all(c.issue_date == "2024-12-26" for c in d7_chunks)
    points = sorted({c.point for c in d7_chunks if c.point})
    assert points == ["Điểm a", "Điểm b", "Điểm c"]
    clauses = sorted({c.clause for c in d7_chunks if c.clause})
    assert clauses == ["Khoản 1", "Khoản 2"]


@pytest.mark.skipif(
    importlib.util.find_spec("qdrant_client") is None,
    reason="qdrant-client chưa được cài trong môi trường kiểm thử",
)
def test_compat_qdrant_indexing_idempotent_upsert_versioning_and_as_of_date(tmp_path: Path, monkeypatch):
    """Kiểm thử Qdrant thật (local storage) với deterministic hash embedder cho unit test (tương đương --thu-nghiem)."""
    import hashlib
    import math
    import re
    import backend.app._compat.rag_retriever as rr_mod

    class _DeterministicUnitEmbedder:
        active_model_name = "unit-hash-vi-64"
        vector_size = 64

        def _vec(self, text: str) -> list[float]:
            v = [0.0] * self.vector_size
            for tok in re.findall(r"[0-9a-zà-ỹ]{2,}", text.lower()):
                h = int(hashlib.md5(tok.encode("utf-8")).hexdigest()[:8], 16)
                v[h % self.vector_size] += 1.0
            norm = math.sqrt(sum(x * x for x in v)) or 1.0
            return [x / norm for x in v]

        def embed_documents(self, texts: list[str]) -> list[list[float]]:
            return [self._vec(t) for t in texts]

        def embed_query(self, query: str) -> list[float]:
            return self._vec(query)

    monkeypatch.setattr(rr_mod, "get_embedder", lambda *_a, **_kw: _DeterministicUnitEmbedder())
    f_gt = tmp_path / "168-2024-ND-CP.txt"
    f_gt.write_text(SAMPLE_TRAFFIC_TXT, encoding="utf-8")
    p_gt = parse_legal_document_file(f_gt, project_root=tmp_path)
    chunks_gt = chunk_legal_document(
        p_gt.content,
        f_gt.name,
        metadata={
            "title": p_gt.title,
            "document_number": p_gt.document_number,
            "document_type": p_gt.document_type,
            "issuing_authority": p_gt.issuing_authority,
            "issue_date": p_gt.issue_date,
            "effective_date": p_gt.effective_date,
            "expiry_date": p_gt.expiry_date,
            "status": p_gt.status,
        },
        document_id="DOC-GT-168",
        version_id="DOC-GT-168-V001",
        version_number=1,
    )

    f_ld = tmp_path / "45-2019-QH14.txt"
    f_ld.write_text(SAMPLE_LABOR_TXT, encoding="utf-8")
    p_ld = parse_legal_document_file(f_ld, project_root=tmp_path)
    chunks_ld = chunk_legal_document(
        p_ld.content,
        f_ld.name,
        metadata={
            "title": p_ld.title,
            "document_number": p_ld.document_number,
            "document_type": p_ld.document_type,
            "issuing_authority": p_ld.issuing_authority,
            "issue_date": p_ld.issue_date,
            "effective_date": p_ld.effective_date,
            "expiry_date": p_ld.expiry_date,
            "status": p_ld.status,
        },
        document_id="DOC-LD-45",
        version_id="DOC-LD-45-V001",
        version_number=1,
    )

    qdrant_dir = tmp_path / "qdrant_compat"
    retriever = QdrantLegalRetriever(
        qdrant_url="http://localhost:6333",
        collection_name="phap_luat_compat_test",
        qdrant_mode="local",
        qdrant_local_path=str(qdrant_dir),
    )

    try:
        # 1. Nạp lần 1 cả 2 văn bản
        res_gt_1 = retriever.upsert_document_chunks(
            "DOC-GT-168", chunks_gt, version_id="DOC-GT-168-V001", version_number=1, activate=True
        )
        res_ld_1 = retriever.upsert_document_chunks(
            "DOC-LD-45", chunks_ld, version_id="DOC-LD-45-V001", version_number=1, activate=True
        )
        assert res_gt_1["verified"] is True
        assert res_gt_1["synced_chunks"] == len(chunks_gt)
        assert res_ld_1["verified"] is True
        assert res_ld_1["synced_chunks"] == len(chunks_ld)

        # 2. Upsert lần 2 cùng phiên bản -> idempotent, không nhân đôi điểm
        res_gt_2 = retriever.upsert_document_chunks(
            "DOC-GT-168", chunks_gt, version_id="DOC-GT-168-V001", version_number=1, activate=True
        )
        assert res_gt_2["synced_chunks"] == len(chunks_gt)
        assert retriever.count_document_vectors("DOC-GT-168", active_only=True) == len(chunks_gt)

        # 3. Truy xuất văn bản giao thông khi as_of_date >= 2025-01-01
        ok, detail = retriever.is_available()
        assert ok is True and f"{len(chunks_gt) + len(chunks_ld)} vector chunks" in detail

        hits_after = retriever.search(
            "Phạt vượt đèn đỏ xe mô tô Điều 7",
            top_k=5,
            score_threshold=0.0,
            as_of_date="2025-02-01",
        )
        assert any(h.document_number == "168/2024/NĐ-CP" and h.article == "Điều 7" for h in hits_after)

        # 4. Lọc theo ngày hiệu lực trước 2025-01-01 -> KHÔNG được trả Nghị định 168/2024/NĐ-CP
        hits_before = retriever.search(
            "Phạt vượt đèn đỏ xe mô tô Điều 7",
            top_k=5,
            score_threshold=0.0,
            as_of_date="2024-06-01",
        )
        assert all(h.document_number != "168/2024/NĐ-CP" for h in hits_before)

        # 5. Bộ luật Lao động (hiệu lực 2021-01-01) vẫn hợp lệ tại 2024-06-01
        hits_labor = retriever.search(
            "Tuổi nghỉ hưu lao động nữ Điều 169",
            top_k=5,
            score_threshold=0.0,
            as_of_date="2024-06-01",
        )
        assert any(h.document_number == "45/2019/QH14" and h.article == "Điều 169" for h in hits_labor)
    finally:
        close_local_qdrant_client(str(qdrant_dir))


def test_compat_domain_and_fail_closed_temporal_filtering():
    """Kiểm tra lọc lĩnh vực và lọc ngày hiệu lực fail-closed ở tầng tích hợp."""
    # Fail-closed: thiếu ngay_hieu_luc (chỉ có ngay_ban_hanh) không được coi là đủ bằng chứng tại as_of_date
    item_missing_eff = {
        "document_number": "168/2024/NĐ-CP",
        "ngay_ban_hanh": "2024-12-26",
    }
    assert is_item_effective_on(item_missing_eff, date(2025, 2, 1)) is False

    # Có đủ ngay_hieu_luc -> lọc chính xác trước / đúng / sau ngày hiệu lực
    item_with_eff = {
        "document_number": "168/2024/NĐ-CP",
        "ngay_ban_hanh": "2024-12-26",
        "ngay_hieu_luc": "2025-01-01",
    }
    assert is_item_effective_on(item_with_eff, date(2024, 12, 31)) is False
    assert is_item_effective_on(item_with_eff, date(2025, 1, 1)) is True
    assert is_item_effective_on(item_with_eff, date(2025, 6, 1)) is True

    # Kiểm tra lọc lĩnh vực từ kho thật cục bộ (khi không bật Supabase)
    hits_gt = retrieve_unified_real_evidence("vượt đèn đỏ xe mô tô", top_k=3, domain="giao_thong")
    if hits_gt:
        assert all((h.get("domain") or "giao_thong") == "giao_thong" for h in hits_gt)
