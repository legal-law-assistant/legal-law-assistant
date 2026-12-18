#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
truy_xuat.py - Tìm Top-K đoạn luật liên quan đến câu hỏi (Evidence cho Agent).

Dùng như module:
    from truy_xuat import tim_kiem
    ket_qua = tim_kiem("Phạt vượt đèn đỏ xe máy bao nhiêu?", k=5, linh_vuc="giao_thong")
    for r in ket_qua: print(r["trich_dan"], r["diem_tuong_dong"], r["noi_dung"][:200])

Dùng từ dòng lệnh:
    python3 truy_xuat.py "Tuổi nghỉ hưu của lao động nữ" --k 5 --linh-vuc lao_dong
Đọc cấu hình (model, collection, nơi đặt Qdrant) từ qdrant_cau_hinh.json do nhung_qdrant.py ghi ra.
"""
from __future__ import annotations

import argparse
import atexit
import json
from pathlib import Path

try:
    from .nhung_qdrant import load_embedder, open_client
except ImportError:
    from nhung_qdrant import load_embedder, open_client

_CACHE: dict = {}


def _khoi_tao(cau_hinh: str):
    if cau_hinh not in _CACHE:
        cfg = json.loads(Path(cau_hinh).read_text(encoding="utf-8"))
        enc, _ = load_embedder(cfg["model"], cfg["model"] == "thu-nghiem")
        client = open_client(cfg.get("qdrant_path"), cfg.get("qdrant_url"))
        atexit.register(client.close)  # đóng sạch khi thoát, tránh thông báo lỗi lúc tắt chương trình
        _CACHE[cau_hinh] = (cfg, enc, client)
    return _CACHE[cau_hinh]


def tim_kiem(cau_hoi: str, k: int = 5, linh_vuc: str | None = None,
             cau_hinh: str = "data/chunks/qdrant_cau_hinh.json") -> list[dict]:
    """Trả về k đoạn luật gần nhất: trich_dan, van_ban, dieu, khoan, diem (điểm của luật), noi_dung, text, diem_tuong_dong (cosine)."""
    from qdrant_client.models import FieldCondition, Filter, MatchValue

    cfg, enc, client = _khoi_tao(cau_hinh)
    flt = Filter(must=[FieldCondition(key="linh_vuc", match=MatchValue(value=linh_vuc))]) if linh_vuc else None
    vec = enc([cau_hoi], is_query=True)[0]
    hits = client.query_points(cfg["collection"], query=vec, limit=k, query_filter=flt, with_payload=True).points
    return [{**h.payload, "diem_tuong_dong": round(h.score, 4)} for h in hits]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cau_hoi")
    ap.add_argument("--k", type=int, default=5)
    ap.add_argument("--linh-vuc", default=None, help="giao_thong | giao_duc | lao_dong | dan_su")
    ap.add_argument("--cau-hinh", default="data/chunks/qdrant_cau_hinh.json")
    a = ap.parse_args()
    for i, r in enumerate(tim_kiem(a.cau_hoi, a.k, a.linh_vuc, a.cau_hinh), 1):
        print(f"{i}. [{r['diem_tuong_dong']}] {r['trich_dan']}\n   {r['noi_dung'][:220].replace(chr(10), ' ')}...\n")
