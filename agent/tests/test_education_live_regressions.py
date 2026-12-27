"""Regression tests for the exact LIVE education prompts, using original corpus.

The provider verdict in these tests is mocked. Real LIVE tests remain required.
"""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from agent.education_evidence import (
    LEVELS, LEARNER, education_kind, education_issues, leading_refusal, education_missing,
)
from agent.exact_evidence import target_for, choose_rows

GD01 = 'Giáo dục phổ thông tại Việt Nam gồm những cấp học nào theo Luật Giáo dục?'
GD04 = 'Sinh viên đại học có những quyền và nghĩa vụ cơ bản nào?'
IDS = {
    '43_2019_qh14_d6_c1', '43_2019_qh14_d6_c2',
    '43_2019_qh14_d28_c1', '43_2019_qh14_d28_c2',
    '43_2019_qh14_d80_c1', '43_2019_qh14_d82_c1', '43_2019_qh14_d83_c1',
    '125_2025_qh15_d32_c1', '125_2025_qh15_d30_c1', '125_2025_qh15_d25_c1',
}


@pytest.fixture(scope='module')
def corpus():
    p = Path(__file__).resolve().parents[2] / 'data/chunks/chunks.jsonl'
    with p.open(encoding='utf-8') as stream:
        rows = [r for line in stream if line.strip() and (r := json.loads(line)).get('chunk_id') in IDS]
    assert {r['chunk_id'] for r in rows} == IDS
    return rows


def test_actual_gd01_point_b_contains_all_levels(corpus):
    target = target_for(GD01, ['giao_duc'])
    assert target.kind == LEVELS
    rows = choose_rows(target, corpus)
    assert [r['chunk_id'] for r in rows] == ['43_2019_qh14_d6_c1']
    assert rows[0]['agent_focus_clause'] == 2 and rows[0]['agent_focus_point'] == 'b'
    assert rows[0]['noi_dung'] == next(r['noi_dung'] for r in corpus if r['chunk_id'] == rows[0]['chunk_id'])
    assert not choose_rows(target, [r for r in corpus if r['chunk_id'] != rows[0]['chunk_id']])


def test_actual_gd04_keeps_rights_duties_and_higher_education(corpus):
    target = target_for(GD04, ['giao_duc'])
    assert target.kind == LEARNER
    rows = choose_rows(target, list(reversed(corpus)))
    assert [r['chunk_id'] for r in rows] == [
        '43_2019_qh14_d80_c1', '43_2019_qh14_d82_c1',
        '43_2019_qh14_d83_c1', '125_2025_qh15_d32_c1']
    assert all(r['noi_dung'] == next(c['noi_dung'] for c in corpus if c['chunk_id'] == r['chunk_id']) for r in rows)
    assert not choose_rows(target, [r for r in corpus if r['chunk_id'] != '43_2019_qh14_d82_c1'])
    assert not choose_rows(target, [r for r in corpus if r['chunk_id'] != '125_2025_qh15_d32_c1'])


def test_exact_education_rejects_wrong_role_and_ambiguous_duplicate(corpus):
    target = target_for(GD04, ['giao_duc'])
    assert not choose_rows(target, [r for r in corpus if r['so_hieu'] == '125/2025/QH15' and r['dieu'] in {'25','30'}])
    d = next(r for r in corpus if r['chunk_id'] == '43_2019_qh14_d83_c1')
    assert not choose_rows(target, [*corpus, {**d, 'chunk_id': 'duplicate_version'}])


def test_target_is_narrow_and_not_historical_or_compound():
    assert education_kind(GD01) == LEVELS and education_kind(GD04) == LEARNER
    for q in [
        'Giáo dục phổ thông tại Việt Nam gồm những cấp học nào năm 2018?',
        'Giáo dục phổ thông gồm những cấp học nào và độ tuổi vào học?',
        'Giảng viên đại học có những quyền và nghĩa vụ cơ bản nào?',
        'Sinh viên đại học bị kỷ luật có quyền khiếu nại không?',
        'Sinh viên đại học có những quyền và nghĩa vụ cơ bản nào năm 2020?',
    ]:
        assert not education_kind(q)
        assert target_for(q, ['giao_duc']) is None
    assert target_for(GD04, ['giao_duc'], True) is None
    assert target_for(GD01, ['dan_su']) is None


def test_rag_fallback_targets_exact_document_and_articles():
    assert [i.target_articles for i in education_issues(LEVELS)] == [['Điều 6'], ['Điều 28']]
    issues = education_issues(LEARNER)
    assert [i.target_articles for i in issues] == [['Điều 80'], ['Điều 82'], ['Điều 83'], ['Điều 32']]
    assert all(i.target_doc_codes == ['GD01'] for i in issues[:3])
    assert '125/2025/QH15' in issues[-1].sub_query


@pytest.mark.parametrize('answer', [
    'Không đủ thông tin trong tài liệu để trả lời. Điều 30 Luật 125/2025/QH15 [Nguồn 1].',
    '**Xin lỗi, hệ thống chưa tìm thấy đủ nguồn văn bản pháp luật** [Nguồn 1].',
    '## Kết quả:\n- Không đủ căn cứ để trả lời. [Nguồn 1]',
])
def test_leading_refusal_detected_even_with_citations(answer):
    assert leading_refusal(answer)


def test_legitimate_later_caveat_or_negative_rule_is_not_refusal():
    assert not leading_refusal('Theo Điều 83 [Nguồn 1]: Được tôn trọng.\nLưu ý: Chưa đủ thông tin về trường cụ thể.')
    assert not leading_refusal('Không được xâm phạm quyền của người học. [Nguồn 1]')
    assert not leading_refusal('Theo Điều 35 [Nguồn 1]: Không cần báo trước trong trường hợp luật định.')


def test_refusal_never_valid_or_cited_even_if_semantic_would_accept(corpus):
    from agent.schemas import LegalDocumentChunk
    from agent.citation_validator import CitationValidator
    from agent.llm import BaseLLMClient
    class NeverCalled(BaseLLMClient):
        def generate(self, system_prompt, user_prompt):
            pytest.fail('Outright refusal must be rejected before a semantic call')
    docs = [LegalDocumentChunk.from_rag_payload(r) for r in corpus if r['chunk_id'] == '125_2025_qh15_d30_c1']
    validator = CitationValidator(llm=NeverCalled())
    answer = ('Không đủ thông tin trong tài liệu để trả lời về quyền và nghĩa vụ cơ bản của sinh viên đại học. '
              'Theo Điều 30 Luật 125/2025/QH15 [Nguồn 1]: Giảng viên thực hiện quyền và nghĩa vụ theo Luật Nhà giáo.')
    verdict = validator.validate(answer, docs, question=GD04)
    assert not verdict.is_valid and verdict.status == 'NOT_VALIDATED'
    assert validator.build_structured_citations(answer, docs, verdict) == []


def _claim(text, *ids, supported=True):
    return SimpleNamespace(claim=text, supported=supported, matched_chunk_ids=list(ids), matched_chunk_id=None)


def _docs(corpus, q):
    from agent.schemas import LegalDocumentChunk
    return [LegalDocumentChunk.from_rag_payload(r) for r in choose_rows(target_for(q, ['giao_duc']), corpus)]


def test_level_completeness_counts_supported_answer_not_retrieved_text(corpus):
    docs = _docs(corpus, GD01)
    cid = docs[0].chunk_id
    assert education_missing(LEVELS, [_claim('Giáo dục tiểu học và trung học cơ sở', cid)], docs)
    assert education_missing(LEVELS, [_claim('Tiểu học, trung học cơ sở và trung học phổ thông', cid, supported=False)], docs)
    assert not education_missing(LEVELS, [_claim('Tiểu học, trung học cơ sở và trung học phổ thông', cid)], docs)


def test_student_completeness_rejects_rights_only_or_teacher_claims(corpus):
    docs = _docs(corpus, GD04)
    duty, right, special = docs[1:]
    rights = _claim('Được tôn trọng và bình đẳng về cơ hội học tập.', right.chunk_id)
    obligations = _claim('Học tập, rèn luyện và chấp hành nội quy.', duty.chunk_id)
    higher = _claim('Được tạo điều kiện thực hành, thực tập.', special.chunk_id)
    assert len(education_missing(LEARNER, [rights], docs)) == 2
    assert education_missing(LEARNER, [rights, obligations], docs)
    assert not education_missing(LEARNER, [rights, obligations, higher], docs)
    assert len(education_missing(LEARNER, [_claim('Giảng viên được nghiên cứu và tôn trọng.', '125_2025_qh15_d30_c1')], docs)) == 3


def test_education_decompose_skips_remote_call_but_preserves_history_date(corpus):
    from agent.config import AgentConfig
    from agent.nodes import AgentNodes
    from agent.llm import BaseLLMClient
    from agent.retriever import BaseRetriever
    class Counting(BaseLLMClient):
        calls = 0
        def generate(self, system_prompt, user_prompt):
            self.calls += 1
            return '{"issues": []}'
    class NoRAG(BaseRetriever):
        def retrieve(self, query, top_k=5, filters=None):
            return []
    llm = Counting()
    nodes = AgentNodes(config=AgentConfig(llm_provider='mock'), retriever=NoRAG(), llm=llm)
    for q in (GD01, GD04):
        s = nodes.decompose_issues(nodes.analyze_question({'question': q}))
        assert s['legal_issues'] and all(i.issue_id.startswith('target_education_') for i in s['legal_issues'])
        assert llm.calls == 0
    s = nodes.decompose_issues(nodes.analyze_question({'question': GD04, 'as_of_date': '2020-01-01'}))
    assert not any(i.issue_id.startswith('target_education_') for i in s['legal_issues'])
    assert llm.calls == 1


def test_semantic_validator_still_required_for_complete_gd01(corpus):
    from agent.citation_validator import CitationValidator
    from agent.llm import BaseLLMClient
    class Judge(BaseLLMClient):
        def __init__(self, valid): self.valid = valid; self.calls = 0
        def generate(self, system_prompt, user_prompt):
            assert 'CITATION_VALIDATOR' in system_prompt
            self.calls += 1
            return json.dumps({'is_valid': self.valid, 'reason': 'fixture', 'unsupported_claims': []})
    docs = _docs(corpus, GD01)
    answer = ('- Theo Điểm b Khoản 2 Điều 6 [Nguồn 1]: Giáo dục phổ thông gồm giáo dục tiểu học, '
              'giáo dục trung học cơ sở và giáo dục trung học phổ thông.')
    for valid in (True, False):
        judge = Judge(valid)
        validator = CitationValidator(llm=judge)
        result = validator.validate(answer, docs, question=GD01)
        assert judge.calls == 1, result.reason
        assert result.is_valid == valid, result.reason
    judge = Judge(True)
    validator = CitationValidator(llm=judge)
    missing = validator.validate(answer.replace(' và giáo dục trung học phổ thông', ''), docs, question=GD01)
    assert not missing.is_valid and judge.calls == 0


def test_complete_gd04_requires_semantic_and_all_facets(corpus):
    from agent.citation_validator import CitationValidator
    from agent.llm import BaseLLMClient
    class Judge(BaseLLMClient):
        def __init__(self): self.calls = 0
        def generate(self, system_prompt, user_prompt):
            assert 'CITATION_VALIDATOR' in system_prompt
            self.calls += 1
            return '{"is_valid": true, "reason": "fixture", "unsupported_claims": []}'
    docs = _docs(corpus, GD04)
    answer = ('- Theo Điều 82 [Nguồn 2]: Học tập, rèn luyện theo chương trình, kế hoạch giáo dục, quy tắc ứng xử của cơ sở giáo dục.\n'
              '- Theo Điều 83 [Nguồn 3]: Được tôn trọng; bình đẳng về cơ hội giáo dục và học tập.\n'
              '- Theo Điều 32 [Nguồn 4]: Người học được tạo điều kiện thực hành, thực tập tại doanh nghiệp và cơ quan sử dụng lao động trong quá trình học tập.')
    judge = Judge()
    validator = CitationValidator(llm=judge)
    verdict = validator.validate(answer, docs, question=GD04)
    assert verdict.is_valid, verdict.reason
    assert judge.calls == 1
    no_duty = validator.validate('\n'.join(answer.splitlines()[1:]), docs, question=GD04)
    assert not no_duty.is_valid and judge.calls == 1
