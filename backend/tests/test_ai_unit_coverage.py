import json
import asyncio

import pytest

from src.ai.llm_service import LLMService
from src.ai.prompts.audit import AuditPrompts
from src.ai.prompts.system import get_audit_context_prompt, get_system_prompt
from src.ai.retriever import ChromaRetriever


class FakeResponse:
    def __init__(self, payload=None, lines=None):
        self.payload = payload or {}
        self.lines = lines or []

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload

    async def aiter_lines(self):
        for line in self.lines:
            yield line


class FakeClient:
    def __init__(self):
        self.posts = []
        self.gets = []

    async def post(self, url, json):
        self.posts.append((url, json))
        if url.endswith('/api/chat'):
            return FakeResponse({'message': {'content': 'chat ok'}})
        if url.endswith('/api/pull'):
            return FakeResponse({})
        return FakeResponse({'response': 'generate ok'})

    async def get(self, url):
        self.gets.append(url)
        return FakeResponse({'models': [{'name': 'qwen2.5:32b-instruct'}]})

    async def aclose(self):
        return None


@pytest.mark.parametrize('factory,args,expected', [
    (AuditPrompts.generate_finding_prompt, ('missing approval', 'Payments', 'High'), 'ECAP'),
    (AuditPrompts.generate_risk_assessment_prompt, ('IT', ['MFA enabled'], ['Old gap']), 'Residual Risk'),
    (AuditPrompts.generate_compliance_check_prompt, ('ISO 27001', ['A.5 policy'], 'draft'), 'Compliance Status'),
    (AuditPrompts.generate_report_summary_prompt, ('Audit', [{'severity': 'High', 'title': 'Gap'}], 'Scope'), 'executive summary'),
    (AuditPrompts.generate_control_testing_prompt, ('Control', 'Objective', 25), 'SAMPLE SIZE: 25'),
    (AuditPrompts.generate_remediation_plan_prompt, ('Finding', 'Root cause', '2026-06-01'), 'REMEDIATION DEADLINE'),
])
def test_audit_prompt_builders_include_expected_sections(factory, args, expected):
    assert expected in factory(*args)


def test_system_prompt_includes_context_and_task_prompt():
    audit = {'code': 'AUD-1', 'name': 'ITGC', 'type': 'IT Audit'}

    contextual = get_audit_context_prompt(audit, user_role='Audit Head', department='IT')
    task_prompt = get_system_prompt('risk_assessment', audit, user_role='Audit Head')

    assert 'AUD-1' in contextual
    assert 'FOCUS AREAS FOR IT AUDIT' in contextual
    assert 'expert risk assessor' in task_prompt
    assert 'Audit Head' in task_prompt


def test_llm_service_generate_chat_models_and_streams(monkeypatch):
    service = LLMService(ollama_url='http://ollama.test', model='default-model')
    fake = FakeClient()
    service.client = fake

    async def exercise():
        generated = await service.generate(
            'prompt',
            system_prompt='system',
            max_tokens=10,
            task_type='document_analysis',
        )
        chatted = await service.chat(
            [{'role': 'user', 'content': 'hello'}],
            max_tokens=5,
            model='chat-model',
        )
        models = await service.list_models()
        exists = await service.check_model_exists('qwen2.5:32b-instruct')
        pulled = await service.pull_model('new-model')
        stream = await service._handle_stream(FakeResponse(lines=[
            json.dumps({'response': 'a'}),
            json.dumps({'message': {'content': 'b'}}),
        ]))
        return generated, chatted, models, exists, pulled, stream

    generated, chatted, models, exists, pulled, stream = asyncio.run(exercise())

    assert generated == 'generate ok'
    assert chatted == 'chat ok'
    assert models == [{'name': 'qwen2.5:32b-instruct'}]
    assert exists is True
    assert pulled is True
    assert stream == 'ab'
    assert fake.posts[0][1]['system'] == 'system'
    assert fake.posts[0][1]['options']['num_predict'] == 10


def test_llm_service_powerful_model_falls_back_when_unavailable(monkeypatch):
    service = LLMService(ollama_url='http://ollama.test', model='default-model')
    monkeypatch.setattr(LLMService, 'MODELS', {
        'fast': 'fast-model',
        'balanced': 'balanced-model',
        'powerful': 'powerful-model',
    })

    async def missing_model(_model_name):
        return False

    service.check_model_exists = missing_model

    selected = asyncio.run(service.select_model('risk_assessment'))

    assert selected == 'balanced-model'
    assert service._powerful_model_available is False


def test_retriever_list_collections_handles_names_and_objects(monkeypatch):
    class Named:
        name = 'object_collection'

    class FakeChromaClient:
        def list_collections(self):
            return ['string_collection', Named()]

    monkeypatch.setattr(ChromaRetriever, '__init__', lambda self: setattr(self, 'client', FakeChromaClient()))
    retriever = ChromaRetriever()

    assert retriever.list_collections() == ['string_collection', 'object_collection']
