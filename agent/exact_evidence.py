"""Narrow, read-only exact article lookup over the team's original evidence.

No generated law, amounts, or forced validation. Other questions use normal RAG.
"""
from __future__ import annotations

import logging
import os
import re
import unicodedata
from dataclasses import dataclass
from typing import Any

from agent.education_evidence import (ARTICLES, EDUCATION_KINDS, education_kind, choose_education_rows)

logger = logging.getLogger(__name__)


def norm(value: Any) -> str:
    text = str(value or '').replace('đ', 'd').replace('Đ', 'D')
    text = ''.join(c for c in unicodedata.normalize('NFKD', text) if not unicodedata.combining(c))
    return ' '.join(text.lower().split())


@dataclass(frozen=True)
class Target:
    kind: str
    domain: str
    articles: tuple[tuple[str, str], ...]
    amendment_numbers: tuple[str, ...] = ()


def target_for(question: str, domains: list[str], multi: bool = False) -> Target | None:
    q = norm(question)
    # Avoid replacing the normal multi-issue pipeline or answering another actor/vehicle.
    if (multi or re.search(r'\b(?:dong thoi|ngoai ra|mat khac|so sanh|con neu|va neu|nhung neu)\b', q)
            or re.search(r'\b(?:19|20)\d{2}\b', q)):
        return None
    if domains == ['giao_duc']:
        kind = education_kind(question)
        if kind:
            return Target(kind, 'giao_duc', ARTICLES[kind])
    if (domains == ['giao_thong'] and re.search(r'\b(?:xe may|xe mo to|mo to|xe gan may)\b', q)
            and re.search(r'\b(?:vuot den do|vuot den tin hieu do|khong chap hanh hieu lenh cua den tin hieu giao thong)\b', q)
            and re.search(r'\b(?:muc (?:tien )?phat|phat (?:tien )?bao nhieu|bi phat|xu phat)\b', q)
            and not re.search(r'\b(?:o to|xe dap|xe may chuyen dung|tai nan|nong do con|den vang|di nguoc chieu|diem giay phep|tru diem|tuoc bang|khieu nai|tham quyen|thu tuc|nam \d{4}|truoc ngay|sau ngay)\b', q)):
        return Target('traffic_signal', 'giao_thong', (('168/2024/NĐ-CP', '7'),), ('238/2026/NĐ-CP',))
    if (domains == ['lao_dong'] and 'nguoi lao dong' in q and 'don phuong' in q
            and ('bao truoc' in q or 'thoi han thong bao' in q)
            and not re.search(r'\b(?:nguoi su dung lao dong|boi thuong|tro cap|tranh chap|thu tuc|khieu nai|sa thai|thu viec|hop dong thu viec|nam \d{4}|truoc ngay|sau ngay)\b', q)):
        return Target('labor_notice', 'lao_dong', (('45/2019/QH14', '35'), ('145/2020/NĐ-CP', '7')))
    return None


def article(row: dict) -> str:
    return norm(row.get('dieu') or row.get('article')).removeprefix('dieu ')


def document(row: dict) -> str:
    return norm(row.get('so_hieu') or row.get('document_number'))


def body(row: dict) -> str:
    return str(row.get('noi_dung') or row.get('content') or '')


def main_part(row: dict) -> bool:
    return str(row.get('phan') if row.get('phan') is not None else '').strip() in ('', '0')


def clause_sections(text: str) -> dict[int, str]:
    """Use original paragraph boundaries; no inference from a range label alone."""
    matches = list(re.finditer(r'(?m)^[ \t]*(\d+)\.[ \t]+(?=\S)', text))
    return {int(m.group(1)): text[m.start():matches[i+1].start() if i+1 < len(matches) else len(text)].strip()
            for i, m in enumerate(matches)}


def point_sections(text: str) -> tuple[str, dict[str, str]]:
    matches = list(re.finditer(r'(?m)^[ \t]*([a-zđ])\)[ \t]+(?=\S)', text, re.IGNORECASE))
    if not matches:
        return text.strip(), {}
    return text[:matches[0].start()].strip(), {m.group(1).lower(): text[m.end():matches[i+1].start() if i+1 < len(matches) else len(text)].strip()
            for i, m in enumerate(matches)}


def _same(row: dict, number: str, art: str) -> bool:
    return document(row) == norm(number) and article(row) == art and main_part(row)


def choose_rows(target: Target, rows: list[dict]) -> list[dict]:
    """Select exact evidence with positive content checks. Return [] if incomplete.

    Keep full original content and original chunk_id, never manufacture a quote.
    """
    candidates = [r for r in rows if r.get('chunk_id') and r.get('linh_vuc') == target.domain and body(r).strip() and main_part(r)]
    if target.kind in EDUCATION_KINDS:
        return choose_education_rows(target.kind, candidates)
    if target.kind == 'traffic_signal':
        # Article 7 title establishes the vehicle, clause body establishes both fine and conduct.
        selected = []
        for r in candidates:
            if not _same(r, '168/2024/NĐ-CP', '7'):
                continue
            title = norm(r.get('ten_dieu'))
            if not ('xe mo to' in title and 'xe gan may' in title):
                continue
            for clause, content in clause_sections(body(r)).items():
                header, points = point_sections(content)
                if 'phat tien' not in norm(header) or not re.search(r'\d[\d.,]*\s*(?:đồng|triệu|nghìn)', header, re.I):
                    continue
                for letter, point in points.items():
                    if 'khong chap hanh hieu lenh cua den tin hieu giao thong' in norm(point):
                        selected.append((r, clause, letter, header, point))
        if len(selected) != 1:
            return []
        r, clause, letter, header, point = selected[0]
        # If the amendment corpus isn't available, or may alter this provision, do not narrow RAG.
        amendments = [a for a in candidates if document(a) in {norm(n) for n in target.amendment_numbers}]
        if any(not any(document(a) == norm(n) and 'hieu luc thi hanh' in norm(a.get('ten_dieu'))
                       for a in amendments) for n in target.amendment_numbers):
            return []
        relevant = []
        for a in amendments:
            combined = norm(str(a.get('ten_dieu') or '') + ' ' + body(a))
            # Conservative: an amendment specifically referencing the same article/clause,
            # signal offence, or modifying the whole Article 7 needs normal RAG/semantic review.
            # Do not assume unrelated amendment articles numbered 7 amend the base Article 7.
            if ('den tin hieu giao thong' in combined
                    or re.search(rf'\bkhoan {clause}\s+dieu 7\b', combined)
                    or re.search(r'\b(?:sua doi|bo sung|bai bo|thay the)\s+(?:toan bo\s+)?dieu 7\b', combined)
                    or re.search(r'\bdieu 7\b', norm(a.get('ten_dieu')))):
                relevant.append(a)
        if relevant:
            # The normal multi-source path is safer if a directly relevant amendment exists.
            return []
        return [{**r, 'agent_focus_clause': clause, 'agent_focus_point': letter,
                 'agent_focus_excerpt': header + '\n' + letter + ') ' + point,
                 'agent_exact_kind': target.kind}]
    if target.kind == 'labor_notice':
        base = [r for r in candidates if _same(r, '45/2019/QH14', '35')]
        special = [r for r in candidates if _same(r, '145/2020/NĐ-CP', '7')]
        c1 = [r for r in base if 'nguoi lao dong co quyen don phuong' in norm(clause_sections(body(r)).get(1))
              and all(k in point_sections(clause_sections(body(r))[1])[1] for k in ('a', 'b', 'c', 'd'))]
        c2 = [r for r in base if 'khong can bao truoc' in norm(clause_sections(body(r)).get(2))]
        sp = [r for r in special if 'thoi han bao truoc' in norm(body(r))
              and 1 in clause_sections(body(r)) and 2 in clause_sections(body(r))]
        if len(c1) != 1 or len(c2) != 1 or len(sp) != 1:
            return []
        out = []
        for r in [c1[0], c2[0], sp[0]]:
            if r['chunk_id'] not in {x['chunk_id'] for x in out}:
                out.append({**r, 'agent_exact_kind': target.kind})
        return out
    return []


def _query_rows(target: Target, dsn: str) -> list[dict]:
    """Bounded and parameterized read-only SELECT, using existing Supabase schema."""
    import psycopg2
    from psycopg2.extras import RealDictCursor
    where, params = [], [target.domain]
    for number, art in target.articles:
        where.append('(so_hieu = ANY(%s) AND dieu = ANY(%s))')
        params.extend(([number, number.replace('Đ', 'D')], [art, 'Điều ' + art]))
    if target.amendment_numbers:
        where.append('so_hieu = ANY(%s)')
        params.append([v for n in target.amendment_numbers for v in (n, n.replace('Đ', 'D'))])
    conn = psycopg2.connect(dsn, connect_timeout=3)
    try:
        conn.set_session(readonly=True)
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SET LOCAL statement_timeout = '2500ms'")
            cur.execute("SET LOCAL lock_timeout = '1000ms'")
            cur.execute('''SELECT chunk_id, linh_vuc, file_goc, ten_van_ban, so_hieu,
                                  loai_van_ban, ngay_ban_hanh, dieu, khoan, diem, chuong,
                                  phan, ten_phan, trich_dan, noi_dung,
                                  payload->>'ten_dieu' AS ten_dieu,
                                  payload->>'van_ban' AS van_ban
                           FROM public.phap_luat_chunks
                           WHERE linh_vuc = %s AND (''' + ' OR '.join(where) + ''')
                           ORDER BY chunk_id LIMIT 101''', params)
            rows = [dict(r) for r in cur.fetchall()]
            # Do not mistake a truncated amendment set for complete evidence.
            return rows if len(rows) <= 100 else []
    finally:
        conn.close()


def fetch_exact(target: Target, remaining: float):
    dsn = os.getenv('SUPABASE_DB_URL', '').strip()
    if not dsn or remaining < 12 or os.getenv('AGENT_EXACT_LOOKUP', '1').lower() in {'0', 'false', 'no'}:
        return []
    try:
        rows = _query_rows(target, dsn)
        selected = choose_rows(target, rows)
        from agent.schemas import LegalDocumentChunk
        docs = [LegalDocumentChunk.from_rag_payload(r) for r in selected]
        logger.info('agent_exact_lookup kind=%s rows=%d selected=%s', target.kind, len(rows),
                    [(d.chunk_id, d.document_number, d.article, d.clause) for d in docs])
        return docs
    except Exception as exc:
        # Never log connection strings or credentials. Existing retrieval remains available.
        logger.warning('agent_exact_lookup_failed kind=%s error=%s', target.kind, type(exc).__name__)
        return []


def exact_claim_error(attribution: str, sentence: str, chunk) -> str:
    """Extra scope checks on raw, structurally parsed exact evidence only."""
    from agent.answer_guards import money_amounts
    meta = chunk.metadata or {}
    kind = meta.get('agent_exact_kind')
    if not kind:
        return ''
    if kind == 'traffic_signal' and money_amounts(sentence):
        # Force the amount and conduct to be bound to the specific clause/point, not
        # another paragraph with a different fine in the same retrieved chunk.
        clause, letter = meta.get('agent_focus_clause'), meta.get('agent_focus_point')
        a = norm(attribution)
        if not re.search(rf'\bkhoan {clause}\s+dieu 7\b', a) or not re.search(rf'\bdiem {re.escape(norm(letter))}\s+khoan {clause}\b', a):
            return 'Mức phạt phải gắn đúng Điểm/Khoản chứa hành vi trong nguồn.'
        actual = money_amounts(str(meta.get('agent_focus_excerpt') or ''))
        if not actual or money_amounts(sentence) != actual:
            return 'Mức tiền phải khớp đầy đủ hai cận của đúng Điểm/Khoản áp dụng.'
    if kind == 'labor_notice':
        # Normalize leading zero but preserve the distinction between days and working days.
        def durations(text):
            return {(int(n), unit) for n, unit in re.findall(r'\b(\d+)\s+(ngay lam viec|ngay|thang)\b', norm(text))}
        wanted = durations(sentence)
        if not wanted:
            return ''
        a = norm(attribution)
        m = re.search(r'\bkhoan (\d+)\s+dieu\s+\d+\b', a) or re.search(r'\bdieu\s+\d+[,;: ]+khoan (\d+)\b', a)
        section = clause_sections(chunk.content).get(int(m.group(1)), '') if m else ''
        if not section:
            return 'Thời hạn phải gắn đúng Khoản có nội dung trong nguồn.'
        p = re.search(r'\bdiem\s+([a-z])\s+khoan\b', a)
        if p:
            # Vietnamese đ must remain distinct from d; recover letter from original attribution.
            raw = re.search(r'(?i)điểm\s+([a-zđ])\s+khoản', attribution)
            letter = raw.group(1).lower() if raw else p.group(1)
            _, points = point_sections(section)
            section = points.get(letter, '')
        if not wanted <= durations(section):
            return 'Thời hạn hoặc đơn vị ngày/ngày làm việc/tháng không khớp nội dung đúng Điều/Khoản/Điểm.'
    return ''
