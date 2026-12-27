"""
Kiểm thử toàn diện cho luồng `feature/rag` đã nâng cấp và tích hợp vào hệ thống Pro:
- `rag/lam_sach_luat.py`: làm sạch .txt, tách Chương/Mục/Điều/Khoản/Điểm (kể cả tiêu đề IN HOA),
  trích xuất metadata có căn cứ (số hiệu, cơ quan ban hành, ngày ban hành, ngày hiệu lực, SHA-256),
  chuyển đổi sang JSON chuẩn Backend.
- `rag/chia_chunk.py`: chia chunk không gộp nhiều Điều, giữ câu dẫn Khoản khi tách Điểm dài,
  đảm bảo chunk_id duy nhất, kiểm tra toàn vẹn `validate_chunk_list`, chuyển đổi `LegalDocumentChunk`.
- `rag/nhung_qdrant.py` + `rag/truy_xuat.py`: tạo embedding (`--thu-nghiem`), nạp Qdrant an toàn
  không xóa collection cũ trừ khi `--recreate`, payload song song (tiếng Việt + schema Backend/Agent),
  truy xuất lai (`tim_kiem` với lọc `linh_vuc`, `so_hieu`, `as_of_date`), adapter `VietnameseLegalRetriever`.
"""
from __future__ import annotations

import importlib
import importlib.util
import json
from pathlib import Path

import pytest

REQUIRED_RAG_EXPORTS = (
    "VietnameseLegalRetriever",
    "build_backend_legal_json",
    "build_unified_payload",
    "chunk_processed_directory",
    "clean_and_parse_document",
    "dong_ket_noi",
    "hit_to_retrieved_evidence",
    "index_chunks_to_qdrant",
    "make_chunks",
    "tim_kiem",
    "to_legal_document_chunk",
    "validate_chunk_list",
)


def _require_rag_branch_exports() -> dict[str, object]:
    """
    Giữ nguyên kiểm thử hợp đồng gốc của nhánh `rag/` (Nguyễn Thanh Hiền phụ trách).
    KHÔNG skip, KHÔNG xfail, KHÔNG đổi sang `_compat` để giả lập RAG PASS.
    Import bên trong test để pytest collect toàn bộ suite không bị crash ở bước collection,
    đồng thời báo rõ danh sách symbol còn thiếu (BLOCKED) trên `rag/__init__.py`.
    """
    rag_mod = importlib.import_module("rag")
    missing = [name for name in REQUIRED_RAG_EXPORTS if not hasattr(rag_mod, name)]
    assert not missing, (
        "BLOCKED (rag/ của Hiền chưa export đủ hợp đồng gốc trên rag/__init__.py): "
        f"thiếu {len(missing)}/{len(REQUIRED_RAG_EXPORTS)} symbol: {', '.join(missing)}. "
        "Xem kiểm thử compatibility tách biệt tại backend/tests/test_rag_compat_pipeline.py."
    )
    return {name: getattr(rag_mod, name) for name in REQUIRED_RAG_EXPORTS}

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


def test_lam_sach_luat_extracts_structure_and_evidence_based_metadata(tmp_path: Path):
    exports = _require_rag_branch_exports()
    clean_and_parse_document = exports["clean_and_parse_document"]
    build_backend_legal_json = exports["build_backend_legal_json"]
    src = tmp_path / "168-2024-ND-CP.txt"
    src.write_text(SAMPLE_TRAFFIC_TXT, encoding="utf-8")

    row, doc, kept = clean_and_parse_document(src, linh_vuc="giao_thong")
    assert row["loi"] == ""
    assert doc is not None
    assert doc["so_hieu"] == "168/2024/NĐ-CP"
    assert doc["loai_van_ban"] == "Nghị định"
    assert doc["co_quan_ban_hanh"] == "CHÍNH PHỦ"
    assert doc["ngay_ban_hanh"] == "2024-12-26"
    assert doc["ngay_hieu_luc"] == "2025-01-01"
    assert doc["ngay_het_hieu_luc"] == ""
    assert doc["tinh_trang_hieu_luc"] == ""  # Không tự suy đoán trạng thái hiệu lực
    assert len(doc["checksum"]) == 64

    dieu_nums = [d["dieu"] for d in doc["dieu"]]
    assert dieu_nums == ["1", "7", "53"]
    d7 = doc["dieu"][1]
    assert "Chương II" in d7["chuong"]
    assert "Mục 1" in d7["muc"]
    assert len(d7["khoan"]) == 2
    assert [dm["ky_hieu"] for dm in d7["khoan"][0]["diem"]] == ["a", "b", "c"]

    backend_json = build_backend_legal_json(doc, kept)
    assert backend_json["document_number"] == "168/2024/NĐ-CP"
    assert backend_json["effective_date"] == "2025-01-01"
    assert "Điều 7." in backend_json["content"]


def test_chia_chunk_preserves_metadata_uniqueness_and_converts_to_legal_chunk(tmp_path: Path):
    exports = _require_rag_branch_exports()
    clean_and_parse_document = exports["clean_and_parse_document"]
    chunk_processed_directory = exports["chunk_processed_directory"]
    validate_chunk_list = exports["validate_chunk_list"]
    to_legal_document_chunk = exports["to_legal_document_chunk"]
    raw_dir = tmp_path / "processed"
    (raw_dir / "giao_thong").mkdir(parents=True)
    (raw_dir / "lao_dong").mkdir(parents=True)

    f1 = tmp_path / "168-2024-ND-CP.txt"
    f1.write_text(SAMPLE_TRAFFIC_TXT, encoding="utf-8")
    _, doc1, _ = clean_and_parse_document(f1, linh_vuc="giao_thong")
    assert doc1 is not None
    (raw_dir / "giao_thong" / "nd168.json").write_text(
        json.dumps(doc1, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    # File thứ 2 cố tình trùng số hiệu để kiểm tra cơ chế chống trùng chunk_id
    doc1_dup = dict(doc1, file_goc="168-2024-ND-CP-copy.txt")
    (raw_dir / "giao_thong" / "nd168_copy.json").write_text(
        json.dumps(doc1_dup, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    out_dir = tmp_path / "chunks"
    summary = chunk_processed_directory(raw_dir, out_dir, max_chars=600)
    assert summary["valid"] is True
    assert summary["chunks_count"] >= 6

    rows = [
        json.loads(line)
        for line in (out_dir / "chunks.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    ids = [r["chunk_id"] for r in rows]
    assert len(ids) == len(set(ids)), "Tất cả chunk_id phải duy nhất kể cả khi 2 file trùng số hiệu"

    valid, errs = validate_chunk_list(rows)
    assert valid is True and errs == []

    # Kiểm tra metadata pháp lý được truyền xuống chunk và chuyển đổi sang LegalDocumentChunk
    first = rows[0]
    assert first["co_quan_ban_hanh"] == "CHÍNH PHỦ"
    assert first["ngay_hieu_luc"] == "2025-01-01"
    legal_chunk = to_legal_document_chunk(first, chunk_index=1)
    assert legal_chunk.document_number == "168/2024/NĐ-CP"
    assert legal_chunk.effective_date == "2025-01-01"
    assert legal_chunk.article == f"Điều {first['dieu']}"


def test_unified_payload_contains_both_vietnamese_and_backend_fields(tmp_path: Path):
    exports = _require_rag_branch_exports()
    clean_and_parse_document = exports["clean_and_parse_document"]
    make_chunks = exports["make_chunks"]
    build_unified_payload = exports["build_unified_payload"]
    f1 = tmp_path / "168-2024-ND-CP.txt"
    f1.write_text(SAMPLE_TRAFFIC_TXT, encoding="utf-8")
    _, doc1, _ = clean_and_parse_document(f1, linh_vuc="giao_thong")
    assert doc1 is not None
    chunks = list(make_chunks(doc1, max_chars=1500))
    payload = build_unified_payload(chunks[1])

    # Trường gốc tiếng Việt của nhánh feature/rag
    assert payload["so_hieu"] == "168/2024/NĐ-CP"
    assert payload["linh_vuc"] == "giao_thong"
    assert payload["dieu"] == "7"
    assert payload["trich_dan"].startswith("Điều 7")

    # Trường chuẩn của Backend FastAPI / Agent / Data Versioning
    assert payload["document_number"] == "168/2024/NĐ-CP"
    assert payload["article"] == "Điều 7"
    assert payload["effective_date"] == "2025-01-01"
    assert payload["is_active_version"] is True
    assert payload["version_status"] == "ACTIVE"
    assert payload["content"] == payload["noi_dung"]


@pytest.mark.skipif(
    importlib.util.find_spec("qdrant_client") is None,
    reason="qdrant-client chưa được cài trong môi trường kiểm thử",
)
def test_end_to_end_qdrant_indexing_safe_upsert_and_retrieval(tmp_path: Path):
    exports = _require_rag_branch_exports()
    clean_and_parse_document = exports["clean_and_parse_document"]
    chunk_processed_directory = exports["chunk_processed_directory"]
    index_chunks_to_qdrant = exports["index_chunks_to_qdrant"]
    tim_kiem = exports["tim_kiem"]
    VietnameseLegalRetriever = exports["VietnameseLegalRetriever"]
    hit_to_retrieved_evidence = exports["hit_to_retrieved_evidence"]
    dong_ket_noi = exports["dong_ket_noi"]
    processed_dir = tmp_path / "processed"
    (processed_dir / "giao_thong").mkdir(parents=True)
    (processed_dir / "lao_dong").mkdir(parents=True)

    f_gt = tmp_path / "168-2024-ND-CP.txt"
    f_gt.write_text(SAMPLE_TRAFFIC_TXT, encoding="utf-8")
    _, doc_gt, _ = clean_and_parse_document(f_gt, linh_vuc="giao_thong")
    assert doc_gt is not None
    (processed_dir / "giao_thong" / "nd168.json").write_text(
        json.dumps(doc_gt, ensure_ascii=False), encoding="utf-8"
    )

    f_ld = tmp_path / "45-2019-QH14.txt"
    f_ld.write_text(SAMPLE_LABOR_TXT, encoding="utf-8")
    _, doc_ld, _ = clean_and_parse_document(f_ld, linh_vuc="lao_dong")
    assert doc_ld is not None
    (processed_dir / "lao_dong" / "blld2019.json").write_text(
        json.dumps(doc_ld, ensure_ascii=False), encoding="utf-8"
    )

    chunks_dir = tmp_path / "chunks"
    chunk_summary = chunk_processed_directory(processed_dir, chunks_dir, max_chars=1500)
    chunks_path = Path(chunk_summary["chunks_path"])
    qdrant_dir = tmp_path / "qdrant"

    # Nạp lần 1 với --thu-nghiem (offline, không tải model nặng)
    res1 = index_chunks_to_qdrant(
        chunks_path,
        collection="phap_luat_test",
        model="thu-nghiem",
        qdrant_path=str(qdrant_dir),
        thu_nghiem=True,
        recreate=False,
    )
    assert res1["total_points"] == chunk_summary["chunks_count"]
    cfg_path = res1["config_path"]

    # Nạp lần 2 KHÔNG có recreate: phải giữ nguyên số điểm (upsert an toàn, không lỗi/không nhân đôi)
    res2 = index_chunks_to_qdrant(
        chunks_path,
        collection="phap_luat_test",
        model="thu-nghiem",
        qdrant_path=str(qdrant_dir),
        thu_nghiem=True,
        recreate=False,
    )
    assert res2["total_points"] == res1["total_points"]

    try:
        # 1. Truy xuất bằng tim_kiem() theo lĩnh vực giao_thong
        hits_gt = tim_kiem("Phạt vượt đèn đỏ xe mô tô Điều 7", k=3, linh_vuc="giao_thong", cau_hinh=cfg_path)
        assert len(hits_gt) >= 1
        assert all(h["linh_vuc"] == "giao_thong" for h in hits_gt)
        assert hits_gt[0]["dieu"] == "7"
        assert hits_gt[0]["so_hieu"] == "168/2024/NĐ-CP"

        # 2. Lọc theo ngày hiệu lực as_of_date (trước 2025-01-01 thì Nghị định 168/2024 chưa có hiệu lực)
        hits_before = tim_kiem(
            "Phạt vượt đèn đỏ xe mô tô",
            k=3,
            linh_vuc="giao_thong",
            cau_hinh=cfg_path,
            as_of_date="2024-06-01",
        )
        assert hits_before == []

        # 3. Truy xuất lĩnh vực lao_dong qua VietnameseLegalRetriever (tương thích agent/graph.py)
        retriever = VietnameseLegalRetriever(cau_hinh=cfg_path, linh_vuc="lao_dong")
        ok, detail = retriever.is_available()
        assert ok is True
        assert "phap_luat_test" in detail

        evidences = retriever.search("Tuổi nghỉ hưu của lao động nữ Điều 169", top_k=3, score_threshold=0.0)
        assert len(evidences) >= 1
        assert evidences[0].document_number == "45/2019/QH14"
        assert evidences[0].article == "Điều 169"
        assert "60 tuổi" in evidences[0].content

        # Kiểm tra helper chuyển đổi
        ev_direct = hit_to_retrieved_evidence(hits_gt[0])
        assert ev_direct.document_number == "168/2024/NĐ-CP"
        assert ev_direct.article == "Điều 7"
    finally:
        dong_ket_noi(cfg_path)
