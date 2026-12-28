#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
danh_gia_recall.py - Đo chất lượng truy xuất (Recall@K, MRR) của rag/truy_xuat.py trên bộ câu hỏi có đáp án.

Chạy (từ thư mục gốc repo, đã có data/qdrant hoặc Qdrant server và data/chunks/qdrant_cau_hinh.json):
    python rag/danh_gia_recall.py --cau-hoi rag/bo_cau_hoi_danh_gia.csv
    python rag/danh_gia_recall.py --cau-hoi rag/bo_cau_hoi_danh_gia.csv --k-max 20 --khong-loc-linh-vuc

Cách chấm:
  * Một câu "trúng ở hạng r" nếu trong K kết quả đầu có chunk thuộc BẤT KỲ cặp so_hieu|dieu nào ở cột dap_an.
  * Chấm CHẶT (cột tu_khoa): thêm điều kiện chunk phải chứa từ khóa đáp án, vì một Điều dài có thể gồm nhiều chunk.
  * Recall@K = số câu trúng trong top K / số câu có đáp án.  MRR = trung bình của 1/hạng trúng đầu tiên (0 nếu không trúng).
  * Câu loai=ngoai_pham_vi (đáp án rỗng) không tính vào Recall/MRR; chỉ ghi điểm tương đồng cao nhất để tham khảo.
Đầu ra: data/reports/danh_gia_recall.md (tóm tắt) và data/reports/danh_gia_recall.csv (từng câu).
Thêm --as-of-date YYYY-MM-DD để đo khi lọc theo ngày hiệu lực.
Mặc định lọc theo cột linh_vuc như khi Agent gọi; thêm --khong-loc-linh-vuc để tìm trên toàn bộ 4 lĩnh vực (khó hơn).
"""
from __future__ import annotations
import argparse
import csv
from collections import defaultdict
from pathlib import Path

try:
    from .truy_xuat import tim_kiem
except ImportError:
    from truy_xuat import tim_kiem


def doc_cau_hoi(path: str) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def tap_dap_an(chuoi: str) -> set[tuple[str, str]]:
    out = set()
    for p in (chuoi or "").split(";"):
        if "|" in p:
            so, d = p.split("|", 1)
            out.add((so.strip(), d.strip()))
    return out


def hang_dau_tien_trung(ket_qua: list[dict], dap_an: set[tuple[str, str]]) -> int:
    """Hạng (bắt đầu từ 1) của chunk đúng đầu tiên; 0 nếu không có trong danh sách."""
    for i, r in enumerate(ket_qua, 1):
        if (str(r.get("so_hieu", "")), str(r.get("dieu", ""))) in dap_an:
            return i
    return 0


def hang_trung_chat(ket_qua: list[dict], dap_an: set[tuple[str, str]], tu_khoa: str) -> int:
    """Chấm CHẶT: đúng Điều VÀ nội dung chunk có chứa tu_khoa (chunk đúng phần của Điều, không chỉ đúng Điều)."""
    kw = (tu_khoa or "").lower()
    for i, r in enumerate(ket_qua, 1):
        if (str(r.get("so_hieu", "")), str(r.get("dieu", ""))) in dap_an:
            if not kw or kw in (str(r.get("text", "")) + " " + str(r.get("noi_dung", ""))).lower():
                return i
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cau-hoi", default="rag/bo_cau_hoi_danh_gia.csv")
    ap.add_argument("--k-max", type=int, default=10, help="lấy tối đa K kết quả mỗi câu")
    ap.add_argument("--cau-hinh", default="data/chunks/qdrant_cau_hinh.json")
    ap.add_argument("--out", default="data/reports")
    ap.add_argument("--khong-loc-linh-vuc", action="store_true", help="bỏ lọc lĩnh vực, tìm trên toàn bộ dữ liệu")
    ap.add_argument("--as-of-date", default=None, help="chỉ tìm quy định có hiệu lực tại ngày này (YYYY-MM-DD)")
    a = ap.parse_args()

    cau_hoi = doc_cau_hoi(a.cau_hoi)
    ks = [k for k in (1, 3, 5, 10, 20) if k <= a.k_max]
    chi_tiet, nhom, chat = [], defaultdict(list), defaultdict(list)
    for i, c in enumerate(cau_hoi, 1):
        lv = None if (a.khong_loc_linh_vuc or c["linh_vuc"] in ("-", "")) else c["linh_vuc"]
        kq = tim_kiem(c["cau_hoi"], k=a.k_max, linh_vuc=lv, cau_hinh=a.cau_hinh, as_of_date=a.as_of_date)
        dap_an = tap_dap_an(c["dap_an"])
        top1 = kq[0]["diem_tuong_dong"] if kq else 0.0
        if not dap_an:
            chi_tiet.append({**c, "hang": "", "diem_top1": top1, "ket_qua_top1": kq[0]["trich_dan"] if kq else ""})
            print(f"[{i}/{len(cau_hoi)}] (ngoài phạm vi) top1={top1}")
            continue
        h = hang_dau_tien_trung(kq, dap_an)
        hc = hang_trung_chat(kq, dap_an, c.get("tu_khoa", ""))
        chi_tiet.append({**c, "hang": h or f">{a.k_max}", "hang_chat": hc or f">{a.k_max}", "diem_top1": top1,
                         "ket_qua_top1": kq[0]["trich_dan"] if kq else ""})
        nhom["tat_ca"].append(h)
        nhom[f"linh_vuc:{c['linh_vuc']}"].append(h)
        nhom[f"loai:{c['loai']}"].append(h)
        chat["tat_ca"].append(hc)
        chat[f"linh_vuc:{c['linh_vuc']}"].append(hc)
        chat[f"loai:{c['loai']}"].append(hc)
        print(f"[{i}/{len(cau_hoi)}] hạng(Điều)={h or 'không trúng'}  hạng(chặt)={hc or 'không trúng'}  {c['cau_hoi'][:50]}")

    def tinh(ds: list[int]) -> dict:
        n = len(ds)
        d = {f"R@{k}": sum(1 for h in ds if 0 < h <= k) / n for k in ks}
        d["MRR"] = sum((1 / h) for h in ds if h) / n
        d["n"] = n
        return d

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    cot = [f"Recall@{k}" for k in ks] + ["MRR", "Số câu"]
    dong = ["| Nhóm | " + " | ".join(cot) + " |", "|" + "---|" * (len(cot) + 1)]
    for ten in ["tat_ca"] + sorted(k for k in nhom if k != "tat_ca"):
        t = tinh(nhom[ten])
        dong.append(f"| {ten} | " + " | ".join(f"{t[f'R@{k}'] * 100:.1f}%" for k in ks) + f" | {t['MRR']:.3f} | {t['n']} |")
    dong_chat = ["| Nhóm | " + " | ".join(cot) + " |", "|" + "---|" * (len(cot) + 1)]
    for ten in ["tat_ca"] + sorted(k for k in chat if k != "tat_ca"):
        t = tinh(chat[ten])
        dong_chat.append(f"| {ten} | " + " | ".join(f"{t[f'R@{k}'] * 100:.1f}%" for k in ks) + f" | {t['MRR']:.3f} | {t['n']} |")
    kem = [c for c in chi_tiet if c["hang"] == f">{a.k_max}"]
    ngoai = [c for c in chi_tiet if c["loai"] == "ngoai_pham_vi"]
    md = ["# Kết quả đánh giá truy xuất", "",
          f"Bộ câu hỏi: `{a.cau_hoi}`; K tối đa {a.k_max}; lọc lĩnh vực: {'không' if a.khong_loc_linh_vuc else 'có'}; as_of_date: {a.as_of_date or 'không'}.", "",
          "## Chấm theo Điều (đúng số hiệu và Điều; chunk nào của Điều cũng tính)", "", *dong, "",
          "## Chấm CHẶT (đúng Điều và chunk chứa từ khóa đáp án; dùng số này để báo cáo)", "", *dong_chat, "",
          "## Câu không trúng trong top K (chấm theo Điều)", ""]
    md += [f"- {c['id']} ({c['linh_vuc']}): {c['cau_hoi']} (đáp án: {c['dap_an']}; top1: {c['ket_qua_top1']})" for c in kem] or ["- Không có."]
    md += ["", "## Câu ngoài phạm vi (điểm tương đồng cao nhất, để chọn ngưỡng từ chối)", ""]
    md += [f"- {c['id']}: {c['cau_hoi']} -> {c['diem_top1']} ({c['ket_qua_top1']})" for c in ngoai] or ["- Không có."]
    (out / "danh_gia_recall.md").write_text("\n".join(md), encoding="utf-8")
    with (out / "danh_gia_recall.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(chi_tiet[0].keys()))
        w.writeheader()
        w.writerows(chi_tiet)
    print("\n== Chấm theo Điều ==\n" + "\n".join(dong))
    print("\n== Chấm CHẶT (chunk chứa từ khóa) ==\n" + "\n".join(dong_chat))
    print(f"\nĐã ghi {out / 'danh_gia_recall.md'} và {out / 'danh_gia_recall.csv'}")


if __name__ == "__main__":
    main()
