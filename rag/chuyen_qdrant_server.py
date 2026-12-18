#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
chuyen_qdrant_server.py - Chép collection từ thư mục Qdrant cục bộ (data/qdrant) sang Qdrant server (Docker),
KHÔNG phải nhúng lại (giữ nguyên vector đã tạo trên Colab).

    docker run -d -p 6333:6333 -v $(pwd)/qdrant_storage:/qdrant/storage qdrant/qdrant
    python rag/chuyen_qdrant_server.py --nguon data/qdrant --dich http://localhost:6333

Xong sẽ cập nhật data/chunks/qdrant_cau_hinh.json để truy_xuat.py kết nối server.
(--dich cũng nhận một đường dẫn thư mục, dùng để thử.)
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--nguon", default="data/qdrant")
    ap.add_argument("--dich", required=True, help="http://localhost:6333 hoặc một thư mục")
    ap.add_argument("--collection", default="phap_luat")
    ap.add_argument("--cau-hinh", default="data/chunks/qdrant_cau_hinh.json")
    ap.add_argument("--khong-ghi-cau-hinh", action="store_true")
    a = ap.parse_args()

    from qdrant_client import QdrantClient
    from qdrant_client.models import Distance, PointStruct, VectorParams

    src = QdrantClient(path=a.nguon)
    la_url = a.dich.startswith("http")
    dst = QdrantClient(url=a.dich) if la_url else QdrantClient(path=a.dich)
    info = src.get_collection(a.collection)
    dim = info.config.params.vectors.size
    tong = src.count(a.collection).count
    if dst.collection_exists(a.collection):
        dst.delete_collection(a.collection)
    dst.create_collection(a.collection, vectors_config=VectorParams(size=dim, distance=Distance.COSINE))

    offset, n = None, 0
    while True:
        pts, offset = src.scroll(a.collection, limit=256, offset=offset, with_payload=True, with_vectors=True)
        if pts:
            dst.upsert(a.collection, points=[PointStruct(id=p.id, vector=p.vector, payload=p.payload) for p in pts])
            n += len(pts)
            print(f"  đã chép {n}/{tong}", end="\r")
        if offset is None:
            break
    kq = dst.count(a.collection).count
    print(f"\nNguồn {tong} point -> đích {kq} point: {'KHỚP' if kq == tong else 'LỆCH, kiểm tra lại'}")

    if not a.khong_ghi_cau_hinh and kq == tong:
        p = Path(a.cau_hinh)
        cfg = json.loads(p.read_text(encoding="utf-8"))
        cfg["qdrant_url"] = a.dich if la_url else None
        cfg["qdrant_path"] = None if la_url else a.dich
        p.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Đã cập nhật {p}")
    src.close()
    dst.close()


if __name__ == "__main__":
    main()
