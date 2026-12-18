#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
thong_ke_points.py - Thống kê số point (chunk) theo từng văn bản pháp luật.

    python rag/thong_ke_points.py                # đọc data/chunks/chunks.jsonl
    python rag/thong_ke_points.py --qdrant       # đối chiếu thêm với số point thực tế trong Qdrant

Đầu ra: data/reports/thong_ke_points.csv (mở bằng Excel) và data/reports/thong_ke_points.md (báo cáo).
Mỗi chunk trong chunks.jsonl = một point trong Qdrant.
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
from pathlib import Path


def doc_chunks(path: Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def dem_qdrant(cau_hinh: Path) -> tuple[int, dict]:
    """Trả về (tổng số point, {file_goc: số point}) đọc trực tiếp từ Qdrant (không cần tải model)."""
    try:
        from .nhung_qdrant import open_client
    except ImportError:
        from nhung_qdrant import open_client
    cfg = json.loads(cau_hinh.read_text(encoding="utf-8"))
    client = open_client(cfg.get("qdrant_path"), cfg.get("qdrant_url"))
    dem, offset = collections.Counter(), None
    while True:
        pts, offset = client.scroll(cfg["collection"], limit=1000, offset=offset,
                                    with_payload=["file_goc"], with_vectors=False)
        for p in pts:
            dem[p.payload.get("file_goc", "")] += 1
        if offset is None:
            break
    tong = client.count(cfg["collection"]).count
    client.close()
    return tong, dict(dem)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--chunks", default="data/chunks/chunks.jsonl")
    ap.add_argument("--out", default="data/reports")
    ap.add_argument("--qdrant", action="store_true", help="đối chiếu với Qdrant (cần thư mục data/qdrant hoặc server)")
    ap.add_argument("--cau-hinh", default="data/chunks/qdrant_cau_hinh.json")
    a = ap.parse_args()

    rows = doc_chunks(Path(a.chunks))
    docs: dict[str, dict] = {}
    for c in rows:
        d = docs.setdefault(c["file_goc"], {
            "file_goc": c["file_goc"], "linh_vuc": c["linh_vuc"], "so_hieu": c["so_hieu"],
            "loai_van_ban": c["loai_van_ban"], "ten_van_ban": c["ten_van_ban"],
            "la_vbhn": c["la_vbhn"], "la_van_ban_sua_doi": c["la_van_ban_sua_doi"],
            "so_point": 0, "dieu": set(), "dai_nhat": 0})
        d["so_point"] += 1
        d["dieu"].add((c["phan"], c["dieu"]))
        d["dai_nhat"] = max(d["dai_nhat"], len(c["text"]))
    ds = sorted(docs.values(), key=lambda d: (d["linh_vuc"], -d["so_point"]))
    tong = len(rows)

    q_tong, q_dem = (None, {})
    if a.qdrant:
        q_tong, q_dem = dem_qdrant(Path(a.cau_hinh))

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    cot = ["linh_vuc", "so_hieu", "loai_van_ban", "ten_van_ban", "file_goc", "la_vbhn",
           "la_van_ban_sua_doi", "so_dieu", "so_point", "do_dai_chunk_lon_nhat"]
    if a.qdrant:
        cot += ["so_point_trong_qdrant", "khop"]
    with open(out / "thong_ke_points.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(cot)
        for d in ds:
            r = [d["linh_vuc"], d["so_hieu"], d["loai_van_ban"], d["ten_van_ban"], d["file_goc"], d["la_vbhn"],
                 d["la_van_ban_sua_doi"], len(d["dieu"]), d["so_point"], d["dai_nhat"]]
            if a.qdrant:
                n = q_dem.get(d["file_goc"], 0)
                r += [n, "OK" if n == d["so_point"] else "LỆCH"]
            w.writerow(r)

    theo_lv = collections.defaultdict(lambda: [0, 0, 0])
    for d in ds:
        s = theo_lv[d["linh_vuc"]]
        s[0] += 1
        s[1] += len(d["dieu"])
        s[2] += d["so_point"]
    md = ["# Thống kê point theo văn bản pháp luật", "",
          f"- Tổng số văn bản: **{len(ds)}**", f"- Tổng số point (chunk): **{tong}**"]
    if a.qdrant:
        md.append(f"- Số point trong Qdrant: **{q_tong}** ({'khớp' if q_tong == tong else 'LỆCH so với chunks.jsonl'})")
    md += ["", "## Theo lĩnh vực", "", "| Lĩnh vực | Số văn bản | Số Điều | Số point |", "|---|---:|---:|---:|"]
    for lv, (n, dieu, p) in sorted(theo_lv.items()):
        md.append(f"| {lv} | {n} | {dieu} | {p} |")
    md.append(f"| **Tổng** | **{len(ds)}** | **{sum(v[1] for v in theo_lv.values())}** | **{tong}** |")
    md += ["", "## Theo văn bản", "", "| Lĩnh vực | Số hiệu | Văn bản | Số Điều | Số point |", "|---|---|---|---:|---:|"]
    for d in ds:
        ten = d["ten_van_ban"] or d["file_goc"]
        md.append(f"| {d['linh_vuc']} | {d['so_hieu']} | {ten[:70].replace('|', '/')} | {len(d['dieu'])} | {d['so_point']} |")
    (out / "thong_ke_points.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    print(f"{len(ds)} văn bản, {tong} point.")
    for lv, (n, dieu, p) in sorted(theo_lv.items()):
        print(f"  {lv}: {n} văn bản, {p} point")
    if a.qdrant:
        lech = [d["file_goc"] for d in ds if q_dem.get(d["file_goc"], 0) != d["so_point"]]
        print(f"Qdrant: {q_tong} point ({'khớp' if q_tong == tong and not lech else 'LỆCH: ' + str(lech[:5])})")
    print(f"Đã ghi {out / 'thong_ke_points.csv'} và {out / 'thong_ke_points.md'}")


if __name__ == "__main__":
    main()
