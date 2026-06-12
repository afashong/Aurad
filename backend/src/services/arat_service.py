"""
ARat (Audit Risk Assessment Tool) Integration Service
Handles data exchange between AURA and ARat, including onboarding data sync
"""
import logging
from datetime import datetime
from flask import current_app
from requests.exceptions import ConnectionError as _ConnError, Timeout as _Timeout
from ..models import User, Audit, AuditPlan, AuditorCapacity, db
from ..constants import AuditStatus
from .http_client import arat_http as _http
from .circuit_breaker import OllamaCircuitBreaker
from .integration_auth import service_headers

logger = logging.getLogger(__name__)


def _arat_cb() -> OllamaCircuitBreaker:
    """Return the ARat circuit breaker instance for the current app."""
    return OllamaCircuitBreaker.from_app(
        current_app._get_current_object(),
        service_name='arat',
    )


def _cb_fast_fail(fallback: dict) -> dict | None:
    """
    Return fallback dict if the ARat circuit is OPEN, else None.

    Usage:
        result = _cb_fast_fail({'success': False, 'error': '...', 'fallback': '...'})
        if result is not None:
            return result
    """
    cb = _arat_cb()
    if not cb.allow_request():
        logger.warning('ARat circuit breaker is OPEN — fast-failing request')
        return fallback
    return None


class ARatService:
    """Service for integrating with ARat application"""

    @staticmethod
    def get_arat_url():
        """Get ARat URL from config"""
        return current_app.config.get('ARAT_URL', 'http://localhost:8004')

    @staticmethod
    def push_onboarding_data(user_id, onboarding_data):
        """
        Push user onboarding data to ARat

        ARat uses this data for:
        - Risk profile assessment
        - Auditor capability matching
        - Audit assignment recommendations
        - Training needs analysis

        Args:
            user_id: User ID
            onboarding_data: Dictionary containing onboarding information

        Returns:
            dict: Response from ARat with status and any recommendations
        """
        user = db.session.get(User, user_id)

        if not user:
            return {
                'success': False,
                'error': 'User not found'
            }

        # Prepare data for ARat
        arat_payload = {
            'userId': user.id,
            'username': user.username,
            'email': user.email,
            'firstName': user.first_name,
            'lastName': user.last_name,
            'role': user.role,
            'department': user.department,
            'onboardingData': {
                'employeeId': onboarding_data.get('employeeId'),
                'experience': onboarding_data.get('experience'),
                'bio': onboarding_data.get('bio'),
                'certifications': onboarding_data.get('certifications', []),
                'skills': onboarding_data.get('skills', []),
                'remoteDays': onboarding_data.get('remoteDays', []),
                'availability': onboarding_data.get('availability', {}),
                'preferences': onboarding_data.get('preferences', {})
            },
            'timestamp': datetime.utcnow().isoformat(),
            'source': 'AURA'
        }

        fast_fail = _cb_fast_fail({
            'success': False,
            'error': 'ARat service is temporarily unavailable',
            'fallback': 'Data saved locally, will sync when ARat is available',
        })
        if fast_fail is not None:
            return fast_fail

        cb = _arat_cb()
        try:
            arat_url = ARatService.get_arat_url()
            response = _http.post(
                f"{arat_url}/api/onboarding/sync",
                json=arat_payload,
                timeout=10,
                headers=service_headers()
            )

            if response.status_code == 200:
                cb.record_success()
                arat_response = response.json()
                return {
                    'success': True,
                    'aratResponse': arat_response,
                    'message': 'Onboarding data synced to ARat successfully'
                }
            else:
                cb.record_failure()
                return {
                    'success': False,
                    'error': f'ARat returned status {response.status_code}',
                    'details': response.text
                }

        except (_ConnError, _Timeout):
            cb.record_failure()
            return {
                'success': False,
                'error': 'Could not reach ARat service',
                'fallback': 'Data saved locally, will sync when ARat is available',
            }
        except Exception as e:
            return {
                'success': False,
                'error': f'Failed to sync with ARat: {str(e)}'
            }

    @staticmethod
    def sync_audit_to_arat(audit_id):
        """
        Sync audit information to ARat for risk assessment

        Args:
            audit_id: Audit ID

        Returns:
            dict: ARat risk assessment response
        """
        audit = db.session.get(Audit, audit_id)

        if not audit:
            return {
                'success': False,
                'error': 'Audit not found'
            }

        # Prepare audit data for ARat risk assessment
        arat_payload = {
            'auditId': audit.id,
            'auditCode': audit.audit_code,
            'auditName': audit.name,
            'auditType': audit.audit_type,
            'department': audit.department,
            'assignedTo': audit.assigned_to,
            'status': audit.status,
            'phase': audit.phase,
            'startDate': audit.start_date.isoformat() if audit.start_date else None,
            'targetDate': audit.target_completion_date.isoformat() if audit.target_completion_date else None,
            'description': audit.description,
            'scope': audit.scope,
            'objectives': audit.objectives,
            'riskLevel': audit.risk_level,
            'findingsCount': audit.findings_count,
            'timestamp': datetime.utcnow().isoformat(),
            'source': 'AURA'
        }

        fast_fail = _cb_fast_fail({
            'success': False,
            'error': 'ARat service is temporarily unavailable',
        })
        if fast_fail is not None:
            return fast_fail

        cb = _arat_cb()
        try:
            arat_url = ARatService.get_arat_url()
            response = _http.post(
                f"{arat_url}/api/audits/sync",
                json=arat_payload,
                timeout=15,
                headers=service_headers()
            )

            if response.status_code == 200:
                cb.record_success()
                arat_response = response.json()

                # ARat may return risk assessment and recommendations
                if 'riskAssessment' in arat_response:
                    audit.risk_level = arat_response['riskAssessment'].get('riskLevel', audit.risk_level)
                    audit.audit_metadata = audit.audit_metadata or {}
                    audit.audit_metadata['aratAssessment'] = arat_response['riskAssessment']
                    db.session.commit()

                return {
                    'success': True,
                    'riskAssessment': arat_response.get('riskAssessment'),
                    'recommendations': arat_response.get('recommendations', []),
                    'message': 'Audit synced to ARat successfully'
                }
            else:
                cb.record_failure()
                return {
                    'success': False,
                    'error': f'ARat returned status {response.status_code}'
                }

        except (_ConnError, _Timeout):
            cb.record_failure()
            return {
                'success': False,
                'error': 'Could not reach ARat service',
            }
        except Exception as e:
            return {
                'success': False,
                'error': f'Failed to sync audit with ARat: {str(e)}'
            }

    @staticmethod
    def get_risk_assessment(audit_id):
        """
        Get risk assessment from ARat for an audit

        Args:
            audit_id: Audit ID

        Returns:
            dict: Risk assessment data
        """
        try:
            arat_url = ARatService.get_arat_url()
            response = _http.get(
                f"{arat_url}/api/risk-assessment/{audit_id}",
                timeout=10
            )

            if response.status_code == 200:
                return {
                    'success': True,
                    'assessment': response.json()
                }
            else:
                return {
                    'success': False,
                    'error': f'ARat returned status {response.status_code}'
                }

        except Exception as e:
            return {
                'success': False,
                'error': f'Failed to get risk assessment: {str(e)}'
            }

    @staticmethod
    def get_auditor_recommendations(audit_type, department):
        """
        Get auditor recommendations from ARat based on skills and availability

        Args:
            audit_type: Type of audit
            department: Department

        Returns:
            dict: Recommended auditors with match scores
        """
        try:
            arat_url = ARatService.get_arat_url()
            response = _http.post(
                f"{arat_url}/api/recommendations/auditors",
                json={
                    'auditType': audit_type,
                    'department': department,
                    'timestamp': datetime.utcnow().isoformat()
                },
                timeout=10
            )

            if response.status_code == 200:
                return {
                    'success': True,
                    'recommendations': response.json()
                }
            else:
                return {
                    'success': False,
                    'error': f'ARat returned status {response.status_code}'
                }

        except Exception as e:
            return {
                'success': False,
                'error': f'Failed to get recommendations: {str(e)}'
            }

    @staticmethod
    def notify_audit_completion(audit_id):
        """
        Notify ARat when an audit is completed

        ARat uses this to:
        - Update auditor performance metrics
        - Refine risk assessment models
        - Update capability assessments

        Args:
            audit_id: Completed audit ID

        Returns:
            dict: Response from ARat
        """
        audit = db.session.get(Audit, audit_id)

        if not audit or audit.status != AuditStatus.COMPLETED:
            return {
                'success': False,
                'error': 'Audit not found or not completed'
            }

        completion_data = {
            'auditId': audit.id,
            'auditCode': audit.audit_code,
            'auditType': audit.audit_type,
            'assignedTo': audit.assigned_to,
            'completedDate': audit.actual_completion_date.isoformat() if audit.actual_completion_date else datetime.utcnow().isoformat(),
            'duration': (audit.actual_completion_date - audit.start_date).days if (audit.actual_completion_date and audit.start_date) else None,
            'findingsCount': audit.findings_count,
            'riskLevel': audit.risk_level,
            'timestamp': datetime.utcnow().isoformat()
        }

        try:
            arat_url = ARatService.get_arat_url()
            response = _http.post(
                f"{arat_url}/api/audits/completed",
                json=completion_data,
                timeout=10
            )

            if response.status_code == 200:
                return {
                    'success': True,
                    'message': 'Audit completion synced to ARat'
                }
            else:
                return {
                    'success': False,
                    'error': f'ARat returned status {response.status_code}'
                }

        except Exception as e:
            return {
                'success': False,
                'error': f'Failed to notify ARat: {str(e)}'
            }

    @staticmethod
    def fetch_audit_plan(year: int) -> dict:
        """
        Fetch the annual audit plan from ARat for the given year.

        Tries ARat first. On success, upserts the result into the local
        AuditPlan cache. Falls back to the cached record on failure.

        Returns:
            dict: { success, plan: AuditPlan.to_dict(), cached: bool }
        """
        cached = AuditPlan.query.filter_by(year=year).first()

        # Fast-fail when ARat circuit is OPEN — serve from cache immediately
        # instead of waiting for the TCP timeout on every dashboard load.
        cb = _arat_cb()
        if not cb.allow_request():
            if cached:
                return {
                    'success': True,
                    'plan': cached.to_dict(),
                    'cached': True,
                    'warning': 'ARat circuit breaker is OPEN — serving cached data',
                }
            return {'success': False, 'error': 'ARat service is temporarily unavailable'}

        try:
            arat_url = ARatService.get_arat_url()
            response = _http.get(
                f"{arat_url}/api/audit-plan/{year}",
                timeout=10,
            )

            if response.status_code != 200:
                raise ValueError(f"ARat returned status {response.status_code}")

            data = response.json()
            raw_audits = data.get('audits', [])

            # Validate and sanitize each entry in the ARat blob before caching.
            # Invalid entries are dropped so a compromised ARat server cannot
            # inject arbitrary data into the UI.
            from ..schemas import validate_arat_audits
            from ..models.audit_access_log import AuditAccessLog
            audits, schema_errors = validate_arat_audits(raw_audits)
            if schema_errors:
                logger.warning(
                    'ARat plan for year %d: %d/%d entries failed validation and were dropped: %s',
                    year, len(schema_errors), len(raw_audits), schema_errors,
                )
                # Write one AuditAccessLog entry per rejected ARat record so
                # super_admin can review and reconcile without trawling app logs.
                for entry_index, error_detail in schema_errors:
                    raw_entry = raw_audits[entry_index] if entry_index < len(raw_audits) else {}
                    AuditAccessLog.log_access(
                        user_id=None,  # system-generated event, no user context
                        resource_type='arat_plan',
                        action='validation_failed',
                        success=False,
                        details={
                            'year': year,
                            'entry_index': entry_index,
                            'audit_code': raw_entry.get('auditCode', '<missing>'),
                            'errors': error_detail,
                        },
                        error_message=f'ARat plan entry {entry_index} failed schema validation',
                    )

            total_hours = sum(a.get('estimatedHours', 0) for a in audits)

            if cached:
                cached.audits = audits
                cached.total_audits = len(audits)
                cached.total_estimated_hours = int(total_hours)
                cached.fetched_at = datetime.utcnow()
                cached.raw_payload = data
            else:
                cached = AuditPlan(
                    year=year,
                    audits=audits,
                    total_audits=len(audits),
                    total_estimated_hours=int(total_hours),
                    fetched_at=datetime.utcnow(),
                    raw_payload=data,
                )
                db.session.add(cached)

            db.session.commit()
            cb.record_success()
            return {'success': True, 'plan': cached.to_dict(), 'cached': False}

        except (_ConnError, _Timeout) as exc:
            cb.record_failure()
            db.session.rollback()
            if cached:
                return {
                    'success': True,
                    'plan': cached.to_dict(),
                    'cached': True,
                    'warning': f'ARat unreachable — serving cached data: {exc}',
                }
            return {'success': False, 'error': f'Failed to fetch audit plan: {exc}'}
        except Exception as exc:
            db.session.rollback()
            if cached:
                return {
                    'success': True,
                    'plan': cached.to_dict(),
                    'cached': True,
                    'warning': f'ARat unreachable — serving cached data: {exc}',
                }
            return {'success': False, 'error': f'Failed to fetch audit plan: {exc}'}

    @staticmethod
    def fetch_capacity(year: int) -> dict:
        """
        Fetch auditor capacity data from ARat for the given year.

        ARat returns a list of monthly capacity records per auditor.
        These are upserted into the local AuditorCapacity table.

        Returns:
            dict: { success, capacity: list[AuditorCapacity.to_dict()], cached: bool }
        """
        try:
            arat_url = ARatService.get_arat_url()
            response = _http.get(
                f"{arat_url}/api/capacity/{year}",
                timeout=10,
            )

            if response.status_code != 200:
                raise ValueError(f"ARat returned status {response.status_code}")

            records = response.json().get('capacity', [])
            synced_at = datetime.utcnow()

            for rec in records:
                user_id = rec.get('userId')
                month = int(rec.get('month', 0))
                if not user_id or not (1 <= month <= 12):
                    continue

                existing = AuditorCapacity.query.filter_by(
                    user_id=user_id, year=year, month=month
                ).first()

                if existing:
                    existing.available_hours = rec.get('availableHours', 0)
                    existing.allocated_hours = rec.get('allocatedHours', 0)
                    existing.synced_at = synced_at
                else:
                    db.session.add(AuditorCapacity(
                        user_id=user_id,
                        year=year,
                        month=month,
                        available_hours=rec.get('availableHours', 0),
                        allocated_hours=rec.get('allocatedHours', 0),
                        synced_at=synced_at,
                    ))

            db.session.commit()
            cached = False

        except Exception:
            db.session.rollback()
            cached = True

        # Return from DB (freshly written or previously cached)
        rows = AuditorCapacity.query.filter_by(year=year).all()
        return {
            'success': True,
            'capacity': [r.to_dict() for r in rows],
            'cached': cached,
        }

    @staticmethod
    def test_connection():
        """
        Test connection to ARat service

        Returns:
            tuple: (success: bool, message: str)
        """
        try:
            arat_url = ARatService.get_arat_url()
            response = _http.get(
                f"{arat_url}/health",
                timeout=5
            )

            if response.status_code == 200:
                return True, "ARat connection successful"
            else:
                return False, f"ARat returned status {response.status_code}"

        except _ConnError:
            return False, "Could not connect to ARat service"
        except Exception as e:
            return False, f"ARat connection failed: {str(e)}"
