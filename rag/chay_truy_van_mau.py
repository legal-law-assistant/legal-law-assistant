#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
chay_truy_van_mau.py - Chạy bộ câu hỏi thử và lưu kết quả Retrieval để gửi nhóm trưởng.

    python rag/chay_truy_van_mau.py                       # dùng bộ câu hỏi có sẵn, top 3
    python rag/chay_truy_van_mau.py --k 5
    python rag/chay_truy_van_mau.py --cau-hoi cau_hoi.txt  # mỗi dòng: lĩnh_vực<TAB>câu hỏi (lĩnh vực: giao_thong|giao_duc|lao_dong|dan_su|-)

Đầu ra: data/reports/truy_van_mau.md (đọc) và data/reports/truy_van_mau.csv (mở bằng Excel).
Cột ghi_chu / dung_sai bỏ trống để người đối chiếu văn bản gốc điền: kết quả này chỉ là đầu ra của hệ thống,
KHÔNG phải đáp án chuẩn, nên chưa thể coi là đo chất lượng (Recall@K cần bộ câu hỏi có đáp án đối chiếu tay).
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

try:
    from .truy_xuat import tim_kiem
except ImportError:
    from truy_xuat import tim_kiem

CAU_HOI_MAC_DINH = [
    ("lao_dong", "Tuổi nghỉ hưu của lao động nữ"),
    ("lao_dong", "Thời gian thử việc tối đa là bao lâu?"),
    ("giao_thong", "Mức phạt khi không đội mũ bảo hiểm"),
    ("giao_thong", "Phạt vượt đèn đỏ xe máy bao nhiêu?"),
    ("dan_su", "Lãi suất vay tối đa theo Bộ luật Dân sự"),
    ("dan_su", "Điều kiện có hiệu lực của giao dịch dân sự"),
    ("giao_duc", "Mức học phí và đối tượng được miễn học phí"),
    ("giao_duc", "Quy định về dạy thêm, học thêm"),
    (None, "Người lao động đơn phương chấm dứt hợp đồng phải báo trước bao nhiêu ngày?"),
    (None, "Điều kiện để được cấp giấy phép lái xe"),
]


def doc_cau_hoi(path: str | None):
    if not path:
        return CAU_HOI_MAC_DINH
    out = []
    for l in Path(path).read_text(encoding="utf-8").splitlines():
        if not l.strip():
            continue
        lv, _, q = l.partition("\t")
        out.append((None if lv.strip() in ("-", "") else lv.strip(), q.strip()))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--k", type=int, default=3)
    ap.add_argument("--cau-hoi", default=None)
    ap.add_argument("--cau-hinh", default="data/chunks/qdrant_cau_hinh.json")
    ap.add_argument("--out", default="data/reports")
    a = ap.parse_args()

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    md = ["# Kết quả truy vấn thử (Retrieval)", "",
          f"Top-{a.k} cho mỗi câu. `diem` là cosine similarity. Kết quả do hệ thống trả về, chưa đối chiếu với văn bản gốc.", ""]
    csv_rows = []
    for i, (lv, q) in enumerate(doc_cau_hoi(a.cau_hoi), 1):
        res = tim_kiem(q, k=a.k, linh_vuc=lv, cau_hinh=a.cau_hinh)
        md += [f"## {i}. {q}", f"Lĩnh vực lọc: `{lv or 'không lọc'}`", ""]
        for r, hit in enumerate(res, 1):
            nd = hit["noi_dung"].replace("\n", " ")
            md += [f"{r}. **{hit['trich_dan']}** (diem {hit['diem_tuong_dong']})", f"   > {nd[:300]}{'...' if len(nd) > 300 else ''}"]
            csv_rows.append([i, q, lv or "", r, hit["diem_tuong_dong"], hit["trich_dan"], hit["so_hieu"],
                             hit["dieu"], hit.get("khoan") or "", hit.get("diem") or "", nd[:300], "", ""])
        md.append("")
        print(f"[{i}] {q} -> {res[0]['trich_dan'] if res else '(không có kết quả)'}")
    (out / "truy_van_mau.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    with open(out / "truy_van_mau.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["stt", "cau_hoi", "linh_vuc_loc", "hang", "diem", "trich_dan", "so_hieu", "dieu", "khoan",
                    "diem_luat", "noi_dung_300_ky_tu", "dung_sai(dien_tay)", "ghi_chu"])
        w.writerows(csv_rows)
    print(f"Đã ghi {out / 'truy_van_mau.md'} và {out / 'truy_van_mau.csv'}")


if __name__ == "__main__":
    main()
