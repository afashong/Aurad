from datetime import datetime, timedelta
from types import SimpleNamespace

from src.tasks.audit_log_prune_tasks import prune_audit_logs
from src.tasks.reconciliation_tasks import reconcile_findings_count
from src.tasks.token_cleanup_tasks import prune_revoked_tokens


def test_prune_audit_logs_commits_and_returns_cutoff(app, monkeypatch):
    executed = {}

    class FakeSession:
        def execute(self, sql, params):
            executed['sql'] = str(sql)
            executed['params'] = params
            return SimpleNamespace(rowcount=3)

        def commit(self):
            executed['committed'] = True

        def rollback(self):
            executed['rolled_back'] = True

        def remove(self):
            executed['removed'] = True

    monkeypatch.setattr('src.tasks.audit_log_prune_tasks.db.session', FakeSession())
    app.config['AUDIT_LOG_RETENTION_DAYS'] = 30

    with app.app_context():
        result = prune_audit_logs()

    assert result['deleted'] == 3
    assert 'DELETE FROM audit_access_logs' in executed['sql']
    assert executed['committed'] is True


def test_prune_revoked_tokens_deletes_expired_rows(monkeypatch):
    calls = {}

    class FakeQuery:
        def filter(self, *_args):
            return self

        def delete(self, synchronize_session=False):
            calls['synchronize_session'] = synchronize_session
            return 4

    class FakeSession:
        def query(self, model):
            calls['model'] = model
            return FakeQuery()

        def commit(self):
            calls['committed'] = True

    monkeypatch.setattr('src.models.db.session', FakeSession())

    assert prune_revoked_tokens() == {'deleted': 4}
    assert calls['synchronize_session'] is False
    assert calls['committed'] is True


def test_reconcile_findings_count_corrects_drift(db, admin_user):
    from src.models import Audit, Finding

    audit_ok = Audit(
        name='Count OK',
        audit_code='COUNT-OK',
        audit_type='internal',
        created_by=admin_user.id,
        findings_count=1,
    )
    audit_drift = Audit(
        name='Count Drift',
        audit_code='COUNT-DRIFT',
        audit_type='internal',
        created_by=admin_user.id,
        findings_count=0,
    )
    db.session.add_all([audit_ok, audit_drift])
    db.session.commit()
    db.session.add_all([
        Finding(audit_id=audit_ok.id, title='OK', created_by=admin_user.id),
        Finding(audit_id=audit_drift.id, title='Drift 1', created_by=admin_user.id),
        Finding(audit_id=audit_drift.id, title='Drift 2', created_by=admin_user.id),
    ])
    db.session.commit()

    result = reconcile_findings_count()

    db.session.refresh(audit_drift)
    assert result['drifted'] >= 1
    assert audit_drift.findings_count == 2
