#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
bo_sung_ngay_ban_hanh.py - Thêm trường ngay_ban_hanh (YYYY-MM-DD) vào chunks.jsonl và payload Qdrant,
KHÔNG cần nhúng lại (vector giữ nguyên, chỉ cập nhật payload).

Ngày ban hành lấy từ dòng "ngày .. tháng .. năm .." đầu tiên trong header_raw của data/processed/<lĩnh vực>/*.json.
Văn bản hợp nhất (la_vbhn) và văn bản không tìm được ngày bị đánh dấu "CẦN KIỂM TRA" để người đọc đối chiếu bản gốc,
vì dòng ngày đầu tiên có thể là ngày hợp nhất hoặc ngày của văn bản gốc.

Ba bước, mỗi bước chạy riêng:
  1) Xem trước (mặc định, không sửa gì):
       python rag/bo_sung_ngay_ban_hanh.py
     In bảng văn bản + ngày, ghi data/chunks/ngay_ban_hanh.json và data/reports/ngay_ban_hanh.csv.
  2) Điền tay các văn bản thiếu/sai: tạo file data/chunks/ngay_ban_hanh_thu_cong.csv (cột so_hieu,ngay_ban_hanh) rồi chạy lại bước 1.
  3) Áp dụng:
       python rag/bo_sung_ngay_ban_hanh.py --cap-nhat-chunks      # ghi lại chunks.jsonl (có bản sao .bak)
       python rag/bo_sung_ngay_ban_hanh.py --cap-nhat-qdrant      # set_payload cho các point (đóng mọi tiến trình khác đang mở data/qdrant)
"""
from __future__ import annotations
import argparse
import csv
import glob
import json
import re
import shutil
import uuid
from pathlib import Path

RE_NGAY = re.compile(r"ngày\s+(\d{1,2})\s+tháng\s+(\d{1,2})\s+năm\s+(\d{4})", re.I)


def point_id(chunk_id: str) -> str:  # giống nhung_qdrant.point_id
    return str(uuid.uuid5(uuid.NAMESPACE_URL, chunk_id))


def trich_ngay(header: str) -> str:
    m = RE_NGAY.search(header or "")
    if not m:
        return ""
    d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
    return f"{y:04d}-{mo:02d}-{d:02d}" if 1 <= d <= 31 and 1 <= mo <= 12 and 1900 <= y <= 2100 else ""


def doc_thu_cong(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        return {r["so_hieu"].strip(): r["ngay_ban_hanh"].strip() for r in csv.DictReader(f) if r.get("so_hieu")}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--processed", default="data/processed")
    ap.add_argument("--chunks", default="data/chunks/chunks.jsonl")
    ap.add_argument("--cau-hinh", default="data/chunks/qdrant_cau_hinh.json")
    ap.add_argument("--thu-cong", default="data/chunks/ngay_ban_hanh_thu_cong.csv")
    ap.add_argument("--out", default="data/reports")
    ap.add_argument("--cap-nhat-chunks", action="store_true")
    ap.add_argument("--cap-nhat-qdrant", action="store_true")
    a = ap.parse_args()

    thu_cong = doc_thu_cong(Path(a.thu_cong))
    theo_file: dict[str, str] = {}  # file_goc -> ngay
    bang = []
    for p in sorted(glob.glob(f"{a.processed}/*/*.json")):
        d = json.loads(Path(p).read_text(encoding="utf-8"))
        so = d.get("so_hieu", "")
        tu_dong = trich_ngay(d.get("header_raw", ""))
        ngay = thu_cong.get(so) or tu_dong
        can_xem = (not ngay) or d.get("la_vbhn", False)
        ly_do = "thiếu ngày" if not ngay else ("văn bản hợp nhất" if d.get("la_vbhn") else "")
        if so in thu_cong:
            ly_do = "điền tay" if ngay else ly_do
            can_xem = False
        theo_file[d.get("file_goc", p)] = ngay
        bang.append({"so_hieu": so, "linh_vuc": d.get("linh_vuc", ""), "la_vbhn": d.get("la_vbhn", False),
                     "ngay_ban_hanh": ngay, "ghi_chu": ("CẦN KIỂM TRA: " + ly_do) if can_xem else ly_do,
                     "file_goc": d.get("file_goc", "")})

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    Path(a.chunks).parent.mkdir(parents=True, exist_ok=True)
    Path("data/chunks/ngay_ban_hanh.json").write_text(json.dumps(theo_file, ensure_ascii=False, indent=2), encoding="utf-8")
    with (out / "ngay_ban_hanh.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(bang[0].keys()))
        w.writeheader()
        w.writerows(bang)
    thieu = [b for b in bang if not b["ngay_ban_hanh"]]
    xem = [b for b in bang if b["ghi_chu"].startswith("CẦN KIỂM TRA")]
    print(f"{len(bang)} văn bản | có ngày: {len(bang) - len(thieu)} | thiếu: {len(thieu)} | cần kiểm tra: {len(xem)}")
    for b in xem:
        print(f"  {b['so_hieu']:<22} {b['ngay_ban_hanh'] or '(trống)':<12} {b['ghi_chu']}")
    print(f"Đã ghi {out / 'ngay_ban_hanh.csv'}")

    if not (a.cap_nhat_chunks or a.cap_nhat_qdrant):
        print("\nChưa sửa gì (chế độ xem trước). Thêm --cap-nhat-chunks hoặc --cap-nhat-qdrant để áp dụng.")
        return
    if thieu:
        print(f"\nCẢNH BÁO: còn {len(thieu)} văn bản chưa có ngày; các chunk của chúng sẽ có ngay_ban_hanh = \"\".")

    rows = [json.loads(l) for l in Path(a.chunks).read_text(encoding="utf-8").splitlines() if l.strip()]
    khong_khop = {r.get("file_goc", "") for r in rows} - set(theo_file)
    if khong_khop:
        print(f"CẢNH BÁO: {len(khong_khop)} file_goc trong chunks không có trong data/processed: {sorted(khong_khop)[:5]}")
    for r in rows:
        r["ngay_ban_hanh"] = theo_file.get(r.get("file_goc", ""), "")

    if a.cap_nhat_chunks:
        shutil.copyfile(a.chunks, a.chunks + ".bak")
        Path(a.chunks).write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
        print(f"Đã ghi lại {a.chunks} ({len(rows)} chunk, bản sao: {a.chunks}.bak)")

    if a.cap_nhat_qdrant:
        cfg = json.loads(Path(a.cau_hinh).read_text(encoding="utf-8"))
        from qdrant_client import QdrantClient

        client = QdrantClient(url=cfg["qdrant_url"]) if cfg.get("qdrant_url") else QdrantClient(path=cfg["qdrant_path"])
        theo_ngay: dict[str, list[str]] = {}
        for r in rows:
            theo_ngay.setdefault(r["ngay_ban_hanh"], []).append(point_id(r["chunk_id"]))
        for ngay, ids in theo_ngay.items():
            for i in range(0, len(ids), 500):
                client.set_payload(cfg["collection"], payload={"ngay_ban_hanh": ngay}, points=ids[i:i + 500])
        # kiểm tra lại: đếm point có ngay_ban_hanh khác rỗng
        from qdrant_client.models import FieldCondition, Filter, IsEmptyCondition, PayloadField
        tong = client.count(cfg["collection"]).count
        rong = client.count(cfg["collection"], count_filter=Filter(must=[FieldCondition(key="ngay_ban_hanh", match={"value": ""})])).count
        print(f"Đã cập nhật payload Qdrant: {tong} point, trong đó {rong} point ngay_ban_hanh rỗng.")
        client.close()


if __name__ == "__main__":
    main()
