"""Offline regression tests using the repository's original legal chunks.

Provider/SQL behavior is isolated; actual Production tests are a separate gate.
"""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from agent.exact_evidence import (
    target_for, choose_rows, clause_sections, point_sections, exact_claim_error,
)
from agent.answer_guards import is_clearly_outside_corpus, money_amounts

TRAFFIC = 'Đi xe máy vượt đèn đỏ bị phạt bao nhiêu?'
LABOR = 'Người lao động đơn phương chấm dứt hợp đồng cần báo trước bao lâu?'


@pytest.fixture(scope='module')
def corpus():
    path = Path(__file__).resolve().parents[2] / 'data/chunks/chunks.jsonl'
    assert path.is_file(), 'Original 6,632-chunk corpus is required for these regression tests'
    numbers = {'168/2024/NĐ-CP', '238/2026/NĐ-CP', '45/2019/QH14', '145/2020/NĐ-CP'}
    with path.open(encoding='utf-8') as f:
        return [r for line in f if line.strip() and (r := json.loads(line)).get('so_hieu') in numbers]


def test_actual_traffic_chunk_is_selected_with_exact_point(corpus):
    plan = target_for(TRAFFIC, ['giao_thong'])
    assert plan and plan.kind == 'traffic_signal'
    docs = choose_rows(plan, corpus)
    assert len(docs) == 1
    row = docs[0]
    assert row['chunk_id'] == '168_2024_nd_cp_d7_c10'
    assert row['agent_focus_clause'] == 7 and row['agent_focus_point'] == 'c'
    assert money_amounts(row['agent_focus_excerpt']) == {4000000, 6000000}
    original = next(x for x in corpus if x['chunk_id'] == row['chunk_id'])
    assert row['noi_dung'] == original['noi_dung']
    assert money_amounts(original['noi_dung']) != money_amounts(row['agent_focus_excerpt'])


def test_traffic_scope_rejects_money_from_neighbor_clause(corpus):
    row = choose_rows(target_for(TRAFFIC, ['giao_thong']), corpus)[0]
    chunk = SimpleNamespace(metadata=row, content=row['noi_dung'])
    header = 'Theo Điểm c Khoản 7 Điều 7 Nghị định 168/2024/NĐ-CP [Nguồn 1]'
    assert not exact_claim_error(header, 'Phạt từ 4.000.000 đồng đến 6.000.000 đồng', chunk)
    assert exact_claim_error(header, 'Phạt từ 6.000.000 đồng đến 8.000.000 đồng', chunk)
    assert exact_claim_error(header, 'Phạt 4.000.000 đồng', chunk)
    assert exact_claim_error(header.replace('Điểm c', 'Điểm b'), 'Phạt từ 4.000.000 đồng đến 6.000.000 đồng', chunk)


def test_traffic_missing_or_relevant_amendment_falls_back(corpus):
    plan = target_for(TRAFFIC, ['giao_thong'])
    without_amend = [r for r in corpus if r['so_hieu'] != '238/2026/NĐ-CP']
    assert choose_rows(plan, without_amend) == []
    # Synthetic negative fixture, never used as a Production law or response.
    conflict = {'chunk_id':'test_conflict', 'so_hieu':'238/2026/NĐ-CP', 'linh_vuc':'giao_thong',
                'dieu':'99', 'phan':0, 'ten_dieu':'Sửa đổi khoản 7 Điều 7', 'noi_dung':'Sửa đổi khoản 7 Điều 7.'}
    assert choose_rows(plan, [*corpus, conflict]) == []


def test_actual_labor_chunks_cover_all_contract_types_and_exceptions(corpus):
    docs = choose_rows(target_for(LABOR, ['lao_dong']), corpus)
    assert [r['chunk_id'] for r in docs] == ['45_2019_qh14_d35_c1', '45_2019_qh14_d35_c2', '145_2020_nd_cp_d7_c1']
    header, pts = point_sections(clause_sections(docs[0]['noi_dung'])[1])
    assert set(pts) == {'a','b','c','d'}
    assert '03 ngày làm việc' in pts['c']
    assert 'không cần báo trước' in docs[1]['noi_dung']
    assert '120 ngày' in docs[2]['noi_dung']
    assert choose_rows(target_for(LABOR, ['lao_dong']), [r for r in corpus if r['chunk_id'] != docs[1]['chunk_id']]) == []


def test_labor_preserves_working_days_and_correct_point(corpus):
    row = choose_rows(target_for(LABOR, ['lao_dong']), corpus)[0]
    chunk = SimpleNamespace(metadata=row, content=row['noi_dung'])
    header = 'Theo Điểm c Khoản 1 Điều 35 [Nguồn 1]'
    assert not exact_claim_error(header, 'Ít nhất 3 ngày làm việc đối với hợp đồng dưới 12 tháng', chunk)
    assert exact_claim_error(header, 'Ít nhất 3 ngày đối với hợp đồng dưới 12 tháng', chunk)
    assert exact_claim_error(header, 'Ít nhất 30 ngày đối với hợp đồng dưới 12 tháng', chunk)
    assert exact_claim_error(header.replace('Điểm c', 'Điểm a'), 'Ít nhất 3 ngày làm việc', chunk)


def test_target_scope_does_not_capture_other_vehicles_or_questions():
    assert target_for(TRAFFIC, ['giao_thong'], True) is None
    assert target_for('Ô tô vượt đèn đỏ bị phạt bao nhiêu?', ['giao_thong']) is None
    assert target_for('Xe máy vượt đèn đỏ gây tai nạn bị phạt bao nhiêu?', ['giao_thong']) is None
    assert target_for('Người sử dụng lao động đơn phương chấm dứt hợp đồng cần báo trước bao lâu?', ['lao_dong']) is None
    assert target_for('Chế độ phụ cấp ưu đãi nghề giáo viên phổ thông?', ['giao_duc']) is None


def test_outside_corpus_guard_is_conservative():
    assert is_clearly_outside_corpus('Tội trộm cắp tài sản bị phạt tù bao nhiêu năm?')
    assert is_clearly_outside_corpus('Theo Bộ luật Hình sự, tội trộm cắp tài sản bị phạt thế nào?')
    assert not is_clearly_outside_corpus('Trộm cắp tài sản trong công ty có bị sa thải không?')
    assert not is_clearly_outside_corpus('Tôi bị trộm cắp tài sản, yêu cầu bồi thường thế nào?')
    assert not is_clearly_outside_corpus(TRAFFIC)
    assert not is_clearly_outside_corpus(LABOR)


def test_exact_lookup_failure_is_safe(monkeypatch):
    import agent.exact_evidence as m
    monkeypatch.setenv('SUPABASE_DB_URL', 'postgresql://example.invalid/test')
    def fail(*a):
        raise RuntimeError('test fixture only')
    monkeypatch.setattr(m, '_query_rows', fail)
    assert m.fetch_exact(target_for(TRAFFIC, ['giao_thong']), 30) == []


def test_no_network_when_disabled_or_budget_is_low(monkeypatch):
    import agent.exact_evidence as m
    monkeypatch.setenv('SUPABASE_DB_URL', 'postgresql://example.invalid/test')
    monkeypatch.setattr(m, '_query_rows', lambda *a: pytest.fail('Unexpected database call'))
    assert m.fetch_exact(target_for(TRAFFIC, ['giao_thong']), 3) == []
    monkeypatch.setenv('AGENT_EXACT_LOOKUP', '0')
    assert m.fetch_exact(target_for(TRAFFIC, ['giao_thong']), 30) == []



def test_actual_traffic_rule_validator_rejects_wrong_money_and_point(corpus):
    from agent.schemas import LegalDocumentChunk
    from agent.citation_validator import CitationValidator
    docs = [LegalDocumentChunk.from_rag_payload(r) for r in choose_rows(target_for(TRAFFIC, ['giao_thong']), corpus)]
    val = CitationValidator()
    answer = ('- Theo Điểm c Khoản 7 Điều 7 Nghị định 168/2024/NĐ-CP [Nguồn 1]: '
              'Người điều khiển xe mô tô, xe gắn máy không chấp hành hiệu lệnh của đèn tín hiệu giao thông '
              'bị phạt tiền từ 4.000.000 đồng đến 6.000.000 đồng.')
    # This tests the unchanged rule checks plus the new exact point/amount gate;
    # real semantic validation is separately required on Preview.
    result = val.validate(answer, docs, question=TRAFFIC, strict_llm=False)
    assert result.is_valid, result.reason
    assert not val.validate(answer.replace('4.000.000 đồng đến 6.000.000', '6.000.000 đồng đến 8.000.000'), docs, question=TRAFFIC, strict_llm=False).is_valid
    assert not val.validate(answer.replace('Điểm c', 'Điểm b'), docs, question=TRAFFIC, strict_llm=False).is_valid


def test_actual_labor_rule_validator_rejects_wrong_duration_unit(corpus):
    from agent.schemas import LegalDocumentChunk
    from agent.citation_validator import CitationValidator
    docs = [LegalDocumentChunk.from_rag_payload(r) for r in choose_rows(target_for(LABOR, ['lao_dong']), corpus)]
    val = CitationValidator()
    answer = ('- Theo Điểm c Khoản 1 Điều 35 Bộ luật Lao động 45/2019/QH14 [Nguồn 1]: '
              'Người lao động làm việc theo hợp đồng lao động xác định thời hạn có thời hạn dưới 12 tháng '
              'phải báo trước ít nhất 03 ngày làm việc.')
    result = val.validate(answer, docs, question=LABOR, strict_llm=False)
    assert result.is_valid, result.reason
    assert not val.validate(answer.replace('03 ngày làm việc', '03 ngày'), docs, question=LABOR, strict_llm=False).is_valid


def test_outside_scope_does_not_call_provider_or_retriever():
    from agent.nodes import AgentNodes
    from agent.config import AgentConfig
    from agent.llm import BaseLLMClient
    from agent.retriever import BaseRetriever
    class NoLLM(BaseLLMClient):
        def generate(self, system_prompt, user_prompt):
            pytest.fail('Outside-corpus question must not call LLM')
    class NoRAG(BaseRetriever):
        def retrieve(self, query, top_k=5, filters=None):
            pytest.fail('Outside-corpus question must not retrieve')
    nodes = AgentNodes(config=AgentConfig(llm_provider='mock'), retriever=NoRAG(), llm=NoLLM())
    state = nodes.analyze_question({'question':'Tội trộm cắp tài sản bị phạt tù bao nhiêu năm?'})
    state = nodes.decompose_issues(state)
    state = nodes.retrieve_documents(state)
    state = nodes.generate_answer(state)
    state = nodes.validate_citations(state)
    state = nodes.fallback_response(state)
    assert state['validation_result']['status'] == 'NOT_VALIDATED'
    assert not state['structured_citations']
    assert 'ngoài phạm vi dữ liệu' in state['generation']
