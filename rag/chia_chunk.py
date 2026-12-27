#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
chia_chunk_v4.py - Chia văn bản luật (JSON từ lam_sach_luat.py) thành chunk để embedding / nạp Qdrant.

Nguyên tắc: mỗi chunk không vượt quá --max-chars ký tự, KHÔNG gộp nhiều Điều vào một chunk
(để trích dẫn Điều/Khoản/Điểm luôn chính xác). Điều ngắn = 1 chunk; Điều dài tách theo Khoản,
Khoản dài tách theo Điểm, Điểm dài quá thì tách theo câu.

    python3 chia_chunk_v4.py --processed ketqua/processed --out ketqua/chunks
    python3 chia_chunk_v4.py --processed ketqua/processed --out ketqua/chunks --max-chars 1500

Đầu ra: <out>/chunks.jsonl (mỗi dòng một chunk) và <out>/thong_ke_chunk.txt.
Trường "text" dùng để embedding (có tiền tố tên văn bản/chương/Điều); "noi_dung" là phần thân thuần.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

try:
    from .hieu_luc import gan_metadata
except ImportError:
    from hieu_luc import gan_metadata


def split_sentences(text: str, max_chars: int) -> list[str]:
    """Cắt đoạn quá dài theo câu/dấu chấm phẩy, gói lại không vượt max_chars."""
    parts = re.split(r"(?<=[\.;])\s+", text)
    out, cur = [], ""
    for p in parts:
        while len(p) > max_chars:  # câu dài bất thường: cắt cứng theo khoảng trắng
            cut = p.rfind(" ", 0, max_chars)
            cut = cut if cut > max_chars // 2 else max_chars
            if cur:
                out.append(cur)
                cur = ""
            out.append(p[:cut].strip())
            p = p[cut:].strip()
        if cur and len(cur) + 1 + len(p) > max_chars:
            out.append(cur)
            cur = p
        else:
            cur = f"{cur} {p}".strip()
    if cur:
        out.append(cur)
    return out


def build_units(d: dict, max_chars: int) -> list[dict]:
    """Chia một Điều thành các đơn vị nhỏ (mỗi đơn vị <= max_chars) kèm nhãn khoản/điểm."""
    units = []
    if d.get("mo_dau"):
        for t in split_sentences(d["mo_dau"], max_chars):
            units.append({"khoan": None, "diem": None, "text": t})
    for k in d.get("khoan", []):
        head = f"{k['so']}. {k['noi_dung']}".strip()
        diem_lines = [(dm["ky_hieu"], f"{dm['ky_hieu']}) {dm['noi_dung']}".strip()) for dm in k.get("diem", [])]
        full = "\n".join([head] + [t for _, t in diem_lines])
        if len(full) <= max_chars:
            units.append({"khoan": k["so"], "diem": None, "text": full})
            continue
        # Khoản dài: gói theo Điểm (khoản đầu mệnh đề đi cùng điểm đầu tiên)
        pieces = [(None, head)] + diem_lines
        # Chunk tiếp theo của Khoản dài phải mang lại câu dẫn của Khoản (ví dụ 'Phạt tiền từ ... đối với ...:'),
        # nếu không đoạn chỉ có các hành vi/điểm mà không có mức phạt hay điều kiện áp dụng.
        head_short = head if len(head) <= 420 else head[:417].rstrip() + "..."
        prefix = f"Khoản {k['so']} (tiếp): {head_short}\n"
        lim_piece = max(300, max_chars - len(prefix) - 2)
        cur_text, cur_diem, started = "", [], False

        def flush():
            nonlocal cur_text, cur_diem, started
            if cur_text:
                units.append({"khoan": k["so"], "diem": (cur_diem[0], cur_diem[-1]) if cur_diem else None,
                              "text": cur_text})
                started = True
            cur_text, cur_diem = "", []

        for kyhieu, t in pieces:
            for sub in (split_sentences(t, lim_piece) if len(t) > lim_piece else [t]):
                if cur_text and len(cur_text) + 1 + len(sub) > max_chars:
                    flush()
                if not cur_text and started:
                    cur_text = prefix + sub
                else:
                    cur_text = f"{cur_text}\n{sub}".strip()
                if kyhieu and kyhieu not in cur_diem:
                    cur_diem.append(kyhieu)
        flush()
    return units


def slug_file(name: str) -> str:
    import unicodedata
    s = unicodedata.normalize("NFD", name.replace("đ", "d").replace("Đ", "D"))
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")[:40]


def range_label(vals: list) -> str | None:
    vals = [v for v in vals if v]
    if not vals:
        return None
    return vals[0] if vals[0] == vals[-1] else f"{vals[0]}-{vals[-1]}"


def make_chunks(doc: dict, max_chars: int):
    loai, so_hieu = doc.get("loai_van_ban", ""), doc.get("so_hieu", "")
    ten = doc.get("ten_van_ban", "")
    ten_hien_thi = f"{loai} {so_hieu}".strip() or doc.get("file_goc", "")
    for d in doc.get("dieu", []):
        ten_phan = (d.get("ten_phan") or "").strip()
        van_ban = f"{ten_phan.capitalize()} (kèm theo {ten_hien_thi})" if ten_phan else ten_hien_thi
        cut = lambda t: t if len(t) <= 220 else t[:217].rstrip() + "..."
        header_lines = [cut(f"{van_ban}" + (f" - {ten}" if ten and not ten_phan else ""))]
        if d.get("chuong"):
            header_lines.append(cut(d["chuong"]))
        header_lines.append(cut(f"Điều {d['dieu']}. {d['ten_dieu']}".strip()))
        header = "\n".join(header_lines)
        budget = max(300, max_chars - len(header) - 2)  # chừa chỗ cho tiền tố
        units = build_units(d, budget)
        if not units and d.get("ten_dieu"):  # Điều chỉ có tiêu đề (nội dung dính trong tên): vẫn giữ lại
            units = [{"khoan": None, "diem": None, "text": d["ten_dieu"]}]
        if not units:
            continue
        # gói các đơn vị liên tiếp vào chunk
        groups, cur = [], []
        for u in units:
            size = sum(len(x["text"]) + 1 for x in cur) + len(u["text"])
            if cur and size > budget:
                groups.append(cur)
                cur = []
            cur.append(u)
        if cur:
            groups.append(cur)
        for gi, g in enumerate(groups):
            body = "\n".join(u["text"] for u in g)
            khoan = range_label([u["khoan"] for u in g])
            diem_vals = [x for u in g if u["diem"] for x in u["diem"]]
            diem = range_label(diem_vals) if khoan and "-" not in khoan else None
            cite = f"Điều {d['dieu']}" + (f" khoản {khoan}" if khoan else "") + (f" điểm {diem}" if diem else "")
            yield {
                "chunk_id": f"{d['id']}_c{gi + 1}",
                "dieu_id": d["id"],
                "van_ban": van_ban,
                "so_hieu": so_hieu,
                "ten_van_ban": ten,
                "loai_van_ban": loai,
                "linh_vuc": doc.get("linh_vuc", ""),
                "la_vbhn": doc.get("la_vbhn", False),
                "la_van_ban_sua_doi": doc.get("la_van_ban_sua_doi", False),
                "file_goc": doc.get("file_goc", ""),
                "ngay_ban_hanh": doc.get("ngay_ban_hanh", ""),
                "phan": d.get("phan", 0),
                "ten_phan": ten_phan,
                "chuong": d.get("chuong", ""),
                "dieu": d["dieu"],
                "ten_dieu": d["ten_dieu"],
                "khoan": khoan,
                "diem": diem,
                "trich_dan": f"{cite}, {van_ban}",
                "noi_dung": body,
                "text": f"{header}\n{body}",
            }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--processed", default="data/processed")
    ap.add_argument("--out", default="data/chunks")
    ap.add_argument("--max-chars", type=int, default=1800, help="độ dài tối đa một chunk (ký tự)")
    a = ap.parse_args()

    files = sorted(Path(a.processed).rglob("*.json"))
    if not files:
        raise SystemExit(f"Không thấy file JSON trong {a.processed}. Chạy lam_sach_luat.py trước.")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    n, lens, per_doc = 0, [], []
    used_ids: set[str] = set()
    so_hieu_files: dict[str, list[str]] = {}
    # bo_sung_ngay_ban_hanh.py ghi file này; đọc lại để chia chunk lần nữa không làm mất ngày ban hành
    f_ngay = out / "ngay_ban_hanh.json"
    ngay_da_co = json.loads(f_ngay.read_text(encoding="utf-8")) if f_ngay.exists() else {}
    with open(out / "chunks.jsonl", "w", encoding="utf-8") as f:
        for p in files:
            doc = json.loads(p.read_text(encoding="utf-8"))
            doc["ngay_ban_hanh"] = doc.get("ngay_ban_hanh") or ngay_da_co.get(doc.get("file_goc"), "")
            chunks = list(make_chunks(doc, a.max_chars))
            for c in chunks:
                if c["chunk_id"] in used_ids:  # hai file trùng số hiệu: thêm hậu tố để không ghi đè nhau khi nạp Qdrant
                    c["chunk_id"] = f"{c['chunk_id']}__{slug_file(doc.get('file_goc', p.stem))}"
                used_ids.add(c["chunk_id"])
            if chunks:
                gan_metadata(chunks)
            for c in chunks:
                f.write(json.dumps(c, ensure_ascii=False) + "\n")
                lens.append(len(c["text"]))
            cnt = len(chunks)
            n += cnt
            per_doc.append((doc.get("file_goc", p.name), len(doc.get("dieu", [])), cnt))
            so_hieu_files.setdefault(doc.get("so_hieu") or doc.get("file_goc", p.name), []).append(doc.get("file_goc", p.name))
    lines = [f"Số văn bản: {len(files)}", f"Số chunk: {n}",
             f"Độ dài text: trung bình {sum(lens) // max(1, len(lens))}, lớn nhất {max(lens) if lens else 0} ký tự",
             f"Chunk > max-chars: {sum(1 for x in lens if x > a.max_chars)}", ""]
    trung = {k: v for k, v in so_hieu_files.items() if len(v) > 1}
    if trung:
        lines += ["CẢNH BÁO: nhiều file cùng số hiệu (kiểm tra có phải bản gốc và bản hợp nhất, hoặc đọc nhầm số hiệu):"]
        lines += [f"  {k}: {', '.join(v)}" for k, v in trung.items()] + [""]
    lines += [f"{name}: {dieu} Điều -> {c} chunk" for name, dieu, c in per_doc]
    (out / "thong_ke_chunk.txt").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines[:4]))
    print(f"\nĐã ghi {out / 'chunks.jsonl'}")


if __name__ == "__main__":
    main()
