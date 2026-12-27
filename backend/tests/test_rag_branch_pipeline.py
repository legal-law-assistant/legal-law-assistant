"""
Kiểm thử tích hợp cho luồng RAG thực tế theo đúng hợp đồng API hiện hành (API(1).md):
- `rag.chia_chunk.make_chunks` + `rag.nhung_qdrant.point_id`: chia chunk từ cấu trúc văn bản tiếng Việt,
  bảo toàn metadata (`so_hieu`, `linh_vuc`, `dieu`, `trich_dan`, `ten_dieu`, `ngay_ban_hanh`) và `chunk_id` duy nhất.
- `backend.app._compat.rag_pipeline`: `parse_legal_document_file`, `chunk_legal_document`, `validate_chunks`,
  `LegalDocumentChunk` (tách Chương/Mục/Điều/Khoản/Điểm, checksum SHA-256, bảo toàn 100% nội dung).
- `backend.app._compat.rag_retriever`: `QdrantLegalRetriever` (nạp Qdrant local, upsert an toàn không nhân đôi,
  truy xuất và lọc theo ngày hiệu lực `as_of_date` theo nguyên tắc fail-closed).
"""
from __future__ import annotations

import hashlib
import importlib.util
import math
import re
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
from rag.chia_chunk import make_chunks
from rag.nhung_qdrant import point_id as rag_point_id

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
2. Phạt tiền từ 6.000.000 đồng đến 8.000.000 đồng đối với người điều khiển xe trên đường mà trong máu hoặc hơi thở có nồng độ cồn vượt quá 50 miligam đến 80 miligam/100 mililít máu.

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

SAMPLE_RAG_DOC_DICT = {
    "linh_vuc": "giao_thong",
    "file_goc": "168-2024-ND-CP.txt",
    "ten_van_ban": "Nghị định 168/2024/NĐ-CP",
    "so_hieu": "168/2024/NĐ-CP",
    "loai_van_ban": "Nghị định",
    "ngay_ban_hanh": "2024-12-26",
    "dieu": [
        {
            "id": "168_2024_nd_cp_d1",
            "dieu": "1",
            "ten_dieu": "Phạm vi điều chỉnh",
            "chuong": "CHƯƠNG I",
            "muc": "",
            "noi_dung": "Nghị định này quy định về hành vi vi phạm hành chính trong lĩnh vực giao thông đường bộ.",
            "khoan": [],
        },
        {
            "id": "168_2024_nd_cp_d7",
            "dieu": "7",
            "ten_dieu": "Xử phạt người điều khiển xe mô tô, xe gắn máy vi phạm quy tắc giao thông đường bộ",
            "chuong": "CHƯƠNG II",
            "muc": "Mục 1",
            "noi_dung": "",
            "khoan": [
                {
                    "so": "1",
                    "noi_dung": "Phạt tiền từ 4.000.000 đồng đến 6.000.000 đồng đối với người điều khiển xe:",
                    "diem": [
                        {"ky_hieu": "a", "noi_dung": "Không chấp hành hiệu lệnh của đèn tín hiệu giao thông (vượt đèn đỏ);"},
                        {"ky_hieu": "b", "noi_dung": "Đi ngược chiều của đường một chiều;"},
                    ],
                },
                {
                    "so": "2",
                    "noi_dung": "Phạt tiền từ 6.000.000 đồng đến 8.000.000 đồng khi có nồng độ cồn vượt quá 50 đến 80 mg/100ml máu.",
                    "diem": [],
                },
            ],
        },
    ],
}


def test_lam_sach_luat_extracts_structure_and_evidence_based_metadata(tmp_path: Path):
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

    chunks = chunk_legal_document(
        parsed.content,
        src.name,
        metadata={
            "title": parsed.title,
            "document_number": parsed.document_number,
            "document_type": parsed.document_type,
            "issuing_authority": parsed.issuing_authority,
            "issue_date": parsed.issue_date,
            "effective_date": parsed.effective_date,
            "expiry_date": parsed.expiry_date,
            "status": parsed.status,
        },
        document_id="DOC-168-2024",
    )
    articles = []
    for c in chunks:
        if c.article and c.article not in articles:
            articles.append(c.article)
    assert articles == ["Điều 1", "Điều 7", "Điều 53"]
    d7 = [c for c in chunks if c.article == "Điều 7"]
    assert all(c.chapter and "CHƯƠNG II" in c.chapter.upper() for c in d7)
    assert all(c.section and "MỤC 1" in c.section.upper() for c in d7)
    assert sorted({c.clause for c in d7 if c.clause}) == ["Khoản 1", "Khoản 2"]
    assert sorted({c.point for c in d7 if c.point}) == ["Điểm a", "Điểm b", "Điểm c"]


def test_chia_chunk_preserves_metadata_uniqueness_and_converts_to_legal_chunk(tmp_path: Path):
    # 1. Kiểm thử trực tiếp rag.chia_chunk.make_chunks & rag.nhung_qdrant.point_id của nhánh rag/
    rag_chunks = list(make_chunks(SAMPLE_RAG_DOC_DICT, max_chars=600))
    assert len(rag_chunks) >= 2
    rag_ids = [c["chunk_id"] for c in rag_chunks]
    assert len(rag_ids) == len(set(rag_ids))
    # point_id phải tất định theo chunk_id
    assert rag_point_id(rag_ids[0]) == rag_point_id(rag_ids[0])
    assert len({rag_point_id(cid) for cid in rag_ids}) == len(rag_ids)

    # 2. Kiểm thử toàn vẹn không mất dữ liệu & chống trùng chunk_id trên _compat
    f1 = tmp_path / "168-2024-ND-CP.txt"
    f1.write_text(SAMPLE_TRAFFIC_TXT, encoding="utf-8")
    p1 = parse_legal_document_file(f1, project_root=tmp_path)
    meta = {
        "title": p1.title,
        "document_number": p1.document_number,
        "issuing_authority": p1.issuing_authority,
        "issue_date": p1.issue_date,
        "effective_date": p1.effective_date,
    }
    c_a = chunk_legal_document(p1.content, f1.name, metadata=meta, document_id="DOC-168-A")
    c_b = chunk_legal_document(p1.content, "168-2024-ND-CP-copy.txt", metadata=meta, document_id="DOC-168-B")
    ok, errs = validate_chunks(p1.content, c_a)
    assert ok is True and errs == []
    all_ids = [c.chunk_id for c in c_a + c_b]
    assert len(all_ids) == len(set(all_ids))
    assert isinstance(c_a[0], LegalDocumentChunk)
    assert c_a[0].issuing_authority == "CHÍNH PHỦ"
    assert c_a[0].effective_date == "2025-01-01"


def test_unified_payload_contains_both_vietnamese_and_backend_fields(tmp_path: Path):
    # Kiểm tra schema tiếng Việt thực tế của rag.chia_chunk.make_chunks
    rag_chunks = list(make_chunks(SAMPLE_RAG_DOC_DICT, max_chars=1500))
    d7_rag = next(c for c in rag_chunks if str(c.get("dieu")) == "7")
    assert d7_rag["so_hieu"] == "168/2024/NĐ-CP"
    assert d7_rag["linh_vuc"] == "giao_thong"
    assert d7_rag["dieu"] == "7"
    assert d7_rag["ten_dieu"].startswith("Xử phạt")
    assert d7_rag["trich_dan"].startswith("Điều 7")
    assert "4.000.000" in d7_rag["noi_dung"]

    # Kiểm tra schema tiếng Anh của Backend (_compat LegalDocumentChunk)
    f1 = tmp_path / "168-2024-ND-CP.txt"
    f1.write_text(SAMPLE_TRAFFIC_TXT, encoding="utf-8")
    p1 = parse_legal_document_file(f1, project_root=tmp_path)
    compat_chunks = chunk_legal_document(
        p1.content,
        f1.name,
        metadata={"title": p1.title, "document_number": p1.document_number, "effective_date": p1.effective_date},
        document_id="DOC-168",
    )
    d7_compat = next(c for c in compat_chunks if c.article == "Điều 7")
    assert d7_compat.document_number == "168/2024/NĐ-CP"
    assert d7_compat.article == "Điều 7"
    assert d7_compat.effective_date == "2025-01-01"


@pytest.mark.skipif(
    importlib.util.find_spec("qdrant_client") is None,
    reason="qdrant-client chưa được cài trong môi trường kiểm thử",
)
def test_end_to_end_qdrant_indexing_safe_upsert_and_retrieval(tmp_path: Path, monkeypatch):
    import backend.app._compat.rag_retriever as rr_mod

    class _UnitHashEmbedder:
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

    monkeypatch.setattr(rr_mod, "get_embedder", lambda *_a, **_kw: _UnitHashEmbedder())

    f_gt = tmp_path / "168-2024-ND-CP.txt"
    f_gt.write_text(SAMPLE_TRAFFIC_TXT, encoding="utf-8")
    p_gt = parse_legal_document_file(f_gt, project_root=tmp_path)
    chunks_gt = chunk_legal_document(
        p_gt.content,
        f_gt.name,
        metadata={"title": p_gt.title, "document_number": p_gt.document_number, "effective_date": p_gt.effective_date},
        document_id="DOC-GT-168",
        version_id="DOC-GT-168-V001",
    )

    f_ld = tmp_path / "45-2019-QH14.txt"
    f_ld.write_text(SAMPLE_LABOR_TXT, encoding="utf-8")
    p_ld = parse_legal_document_file(f_ld, project_root=tmp_path)
    chunks_ld = chunk_legal_document(
        p_ld.content,
        f_ld.name,
        metadata={"title": p_ld.title, "document_number": p_ld.document_number, "effective_date": p_ld.effective_date},
        document_id="DOC-LD-45",
        version_id="DOC-LD-45-V001",
    )

    qdrant_dir = tmp_path / "qdrant"
    retriever = QdrantLegalRetriever(
        qdrant_url="http://localhost:6333",
        collection_name="phap_luat_test",
        qdrant_mode="local",
        qdrant_local_path=str(qdrant_dir),
    )

    try:
        res1 = retriever.upsert_document_chunks("DOC-GT-168", chunks_gt, version_id="DOC-GT-168-V001", activate=True)
        res_ld = retriever.upsert_document_chunks("DOC-LD-45", chunks_ld, version_id="DOC-LD-45-V001", activate=True)
        assert res1["verified"] is True and res_ld["verified"] is True

        # Upsert lần 2 KHÔNG nhân đôi điểm
        res2 = retriever.upsert_document_chunks("DOC-GT-168", chunks_gt, version_id="DOC-GT-168-V001", activate=True)
        assert res2["synced_chunks"] == res1["synced_chunks"]

        # Truy xuất giao thông khi có hiệu lực (2025-02-01)
        hits_gt = retriever.search("Phạt vượt đèn đỏ xe mô tô Điều 7", top_k=5, score_threshold=0.0, as_of_date="2025-02-01")
        assert any(h.document_number == "168/2024/NĐ-CP" and h.article == "Điều 7" for h in hits_gt)

        # Lọc trước 2025-01-01 -> KHÔNG trả Nghị định 168/2024
        hits_before = retriever.search("Phạt vượt đèn đỏ xe mô tô", top_k=5, score_threshold=0.0, as_of_date="2024-06-01")
        assert all(h.document_number != "168/2024/NĐ-CP" for h in hits_before)

        # Truy xuất Bộ luật Lao động (hiệu lực 2021-01-01)
        hits_ld = retriever.search("Tuổi nghỉ hưu lao động nữ Điều 169", top_k=5, score_threshold=0.0, as_of_date="2024-06-01")
        assert any(h.document_number == "45/2019/QH14" and h.article == "Điều 169" and "60 tuổi" in h.content for h in hits_ld)
    finally:
        close_local_qdrant_client(str(qdrant_dir))
