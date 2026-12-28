"""Search hints, not answers: grounded in the repository's legal corpus.

Do not infer an incident's question from a benchmark label. These patterns only
augment current-law retrieval; they do not replace the original question or
establish an effective date. Sources still go through both validators.
"""
from __future__ import annotations
import re
from agent.text_utils import (normalize_vi, extract_article_refs, extract_doc_numbers,
                              extract_doc_codes, extract_clause_refs)
from agent.answer_guards import clause_numbers


def topic_hints(question: str, domains: list[str]):
    from agent.schemas import LegalIssue
    q = normalize_vi(question)
    # No current-law shortcut for explicitly dated/other-version queries.
    without_doc_numbers = q
    for number in extract_doc_numbers(question):
        without_doc_numbers = without_doc_numbers.replace(normalize_vi(number), ' ')
    if re.search(r'\b(?:19|20)\d{2}\b|\b(?:truoc ngay|sau ngay|hoi to)\b', without_doc_numbers):
        return []
    results = []
    def add(key, code, art, query):
        results.append(LegalIssue(issue_id='target_' + key, description=query,
                     domain=domains[0], sub_query=query,
                     target_doc_codes=[code] if code else [], target_articles=['Điều ' + str(art)]))
    if domains == ['giao_duc']:
        if 'hoc them' in q and ('ep buoc' in q or 'bat buoc' in q):
            add('education_tutoring', 'GD01', 22,
                'Luật Giáo dục 43/2019/QH14 Điều 22 khoản 5 các hành vi bị nghiêm cấm ép buộc học sinh học thêm để thu tiền')
        if 'hoc tap' in q and any(k in q for k in ('binh dang', 'quyen hoc tap', 'quyen va nghia vu hoc tap')):
            add('education_equal_access', 'GD01', 13,
                'Luật Giáo dục 43/2019/QH14 Điều 13 quyền và nghĩa vụ học tập bình đẳng cơ hội học tập')
        if 'hoc phi' in q and 'khuyet tat' in q and any(k in q for k in ('sinh vien', 'dai hoc', 'nghe nghiep')):
            add('education_tuition_eligibility', 'GD04', 15,
                'Nghị định 238/2025/NĐ-CP Điều 15 khoản 3 đối tượng miễn học phí sinh viên người khuyết tật')
            if any(k in q for k in ('ho so', 'thu tuc', 'giay to', 'nop don', 'xin mien')):
                add('education_tuition_application', 'GD04', 18,
                    'Nghị định 238/2025/NĐ-CP Điều 18 khoản 3 khoản 4 hồ sơ miễn giảm học phí giáo dục đại học giấy xác nhận khuyết tật')
    elif domains == ['lao_dong']:
        if (any(k in q for k in ('nguoi lao dong', 'nhan vien'))
                and any(k in q for k in ('nghi viec', 'don phuong cham dut'))
                and any(k in q for k in ('bao truoc', 'thong bao truoc'))
                and not re.search(r'\b(?:nguoi su dung lao dong don phuong|cong ty don phuong|sa thai|boi thuong|thu viec|tro cap|tranh chap)\b', q)):
            add('worker_notice', 'LD01', 35,
                'Bộ luật Lao động 45/2019/QH14 Điều 35 khoản 1 khoản 2 người lao động đơn phương chấm dứt hợp đồng thời hạn báo trước')
            add('worker_special_notice', '', 7,
                'Nghị định 145/2020/NĐ-CP Điều 7 thời hạn báo trước ngành nghề công việc đặc thù')
    elif domains == ['dan_su']:
        # A search hint grounded in the existing DS01_Dieu328 corpus entry.
        # Not a mapping from an external incident label such as DS-01.
        if 'dat coc' in q and any(k in q for k in ('tu choi', 'tra lai', 'mat coc', 'phat coc')):
            add('civil_deposit', 'DS01', 328,
                'Bộ luật Dân sự 91/2015/QH13 Điều 328 đặt cọc từ chối giao kết thực hiện hợp đồng xử lý tài sản đặt cọc')
    return results[:3]


def article_keys(text: str | None) -> set[str]:
    # Use metadata only, never a body cross-reference, and match 7 != 70.
    raw = str(text or '').strip()
    refs = extract_article_refs(raw)
    if not refs and re.fullmatch(r'\d+[a-zđ]?', raw, re.I):
        refs = ['Điều ' + raw]
    return {normalize_vi(a) for a in refs}


def exact_target_match(issue, chunk) -> set[str]:
    if not chunk.content.strip():
        return set()
    numbers = {normalize_vi(n) for n in extract_doc_numbers(issue.sub_query)}
    codes = set(issue.target_doc_codes or [])
    number = normalize_vi(chunk.document_number or '')
    if not numbers and not codes:
        return set()  # article numbers alone are ambiguous across laws
    if numbers and number not in numbers:
        return set()
    if codes and chunk.doc_code not in codes and not (numbers and number in numbers):
        return set()
    requested = set().union(*(article_keys(a) for a in issue.target_articles))
    return article_keys(chunk.article) & requested


def has_explicit_target(issue) -> bool:
    """Do not treat an article number alone as identifying a particular law."""
    numbers = set(extract_doc_numbers(issue.sub_query))
    codes = set(extract_doc_codes(issue.sub_query))
    return bool(issue.target_articles and extract_article_refs(issue.sub_query)
                and (len(numbers) == 1 or (not numbers and len(codes) == 1)))


def clause_priority(issue, exact_chunks):
    """Reserve per requested article/clause, based on original metadata only.

    Do not associate clauses with one article when the query names multiple
    articles; do not infer clause coverage from cross-references in body text.
    If no clause metadata is available, keep ordinary article-level evidence
    without claiming a clause match. The validator still decides support.
    """
    requested_articles = set().union(*(article_keys(a) for a in issue.target_articles))
    requested_clauses = set()
    if len(requested_articles) == 1 and article_keys(issue.sub_query) == requested_articles:
        requested_clauses = set().union(*(clause_numbers(c) for c in extract_clause_refs(issue.sub_query)))
    by_article = {}
    for ch in exact_chunks:
        for art in sorted(exact_target_match(issue, ch)):
            by_article.setdefault(art, []).append(ch)
    groups = {}
    for art, docs in sorted(by_article.items()):
        if not requested_clauses:
            groups[art] = {d.chunk_id for d in docs}
            continue
        covered = {d.chunk_id: clause_numbers(d.clause or '')
                   if article_keys(d.article) == {art} else set() for d in docs}
        matched = False
        for clause in sorted(requested_clauses):
            ids = {cid for cid, clauses in covered.items() if clause in clauses}
            if ids:
                groups[f'{art}/khoan {clause}'] = ids
                matched = True
        if not matched:
            unknown = {cid for cid, clauses in covered.items() if not clauses}
            if unknown:
                groups[art] = unknown
    return groups


def prioritized_chunks(ranked, priority, target_k):
    # Keep normal relevance/amendment slots. Reserve no more than K-2 for
    # exact document+article targets. All candidates have already passed
    # domain/date/relevance filtering, and the original chunk is unchanged.
    limit = max(0, target_k - 2)
    out = []
    for ids in priority.values():
        if len(out) >= limit:
            break
        if any(ch.chunk_id in ids for ch in out):
            continue
        candidate = next((ch for ch in ranked if ch.chunk_id in ids), None)
        if candidate is not None:
            out.append(candidate)
    return out
