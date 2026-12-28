"""Offline regression coverage for provider failures and evidence selection."""
import json
from types import SimpleNamespace
import httpx
import pytest

from agent.llm_policy import (stage_budget, available_time, attempt_timeout,
                              retry_delay, can_retry)
from agent.llm import GeminiRESTClient, GeminiAPIError, BaseLLMClient
from agent.evidence_priority import topic_hints, exact_target_match, prioritized_chunks
from agent.schemas import LegalDocumentChunk, LegalIssue
from agent.retriever import BaseRetriever, MultiDocumentRetriever
from agent.config import AgentConfig
from agent.runner import LegalAssistantAgent
from agent.citation_validator import CitationValidator


def test_policy_reserves_validator_time():
    assert stage_budget('generate', 30, 25) == 17
    assert stage_budget('decompose', 30, 21) == 2
    assert stage_budget('decompose', 30, 18) == 0
    assert stage_budget('validate', 30, 7) == 7
    assert available_time('generate', 20, 3, 12) == 4


def test_policy_attempts_are_bounded():
    assert attempt_timeout('generate', 0, 20) == 12
    assert attempt_timeout('generate', 1, 7.5) == 7.5
    assert attempt_timeout('validate', 0, 12) == 8
    assert attempt_timeout('decompose', 0, 5) == 2.5
    assert can_retry(0, 3, .15)
    assert not can_retry(1, 20, .15)
    assert not can_retry(0, 1.9, 0)
    assert retry_delay(429, '60') is None
    assert retry_delay(400, None) is None
    assert retry_delay(503, '0.1') == .1


def install_transport(monkeypatch, handler):
    original = httpx.Client
    monkeypatch.setattr('agent.llm.httpx.Client', lambda **kw: original(
        transport=httpx.MockTransport(handler), **kw))
    monkeypatch.setattr('time.sleep', lambda s: None)


def ok_response(text):
    return httpx.Response(200, json={'candidates':[{'finishReason':'STOP',
                            'content':{'parts':[{'text':text}]}}]})


def test_gemini_read_timeout_retries_once_then_succeeds(monkeypatch):
    calls = []
    def handler(request):
        calls.append(request.extensions['timeout']['read'])
        if len(calls) == 1:
            raise httpx.ReadTimeout('private payload', request=request)
        return ok_response('answer')
    install_transport(monkeypatch, handler)
    assert GeminiRESTClient('fake-key', 'gemini-3.1-flash-lite').generate('system','question') == 'answer'
    assert len(calls) == 2 and calls[0] <= 12 and calls[1] <= 20


def test_gemini_persistent_read_timeout_fails_closed(monkeypatch):
    calls = []
    def handler(request):
        calls.append(1)
        raise httpx.ReadTimeout('secret test payload', request=request)
    install_transport(monkeypatch, handler)
    with pytest.raises(GeminiAPIError) as err:
        GeminiRESTClient('fake-key').generate('system','question')
    assert len(calls) == 2
    assert 'ReadTimeout' in str(err.value) and 'secret test payload' not in str(err.value)


def test_gemini_does_not_retry_400(monkeypatch):
    calls = []
    def handler(request):
        calls.append(1)
        return httpx.Response(400, json={'error':{'status':'INVALID_ARGUMENT'}})
    install_transport(monkeypatch, handler)
    with pytest.raises(GeminiAPIError):
        GeminiRESTClient('fake-key').generate('system','question')
    assert len(calls) == 1


def test_gemini_503_retries_within_budget(monkeypatch):
    calls = []
    def handler(request):
        calls.append(1)
        return httpx.Response(503, headers={'Retry-After':'0'}) if len(calls)==1 else ok_response('answer')
    install_transport(monkeypatch, handler)
    assert GeminiRESTClient('fake-key').generate('system','question') == 'answer'
    assert len(calls) == 2


def test_gemini_no_generation_when_validation_reserve_exhausted(monkeypatch):
    monkeypatch.setattr('agent.request_budget.remaining_seconds', lambda: 8.0)
    install_transport(monkeypatch, lambda req: pytest.fail('should not call provider'))
    with pytest.raises(GeminiAPIError, match='budget exhausted'):
        GeminiRESTClient('fake-key').generate('system','question')


def test_gemini_malformed_provider_response_is_safe(monkeypatch):
    install_transport(monkeypatch, lambda req: httpx.Response(200, text='not json'))
    with pytest.raises(GeminiAPIError, match='malformed response'):
        GeminiRESTClient('fake-key').generate('system','question')


def test_education_search_hints_use_real_article_metadata():
    a = topic_hints('Giáo viên ép buộc học sinh học thêm để thu tiền có bị cấm không?', ['giao_duc'])
    assert [(x.target_doc_codes, x.target_articles) for x in a] == [(['GD01'], ['Điều 22'])]
    b = topic_hints('Sinh viên khuyết tật được miễn học phí không và hồ sơ gồm gì?', ['giao_duc'])
    assert {v for i in b for v in i.target_articles} == {'Điều 15', 'Điều 18'}
    c = topic_hints('Quyền bình đẳng học tập của công dân thế nào?', ['giao_duc'])
    assert c[0].target_articles == ['Điều 13']


def test_worker_notice_hints_not_employer_or_historical():
    assert topic_hints('Người lao động muốn nghỉ việc cần báo trước bao lâu?', ['lao_dong'])
    assert not topic_hints('Công ty đơn phương chấm dứt hợp đồng với người lao động cần báo trước bao lâu?', ['lao_dong'])
    assert not topic_hints('Năm 2020 người lao động nghỉ việc phải báo trước bao lâu?', ['lao_dong'])


def make_doc(cid, art, code='GD04', number='238/2025/NĐ-CP', domain='giao_duc', content='Quy định học phí sinh viên khuyết tật.'):
    return LegalDocumentChunk(chunk_id=cid, article='Điều '+str(art), doc_code=code,
        document_number=number, document_name='Văn bản '+number, domain=domain, content=content, score=.8)


def test_exact_target_matches_document_and_article_not_cross_reference():
    issue = topic_hints('Sinh viên khuyết tật được miễn học phí không?', ['giao_duc'])[0]
    assert exact_target_match(issue, make_doc('ok', 15)) == {'dieu 15'}
    assert not exact_target_match(issue, make_doc('wrong', 150, content='Nhắc tới Điều 15'))
    assert not exact_target_match(issue, make_doc('other', 15, 'GD01', '43/2019/QH14'))


def test_priority_keeps_target_and_normal_slots():
    ds = [make_doc(str(i), i) for i in range(1,7)]
    chosen = prioritized_chunks(ds, {('a','dieu 5'):{'5'}, ('b','dieu 6'):{'6'}}, 3)
    assert [d.chunk_id for d in chosen] == ['5']


class StaticRAG(BaseRetriever):
    def __init__(self, docs): self.docs = docs
    def retrieve(self, query, top_k=5, filters=None): return self.docs[:top_k]


class TimeoutJudge(BaseLLMClient):
    def __init__(self, verdict): self.verdict = verdict; self.validation_calls = 0
    def generate(self, system_prompt, user_prompt):
        if 'CITATION_VALIDATOR' in system_prompt:
            self.validation_calls += 1
            if self.verdict is None:
                raise GeminiAPIError('ReadTimeout (stage=validate)')
            return json.dumps({'is_valid':self.verdict,'reason':'fixture','unsupported_claims':[]})
        if 'phân rã câu hỏi' in system_prompt:
            return '{"issues":[]}'
        return '- Theo Khoản 1 Điều 35 [Nguồn 1]: Người lao động làm việc theo hợp đồng không xác định thời hạn phải báo trước ít nhất 45 ngày.'


def test_validator_timeout_or_rejection_never_returns_valid():
    doc = LegalDocumentChunk(chunk_id='notice', document_name='Bộ luật Lao động',
        document_number='45/2019/QH14', doc_code='LD01', domain='lao_dong',
        article='Điều 35', clause='Khoản 1',
        content='Người lao động làm việc theo hợp đồng không xác định thời hạn phải báo trước ít nhất 45 ngày.')
    for verdict in (None, False, True):
        llm = TimeoutJudge(verdict)
        agent = LegalAssistantAgent(config=AgentConfig(llm_provider='mock',max_retries=0,
              enable_amendment_expansion=False),retriever=StaticRAG([doc]),llm=llm)
        response = agent.ask('Người lao động đơn phương chấm dứt hợp đồng không xác định thời hạn cần báo trước bao lâu?')
        assert llm.validation_calls == 1
        if verdict is True:
            assert response.citation_status == 'VALID' and response.citations
        else:
            assert response.citation_status != 'VALID' and not response.citations


def test_retrieval_reserves_matching_articles_instead_of_wrong_law():
    wrong = make_doc('wrong', 15, 'GD01', '43/2019/QH14')
    docs = [wrong, make_doc('noise1', 12), make_doc('noise2', 13), make_doc('noise3', 14),
            make_doc('right', 15), make_doc('application',18)]
    issue = topic_hints('Sinh viên khuyết tật được miễn học phí không?', ['giao_duc'])[0]
    multi = MultiDocumentRetriever(StaticRAG(docs),top_k=3,enable_amendment_expansion=False)
    chosen, _ = multi.retrieve_for_issues('Sinh viên khuyết tật được miễn học phí không?', [issue],
                                            allowed_domains=['giao_duc'])
    assert 'right' in {x.chunk_id for x in chosen}

# Follow-up to PR #70: simulate *elapsed* timeout rather than an instantaneous
# exception; otherwise a broken retry allocation can pass a mock transport test.
@pytest.mark.parametrize("stage,system,cap", [
    ('decompose', 'Hãy phân rã câu hỏi', 5.0),
    ('generate', 'system', 20.0),
    ('validate', 'CITATION_VALIDATOR', 12.0),
])
def test_elapsed_read_timeout_retry_all_stages(monkeypatch, stage, system, cap):
    clock = [100.0]
    calls = []
    def handler(request):
        read_timeout = request.extensions['timeout']['read']
        calls.append(read_timeout)
        if len(calls) == 1:
            clock[0] += read_timeout + 0.05
            raise httpx.ReadTimeout('simulated elapsed read timeout', request=request)
        clock[0] += 0.2
        return ok_response('answer')
    install_transport(monkeypatch, handler)
    monkeypatch.setattr('time.monotonic', lambda: clock[0])
    monkeypatch.setattr('time.sleep', lambda sec: clock.__setitem__(0, clock[0] + sec))
    monkeypatch.setattr('agent.request_budget.remaining_seconds', lambda: max(0., 138.0 - clock[0]))
    assert GeminiRESTClient('fake-key').generate(system, 'question') == 'answer'
    assert len(calls) == 2 and calls[0] < cap
    assert clock[0] - 100.0 <= cap
    assert calls[1] < cap


@pytest.mark.parametrize("system,cap", [
    ('Hãy phân rã câu hỏi', 5.0), ('system', 20.0), ('CITATION_VALIDATOR', 12.0),
])
def test_elapsed_persistent_timeout_has_no_third_attempt(monkeypatch, system, cap):
    clock = [100.0]
    calls = []
    def handler(request):
        timeout = request.extensions['timeout']['read']
        calls.append(timeout)
        clock[0] += timeout
        raise httpx.ReadTimeout('private text', request=request)
    install_transport(monkeypatch, handler)
    monkeypatch.setattr('time.monotonic', lambda: clock[0])
    monkeypatch.setattr('time.sleep', lambda sec: clock.__setitem__(0, clock[0] + sec))
    monkeypatch.setattr('agent.request_budget.remaining_seconds', lambda: max(0., 138.0 - clock[0]))
    with pytest.raises(GeminiAPIError, match='ReadTimeout') as err:
        GeminiRESTClient('fake-key').generate(system, 'question')
    assert len(calls) == 2 and clock[0] - 100.0 <= cap + 1e-6
    assert 'private text' not in str(err.value)


def test_tight_generation_window_cannot_retry_past_validation_reserve(monkeypatch):
    clock = [100.0]
    calls = []
    def handler(request):
        timeout = request.extensions['timeout']['read']
        calls.append(timeout)
        clock[0] += timeout
        raise httpx.ReadTimeout('timeout', request=request)
    install_transport(monkeypatch, handler)
    monkeypatch.setattr('time.monotonic', lambda: clock[0])
    monkeypatch.setattr('agent.request_budget.remaining_seconds', lambda: max(0., 117.0 - clock[0]))
    with pytest.raises(GeminiAPIError, match='ReadTimeout'):
        GeminiRESTClient('fake-key').generate('system', 'question')
    assert calls == [9.0]
    assert 117.0 - clock[0] == 8.0


def test_malformed_provider_error_details_cannot_escape(monkeypatch):
    install_transport(monkeypatch, lambda req: httpx.Response(400, json={
        'error': {'status': 'INVALID_ARGUMENT', 'details': 123}}))
    with pytest.raises(GeminiAPIError, match='HTTP 400'):
        GeminiRESTClient('fake-key').generate('system', 'question')


def test_clause_priority_keeps_both_application_clauses():
    from agent.evidence_priority import clause_priority
    issues = topic_hints('Sinh viên khuyết tật được miễn học phí không và hồ sơ gồm gì?', ['giao_duc'])
    application = next(i for i in issues if i.target_articles == ['Điều 18'])
    docs = [make_doc('wrong', 18).model_copy(update={'clause':'Khoản 1-2'}),
            make_doc('public', 18).model_copy(update={'clause':'Khoản 3'}),
            make_doc('private', 18).model_copy(update={'clause':'Khoản 4'})]
    assert clause_priority(application, docs) == {
        'dieu 18/khoan 3': {'public'}, 'dieu 18/khoan 4': {'private'}}
    assert clause_priority(application, docs[:1]) == {}


def test_clause_priority_does_not_infer_from_body_or_other_law():
    from agent.evidence_priority import clause_priority
    issue = topic_hints('Sinh viên khuyết tật được miễn học phí không?', ['giao_duc'])[0]
    wrong = make_doc('wrong', 15, content='Có nhắc đến khoản 3 Điều 15.').model_copy(update={'clause':'Khoản 7-14'})
    other = make_doc('other', 15, 'GD01', '43/2019/QH14').model_copy(update={'clause':'Khoản 3'})
    assert not clause_priority(issue, [wrong, other])


def test_retrieval_reserves_eligibility_and_both_application_clauses():
    question = 'Sinh viên khuyết tật được miễn học phí không và hồ sơ gồm gì?'
    issues = topic_hints(question, ['giao_duc'])
    docs = [make_doc('noise'+str(i), 18).model_copy(update={'clause':'Khoản 7'}) for i in range(4)]
    docs.extend([make_doc('eligibility', 15).model_copy(update={'clause':'Khoản 1-6'}),
                 make_doc('public', 18).model_copy(update={'clause':'Khoản 3'}),
                 make_doc('private', 18).model_copy(update={'clause':'Khoản 4'})])
    multi = MultiDocumentRetriever(StaticRAG(docs),top_k=5,enable_amendment_expansion=False)
    chosen, _ = multi.retrieve_for_issues(question, issues, allowed_domains=['giao_duc'])
    assert {'eligibility', 'public', 'private'} <= {d.chunk_id for d in chosen}


def test_civil_explicit_target_cannot_use_same_article_of_wrong_law():
    from agent.evidence_priority import has_explicit_target
    question = 'Theo Điều 328 Bộ luật Dân sự 91/2015/QH13, xử lý đặt cọc thế nào?'
    issue = LegalIssue(issue_id='issue_1', domain='dan_su',description=question,
                      sub_query=question,target_doc_codes=['DS01'],target_articles=['Điều 328'])
    assert has_explicit_target(issue)
    docs = [make_doc('noise'+str(i), 328, 'DS04', '21/2021/NĐ-CP','dan_su') for i in range(4)]
    docs.append(make_doc('right', 328,'DS01','91/2015/QH13','dan_su','Quy định đặt cọc.'))
    chosen, _ = MultiDocumentRetriever(StaticRAG(docs),top_k=3,enable_amendment_expansion=False).retrieve_for_issues(
        question,[issue],allowed_domains=['dan_su'])
    assert 'right' in {d.chunk_id for d in chosen}
    assert not exact_target_match(issue, docs[0])


def test_civil_deposit_hint_only_for_identified_topic():
    hints = topic_hints('Bên nhận đặt cọc từ chối giao kết hợp đồng có phải trả lại tiền không?', ['dan_su'])
    assert len(hints) == 1 and hints[0].target_articles == ['Điều 328']
    assert not topic_hints('Tôi muốn tìm hiểu quy định dân sự', ['dan_su'])


@pytest.mark.parametrize('payload', [
    {'is_valid': True},
    {'is_valid': True, 'reason': 'fixture', 'unsupported_claims': ''},
    {'is_valid': True, 'reason': 'fixture', 'unsupported_claims': [False]},
])
def test_incomplete_semantic_verdict_never_becomes_valid(payload):
    class MalformedJudge(TimeoutJudge):
        def generate(self, system_prompt, user_prompt):
            if 'CITATION_VALIDATOR' in system_prompt:
                self.validation_calls += 1
                return json.dumps(payload)
            return super().generate(system_prompt,user_prompt)
    doc = LegalDocumentChunk(chunk_id='notice', document_name='Bộ luật Lao động',
        document_number='45/2019/QH14',doc_code='LD01',domain='lao_dong',article='Điều 35',clause='Khoản 1',
        content='Người lao động làm việc theo hợp đồng không xác định thời hạn phải báo trước ít nhất 45 ngày.')
    judge = MalformedJudge(None)
    response = LegalAssistantAgent(config=AgentConfig(llm_provider='mock',max_retries=0,
          enable_amendment_expansion=False),retriever=StaticRAG([doc]),llm=judge).ask(
          'Người lao động đơn phương chấm dứt hợp đồng không xác định thời hạn cần báo trước bao lâu?')
    assert judge.validation_calls == 1
    assert response.citation_status == 'NOT_VALIDATED' and not response.citations


def test_exhausted_semantic_provider_does_not_regenerate_unverified_answer():
    class CountingJudge(TimeoutJudge):
        def __init__(self):
            super().__init__(None)
            self.generation_calls = 0
        def generate(self, system_prompt, user_prompt):
            if 'CITATION_VALIDATOR' not in system_prompt and 'phân rã câu hỏi' not in system_prompt:
                self.generation_calls += 1
            return super().generate(system_prompt,user_prompt)
    doc = LegalDocumentChunk(chunk_id='notice',document_name='Bộ luật Lao động',
        document_number='45/2019/QH14',doc_code='LD01',domain='lao_dong',article='Điều 35',clause='Khoản 1',
        content='Người lao động làm việc theo hợp đồng không xác định thời hạn phải báo trước ít nhất 45 ngày.')
    judge = CountingJudge()
    response = LegalAssistantAgent(config=AgentConfig(llm_provider='mock',max_retries=1,
          enable_amendment_expansion=False),retriever=StaticRAG([doc]),llm=judge).ask(
          'Người lao động đơn phương chấm dứt hợp đồng không xác định thời hạn cần báo trước bao lâu?')
    assert judge.generation_calls == judge.validation_calls == 1
    assert response.retry_count == 0 and response.citation_status == 'NOT_VALIDATED' and not response.citations
