import asyncio

from src.ai.llm_service import LLMService


def test_powerful_model_falls_back_to_balanced_when_unavailable(monkeypatch):
    service = LLMService(ollama_url='http://ollama.test')

    async def unavailable(_model):
        return False

    monkeypatch.setattr(service, 'check_model_exists', unavailable)

    selected = asyncio.run(service.select_model('risk_assessment'))

    assert selected == service.MODELS['balanced']


def test_powerful_model_uses_configured_brain_when_available(monkeypatch):
    service = LLMService(ollama_url='http://ollama.test')

    async def available(_model):
        return True

    monkeypatch.setattr(service, 'check_model_exists', available)

    selected = asyncio.run(service.select_model('report_generation'))

    assert selected == service.MODELS['powerful']


def test_fast_and_balanced_tasks_do_not_probe_powerful_model(monkeypatch):
    service = LLMService(ollama_url='http://ollama.test')

    async def fail_if_called(_model):
        raise AssertionError('check_model_exists should not run for non-powerful tasks')

    monkeypatch.setattr(service, 'check_model_exists', fail_if_called)

    assert asyncio.run(service.select_model('chat')) == service.MODELS['fast']
    assert asyncio.run(service.select_model('document_analysis')) == service.MODELS['balanced']
