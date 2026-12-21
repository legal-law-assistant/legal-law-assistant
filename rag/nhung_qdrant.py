#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
nhung_qdrant.py - Tạo embedding cho các chunk luật và nạp vào Qdrant.

Cài đặt:   pip3 install qdrant-client sentence-transformers

Chạy (Qdrant chạy ngay trên máy, lưu trong thư mục, không cần Docker):
    python3 nhung_qdrant.py --chunks ketqua/chunks/chunks.jsonl --qdrant-path ketqua/qdrant

Dùng Qdrant server (Docker: docker run -p 6333:6333 qdrant/qdrant):
    python3 nhung_qdrant.py --chunks ketqua/chunks/chunks.jsonl --qdrant-url http://localhost:6333

Đổi model:  --model BAAI/bge-m3 (mặc định) | intfloat/multilingual-e5-base | ...
Thử nhanh với 200 chunk đầu (có tải model thật):  thêm --gioi-han 200
Chạy thử nhanh, không tải model:  thêm --thu-nghiem (vector giả, chỉ để kiểm tra đường ống).
Cả nhóm phải dùng CÙNG model và CÙNG collection khi truy xuất.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import uuid
from pathlib import Path


def load_embedder(model_name: str, thu_nghiem: bool):
    """Trả về (hàm encode(list[str], is_query) -> list[list[float]], số chiều)."""
    if thu_nghiem:
        dim = 64

        def enc(texts, is_query=False):
            out = []
            for t in texts:
                v = [0.0] * dim
                for w in re.findall(r"\w+", t.lower()):
                    h = int(hashlib.md5(w.encode()).hexdigest(), 16)
                    v[h % dim] += 1.0 if (h >> 8) % 2 else -1.0
                n = sum(x * x for x in v) ** 0.5 or 1.0
                out.append([x / n for x in v])
            return out

        return enc, dim
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(model_name)
    model.max_seq_length = 1024 if "bge-m3" in model_name.lower() else 512
    e5 = "e5" in model_name.lower()

    def enc(texts, is_query=False):
        if e5:
            texts = [("query: " if is_query else "passage: ") + t for t in texts]
        return model.encode(texts, batch_size=16, normalize_embeddings=True, show_progress_bar=not is_query).tolist()

    return enc, model.get_sentence_embedding_dimension()


def open_client(path: str | None, url: str | None):
    from qdrant_client import QdrantClient

    return QdrantClient(url=url) if url else QdrantClient(path=path)


def point_id(chunk_id: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, chunk_id))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--chunks", default="data/chunks/chunks.jsonl")
    ap.add_argument("--collection", default="phap_luat")
    ap.add_argument("--model", default="BAAI/bge-m3")
    ap.add_argument("--qdrant-path", default="data/qdrant")
    ap.add_argument("--qdrant-url", default=None)
    ap.add_argument("--batch", type=int, default=64)
    ap.add_argument("--gioi-han", type=int, default=0, help="chỉ nạp N chunk đầu để thử nhanh (0 = nạp hết)")
    ap.add_argument("--thu-nghiem", action="store_true", help="vector giả để kiểm tra đường ống, không tải model")
    a = ap.parse_args()

    from qdrant_client.models import Distance, PointStruct, VectorParams

    rows = [json.loads(l) for l in Path(a.chunks).read_text(encoding="utf-8").splitlines() if l.strip()]
    if a.gioi_han:
        rows = rows[:a.gioi_han]
    print(f"{len(rows)} chunk; model: {'(thử nghiệm)' if a.thu_nghiem else a.model}")
    enc, dim = load_embedder(a.model, a.thu_nghiem)
    client = open_client(a.qdrant_path, a.qdrant_url)
    if client.collection_exists(a.collection):
        client.delete_collection(a.collection)
    client.create_collection(a.collection, vectors_config=VectorParams(size=dim, distance=Distance.COSINE))

    for i in range(0, len(rows), a.batch):
        part = rows[i:i + a.batch]
        vecs = enc([r["text"] for r in part])
        client.upsert(a.collection, points=[PointStruct(id=point_id(r["chunk_id"]), vector=v, payload=r)
                                            for r, v in zip(part, vecs)])
        print(f"  đã nạp {min(i + a.batch, len(rows))}/{len(rows)}", end="\r")
    print(f"\nXong. Collection '{a.collection}': {client.count(a.collection).count} điểm, {dim} chiều.")
    (Path(a.chunks).parent / "qdrant_cau_hinh.json").write_text(json.dumps(
        {"collection": a.collection, "model": "thu-nghiem" if a.thu_nghiem else a.model, "dim": dim,
         "qdrant_path": None if a.qdrant_url else a.qdrant_path, "qdrant_url": a.qdrant_url}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    client.close()


if __name__ == "__main__":
    main()
