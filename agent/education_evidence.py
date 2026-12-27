"""Conservative evidence routing and answer completeness for two education intents.

The targets are supported by the actual repository corpus, not by a case-ID
lookup. They are only search/verification hints. Never produce a canned answer,
change the original evidence, or substitute for semantic citation validation.
Historical and contextual requests retain the ordinary date-aware path.
"""
from __future__ import annotations

import re
from agent.text_utils import normalize_vi, strip_markdown

LEVELS = 'education_school_levels'
LEARNER = 'education_student_rights_duties'
EDUCATION_KINDS = frozenset((LEVELS, LEARNER))
EDU_LAW = '43/2019/QH14'
HIGHER_EDU_LAW = '125/2025/QH15'

# These are retrieval targets, NOT stored answers. The corpus contains the
# consolidated Education Law and Article 32 of the new Higher Education Law.
# D6 lists all three levels; D28 is a fallback corroborating query, not required
# for an enumeration that does not ask about duration or admission age.
ARTICLES = {
    LEVELS: ((EDU_LAW, '6'), (EDU_LAW, '28')),
    LEARNER: ((EDU_LAW, '80'), (EDU_LAW, '82'), (EDU_LAW, '83'), (HIGHER_EDU_LAW, '32')),
}


def education_kind(question: str) -> str | None:
    """Narrow standalone intents, including close paraphrases; no date guessing."""
    q = normalize_vi(strip_markdown(question or '')).strip(' ?.!')
    if re.fullmatch(
        r'(?:theo luat giao duc[, ]+)?giao duc pho thong(?: tai viet nam| o viet nam)? '
        r'(?:gom|bao gom|co) (?:nhung |cac )?cap hoc nao(?: theo luat giao duc)?', q
    ) or re.fullmatch(r'(?:cac )?cap hoc cua giao duc pho thong(?: tai viet nam)? la gi(?: theo luat giao duc)?', q):
        return LEVELS
    if re.fullmatch(
        r'sinh vien dai hoc co (?:nhung |cac )?quyen va (?:nghia vu|nhiem vu)(?: co ban)? (?:nao|gi)'
        r'(?: theo (?:luat giao duc|luat giao duc dai hoc))?', q
    ) or re.fullmatch(
        r'(?:cac )?quyen va (?:nghia vu|nhiem vu)(?: co ban)? cua sinh vien dai hoc la gi'
        r'(?: theo (?:luat giao duc|luat giao duc dai hoc))?', q
    ):
        return LEARNER
    return None


def education_issues(kind: str):
    from agent.schemas import LegalIssue
    if kind == LEVELS:
        specs = [
            ('levels', EDU_LAW, '6', 'Hệ thống giáo dục quốc dân; điểm b khoản 2 giáo dục phổ thông gồm các cấp học'),
            ('levels_detail', EDU_LAW, '28', 'Cấp học và độ tuổi của giáo dục phổ thông; khoản 1'),
        ]
    elif kind == LEARNER:
        specs = [
            ('learner_scope', EDU_LAW, '80', 'Người học; khoản 3 sinh viên của trường đại học'),
            ('learner_duties', EDU_LAW, '82', 'Nhiệm vụ của người học học tập rèn luyện chấp hành nội quy'),
            ('learner_rights', EDU_LAW, '83', 'Quyền của người học trong cơ sở giáo dục'),
            ('higher_learner', HIGHER_EDU_LAW, '32', 'Người học; quyền nghĩa vụ trong giáo dục đại học'),
        ]
    else:
        return []
    return [LegalIssue(issue_id='target_education_' + key, domain='giao_duc',
            description=description,
            sub_query=f"{'Luật Giáo dục' if number == EDU_LAW else 'Luật Giáo dục đại học'} {number} Điều {article} {description}",
            target_doc_codes=['GD01'] if number == EDU_LAW else [],
            target_articles=['Điều ' + article])
            for key, number, article, description in specs]


def _n(value) -> str:
    return normalize_vi(str(value or ''))


def _row_key(row):
    return (_n(row.get('so_hieu') or row.get('document_number')),
            _n(row.get('dieu') or row.get('article')).removeprefix('dieu '))


def _row_body(row) -> str:
    return str(row.get('noi_dung') or row.get('content') or '')


def _sections(text: str) -> set[int]:
    # Body boundaries, never a metadata clause range alone.
    return {int(m.group(1)) for m in re.finditer(r'(?m)^[ \t]*(\d+)\.[ \t]+(?=\S)', text)}


def choose_education_rows(kind: str, candidates: list[dict]) -> list[dict]:
    """Require complete positive evidence and stable order; fall back if missing.

    Input is already filtered to the original domain/main part by exact_evidence.
    We additionally check exact document number, article, title and body. Reject
    ambiguous duplicate complete rows instead of silently selecting a version.
    Do not alter original content, identifiers or document metadata.
    """
    if kind == LEVELS:
        hits = []
        for row in candidates:
            if (_row_key(row) != (_n(EDU_LAW), '6') or
                    _n(row.get('ten_dieu')) != 'he thong giao duc quoc dan'):
                continue
            # The actual D6 c1 contains point b inline with the following point c.
            # Locate the provision itself, not just words from other paragraphs.
            text = _n(_row_body(row))
            match = re.search(r'\bb\)\s*giao duc pho thong\s+gom\s+(.+?)(?=;|\bc\)|$)', text)
            if match and all(term in match.group(1) for term in
                    ('giao duc tieu hoc', 'giao duc trung hoc co so', 'giao duc trung hoc pho thong')):
                hits.append(row)
        if len(hits) != 1:
            return []
        return [{**hits[0], 'agent_exact_kind': kind,
                 'agent_focus_clause': 2, 'agent_focus_point': 'b'}]
    if kind != LEARNER:
        return []
    requirements = [
        (EDU_LAW, '80', 'nguoi hoc', (3,), ('sinh vien', 'truong dai hoc')),
        (EDU_LAW, '82', 'nhiem vu cua nguoi hoc', tuple(range(1, 6)),
         ('hoc tap', 'ren luyen', 'noi quy', 'tai san')),
        (EDU_LAW, '83', 'quyen cua nguoi hoc', tuple(range(1, 11)),
         ('binh dang', 'moi truong giao duc an toan', 'van bang', 'kien nghi')),
        (HIGHER_EDU_LAW, '32', 'nguoi hoc', (1, 2, 3),
         ('quyen', 'nghia vu', 'chuong trinh dao tao', 'thuc tap', 'nghien cuu khoa hoc')),
    ]
    result = []
    for number, art, title, clauses, terms in requirements:
        hits = [row for row in candidates
                if _row_key(row) == (_n(number), art)
                and _n(row.get('ten_dieu')) == title
                and set(clauses) <= _sections(_row_body(row))
                and all(term in _n(_row_body(row)) for term in terms)]
        if len(hits) != 1:
            return []
        result.append({**hits[0], 'agent_exact_kind': kind})
    return result if len({r['chunk_id'] for r in result}) == len(result) else []


def education_prompt(kind: str) -> str:
    if kind == LEVELS:
        return ("\nTRỌNG TÂM: liệt kê đủ ba cấp giáo dục phổ thông theo đúng nguồn "
                "Điểm b Khoản 2 Điều 6 Luật Giáo dục nếu có. Dùng đúng tên đầy đủ của các cấp, "
                "không lẫn mầm non, nghề nghiệp hay đại học. Không cần độ tuổi, thời lượng, "
                "hay quy định về giáo viên nếu câu hỏi không yêu cầu. Nếu dùng Điều 28, "
                "trích đúng đoạn của từng cấp; không tự thêm nguồn không có trong danh sách.")
    if kind == LEARNER:
        return ("\nTRỌNG TÂM: đối tượng là SINH VIÊN ĐẠI HỌC, không phải giảng viên, nhà giáo "
                "hay thí sinh dự tuyển. Phân biệt (1) phạm vi người học theo Điều 80, "
                "(2) quyền cơ bản theo Điều 83, (3) nhiệm vụ theo Điều 82 của Luật Giáo dục, "
                "và (4) quyền đặc thù của người học đại học theo Điều 32 Luật Giáo dục đại học, "
                "nếu các nguồn đó thực sự có mặt. Nêu vài ý thiết thực cho cả quyền lẫn nhiệm vụ; "
                "giữ các điều kiện pháp lý, không trình bày ngoại lệ thành quyền tuyệt đối. "
                "Mỗi dòng chỉ gắn Điều và [Nguồn i] của văn bản chứa chính nội dung đó. "
                "Không trích Điều 30 về giảng viên để thay thế quyền của sinh viên. "
                "Không dùng một lời từ chối kèm liệt kê nguồn lạc đề như câu trả lời.")
    return ''


def leading_refusal(answer: str) -> bool:
    """An outright opening refusal never becomes an answer because of source tags.

    Only examine the opening sentence (or first substantive line following a
    short heading). A later qualification or a quoted negative legal rule is
    NOT automatically a refusal. Existing uncited-refusal handling stays intact.
    """
    text = strip_markdown(answer or '')
    for line in text.splitlines():
        line = re.sub(r'^\s*(?:[-*•>]+|\d+[.)])\s*', '', line).strip()
        if not line:
            continue
        q = _n(line)
        if q.endswith(':') and len(q) < 100 and not re.search(r'\b(?:khong du|chua du|khong tim thay|chua tim thay)\b', q):
            continue
        return bool(re.match(
            r'^(?:(?:xin loi|rat tiec|toi rat tiec|luu y)[,:. ]+)?'
            r'(?:(?:he thong|toi|tro ly)\s+)?'
            r'(?:(?:khong|chua) du (?:thong tin|can cu|du lieu|chung cu|tai lieu)\b'
            r'|(?:khong|chua) tim thay (?:du |duoc )?(?:thong tin|can cu|chung cu|nguon|quy dinh|tai lieu)\b'
            r'|(?:khong|chua) the (?:tra loi|xac minh|xac dinh)\b)', q))
    return False


def _doc_key(chunk):
    return (_n(getattr(chunk, 'document_number', None)),
            _n(getattr(chunk, 'article', None)).removeprefix('dieu '))


def education_missing(kind: str | None, verifications, chunks) -> list[str]:
    """Minimum requested-answer coverage using only rule-supported claim text.

    This is an additional rejection gate, NOT a proof of factual entailment.
    It never makes a draft VALID. The normal semantic validator must still pass.
    Do not count an article merely retrieved, or words in its source excerpt.
    """
    if kind not in EDUCATION_KINDS:
        return []
    by_id = {c.chunk_id: c for c in chunks}
    claims = {}
    for v in verifications:
        if not v.supported:
            continue
        ids = set(v.matched_chunk_ids or [])
        if v.matched_chunk_id:
            ids.add(v.matched_chunk_id)
        # Only evidence actually attributed by the rule-based verifier.
        text = _n(strip_markdown(v.claim))
        for cid in ids:
            if cid in by_id:
                claims.setdefault(_doc_key(by_id[cid]), []).append(text)
    if kind == LEVELS:
        answer = ' '.join(claims.get((_n(EDU_LAW), '6'), []) + claims.get((_n(EDU_LAW), '28'), []))
        if not all(term in answer for term in ('tieu hoc', 'trung hoc co so', 'trung hoc pho thong')):
            return ['Cần nêu đầy đủ ba cấp giáo dục phổ thông, được hỗ trợ bởi Điều 6 hoặc Điều 28 Luật Giáo dục.']
        return []
    missing = []
    obligations = ' '.join(claims.get((_n(EDU_LAW), '82'), []))
    rights = ' '.join(claims.get((_n(EDU_LAW), '83'), []))
    higher = ' '.join(claims.get((_n(HIGHER_EDU_LAW), '32'), []))
    if not any(k in obligations for k in ('ren luyen', 'noi quy', 'chap hanh', 'tai san', 'ton trong', 'truyen thong', 'bao ve moi truong')):
        missing.append('Chưa có nội dung nhiệm vụ của người học được Điều 82 Luật Giáo dục hỗ trợ.')
    if not any(k in rights for k in ('binh dang', 'ton trong', 'an toan', 'thong tin', 'van bang', 'thu vien', 'kien nghi', 'sang tao', 'co so vat chat')):
        missing.append('Chưa có nội dung quyền của người học được Điều 83 Luật Giáo dục hỗ trợ.')
    if not any(k in higher for k in ('chuong trinh dao tao', 'tro giang', 'thuc tap', 'thuc hanh', 'nghien cuu', 'khoi nghiep', 'so huu tri tue')):
        missing.append('Chưa có nội dung quyền đặc thù của người học đại học được Điều 32 Luật Giáo dục đại học hỗ trợ.')
    return missing
