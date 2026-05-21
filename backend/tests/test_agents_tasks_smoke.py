import importlib

import pytest

from src.agents.anomaly_detector import AnomalyDetectorAgent
from src.agents.compliance_auditor import ComplianceAuditorAgent
from src.agents.document_processor import DocumentProcessorAgent
from src.agents.evidence_analyzer import EvidenceAnalyzerAgent
from src.agents.orchestrator import AgentOrchestrator
from src.agents.report_generator import ReportGeneratorAgent
from src.agents.risk_assessor import RiskAssessorAgent


@pytest.mark.parametrize('agent_cls', [
    DocumentProcessorAgent,
    EvidenceAnalyzerAgent,
    RiskAssessorAgent,
    ReportGeneratorAgent,
    ComplianceAuditorAgent,
    AnomalyDetectorAgent,
])
def test_core_agents_construct_with_prompt_and_tasks(agent_cls, monkeypatch):
    monkeypatch.setenv('AGENT_MODEL_FAST', 'test-fast')
    monkeypatch.setenv('AGENT_MODEL_ANALYST', 'test-analyst')
    monkeypatch.setenv('AGENT_MODEL_BRAIN', 'test-brain')

    agent = agent_cls(ollama_url='http://ollama.test')

    assert agent.name
    assert agent.system_prompt
    assert agent.supported_task_types
    assert all(agent.validate_task({'task_type': task}) for task in agent.supported_task_types)


def test_orchestrator_registers_all_core_agents(monkeypatch):
    monkeypatch.setenv('AGENT_MODEL_FAST', 'test-fast')
    monkeypatch.setenv('AGENT_MODEL_ANALYST', 'test-analyst')
    monkeypatch.setenv('AGENT_MODEL_BRAIN', 'test-brain')

    orchestrator = AgentOrchestrator(ollama_url='http://ollama.test')

    assert {
        'document_processor',
        'evidence_analyzer',
        'risk_assessor',
        'report_generator',
        'compliance_auditor',
        'anomaly_detector',
    }.issubset(orchestrator.agents)
    assert orchestrator.get_available_workflows()['templates']


def test_task_package_exports_registered_celery_tasks():
    task_module = importlib.import_module('src.tasks')

    assert task_module.__all__
    for exported_name in task_module.__all__:
        task = getattr(task_module, exported_name)
        assert callable(task)
        assert hasattr(task, 'name')
