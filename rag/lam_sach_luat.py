#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
lam_sach_luat.py - Làm sạch và tách cấu trúc Điều/Khoản/Điểm cho văn bản pháp luật.

Đầu vào : thư mục data/raw/<ten_linh_vuc>/*.pdf|*.doc|*.docx  (giữ nguyên 4 thư mục con từ Drive)
Đầu ra  : data/clean/<linh_vuc>/<ten>.txt        văn bản đã làm sạch (bỏ đầu, bỏ phần ký)
          data/processed/<linh_vuc>/<ten>.json   cấu trúc Điều/Khoản/Điểm + metadata
          data/reports/bao_cao_kiem_tra.csv      mỗi file một dòng: số Điều, Điều thiếu, nghi scan, cảnh báo...
          data/interim/doc2docx/                 các file .doc đã chuyển sang .docx

Cài đặt:
    pip install pdfplumber python-docx
    # Chuyển .doc cũ: cài LibreOffice (https://www.libreoffice.org), script tự tìm soffice
    # OCR (tùy chọn, chỉ cần cho file scan): pip install pytesseract pdf2image
    #   + cài Tesseract có gói tiếng Việt (vie) và Poppler

Chạy:
    python lam_sach_luat.py --raw data/raw --out data
    python lam_sach_luat.py --raw data/raw --out data --only 168      # chỉ file có "168" trong tên
    python lam_sach_luat.py --raw data/raw --out data --ocr           # OCR trang không có chữ
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from collections import Counter
from pathlib import Path

DIEM_ORDER = list("abcdđeghiklmnopqrstuvxy")  # thứ tự điểm trong văn bản pháp luật Việt Nam

# ----------------------------------------------------------------------------------------------
# Biểu thức chính quy
# ----------------------------------------------------------------------------------------------
RE_CHUONG = re.compile(r"^Chương\s+([IVXLC]+)\b\s*[\.:\-–]?\s*(.*)$")
RE_MUC = re.compile(r"^Mục\s+(\d+)\b\s*[\.:\-–]?\s*(.*)$")
RE_DIEU = re.compile(r"^Điều\s+(\d+[a-z]?)\s*[\.:]\s*(.*)$")
RE_KHOAN = re.compile(r"^(\d{1,3})\.\s+(\S.*)$")
RE_DIEM = re.compile(r"^([a-zđ])\)\s+(\S.*)$")
RE_START_BODY = re.compile(r"^(Phần thứ\b|Chương\s+[IVXLC]+\b|Điều\s+\d+[a-z]?\s*[\.:])")
RE_STRUCT = re.compile(
    r"^(Phần thứ\b|Chương\s+[IVXLC]+\b|Mục\s+\d+\b|Điều\s+\d+[a-z]?\s*[\.:]|PHỤ LỤC|\d{1,3}\.\s+\S|[a-zđ]\)\s+\S|Nơi nhận)"
)
RE_SIGN = re.compile(
    r"^(Nơi nhận\s*:|TM\.\s|KT\.\s|CHỦ TỊCH QUỐC HỘI|XÁC THỰC VĂN BẢN HỢP NHẤT|(Luật|Nghị quyết|Bộ luật) này đã được Quốc hội)"
)
RE_PHULUC = re.compile(r"^PHỤ LỤC\b")
RE_RESET = re.compile(
    r"^Điều\s+\d+[a-z]?\s*[\.:]\s*(Sửa đổi|Bổ sung|Bãi bỏ|Hiệu lực|Tổ chức thực hiện|Điều khoản thi hành|Quy định chuyển tiếp|Trách nhiệm thi hành)",
    re.I,
)
RE_INLINE_WS = re.compile(r"(?<=[\.;:])\s+")
RE_INL_HEAD = re.compile(r"\s+((?:Chương\s+[IVXLC]+\b|Điều\s+\d+[a-z]?\s*[\.:])\s+)")
RE_SO_HIEU = re.compile(r"\b(\d{1,4}/\d{4}/[A-ZĐ0-9]+(?:-[A-ZĐ0-9]+)*)")
STARTERS = re.compile(
    r"\s(?=(?:Trong\s+)?(?:Luật|Nghị định|Thông tư|Nghị quyết|Bộ luật|Quy chế|Điều lệ|Pháp lệnh)\s+này\b)"
)
REF_WORDS = {
    "tại", "theo", "của", "và", "hoặc", "các", "từ", "đến", "với", "sau", "trước", "như", "tới",
    "khoản", "điểm", "điều", "chương", "mục", "cả", "tất",
}
LOAI = [
    ("BỘ LUẬT", "Bộ luật"), ("LUẬT", "Luật"), ("NGHỊ ĐỊNH", "Nghị định"), ("THÔNG TƯ", "Thông tư"),
    ("NGHỊ QUYẾT", "Nghị quyết"), ("ĐIỀU LỆ", "Điều lệ"), ("QUY CHẾ", "Quy chế"),
]
# Các dòng rác: (tên, regex, chỉ áp dụng cho PDF?)
JUNK = [
    ("chu_ky_so", re.compile(r"^(ÿþ.*|\s*(Người ký|Ký bởi)\s*:.*|.*thongtinchinhphu@chinhphu\.vn.*|Ngày ký\s*:.*)$"), False),
    ("cong_bao", re.compile(r"^(CÔNG BÁO\s*/\s*Số.*|Số\s+\d+\s*\+\s*\d+\s+Ngày.*)$", re.I), False),
    ("thu_vien_phap_luat", re.compile(r"^(THƯ VIỆN PHÁP LUẬT|LuatVietnam.*|www\.thuvienphapluat\.vn.*)$", re.I), False),
    ("so_trang", re.compile(r"^(Trang\s+\d+\s*/\s*\d+|\d{1,3})$", re.I), True),
]
LEGACY_FONT = re.compile(r"[¸¹µ¶·®¬ª]")

_OCR_WARNED = False


def slugify(s: str) -> str:
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D"))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_").lower()
    return s or "van_ban"


# ----------------------------------------------------------------------------------------------
# Đọc file
# ----------------------------------------------------------------------------------------------
def find_soffice() -> str | None:
    for name in ("soffice", "libreoffice"):
        p = shutil.which(name)
        if p:
            return p
    for p in (
        r"C:\Program Files\LibreOffice\program\soffice.exe",
        r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
        "/Applications/LibreOffice.app/Contents/MacOS/soffice",
    ):
        if Path(p).exists():
            return p
    return None


def convert_doc_to_docx(path: Path, outdir: Path) -> Path:
    """Chuyển .doc -> .docx bằng LibreOffice (bản sao tên ASCII để tránh lỗi dấu ':' trên Windows)."""
    outdir.mkdir(parents=True, exist_ok=True)
    target = outdir / (slugify(path.stem) + ".docx")
    if target.exists():
        return target
    soffice = find_soffice()
    textutil = shutil.which("textutil")  # có sẵn trên macOS
    if not soffice and not textutil:
        raise RuntimeError("Không tìm thấy LibreOffice (soffice) hoặc textutil để chuyển file .doc")
    with tempfile.TemporaryDirectory() as td:
        tmp_src = Path(td) / (slugify(path.stem) + ".doc")
        shutil.copy2(path, tmp_src)
        out = Path(td) / (tmp_src.stem + ".docx")
        if soffice:
            subprocess.run(
                [soffice, "--headless", "--convert-to", "docx", "--outdir", td, str(tmp_src)],
                check=True, capture_output=True, timeout=240,
            )
        else:
            subprocess.run(["textutil", "-convert", "docx", "-output", str(out), str(tmp_src)],
                           check=True, capture_output=True, timeout=240)
        if not out.exists():
            raise RuntimeError("Không chuyển được file .doc sang .docx")
        shutil.copy2(out, target)
    return target


def read_docx_raw(path: Path) -> str:
    """Đọc DOCX trực tiếp từ word/document.xml (dùng khi python-docx lỗi vì thiếu docProps/app.xml...)."""
    import xml.etree.ElementTree as ET
    import zipfile

    W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

    def para_text(p):
        parts = []
        for el in p.iter():
            if el.tag == W + "t" and el.text:
                parts.append(el.text)
            elif el.tag == W + "tab":
                parts.append(" ")
            elif el.tag in (W + "br", W + "cr"):
                parts.append("\n")
        return "".join(parts)

    with zipfile.ZipFile(path) as z:
        # Một số công cụ xuất DOCX ghi tên phần trong zip bằng dấu '\\', viết hoa/thường khác chuẩn...
        names = {n.replace("\\", "/").lstrip("/").lower(): n for n in z.namelist()}
        member = names.get("word/document.xml")
        if member is None:  # tìm phần có thân văn bản (<w:body)
            for key, orig in names.items():
                if key.startswith("word/") and key.endswith(".xml"):
                    if b"<w:body" in z.read(orig)[:200000]:
                        member = orig
                        break
        if member is None:
            raise RuntimeError("DOCX không có phần nội dung chính; các phần trong file: "
                               + ", ".join(list(z.namelist())[:10]))
        root = ET.fromstring(z.read(member))
    body = root.find(W + "body")
    out = []
    for child in list(body):
        if child.tag == W + "p":
            out.append(para_text(child))
        elif child.tag == W + "tbl":
            for tr in child.iter(W + "tr"):
                cells = []
                for tc in tr.findall(W + "tc"):
                    t = " ".join(para_text(p).strip() for p in tc.iter(W + "p")).strip()
                    if t:
                        cells.append(t)
                out.append(" | ".join(cells))
    return "\n".join(out)


def read_docx(path: Path) -> str:
    try:
        return _read_docx_lib(path)
    except Exception:
        return read_docx_raw(path)


def _read_docx_lib(path: Path) -> str:
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    doc = Document(str(path))
    out = []
    for child in doc.element.body.iterchildren():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            out.append(Paragraph(child, doc).text)
        elif tag == "tbl":
            for row in Table(child, doc).rows:
                seen, cells = set(), []
                for c in row.cells:
                    if id(c._tc) in seen:
                        continue
                    seen.add(id(c._tc))
                    cells.append(c.text.strip().replace("\n", " "))
                out.append(" | ".join(x for x in cells if x))
    return "\n".join(out)


def ocr_page(pdf_path: Path, index: int, dpi: int = 200) -> str | None:
    global _OCR_WARNED
    try:
        import pytesseract
        from pdf2image import convert_from_path

        imgs = convert_from_path(str(pdf_path), dpi=dpi, first_page=index + 1, last_page=index + 1)
        return pytesseract.image_to_string(imgs[0], lang="vie")
    except Exception as e:  # thiếu thư viện, thiếu Tesseract/Poppler...
        if not _OCR_WARNED:
            print(f"  [!] OCR không chạy được: {e}")
            _OCR_WARNED = True
        return None


def read_pdf(path: Path, min_chars: int, use_ocr: bool):
    import pdfplumber

    pages, few_text, ocr_done, few_pages = [], 0, 0, []
    with pdfplumber.open(str(path)) as pdf:
        for i, page in enumerate(pdf.pages):
            try:
                t = page.extract_text() or ""
            except Exception:
                t = ""
            if len(t.strip()) < min_chars:
                few_text += 1
                few_pages.append(i + 1)
                if use_ocr:
                    o = ocr_page(path, i)
                    if o is not None:
                        ocr_done += 1
                        if len(o.strip()) > len(t.strip()):
                            t = o
            pages.append(t)
    return pages, few_text, ocr_done, few_pages


# ----------------------------------------------------------------------------------------------
# Làm sạch
# ----------------------------------------------------------------------------------------------
def normalize(text: str) -> str:
    text = unicodedata.normalize("NFC", text).replace("\r", "")
    for ch in ("\u200b", "\ufeff", "\u00ad"):
        text = text.replace(ch, "")
    text = text.replace("\xa0", " ")
    return re.sub(r"[ \t]+", " ", text)


def strip_repeated_edges(pages: list[str]):
    """Xóa đầu/cuối trang lặp lại (tiêu đề chạy, số trang)."""
    if len(pages) < 4:
        return pages, 0
    key = lambda s: re.sub(r"\d+", "#", s)
    cnt = Counter()
    for t in pages:
        ls = [l.strip() for l in t.splitlines() if l.strip()]
        for l in set(ls[:2] + ls[-2:]):
            if not RE_STRUCT.match(l):
                cnt[key(l)] += 1
    limit = max(3, int(0.4 * len(pages)))
    bad = {k for k, v in cnt.items() if v >= limit}
    removed, out = 0, []
    for t in pages:
        ls = t.splitlines()
        nz = [i for i, l in enumerate(ls) if l.strip()]
        drop = {i for i in nz[:2] + nz[-2:] if key(ls[i].strip()) in bad and not RE_STRUCT.match(ls[i].strip())}
        removed += len(drop)
        out.append("\n".join(l for i, l in enumerate(ls) if i not in drop))
    return out, removed


def remove_junk(lines: list[str], is_pdf: bool):
    stats, out = Counter(), []
    for l in lines:
        s = l.strip()
        hit = None
        for name, rx, pdf_only in JUNK:
            if (not pdf_only or is_pdf) and rx.match(s):
                hit = name
                break
        if hit:
            stats[hit] += 1
        else:
            out.append(s)
    return [l for l in out if l], stats


def join_wrapped(lines: list[str]) -> list[str]:
    """Nối các dòng PDF bị ngắt giữa câu."""
    out: list[str] = []
    for l in lines:
        if not out:
            out.append(l)
            continue
        prev = out[-1]
        if RE_STRUCT.match(l) or RE_SIGN.match(l):
            out.append(l)
            continue
        if re.match(r"^(Chương\s+[IVXLC]+|Mục\s+\d+)$", prev) and l.isupper():
            out[-1] = prev + " " + l
            continue
        if (RE_DIEU.match(prev) or RE_CHUONG.match(prev)) and len(prev) < 200:
            out[-1] = prev + " " + l if l[0].islower() else prev
            if not l[0].islower():
                out.append(l)
            continue
        if l[0].islower() or not re.search(r"[\.;:!?”\"…]$", prev):
            out[-1] = prev + " " + l
        else:
            out.append(l)
    return out


def split_inline_headings(line: str) -> list[str]:
    """Tách 'Chương I ... Điều 1. ...' nằm cùng một dòng thành nhiều dòng."""
    pieces, last = [], 0
    for m in RE_INL_HEAD.finditer(line):
        before = line[:m.start()].rstrip()
        after = line[m.end():m.end() + 1]
        if not before or not after.isupper():
            continue
        prev_word = before.split()[-1]
        if prev_word.lower().strip(",;:") in REF_WORDS:
            continue
        if before[-1] not in ".;:”\")" and not prev_word.isupper():
            continue
        pieces.append(line[last:m.start()])
        last = m.start() + 1
    pieces.append(line[last:])
    return [p.strip() for p in pieces if p.strip()]


# ----------------------------------------------------------------------------------------------
# Metadata
# ----------------------------------------------------------------------------------------------
def extract_meta(header_lines: list[str], filename: str) -> dict:
    head = "\n".join(header_lines)
    # Chọn số hiệu của CHÍNH văn bản, không lấy số của luật được 'Căn cứ'. Thứ tự ưu tiên:
    #  1) số khớp với số/năm trong tên file (nếu tên file có dạng NN-YYYY)
    #  2) văn bản hợp nhất: số dạng N/VBHN-...
    #  3) số đứng sau 'Số:' / 'Luật số:'   4) số đầu tiên tìm được trong phần đầu
    la_vbhn_hdr = "VĂN BẢN HỢP NHẤT" in head or "vbhn" in filename.lower()
    cands = []  # (số hiệu, loại)
    for m in re.finditer(r"(?:Số|số)\s*:\s*(\d{1,4})\s*/\s*(\d{4})\s*/\s*([A-ZĐ0-9]+(?:-[A-ZĐ0-9]+)*)", head):
        cands.append((f"{m.group(1)}/{m.group(2)}/{m.group(3)}", "so"))
    for m in re.finditer(r"(?:Số|số)\s*:\s*(\d{1,4}/(?:VBHN|[A-ZĐ]{2,})[A-ZĐ0-9\-]*)", head):
        cands.append((m.group(1), "so"))
    for m in RE_SO_HIEU.finditer(head):
        cands.append((m.group(1), "chung"))
    mf = re.search(r"(\d{1,4})[-_/](\d{4})", filename)
    so_hieu = ""
    if mf:
        so_hieu = next((c for c, _ in cands
                        if re.match(rf"0*{int(mf.group(1))}/{mf.group(2)}(/|$)", c)), "")
    if not so_hieu and la_vbhn_hdr:
        so_hieu = next((c for c, _ in cands if "VBHN" in c), "")
    if not so_hieu:
        so_hieu = next((c for c, k in cands if k == "so"), "") or (cands[0][0] if cands else "")
    # Số tìm được không khớp tên file (ví dụ lấy nhầm số của luật được 'Căn cứ'): dựng lại từ tên file
    sua_ten = {"BGDDT": "BGDĐT", "ND-CP": "NĐ-CP"}
    # (văn bản hợp nhất giữ số của văn bản gốc hoặc số VBHN; không ép theo tên file)
    if mf and so_hieu and not la_vbhn_hdr and not re.match(rf"0*{int(mf.group(1))}/{mf.group(2)}(/|$)", so_hieu):
        m2 = re.search(r"(\d{1,4})[-_](\d{4})[-_]((?:ND-CP|NĐ-CP|TT-[A-Za-z]+|QH\d{0,2}|NQ-[A-Za-z0-9]+))", filename)
        if m2:
            code = m2.group(3)
            for a, b in sua_ten.items():
                code = code.replace(a, b)
            so_hieu = f"{int(m2.group(1)):02d}/{m2.group(2)}/{code}"
    if not so_hieu and la_vbhn_hdr:
        mv = re.search(r"VBHN[_-](\d{1,4})[-_]([A-Za-zĐ]{2,})", filename)
        if mv:
            so_hieu = f"{mv.group(1)}/VBHN-{mv.group(2).upper()}"
    so_hieu_file = ""
    if not so_hieu:
        so_hieu_file = f"{mf.group(1)}/{mf.group(2)}" if mf else ""
    loai, parts = "", []
    for i, l in enumerate(header_lines):
        hit = next(((k, n) for k, n in LOAI if l == k or l.startswith(k + " ")), None)
        if not hit:
            continue
        loai, rest = hit[1], l[len(hit[0]):].strip()
        if rest:
            parts.append(rest)
        for l2 in header_lines[i + 1:i + 5]:
            if l2.startswith("Căn cứ") or RE_START_BODY.match(l2) or re.match(r"^(Luật|Nghị định|Thông tư) số", l2):
                break
            parts.append(l2)
            if len(" ".join(parts)) > 300:
                break
        break
    ten = " ".join(parts).strip()
    la_vbhn = "VĂN BẢN HỢP NHẤT" in head or "VBHN" in so_hieu or "vbhn" in filename.lower()
    la_sua_doi = bool(re.search(r"sửa đổi|bổ sung", ten, re.I)) and not la_vbhn
    return {
        "loai_van_ban": loai, "so_hieu": so_hieu, "so_hieu_doan_tu_ten_file": so_hieu_file,
        "ten_van_ban": ten, "la_vbhn": la_vbhn, "la_van_ban_sua_doi": la_sua_doi,
    }


# ----------------------------------------------------------------------------------------------
# Tách cấu trúc Chương / Điều / Khoản / Điểm
# ----------------------------------------------------------------------------------------------
def extract_phan_name(lines: list[str]) -> str:
    """Từ các dòng sau chữ ký, lấy tên Quy chế/Điều lệ đính kèm (cụm chữ in hoa), ví dụ 'QUY CHẾ THI TỐT NGHIỆP ...'."""
    toks = " ".join(lines).split()
    for i, t in enumerate(toks):
        nxt = toks[i + 1] if i + 1 < len(toks) else ""
        if (t, nxt) in {("QUY", "CHẾ"), ("QUY", "ĐỊNH"), ("QUY", "TRÌNH"), ("QUY", "CHUẨN"), ("ĐIỀU", "LỆ"),
                        ("CHƯƠNG", "TRÌNH")}:
            out = []
            for u in toks[i:i + 40]:
                if u.isupper() or u in {"-", "–"}:
                    out.append(u)
                else:
                    break
            if len(out) <= 2:  # tên viết hoa chữ đầu: lấy tiếp đến khi gặp dấu '('
                for u in toks[i + len(out):i + 25]:
                    if u.startswith("("):
                        break
                    out.append(u)
            return " ".join(out).strip(" ,-–")
    return ""


def is_phu_luc(seg: str) -> bool:
    """Dòng mở đầu Phụ lục / biểu mẫu (không nhầm với câu có nhắc đến 'Phụ lục I' giữa đoạn)."""
    if RE_PHULUC.match(seg):
        return True
    if re.match(r"^Phụ lục\s+[IVXLC0-9]+\s*([:\-–.]\s*\S.*)?$", seg) and len(seg) < 200:
        return True
    return bool(re.match(r"^Mẫu số\s+\d+[a-z]?\b", seg, re.I) and len(seg) < 60)


RE_MAU_DIEU = re.compile(r"\.{5,}|…{2,}|\[[^\]]{3,}\]")  # 'Điều 1.' của biểu mẫu: có [tên ...] hoặc dòng chấm


class Parser:
    def __init__(self, la_sua_doi: bool):
        self.sua = la_sua_doi
        self.chuong = self.muc = ""
        self.pending = ""            # đang chờ tiêu đề của Chương/Mục ở dòng kế
        self.phan = 0                # tăng khi gặp Quy chế/Điều lệ đính kèm (số Điều bắt đầu lại từ 1)
        self.max_dieu = 0
        self.n_phan = 0
        self.main_max = self.last_no = 0
        self.dieu = None
        self.khoan = 0
        self.diem = None
        self.blk = None
        self.skip = False            # đang ở khối chữ ký / nơi nhận
        self.in_pl = False
        self.depth = 0               # độ sâu trích dẫn trong văn bản sửa đổi
        self.dieus, self.tien, self.tail, self.phu_luc, self.kept = [], [], [], [], []
        self.sign_start = None
        self.phan_names = {}

    @staticmethod
    def _next_diem(cur):
        if cur is None:
            return "a"
        i = DIEM_ORDER.index(cur) if cur in DIEM_ORDER else -1
        return DIEM_ORDER[i + 1] if 0 <= i + 1 < len(DIEM_ORDER) else ""

    def feed(self, line: str):
        if self.skip or self.in_pl or self.depth > 0 or self.dieu is None or RE_DIEU.match(line):
            return self.segment(line)
        sim_k, sim_d = self.khoan, self.diem
        cuts = []
        mk, md = RE_KHOAN.match(line), RE_DIEM.match(line)
        if mk and int(mk.group(1)) == sim_k + 1:
            sim_k, sim_d = sim_k + 1, None
        elif md and sim_k > 0 and md.group(1) == self._next_diem(sim_d):
            sim_d = md.group(1)
        for m in RE_INLINE_WS.finditer(line):
            rest = line[m.end():]
            k, d = RE_KHOAN.match(rest), RE_DIEM.match(rest)
            if k and int(k.group(1)) == sim_k + 1 and (k.group(2)[0].isupper() or k.group(2)[0] in "“\""):
                cuts.append(m.end())
                sim_k, sim_d = sim_k + 1, None
            elif d and sim_k > 0 and d.group(1) == self._next_diem(sim_d) and d.group(2)[0].isalpha():
                cuts.append(m.end())
                sim_d = d.group(1)
        prev = 0
        for c in cuts:
            self.segment(line[prev:c])
            prev = c
        self.segment(line[prev:])

    def segment(self, seg: str):
        seg = seg.strip()
        if not seg:
            return
        if self.skip:
            if RE_START_BODY.match(seg) or is_phu_luc(seg):
                self.skip = False
            else:
                self.tail.append(seg)
                return
        elif self.depth == 0 and RE_SIGN.match(seg):
            self.skip = True
            self.sign_start = len(self.tail)
            self.tail.append(seg)
            return
        self.kept.append(seg)
        if self.in_pl:
            self.phu_luc.append(seg)
            return
        if self.depth == 0 and (is_phu_luc(seg) or (self.dieu is not None and RE_DIEU.match(seg) and RE_MAU_DIEU.search(seg))):
            self.in_pl = True
            self.phu_luc.append(seg)
            return
        if self.depth > 0 and RE_RESET.match(seg):
            self.depth = 0
        handled = self.depth == 0 and self._structure(seg)
        if not handled:
            self._text(seg)
        self._qdepth(seg)

    def _qdepth(self, seg):
        if not self.sua:
            return
        d = seg.count("“") - seg.count("”")
        if seg.count('"') % 2:
            d += 1 if self.depth == 0 else -1
        self.depth = max(0, self.depth + d)

    def _structure(self, seg) -> bool:
        m = RE_CHUONG.match(seg)
        if m:
            self.chuong, self.muc = f"Chương {m.group(1)}", ""
            if m.group(2).strip():
                self.chuong += " " + m.group(2).strip()
                self.pending = ""
            else:
                self.pending = "chuong"
            return True
        m = RE_MUC.match(seg)
        if m:
            self.muc = f"Mục {m.group(1)}" + (" " + m.group(2).strip() if m.group(2).strip() else "")
            self.pending = "" if m.group(2).strip() else "muc"
            return True
        m = RE_DIEU.match(seg)
        if m:
            self._new_dieu(m.group(1), m.group(2))
            return True
        if self.dieu is None:
            return False
        m = RE_KHOAN.match(seg)
        if m and int(m.group(1)) == self.khoan + 1:
            self.khoan, self.diem = int(m.group(1)), None
            k = {"so": m.group(1), "noi_dung": m.group(2).strip(), "diem": []}
            self.dieu["khoan"].append(k)
            self.blk = k
            return True
        m = RE_DIEM.match(seg)
        if m and self.khoan > 0 and m.group(1) == self._next_diem(self.diem):
            self.diem = m.group(1)
            dm = {"ky_hieu": m.group(1), "noi_dung": m.group(2).strip()}
            self.dieu["khoan"][-1]["diem"].append(dm)
            self.blk = dm
            return True
        return False

    def _new_dieu(self, so: str, title: str):
        n = int(re.match(r"\d+", so).group())
        # Văn bản hợp nhất chèn Điều của văn bản sửa đổi vào giữa: khi số Điều nối lại mạch chính thì quay về phần 0
        if (self.phan and self.phan_names.get(self.phan, "").startswith("Điều khoản thi hành")
                and n == self.main_max + 1 and n != self.last_no + 1):
            self.phan, self.max_dieu = 0, self.main_max
        if (not self.sua and self.max_dieu > 1 and n < self.max_dieu and "THI HÀNH" in self.chuong.upper()
                and not (n == 1 and self.sign_start is not None)):
            # Văn bản hợp nhất: cuối văn bản có kèm 'Điều khoản thi hành' của các văn bản sửa đổi, đánh số Điều riêng
            self.n_phan += 1
            self.phan = self.n_phan
            self.max_dieu = 0
            self.phan_names[self.phan] = f"Điều khoản thi hành của văn bản sửa đổi, bổ sung (phần {self.phan})"
        elif not self.sua and n == 1 and self.max_dieu > 1 and self.sign_start is not None:
            self.n_phan += 1
            self.phan = self.n_phan
            self.max_dieu = 0
            self.chuong = self.muc = ""
            if self.sign_start is not None:
                self.phan_names[self.phan] = extract_phan_name(self.tail[self.sign_start:])
            self.sign_start = None
        self.max_dieu = max(self.max_dieu, n)
        self.last_no = n
        if self.phan == 0:
            self.main_max = self.max_dieu
        rest = ""
        if len(title) > 60:
            m = STARTERS.search(title)
            if m and len(title[:m.start()].split()) >= 2:
                title, rest = title[:m.start()], title[m.end():]
        if rest.strip() and self.kept:
            self.kept[-1] = f"Điều {so}. {title.strip()}"  # tránh lặp câu đầu trong file .txt
        d = {"phan": self.phan, "ten_phan": self.phan_names.get(self.phan, ""), "chuong": self.chuong, "muc": self.muc, "dieu": so,
             "ten_dieu": title.strip(), "mo_dau": "", "khoan": []}
        self.dieus.append(d)
        self.dieu, self.khoan, self.diem, self.blk, self.pending = d, 0, None, d, ""
        if rest.strip():
            self.feed(rest.strip())

    def _text(self, seg):
        if self.pending and seg.isupper():
            if self.pending == "chuong":
                self.chuong += " " + seg
            else:
                self.muc += " " + seg
            self.pending = ""
            return
        if self.dieu is None:
            self.tien.append(seg)
            return
        key = "mo_dau" if self.blk is self.dieu else "noi_dung"
        sep = "\n" if (self.depth > 0 or seg.startswith(("“", '"'))) else " "
        self.blk[key] = (self.blk[key] + sep + seg).strip()


def flatten_dieu(d: dict) -> str:
    lines = [f"Điều {d['dieu']}. {d['ten_dieu']}"]
    if d["mo_dau"]:
        lines.append(d["mo_dau"])
    for k in d["khoan"]:
        lines.append(f"{k['so']}. {k['noi_dung']}")
        for dm in k["diem"]:
            lines.append(f"{dm['ky_hieu']}) {dm['noi_dung']}")
    return "\n".join(lines)


def check_continuity(dieus: list[dict]):
    missing, dup = [], []
    for p in sorted({d["phan"] for d in dieus}):
        ids = [d["dieu"] for d in dieus if d["phan"] == p]
        nums = {int(re.match(r"\d+", i).group()) for i in ids}
        start = 1 if p == 0 else min(nums or {1})  # phần đính kèm có thể không bắt đầu từ Điều 1
        miss = sorted(set(range(start, max(nums) + 1)) - nums) if nums else []
        dups = [i for i, c in Counter(ids).items() if c > 1]
        if miss:
            missing.append(f"phan{p}:{miss}")
        if dups:
            dup.append(f"phan{p}:{dups}")
    return "; ".join(missing), "; ".join(dup)


# ----------------------------------------------------------------------------------------------
# Xử lý một file
# ----------------------------------------------------------------------------------------------
def process_file(path: Path, linh_vuc: str, args, dirs: dict) -> dict:
    row = {"file": path.name, "linh_vuc": linh_vuc, "dinh_dang": path.suffix.lower().lstrip("."),
           "so_trang": "", "so_trang_it_chu": "", "so_trang_ocr": "", "so_ky_tu": "", "nghi_scan": "",
           "loai_van_ban": "", "so_hieu": "", "so_hieu_doan_tu_ten_file": "", "ten_van_ban": "",
           "la_vbhn": "", "la_van_ban_sua_doi": "", "so_dieu": "", "dieu_thieu": "", "dieu_trung": "",
           "dong_rac_da_xoa": "", "co_phu_luc": "", "canh_bao": "", "loi": "",
           "tinh_trang_hieu_luc": "", "van_ban_bi_sua_doi": "", "nguon_url": ""}
    warns: list[str] = []
    src, is_pdf = path, False
    if path.suffix.lower() == ".doc":
        src = convert_doc_to_docx(path, dirs["interim"] / linh_vuc)
    if src.suffix.lower() == ".docx":
        text = read_docx(src)
    elif src.suffix.lower() == ".pdf":
        is_pdf = True
        pages, few, ocr_done, few_pages = read_pdf(src, args.min_chars, args.ocr)
        pages, edge_removed = strip_repeated_edges(pages)
        text = "\n".join(pages)
        row.update(so_trang=len(pages), so_trang_it_chu=few, so_trang_ocr=ocr_done)
        if pages and few / len(pages) > 0.5 and ocr_done == 0:
            row["nghi_scan"] = "CÓ"
            warns.append("đa số trang không có chữ -> cần OCR hoặc tìm bản khác")
        elif few:
            ds = ", ".join(map(str, few_pages[:12])) + (" ..." if len(few_pages) > 12 else "")
            warns.append(f"{few} trang ít chữ (có thể là ảnh) - trang {ds}")
    else:
        raise RuntimeError("định dạng không hỗ trợ")

    text = normalize(text)
    if len(LEGACY_FONT.findall(text)) > 20:
        warns.append("nghi font cũ TCVN3/VNI (chữ bị mã hóa sai)")
    lines, junk = remove_junk(text.splitlines(), is_pdf)
    flat = [p for l in lines for p in split_inline_headings(l)]
    idx = next((i for i, l in enumerate(flat) if RE_START_BODY.match(l)), None)
    cut = idx if idx is not None else 0
    header, body = flat[:cut], flat[cut:]
    if is_pdf:  # PDF bị ngắt dòng giữa câu: chỉ nối phần thân, phần đầu giữ nguyên
        body = [p for l in join_wrapped(body) for p in split_inline_headings(l)]
    lines = header + body
    row["so_ky_tu"] = sum(len(l) for l in lines)
    row["dong_rac_da_xoa"] = ", ".join(f"{k}={v}" for k, v in junk.items())
    if row["so_ky_tu"] < 500:
        row["loi"] = "gần như không có chữ" + (" (PDF dạng ảnh: tìm bản DOCX hoặc chạy lại với --ocr)" if is_pdf else "")
        row["canh_bao"] = "; ".join(warns)
        return row

    if idx is None:
        warns.append("không thấy Chương/Điều -> không tách được cấu trúc")
        header = lines[:20]
    elif idx == 0:
        warns.append("không có phần đầu (trang 1 có thể thiếu chữ) -> metadata lấy từ tên file")
    meta = extract_meta(header, path.name)
    if not meta["so_hieu"]:
        warns.append("không đọc được số hiệu từ nội dung")
    row.update({k: v for k, v in meta.items() if k in row})

    ps = Parser(meta["la_van_ban_sua_doi"])
    for l in body:
        ps.feed(l)
    if ps.depth > 0:
        warns.append("dấu ngoặc kép trích dẫn chưa đóng -> kiểm tra văn bản sửa đổi")
    for d in ps.dieus:
        d["noi_dung"] = flatten_dieu(d)
    base = slugify(meta["so_hieu"] or path.stem)
    for d in ps.dieus:
        d["id"] = f"{base}_d{d['dieu']}" + (f"_p{d['phan']}" if d["phan"] else "")

    row["so_dieu"] = len(ps.dieus)
    row["co_phu_luc"] = "CÓ" if ps.phu_luc else ""
    if not ps.dieus:
        warns.append("không có Điều nào")
    elif not meta["la_van_ban_sua_doi"]:
        row["dieu_thieu"], row["dieu_trung"] = check_continuity(ps.dieus)
        if row["dieu_thieu"]:
            warns.append("Điều không liên tục -> so lại với bản gốc")
        if row["dieu_trung"]:
            warns.append("có Điều trùng số -> kiểm tra dòng trích dẫn/biểu mẫu bị nhận nhầm là Điều")
    if ps.n_phan:
        warns.append(f"có {ps.n_phan + 1} phần (văn bản chính + phần đính kèm: quy chế/điều lệ hoặc điều khoản thi hành của văn bản sửa đổi)")

    stem = slugify(path.stem)
    (dirs["clean"] / linh_vuc).mkdir(parents=True, exist_ok=True)
    (dirs["processed"] / linh_vuc).mkdir(parents=True, exist_ok=True)
    (dirs["clean"] / linh_vuc / f"{stem}.txt").write_text("\n".join(ps.kept), encoding="utf-8")
    out = {"file_goc": path.name, "linh_vuc": linh_vuc, **meta,
           "header_raw": "\n".join(header)[:1500],
           "tien_dieu": " ".join(ps.tien), "dieu": ps.dieus, "phu_luc": "\n".join(ps.phu_luc)}
    (dirs["processed"] / linh_vuc / f"{stem}.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    row["canh_bao"] = "; ".join(warns)
    return row


def goi_y_tim(filename: str) -> str:
    """Từ tên file đoán từ khóa để tìm bản khác, ví dụ 'Nghị định 168/2024/NĐ-CP'."""
    stem = Path(filename).stem
    flat = slugify(stem).replace("_", "")
    loai = next((v for k, v in (("nghidinh", "Nghị định"), ("thongtu", "Thông tư"), ("nghiquyet", "Nghị quyết"),
                                ("vbhn", "Văn bản hợp nhất"), ("boluat", "Bộ luật"), ("luat", "Luật")) if k in flat), "")
    m = re.search(r"(\d{1,4})[-_/:](\d{4})(?:[-_/:](ND-CP|NĐ-CP|TT-[A-Za-zĐ]+|QH\d{0,2}|NQ-[A-Za-zĐ]+|VBHN-[A-Za-zĐ]+))?", stem)
    if not m:
        return stem
    co_quan = (m.group(3) or "").replace("ND-CP", "NĐ-CP").replace("BGDDT", "BGDĐT")
    return f"{loai} {m.group(1)}/{m.group(2)}" + (f"/{co_quan}" if co_quan else "")


def liet_ke_can_tai_lai(rows: list[dict], report_dir: Path) -> None:
    bad = [r for r in rows if r.get("loi")]
    if not bad:
        return
    print(f"\n=== {len(bad)} FILE KHÔNG ĐỌC ĐƯỢC - CẦN TẢI BẢN KHÁC (ưu tiên .docx/.doc) ===")
    out = []
    for i, r in enumerate(bad, 1):
        goi_y = goi_y_tim(r["file"])
        print(f"{i:>2}. [{r.get('linh_vuc', '')}] {r['file']}\n    Lý do : {r['loi']}\n    Tìm   : {goi_y}")
        out.append({"stt": i, "linh_vuc": r.get("linh_vuc", ""), "file": r["file"], "ly_do": r["loi"], "goi_y_tim": goi_y})
    with open(report_dir / "can_tai_lai.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["stt", "linh_vuc", "file", "ly_do", "goi_y_tim"])
        w.writeheader()
        w.writerows(out)
    print(f"\nĐã lưu danh sách: {report_dir / 'can_tai_lai.csv'}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raw", default="data/raw", help="thư mục chứa các thư mục con theo lĩnh vực")
    ap.add_argument("--out", default="data", help="thư mục gốc cho kết quả")
    ap.add_argument("--ocr", action="store_true", help="OCR các trang PDF không có chữ")
    ap.add_argument("--min-chars", type=int, default=100, help="trang có ít hơn số ký tự này bị coi là thiếu chữ")
    ap.add_argument("--only", default="", help="chỉ xử lý file có chuỗi này trong tên")
    args = ap.parse_args()

    raw, out = Path(args.raw), Path(args.out)
    if not raw.exists():
        sys.exit(
            f"Không thấy thư mục {raw.resolve()}\n"
            "Script tìm theo thư mục hiện tại. Cách xử lý:\n"
            "  1) python3 tai_du_lieu.py                      (tải Drive về data/raw trong thư mục hiện tại), hoặc\n"
            "  2) python3 lam_sach_luat.py --raw \"/đường/dẫn/tới/thư mục đã tải\" --out data"
        )
    dirs = {"clean": out / "clean", "processed": out / "processed",
            "interim": out / "interim" / "doc2docx", "reports": out / "reports"}
    dirs["reports"].mkdir(parents=True, exist_ok=True)

    files = sorted(p for p in raw.rglob("*")
                   if p.is_file() and p.suffix.lower() in (".pdf", ".doc", ".docx") and not p.name.startswith("~$"))
    if args.only:
        files = [p for p in files if args.only in p.name]
    print(f"Tìm thấy {len(files)} file.\n")

    rows = []
    for i, p in enumerate(files, 1):
        rel = p.relative_to(raw)
        # lĩnh vực = tên thư mục chứa file (không phụ thuộc việc tải về có thêm thư mục bọc ngoài hay không)
        linh_vuc = slugify(p.parent.name).replace("luat_", "", 1) if p.parent != raw else "khac"
        print(f"[{i}/{len(files)}] {rel}")
        try:
            row = process_file(p, linh_vuc, args, dirs)
        except Exception as e:
            row = {"file": p.name, "linh_vuc": linh_vuc, "loi": f"{type(e).__name__}: {e}"}
        rows.append(row)
        status = row.get("loi") or (f"{row.get('so_dieu')} Điều" + (f" | ! {row['canh_bao']}" if row.get("canh_bao") else ""))
        print(f"    -> {status}")

    cols = ["file", "linh_vuc", "dinh_dang", "so_trang", "so_trang_it_chu", "so_trang_ocr", "so_ky_tu", "nghi_scan",
            "loai_van_ban", "so_hieu", "so_hieu_doan_tu_ten_file", "ten_van_ban", "la_vbhn", "la_van_ban_sua_doi",
            "so_dieu", "dieu_thieu", "dieu_trung", "dong_rac_da_xoa", "co_phu_luc", "canh_bao", "loi",
            "tinh_trang_hieu_luc", "van_ban_bi_sua_doi", "nguon_url"]
    rp = dirs["reports"] / "bao_cao_kiem_tra.csv"
    with open(rp, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)

    n_err = sum(1 for r in rows if r.get("loi"))
    n_warn = sum(1 for r in rows if r.get("canh_bao") and not r.get("loi"))
    print(f"\nXong: {len(rows) - n_err - n_warn} ổn, {n_warn} có cảnh báo, {n_err} lỗi/không đọc được.")
    print(f"Báo cáo: {rp}")
    liet_ke_can_tai_lai(rows, dirs["reports"])


if __name__ == "__main__":
    main()
