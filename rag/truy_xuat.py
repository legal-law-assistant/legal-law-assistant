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
    from .hieu_luc import chuan_hoa_ngay, loc_theo_ngay
    from .nhung_qdrant import load_embedder, open_client
except ImportError:
    from hieu_luc import chuan_hoa_ngay, loc_theo_ngay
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


def _bo_loc(linh_vuc: str | None, ngay: str):
    """Bộ lọc Qdrant. Trường ngày rỗng không khớp điều kiện khoảng ngày nào, nên chunk thiếu ngay_hieu_luc bị loại."""
    from qdrant_client.models import DatetimeRange, FieldCondition, Filter, MatchValue

    must, must_not = [], []
    if linh_vuc:
        must.append(FieldCondition(key="linh_vuc", match=MatchValue(value=linh_vuc)))
    if ngay:
        must.append(FieldCondition(key="ngay_hieu_luc", range=DatetimeRange(lte=ngay)))
        must_not.append(FieldCondition(key="ngay_het_hieu_luc", range=DatetimeRange(lt=ngay)))
        must_not += [FieldCondition(key=key, range=DatetimeRange(gt=ngay))
                     for key in ("version_date", "ngay_hop_nhat", "ngay_ban_hanh")]
        must_not.append(Filter(must=[FieldCondition(key="la_vbhn", match=MatchValue(value=True)),
                                     FieldCondition(key="ngay_hop_nhat", match=MatchValue(value=""))]))
    return Filter(must=must or None, must_not=must_not or None) if must or must_not else None


def tim_kiem(cau_hoi: str, k: int = 5, linh_vuc: str | None = None,
             cau_hinh: str = "data/chunks/qdrant_cau_hinh.json", as_of_date: str | None = None) -> list[dict]:
    """Trả về k đoạn luật gần nhất: trich_dan, van_ban, dieu, khoan, diem (điểm của luật), noi_dung, text, diem_tuong_dong (cosine).

    as_of_date (YYYY-MM-DD hoặc DD/MM/YYYY): chỉ lấy chunk chắc chắn có hiệu lực tại ngày đó; bỏ trống thì không lọc ngày.
    """
    ngay = chuan_hoa_ngay(as_of_date)
    cfg, enc, client = _khoi_tao(cau_hinh)
    vec = enc([cau_hoi], is_query=True)[0]
    hits = client.query_points(cfg["collection"], query=vec, limit=k, query_filter=_bo_loc(linh_vuc, ngay), with_payload=True).points
    return loc_theo_ngay([{**h.payload, "diem_tuong_dong": round(h.score, 4)} for h in hits], ngay)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cau_hoi")
    ap.add_argument("--k", type=int, default=5)
    ap.add_argument("--linh-vuc", default=None, help="giao_thong | giao_duc | lao_dong | dan_su")
    ap.add_argument("--cau-hinh", default="data/chunks/qdrant_cau_hinh.json")
    ap.add_argument("--as-of-date", default=None, help="chỉ lấy quy định có hiệu lực tại ngày này (YYYY-MM-DD)")
    a = ap.parse_args()
    for i, r in enumerate(tim_kiem(a.cau_hoi, a.k, a.linh_vuc, a.cau_hinh, a.as_of_date), 1):
        print(f"{i}. [{r['diem_tuong_dong']}] {r['trich_dan']}\n   {r['noi_dung'][:220].replace(chr(10), ' ')}...\n")
