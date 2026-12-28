#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
hieu_luc.py - Metadata thời gian của chunk: tách ngày ban hành khỏi ngày hiệu lực, và lọc theo as_of_date.

Năm trường (chuỗi YYYY-MM-DD; "" = chưa có căn cứ, KHÔNG đoán):
  ngay_hieu_luc      ngày mà từ đó TOÀN BỘ nội dung của chunk có hiệu lực
  ngay_het_hieu_luc  ngày CUỐI CÙNG toàn bộ chunk còn hiệu lực ("hết hiệu lực từ 01/7" -> 30/6)
  version_id         mã ổn định của bản văn bản đang lưu, không đổi khi bổ sung ngày
  version_date       ngày của bản đang lưu: VBHN = ngay_hop_nhat, văn bản gốc = ngay_ban_hanh
  ngay_hop_nhat      ngày ký xác thực văn bản hợp nhất (chỉ VBHN)

Quy tắc: không bao giờ lấy ngay_ban_hanh thay ngay_hieu_luc. Ngoại lệ duy nhất là khi chính văn bản ghi
"có hiệu lực kể từ ngày ký (ban hành)" và ngay_ban_hanh đã được xác minh.
Quy ước ngày khớp với agent/conversation_context.py::eligible_at (ngày hết hiệu lực tính cả ngày đó).
Module chỉ dùng thư viện chuẩn.
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import re
import unicodedata
from pathlib import Path
from typing import Any, Iterable

TRUONG_NGAY = ("ngay_hieu_luc", "ngay_het_hieu_luc", "version_date", "ngay_hop_nhat")
TRUONG_HIEU_LUC = ("ngay_hieu_luc", "ngay_het_hieu_luc", "version_id", "version_date", "ngay_hop_nhat")
FILE_THU_CONG = Path(__file__).resolve().parent / "hieu_luc_thu_cong.csv"

_LOAI = r"(?:Bộ luật|Luật|Nghị định|Nghị quyết|Thông tư liên tịch|Thông tư|Quyết định)"
_NGAY = r"ngày\s+(\d{1,2})\s+tháng\s+(\d{1,2})\s+năm\s+(\d{4})"
_CO_HIEU_LUC = rf"(?<!của ){_LOAI}(?: này)?(?: đã được [^.]{{0,160}}? và)? có hiệu lực(?: thi hành)?(?: kể)?(?: từ)?"
RE_DIEU_HIEU_LUC = re.compile(r"hiệu lực(?: và trách nhiệm)? thi hành|điều khoản thi hành|này có hiệu lực", re.I)
RE_HIEU_LUC = re.compile(rf"{_CO_HIEU_LUC} {_NGAY}")
RE_TU_NGAY_KY = re.compile(rf"{_CO_HIEU_LUC} ngày ký")
RE_DAU_VBHN = re.compile(rf"^[^;]*?số (\S+) ngày [^;]*?, có hiệu lực kể từ {_NGAY}")
RE_HOP_NHAT = re.compile(rf"XÁC THỰC VĂN BẢN HỢP NHẤT[^“”]{{0,80}}?{_NGAY}")
RE_TRICH_DAN = re.compile(r"“[^”]*(?:”|$)")


def chuan_hoa_ngay(value: Any) -> str:
    """'' nếu trống; YYYY-MM-DD nếu hợp lệ (nhận cả DD/MM/YYYY, date, datetime); sai thì ValueError."""
    if value is None:
        return ""
    if isinstance(value, dt.datetime):
        return value.date().isoformat()
    if isinstance(value, dt.date):
        return value.isoformat()
    s = str(value).strip()
    if not s:
        return ""
    for mau, fmt in ((r"\d{4}-\d{2}-\d{2}", "%Y-%m-%d"), (r"\d{1,2}/\d{1,2}/\d{4}", "%d/%m/%Y")):
        if re.fullmatch(mau, s):
            return dt.datetime.strptime(s, fmt).date().isoformat()
    raise ValueError(f"Ngày không hợp lệ: {value!r} (cần YYYY-MM-DD hoặc DD/MM/YYYY)")


def _iso(d: str, m: str, y: str) -> str:
    try:
        return dt.date(int(y), int(m), int(d)).isoformat()
    except ValueError:
        return ""


def _la_vbhn(p: dict) -> bool:
    return (str(p.get("la_vbhn")).lower() in ("true", "1")
            or any("vbhn" in str(p.get(k) or "").lower() for k in ("file_goc", "so_hieu")))


def tao_version_id(so_hieu: str, file_goc: str) -> str:
    s = unicodedata.normalize("NFD", (so_hieu or "khong_so").replace("đ", "d").replace("Đ", "D"))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    slug = re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")
    ten = unicodedata.normalize("NFC", file_goc or "")
    return f"{slug}__{hashlib.sha1(ten.encode('utf-8')).hexdigest()[:8]}"


def doc_thu_cong(path: Path | str = FILE_THU_CONG) -> dict[tuple[str, str], dict]:
    """CSV: so_hieu, chunk_id ('*' = cả văn bản), ngay_hieu_luc, ngay_het_hieu_luc, ngay_hop_nhat, can_cu.

    Ô ngày: để trống = không đụng tới; '-' = cố ý để trống vì chưa xác định được; còn lại phải là ngày hợp lệ.
    """
    path = Path(path)
    out: dict[tuple[str, str], dict] = {}
    if not path.exists():
        return out
    with path.open(encoding="utf-8-sig", newline="") as f:
        for i, r in enumerate(csv.DictReader(f), 2):
            khoa = (r["so_hieu"].strip(), r["chunk_id"].strip())
            if not all(khoa) or not (r.get("can_cu") or "").strip():
                raise ValueError(f"{path.name} dòng {i}: thiếu so_hieu, chunk_id hoặc can_cu")
            if khoa in out:
                raise ValueError(f"{path.name} dòng {i}: trùng {khoa}")
            dong = {"can_cu": r["can_cu"].strip()}
            for k in ("ngay_hieu_luc", "ngay_het_hieu_luc", "ngay_hop_nhat"):
                v = (r.get(k) or "").strip()
                if v:
                    dong[k] = "" if v == "-" else chuan_hoa_ngay(v)
            out[khoa] = dong
    return out


def trich_ngay_hieu_luc(chunks: list[dict]) -> tuple[str, str]:
    """(ngày, căn cứ) từ điều khoản thi hành của chính văn bản; ('', lý do) nếu không chắc chắn."""
    dau = chunks[0]
    tu_dieu, can_cu, tu_ngay_ky = "", "", ""
    for c in chunks:
        # Chỉ xét phần văn bản chính; phần đính kèm và lời trích trong “...” có thể nói về văn bản khác.
        if c.get("phan") or not RE_DIEU_HIEU_LUC.search(c.get("ten_dieu") or ""):
            continue
        t = RE_TRICH_DAN.sub(" ", f"{c.get('ten_dieu') or ''}\n{c.get('noi_dung') or ''}")
        m = RE_HIEU_LUC.search(t)
        if m:
            tu_dieu, can_cu = _iso(*m.groups()), f"Điều {c['dieu']}: {' '.join(m[0].split())}"
            break
        if RE_TU_NGAY_KY.search(t):
            tu_ngay_ky = f"Điều {c['dieu']}: có hiệu lực kể từ ngày ký"
            break
    m = RE_DAU_VBHN.search(dau.get("ten_van_ban") or "")
    tu_dau = _iso(*m.groups()[1:]) if m else ""
    if tu_dieu and tu_dau and tu_dieu != tu_dau:
        return "", f"CẦN KIỂM TRA: điều khoản thi hành {tu_dieu} khác phần đầu văn bản {tu_dau}"
    if tu_dieu:
        return tu_dieu, can_cu
    if tu_dau:
        return tu_dau, f"Phần đầu văn bản hợp nhất, văn bản gốc số {m[1]}"
    if tu_ngay_ky:
        if _la_vbhn(dau):  # ngay_ban_hanh của VBHN có thể là ngày hợp nhất, không dùng được
            return "", f"CẦN KIỂM TRA: {tu_ngay_ky}, văn bản hợp nhất"
        ngay = chuan_hoa_ngay(dau.get("ngay_ban_hanh"))
        return ngay, tu_ngay_ky if ngay else f"CẦN KIỂM TRA: {tu_ngay_ky}, chưa có ngay_ban_hanh"
    return "", "CẦN KIỂM TRA: không tìm thấy ngày hiệu lực trong văn bản"


def gan_metadata(rows: list[dict], thu_cong: dict | None = None) -> list[dict]:
    """Gán 5 trường vào từng chunk (sửa tại chỗ), giữ nguyên mọi trường khác. Trả về bảng căn cứ theo văn bản."""
    thu_cong = doc_thu_cong() if thu_cong is None else thu_cong
    theo_vb: dict[str, list[dict]] = {}
    for r in rows:
        theo_vb.setdefault(r.get("file_goc") or r.get("so_hieu") or "", []).append(r)
    bang, da_dung = [], set()
    for file_goc, chunks in theo_vb.items():
        so = chunks[0].get("so_hieu") or ""
        vbhn = _la_vbhn(chunks[0])
        hieu_luc, can_cu = trich_ngay_hieu_luc(chunks)
        het, hop_nhat = "", ""
        if vbhn:
            hop_nhat = next((_iso(*m.groups()) for c in reversed(chunks)
                             if (m := RE_HOP_NHAT.search(c.get("noi_dung") or ""))), "")
        ca_vb = thu_cong.get((so, "*"))
        if ca_vb:
            da_dung.add((so, "*"))
            hieu_luc = ca_vb.get("ngay_hieu_luc", hieu_luc)
            het = ca_vb.get("ngay_het_hieu_luc", het)
            hop_nhat = ca_vb.get("ngay_hop_nhat", hop_nhat)
            can_cu = ca_vb["can_cu"] if "ngay_hieu_luc" in ca_vb else f"{can_cu} | {ca_vb['can_cu']}"
        ban_hanh = chuan_hoa_ngay(chunks[0].get("ngay_ban_hanh"))
        n_rieng = 0
        for c in chunks:
            rieng = thu_cong.get((so, c["chunk_id"]), {})
            if rieng:
                da_dung.add((so, c["chunk_id"]))
                n_rieng += 1
            c.update(ngay_hieu_luc=rieng.get("ngay_hieu_luc", hieu_luc),
                     ngay_het_hieu_luc=rieng.get("ngay_het_hieu_luc", het),
                     version_id=tao_version_id(so, file_goc),
                     version_date=hop_nhat if vbhn else ban_hanh,
                     ngay_hop_nhat=hop_nhat)
        ghi_chu = [] if hieu_luc else ["thiếu ngay_hieu_luc"]
        if vbhn and not hop_nhat:
            ghi_chu.append("thiếu ngay_hop_nhat")
        bang.append({"so_hieu": so, "la_vbhn": vbhn, "ngay_ban_hanh": ban_hanh, "ngay_hieu_luc": hieu_luc,
                     "ngay_het_hieu_luc": het, "ngay_hop_nhat": hop_nhat, "so_chunk": len(chunks),
                     "so_chunk_ngay_rieng": n_rieng, "can_cu": can_cu, "can_bo_sung": "; ".join(ghi_chu),
                     "file_goc": file_goc})
    co_vb = {b["so_hieu"] for b in bang}
    thua = [k for k in thu_cong if k[0] in co_vb and k not in da_dung]
    if thua:
        raise ValueError(f"hieu_luc_thu_cong.csv có chunk_id không tồn tại (đã đổi cách chia chunk?), cần rà lại: {thua[:5]}")
    return bang


def con_hieu_luc(p: dict, as_of_date: Any) -> bool:
    """Chunk có chắc chắn áp dụng được tại as_of_date không. Thiếu dữ liệu thì trả False."""
    ngay = chuan_hoa_ngay(as_of_date)
    if not ngay:
        return True
    try:
        bat_dau, het, ban, hop_nhat = (chuan_hoa_ngay(p.get(k)) for k in TRUONG_NGAY)
        ban_hanh = chuan_hoa_ngay(p.get("ngay_ban_hanh"))
    except ValueError:
        return False
    if not bat_dau or ngay < bat_dau or (het and ngay > het):
        return False
    if any(x and ngay < x for x in (ban, hop_nhat, ban_hanh)):
        return False
    if _la_vbhn(p) and not (ban or hop_nhat):
        return False
    m = re.search(r"/((?:19|20)\d{2})/", str(p.get("so_hieu") or ""))
    return not (m and int(m[1]) > int(ngay[:4]))


def loc_theo_ngay(rows: Iterable[dict], as_of_date: Any) -> list[dict]:
    return [r for r in rows if con_hieu_luc(r, as_of_date)]
