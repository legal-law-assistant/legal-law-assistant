#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
bo_sung_hieu_luc.py - Bổ sung ngay_hieu_luc, ngay_het_hieu_luc, version_id, version_date, ngay_hop_nhat
vào chunks.jsonl và payload Qdrant. KHÔNG nhúng lại, KHÔNG sửa ngay_ban_hanh.

    python rag/bo_sung_hieu_luc.py                       # xem trước, chỉ ghi data/reports/hieu_luc.csv
    python rag/bo_sung_hieu_luc.py --cap-nhat-chunks     # ghi chunks.jsonl (sao lưu .bak)
    python rag/bo_sung_hieu_luc.py --cap-nhat-qdrant     # cập nhật payload Qdrant

Ngày riêng của từng Điều/Khoản và ngày điền tay nằm ở rag/hieu_luc_thu_cong.csv, dòng nào cũng phải có can_cu.
"""
from __future__ import annotations

import argparse
import csv
import json
import shutil
import uuid
from pathlib import Path

try:
    from .hieu_luc import FILE_THU_CONG, TRUONG_HIEU_LUC, doc_thu_cong, gan_metadata
except ImportError:
    from hieu_luc import FILE_THU_CONG, TRUONG_HIEU_LUC, doc_thu_cong, gan_metadata


def _phan_moi(r: dict) -> dict:
    return {k: r[k] for k in TRUONG_HIEU_LUC}


def cap_nhat_qdrant(rows: list[dict], cau_hinh: str) -> None:
    from qdrant_client import QdrantClient

    cfg = json.loads(Path(cau_hinh).read_text(encoding="utf-8"))
    client = QdrantClient(url=cfg["qdrant_url"]) if cfg.get("qdrant_url") else QdrantClient(path=cfg["qdrant_path"])
    try:
        n = client.count(cfg["collection"]).count
        if n != len(rows):
            raise RuntimeError(f"Qdrant có {n} point, chunks.jsonl có {len(rows)}; dừng.")
        nhom: dict[str, list[str]] = {}
        for r in rows:
            pid = str(uuid.uuid5(uuid.NAMESPACE_URL, r["chunk_id"]))  # giống nhung_qdrant.point_id
            nhom.setdefault(json.dumps(_phan_moi(r), ensure_ascii=False), []).append(pid)
        for payload, ids in nhom.items():
            for i in range(0, len(ids), 500):
                client.set_payload(cfg["collection"], payload=json.loads(payload), points=ids[i:i + 500])
        print(f"Qdrant: đã cập nhật payload {n} point.")
    finally:
        client.close()


def ghi_bao_cao(bang: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(bang[0]))
        w.writeheader()
        w.writerows(bang)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--chunks", default="data/chunks/chunks.jsonl")
    ap.add_argument("--cau-hinh", default="data/chunks/qdrant_cau_hinh.json")
    ap.add_argument("--thu-cong", default=str(FILE_THU_CONG))
    ap.add_argument("--bao-cao", default="data/reports/hieu_luc.csv")
    ap.add_argument("--cap-nhat-chunks", action="store_true")
    ap.add_argument("--cap-nhat-qdrant", action="store_true")
    a = ap.parse_args()

    rows = [json.loads(l) for l in Path(a.chunks).read_text(encoding="utf-8").splitlines() if l.strip()]
    if not rows or len({r["chunk_id"] for r in rows}) != len(rows):
        raise SystemExit("chunks.jsonl rỗng hoặc trùng chunk_id; dừng.")
    thu_cong = doc_thu_cong(a.thu_cong)
    bang = gan_metadata(rows, thu_cong)

    if a.cap_nhat_chunks:
        shutil.copyfile(a.chunks, a.chunks + ".bak")
        Path(a.chunks).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
        print(f"Đã ghi {a.chunks} (bản sao: {a.chunks}.bak)")
    if a.cap_nhat_qdrant:
        cap_nhat_qdrant(rows, a.cau_hinh)

    ghi_bao_cao(bang, Path(a.bao_cao))
    can = [b for b in bang if b["can_bo_sung"]]
    print(f"{len(bang)} văn bản, {sum(1 for b in bang if b['ngay_hieu_luc'])} có ngay_hieu_luc; cần bổ sung: {len(can)}")
    for b in can:
        print(f"  {b['so_hieu']:<24} {b['can_bo_sung']}")
    print(f"Báo cáo: {a.bao_cao}")


if __name__ == "__main__":
    main()
