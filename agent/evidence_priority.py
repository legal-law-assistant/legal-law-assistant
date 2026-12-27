"""Search hints, not answers: grounded in the repository's legal corpus.

Do not infer an incident's question from a benchmark label. These patterns only
augment current-law retrieval; they do not replace the original question or
establish an effective date. Sources still go through both validators.
"""
from __future__ import annotations
import re
from agent.text_utils import normalize_vi, extract_article_refs, extract_doc_numbers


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
                'Luật Giáo dục 43/2019/QH14 Điều 22 các hành vi bị nghiêm cấm ép buộc học sinh học thêm để thu tiền')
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
                'Bộ luật Lao động 45/2019/QH14 Điều 35 người lao động đơn phương chấm dứt hợp đồng thời hạn báo trước')
            add('worker_special_notice', '', 7,
                'Nghị định 145/2020/NĐ-CP Điều 7 thời hạn báo trước ngành nghề công việc đặc thù')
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
