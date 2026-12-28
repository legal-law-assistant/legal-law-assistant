#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
bo_sung_ngay_ban_hanh.py - Thêm trường ngay_ban_hanh (YYYY-MM-DD) vào chunks.jsonl và payload Qdrant,
KHÔNG cần nhúng lại (vector giữ nguyên, chỉ cập nhật payload).

Các chốt an toàn đã rà soát (PR #26):
  1. Kiểm tra ngày thực tế theo lịch (datetime.date) ở định dạng YYYY-MM-DD.
  2. KHÔNG tự áp ngày chưa xác minh cho văn bản hợp nhất (la_vbhn=True) khi chưa có trong file điền tay.
  3. Hỗ trợ mapping ngày thủ công qua CSV (cột so_hieu,ngay_ban_hanh) để tái lập kết quả.
  4. Kiểm tra đủ 6.632 point (mặc định --expected-points 6632), không thiếu ID hoặc payload rỗng.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import glob
import json
import re
import shutil
import uuid
from pathlib import Path

RE_NGAY = re.compile(r"ngày\s+(\d{1,2})\s+tháng\s+(\d{1,2})\s+năm\s+(\d{4})", re.I)
RE_ISO_DATE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")


def point_id(chunk_id: str) -> str:  # giống nhung_qdrant.point_id
    return str(uuid.uuid5(uuid.NAMESPACE_URL, chunk_id))


def hop_le_iso_date(value: str) -> bool:
    """Validate ngày thực tế theo lịch định dạng YYYY-MM-DD."""
    m = RE_ISO_DATE.match((value or "").strip())
    if not m:
        return False
    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if not (1900 <= y <= 2100):
        return False
    try:
        dt.date(y, mo, d)
        return True
    except ValueError:
        return False


def trich_ngay(header: str) -> str:
    # Ngày sau "Căn cứ" là của văn bản được viện dẫn, không phải của văn bản này
    m = RE_NGAY.search(re.split(r"(?m)^\s*Căn cứ\b", header or "")[0])
    if not m:
        return ""
    d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
    iso = f"{y:04d}-{mo:02d}-{d:02d}"
    return iso if hop_le_iso_date(iso) else ""


def doc_thu_cong(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    mapping: dict[str, str] = {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            so = (r.get("so_hieu") or "").strip()
            ngay = (r.get("ngay_ban_hanh") or "").strip()
            if not so:
                continue
            if ngay and not hop_le_iso_date(ngay):
                raise ValueError(f"Ngày thủ công không hợp lệ cho '{so}': '{ngay}' (yêu cầu YYYY-MM-DD hợp lệ)")
            mapping[so] = ngay
    return mapping


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--processed", default="data/processed")
    ap.add_argument("--chunks", default="data/chunks/chunks.jsonl")
    ap.add_argument("--cau-hinh", default="data/chunks/qdrant_cau_hinh.json")
    ap.add_argument("--thu-cong", default="data/chunks/ngay_ban_hanh_thu_cong.csv")
    ap.add_argument("--out", default="data/reports")
    ap.add_argument("--expected-points", type=int, default=6632)
    ap.add_argument("--cap-nhat-chunks", action="store_true")
    ap.add_argument("--cap-nhat-qdrant", action="store_true")
    a = ap.parse_args()

    thu_cong = doc_thu_cong(Path(a.thu_cong))
    theo_file: dict[str, str] = {}  # file_goc -> ngay (chỉ lưu ngày đã xác minh)
    bang = []
    for p in sorted(glob.glob(f"{a.processed}/*/*.json")):
        d = json.loads(Path(p).read_text(encoding="utf-8"))
        so = d.get("so_hieu", "")
        la_vbhn = bool(d.get("la_vbhn", False))
        tu_dong = trich_ngay(d.get("header_raw", ""))

        if so in thu_cong:
            ngay = thu_cong[so]
            ly_do = "điền tay" if ngay else "thiếu ngày"
            can_xem = not bool(ngay)
        elif la_vbhn:
            # KHÔNG tự áp ngày chưa xác minh cho VBHN
            ngay = ""
            ly_do = "văn bản hợp nhất (chưa xác minh tay)"
            can_xem = True
        else:
            ngay = tu_dong
            ly_do = "" if ngay else "thiếu ngày"
            can_xem = not bool(ngay)

        theo_file[d.get("file_goc", p)] = ngay
        bang.append(
            {
                "so_hieu": so,
                "linh_vuc": d.get("linh_vuc", ""),
                "la_vbhn": la_vbhn,
                "ngay_ban_hanh": ngay,
                "ngay_goi_y_tu_dong": tu_dong if la_vbhn else "",
                "ghi_chu": ("CẦN KIỂM TRA: " + ly_do) if can_xem else ly_do,
                "file_goc": d.get("file_goc", ""),
            }
        )

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    Path(a.chunks).parent.mkdir(parents=True, exist_ok=True)
    Path("data/chunks/ngay_ban_hanh.json").write_text(json.dumps(theo_file, ensure_ascii=False, indent=2), encoding="utf-8")
    if bang:
        with (out / "ngay_ban_hanh.csv").open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(bang[0].keys()))
            w.writeheader()
            w.writerows(bang)
    thieu = [b for b in bang if not b["ngay_ban_hanh"]]
    xem = [b for b in bang if b["ghi_chu"].startswith("CẦN KIỂM TRA")]
    print(f"{len(bang)} văn bản | có ngày xác minh: {len(bang) - len(thieu)} | thiếu/chờ xác minh: {len(thieu)} | cần kiểm tra: {len(xem)}")
    for b in xem:
        print(f"  {b['so_hieu']:<22} {b['ngay_ban_hanh'] or '(trống)':<12} {b['ghi_chu']}")
    print(f"Đã ghi {out / 'ngay_ban_hanh.csv'}")

    if not (a.cap_nhat_chunks or a.cap_nhat_qdrant):
        print("\nChưa sửa gì (chế độ xem trước). Thêm --cap-nhat-chunks hoặc --cap-nhat-qdrant để áp dụng.")
        return
    if thieu:
        print(f"\nCẢNH BÁO: còn {len(thieu)} văn bản chưa có ngày xác minh; các chunk của chúng sẽ có ngay_ban_hanh = \"\".")

    rows = [json.loads(l) for l in Path(a.chunks).read_text(encoding="utf-8").splitlines() if l.strip()]
    if any(not r.get("chunk_id") for r in rows):
        raise RuntimeError("Phát hiện chunk thiếu chunk_id trong chunks.jsonl; dừng để bảo vệ dữ liệu.")
    if a.expected_points and len(rows) != a.expected_points:
        raise RuntimeError(f"Số chunk không khớp: got={len(rows)}, expected={a.expected_points}")

    khong_khop = {r.get("file_goc", "") for r in rows} - set(theo_file)
    if khong_khop:
        print(f"CẢNH BÁO: {len(khong_khop)} file_goc trong chunks không có trong data/processed: {sorted(khong_khop)[:5]}")
    for r in rows:
        r["ngay_ban_hanh"] = theo_file.get(r.get("file_goc", ""), "")

    if a.cap_nhat_chunks:
        bak = Path(a.chunks + ".bak")
        shutil.copyfile(a.chunks, bak)
        Path(a.chunks).write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
        print(f"Đã ghi lại {a.chunks} ({len(rows)} chunk, bản sao: {bak})")

    if a.cap_nhat_qdrant:
        cfg = json.loads(Path(a.cau_hinh).read_text(encoding="utf-8"))
        from qdrant_client import QdrantClient
        from qdrant_client.models import FieldCondition, Filter

        client = QdrantClient(url=cfg["qdrant_url"]) if cfg.get("qdrant_url") else QdrantClient(path=cfg["qdrant_path"])
        try:
            tong_truoc = client.count(cfg["collection"]).count
            if a.expected_points and tong_truoc != a.expected_points:
                raise RuntimeError(f"Qdrant count không khớp: got={tong_truoc}, expected={a.expected_points}")

            theo_ngay: dict[str, list[str]] = {}
            for r in rows:
                theo_ngay.setdefault(r["ngay_ban_hanh"], []).append(point_id(r["chunk_id"]))
            for ngay, ids in theo_ngay.items():
                for i in range(0, len(ids), 500):
                    client.set_payload(cfg["collection"], payload={"ngay_ban_hanh": ngay}, points=ids[i : i + 500])

            tong_sau = client.count(cfg["collection"]).count
            rong = client.count(
                cfg["collection"],
                count_filter=Filter(must=[FieldCondition(key="ngay_ban_hanh", match={"value": ""})]),
            ).count
            print(f"Đã cập nhật payload Qdrant: {tong_truoc} -> {tong_sau} point, trong đó {rong} point ngay_ban_hanh rỗng.")
        finally:
            client.close()


if __name__ == "__main__":
    main()
