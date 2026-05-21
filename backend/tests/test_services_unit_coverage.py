from types import SimpleNamespace
from unittest.mock import patch

from src.services.confidence_score_service import ConfidenceScoreService
from src.services.population_testing_service import (
    FieldworkAssistService,
    PopulationTestingService,
)


def test_confidence_score_service_scores_and_recommendations():
    meta = {
        'mimeType': 'application/pdf',
        'filename': 'evidence.docx',
        'fileSize': 50,
        'classification': {
            'documentType': 'evidence',
            'controlReference': 'ISO A.9',
            'entityName': 'IT',
        },
    }
    text = 'Access control evidence for ISO A.9. ' * 20

    integrity = ConfidenceScoreService.calculate_integrity_score(meta, text)
    relevance = ConfidenceScoreService.calculate_relevance_score(
        meta,
        audit_type='IT Audit',
        audit_scope='access control evidence',
        checklist_items=['ISO A.9'],
        parsed_text=text,
    )
    historical = ConfidenceScoreService.calculate_historical_accuracy_score(
        meta,
        audit_id='audit-1',
        similar_documents=[{'status': 'approved'}, {'source': 'approved'}],
    )
    result = ConfidenceScoreService.score_document(
        document_meta=meta,
        parsed_text=text,
        audit_type='IT Audit',
        audit_scope='access control evidence',
        checklist_items=['ISO A.9'],
        audit_id='audit-1',
        similar_documents=[{'status': 'approved'}],
    )

    assert 0 <= integrity <= 1
    assert 0 <= relevance <= 1
    assert 0 <= historical <= 1
    assert 'compositeScore' in result
    assert 'recommendation' in result


def test_population_testing_handles_missing_and_successful_audit(monkeypatch):
    class FakeQuery:
        def __init__(self, audit):
            self.audit = audit

        def get(self, _audit_id):
            return self.audit

    monkeypatch.setattr('src.models.Audit', type('FakeAudit', (), {'query': FakeQuery(None)}))
    missing = PopulationTestingService.test_population('missing')
    assert missing == {'success': False, 'error': 'Audit not found'}

    audit = SimpleNamespace(
        name='Audit',
        audit_type='internal',
        scope='payments',
        department='IT',
        risk_level='high',
        audit_metadata={},
    )
    monkeypatch.setattr('src.models.Audit', type('FakeAudit', (), {'query': FakeQuery(audit)}))

    fake_result = {
        'populationSize': 10,
        'testedSize': 10,
        'passCount': 9,
        'failCount': 1,
        'exceptions': [{'id': 'E1'}],
        'anomalies': [],
    }
    with patch('src.agents.orchestrator.AgentOrchestrator') as orchestrator:
        orchestrator.return_value.run.return_value = fake_result
        result = PopulationTestingService.test_population('audit-1', 'all')

    assert result['success'] is True
    assert result['populationSize'] == 10
    assert result['failCount'] == 1


def test_population_sample_and_fieldwork_assist_missing_audit(monkeypatch):
    class FakeAuditQuery:
        def get(self, _audit_id):
            return None

    monkeypatch.setattr('src.models.Audit', type('FakeAudit', (), {'query': FakeAuditQuery()}))

    sample = PopulationTestingService.get_transaction_sample('audit-1', 25)
    assist = FieldworkAssistService.assist('audit-1', 'What next?')

    assert sample['success'] is True
    assert assist == {'success': False, 'error': 'Audit not found'}
