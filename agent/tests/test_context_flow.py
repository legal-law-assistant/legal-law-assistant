"""Regression tests exercising the real Agent graph with offline providers."""
import json
from types import SimpleNamespace

from agent.config import AgentConfig
from agent.llm import BaseLLMClient
from agent.nodes import AgentNodes
from agent.retriever import BaseRetriever, MultiDocumentRetriever
from agent.runner import LegalAssistantAgent
from agent.schemas import LegalDocumentChunk, LegalIssue
from agent.citation_validator import CitationValidator


QUESTION = 'Người lao động đơn phương chấm dứt hợp đồng lao động cần báo trước bao lâu?'


def notice_doc(chunk_id='valid_notice', effective='2021-01-01'):
    return LegalDocumentChunk(
        chunk_id=chunk_id, doc_code='LD01', document_name='Bộ luật Lao động',
        document_number='45/2019/QH14', domain='lao_dong', article='Điều 35',
        clause='Khoản 1', content='Người lao động làm việc theo hợp đồng lao động không xác định thời hạn phải báo trước ít nhất 45 ngày.',
        metadata={'effective_date': effective}, score=0.9,
    )


class SpyRetriever(BaseRetriever):
    def __init__(self, docs):
        self.docs = docs
        self.calls = []

    def retrieve(self, query, top_k=5, filters=None):
        self.calls.append((query, dict(filters or {})))
        return self.docs[:top_k]


class SpyLLM(BaseLLMClient):
    def __init__(self):
        self.calls = []

    def generate(self, system_prompt, user_prompt):
        self.calls.append((system_prompt, user_prompt))
        if 'CITATION_VALIDATOR' in system_prompt:
            return json.dumps({'is_valid': True, 'reason': 'fixture', 'unsupported_claims': []})
        if 'phân rã câu hỏi' in system_prompt:
            return json.dumps({'issues': []})
        return '- Theo Khoản 1 Điều 35 [Nguồn 1]: Người lao động làm việc theo hợp đồng lao động không xác định thời hạn phải báo trước ít nhất 45 ngày.'


def build(docs=None):
    rag, llm = SpyRetriever(docs if docs is not None else [notice_doc()]), SpyLLM()
    agent = LegalAssistantAgent(config=AgentConfig(llm_provider='mock', max_retries=0,
                                  enable_amendment_expansion=False), retriever=rag, llm=llm)
    return agent, rag, llm


def generation_prompts(llm):
    return [p for s,p in llm.calls if 'CITATION_VALIDATOR' not in s and 'phân rã câu hỏi' not in s]


def test_three_turn_graph_uses_history_in_retrieval_and_generation():
    agent, rag, llm = build()
    a1 = agent.ask(QUESTION, conversation_id='thread-a')
    history = [{'question': QUESTION, 'answer': a1.answer}]
    q2 = 'Còn hợp đồng không xác định thời hạn thì sao?'
    a2 = agent.ask(q2, conversation_id='thread-a', history=history)
    history.append({'question': q2, 'answer': a2.answer})
    q3 = 'Vậy phải báo trước bao lâu?'
    agent.ask(q3, conversation_id='thread-a', history=history)
    assert any(q3 in q and QUESTION in q and q2 in q for q,_ in rag.calls)
    prompt = generation_prompts(llm)[-1]
    assert q3 in prompt and q2 in prompt and 'KHÔNG phải căn cứ pháp luật' in prompt
    assert any('CITATION_VALIDATOR' in s and q3 in p for s,p in llm.calls)


def test_default_and_explicit_empty_context_preserve_legacy_behavior():
    agent, _, llm = build()
    r1 = agent.ask(QUESTION, 'thread-a', 0)
    p1 = generation_prompts(llm)[-1]
    r2 = agent.ask(QUESTION, conversation_id='thread-a', max_retries=0, history=[], as_of_date=None)
    assert p1 == generation_prompts(llm)[-1]
    assert r1.answer == r2.answer and r1.citation_status == r2.citation_status == 'VALID'
    assert 'Lịch sử hội thoại' not in p1 and 'as_of_date' not in p1


def test_independent_question_and_next_request_do_not_leak_context():
    agent, rag, llm = build()
    history = [{'role':'user','content':'Đi xe máy vượt đèn đỏ bị phạt bao nhiêu?'},
               {'role':'assistant','content':'OLD_PRIVATE_HISTORY'}]
    agent.ask(QUESTION, conversation_id='thread-a', history=history)
    assert 'OLD_PRIVATE_HISTORY' not in generation_prompts(llm)[-1]
    assert all('vượt đèn đỏ' not in q for q,_ in rag.calls)
    llm.calls.clear(); rag.calls.clear()
    agent.ask(QUESTION, conversation_id='thread-b')
    assert all('OLD_PRIVATE_HISTORY' not in p for _,p in llm.calls)
    assert all('vượt đèn đỏ' not in q for q,_ in rag.calls)


def test_date_filters_before_generation_and_reaches_semantic_prompt():
    valid = notice_doc(); future = notice_doc('future_marker','2027-01-01')
    future.content += ' FUTURE_MARKER'
    unknown = notice_doc('unknown_marker', None); unknown.content += ' UNKNOWN_MARKER'
    agent, rag, llm = build([future, unknown, valid])
    response = agent.ask(QUESTION, as_of_date='2025-01-01')
    assert any(f.get('as_of_date') == '2025-01-01' for _,f in rag.calls)
    prompts = generation_prompts(llm)
    assert prompts and 'as_of_date' in prompts[-1] and '2025-01-01' in prompts[-1]
    assert 'FUTURE_MARKER' not in prompts[-1] and 'UNKNOWN_MARKER' not in prompts[-1]
    assert any('CITATION_VALIDATOR' in s and '2025-01-01' in p for s,p in llm.calls)
    assert response.citation_status == 'VALID' and len(response.citations) == 1


def test_missing_temporal_evidence_refuses_safely():
    agent, _, llm = build([notice_doc('unknown', None)])
    response = agent.ask(QUESTION, as_of_date='2025-01-01')
    assert response.citation_status == 'NOT_VALIDATED' and not response.citations
    assert '2025-01-01' in response.answer
    assert not generation_prompts(llm)


def test_direct_validator_cannot_validate_out_of_date_evidence():
    validator = CitationValidator(SpyLLM())
    result = validator.validate('- Theo Khoản 1 Điều 35 [Nguồn 1]: Phải báo trước ít nhất 45 ngày.',
                                [notice_doc('future', '2027-01-01')], as_of_date='2025-01-01')
    assert not result.is_valid and result.status == 'NOT_VALIDATED'


def test_old_and_new_backend_facades_keep_same_response_schema():
    agent, _, _ = build()
    old = agent.ask_backend(QUESTION, 'thread-a', 'request-old')
    new = agent.ask_backend(QUESTION, 'thread-a', 'request-new', as_of_date='2025-01-01', history=[])
    assert set(old) == set(new) == {'answer','citations','citation_status','request_id'}
    assert old['request_id'] == 'request-old' and new['request_id'] == 'request-new'


def test_answer_question_forwards_optional_fields(monkeypatch):
    from agent import runner
    calls = []
    class Stub:
        def ask_backend(self, **kwargs):
            calls.append(kwargs)
            return {'ok': True}
    monkeypatch.setattr(runner, 'LegalAssistantAgent', Stub)
    history = [{'role':'user','content':QUESTION}]
    assert runner.answer_question({'question':'Vậy bao lâu?', 'conversation_id':'a', 'history':history,
                                    'as_of_date':'2025-01-01'}) == {'ok':True}
    assert calls[-1]['history'] == history and calls[-1]['as_of_date'] == '2025-01-01'
    runner.answer_question(SimpleNamespace(question=QUESTION))
    assert calls[-1].get('history') is None and calls[-1].get('as_of_date') is None


def test_followup_about_points_does_not_require_previous_money_answer():
    doc = LegalDocumentChunk(chunk_id='points', doc_code='GT06', document_name='Nghị định 168/2024/NĐ-CP',
                             document_number='168/2024/NĐ-CP', domain='giao_thong', article='Điều 7',
                             clause='Khoản 13', content='Người điều khiển xe vi phạm bị trừ điểm giấy phép lái xe 04 điểm.', score=0.9)
    validator = CitationValidator(SpyLLM())
    answer = '- Theo Khoản 13 Điều 7 [Nguồn 1]: Người điều khiển xe vi phạm bị trừ điểm giấy phép lái xe 04 điểm.'
    result = validator.validate(answer, [doc], question='Còn bị trừ mấy điểm? (Bối cảnh: xe máy vượt đèn đỏ bị phạt bao nhiêu?)',
                                current_question='Còn bị trừ mấy điểm?')
    assert result.is_valid, result.reason
