"""
PreRat (Pre-Engagement Risk Assessment Tool) Integration Service
Handles data exchange between AURA and PreRat for risk assessments, checklists, and historical exceptions
"""
import logging
from datetime import datetime
from flask import current_app
from requests.exceptions import ConnectionError as _ConnError, Timeout as _Timeout
from ..models import Audit, Finding, db
from .http_client import prerat_http as _http
from .circuit_breaker import OllamaCircuitBreaker
from .integration_auth import service_headers

logger = logging.getLogger(__name__)


def _prerat_cb() -> OllamaCircuitBreaker:
    """Return the PreRat circuit breaker instance for the current app."""
    return OllamaCircuitBreaker.from_app(
        current_app._get_current_object(),
        service_name='prerat',
    )


def _cb_fast_fail(fallback: dict) -> dict | None:
    """Return fallback dict if the PreRat circuit is OPEN, else None."""
    cb = _prerat_cb()
    if not cb.allow_request():
        logger.warning('PreRat circuit breaker is OPEN — fast-failing request')
        return fallback
    return None


class PreRatService:
    """Service for integrating with PreRat application"""

    @staticmethod
    def get_prerat_url():
        """Get PreRat URL from config"""
        return current_app.config.get('PRERAT_URL', 'http://localhost:8002')

    @staticmethod
    def pull_historical_exceptions(audit_type: str, department: str = None):
        """
        Pull historical exceptions from previous audits from PreRat.
        
        Used during pre-scoping to identify recurring risks.
        
        Args:
            audit_type: Type of audit (e.g., 'iso_27001', 'pci_dss')
            department: Optional department filter
            
        Returns:
            dict: Historical exceptions and recurring risks
        """
        fast_fail = _cb_fast_fail({
            'success': False,
            'error': 'PreRat service is temporarily unavailable',
            'exceptions': [],
        })
        if fast_fail is not None:
            return fast_fail

        cb = _prerat_cb()
        try:
            prerat_url = PreRatService.get_prerat_url()
            
            params = {'auditType': audit_type}
            if department:
                params['department'] = department
                
            response = _http.get(
                f"{prerat_url}/api/exceptions/history",
                params=params,
                timeout=15,
                headers=service_headers(content_type=False),
            )

            if response.status_code == 200:
                cb.record_success()
                data = response.json()
                return {
                    'success': True,
                    'exceptions': data.get('exceptions', []),
                    'recurringRisks': data.get('recurringRisks', []),
                }
            else:
                cb.record_failure()
                return {
                    'success': False,
                    'error': f'PreRat returned status {response.status_code}',
                    'exceptions': [],
                }

        except (_ConnError, _Timeout):
            cb.record_failure()
            return {
                'success': False,
                'error': 'Could not reach PreRat service',
                'exceptions': [],
            }
        except Exception as e:
            return {
                'success': False,
                'error': f'Failed to pull exceptions: {str(e)}',
                'exceptions': [],
            }

    @staticmethod
    def pull_historical_findings(audit_type: str, department: str = None):
        """
        Pull findings from previous audits to identify patterns.
        
        This is AURA-specific (local query) that complements PreRat data.
        
        Args:
            audit_type: Type of audit
            department: Optional department filter
            
        Returns:
            dict: Historical findings grouped by category
        """
        query = Finding.query.join(Audit).filter(
            Audit.audit_type == audit_type
        )
        
        if department:
            query = query.filter(Audit.department == department)
        
        findings = query.order_by(Finding.created_at.desc()).limit(100).all()
        
        categorized = {}
        for f in findings:
            cat = f.category or 'uncategorized'
            if cat not in categorized:
                categorized[cat] = []
            categorized[cat].append({
                'id': f.id,
                'title': f.title,
                'description': f.description,
                'severity': f.severity,
                'status': f.status,
            })
        
        return {
            'success': True,
            'findingsByCategory': categorized,
            'count': len(findings),
        }

    @staticmethod
    def push_checklist(audit_id: str, checklist_data: dict):
        """
        Push finalized checklist to PreRat after auditor approval.
        
        Args:
            audit_id: Audit ID
            checklist_data: Full checklist structure
            
        Returns:
            dict: Response from PreRat
        """
        audit = db.session.get(Audit, audit_id)
        if not audit:
            return {'success': False, 'error': 'Audit not found'}

        payload = {
            'auditId': audit.id,
            'auditCode': audit.audit_code,
            'auditType': audit.audit_type,
            'department': audit.department,
            'checklist': checklist_data,
            'finalizedAt': datetime.utcnow().isoformat(),
            'finalizedBy': audit.assigned_to,
            'source': 'AURA',
        }

        fast_fail = _cb_fast_fail({
            'success': False,
            'error': 'PreRat service is temporarily unavailable',
        })
        if fast_fail is not None:
            return fast_fail

        cb = _prerat_cb()
        try:
            prerat_url = PreRatService.get_prerat_url()
            response = _http.post(
                f"{prerat_url}/api/checklists/push",
                json=payload,
                timeout=15,
                headers=service_headers()
            )

            if response.status_code in (200, 201):
                cb.record_success()
                return {
                    'success': True,
                    'message': 'Checklist pushed to PreRat successfully',
                    'preratChecklistId': response.json().get('checklistId'),
                }
            else:
                cb.record_failure()
                return {
                    'success': False,
                    'error': f'PreRat returned status {response.status_code}',
                }

        except (_ConnError, _Timeout):
            cb.record_failure()
            return {
                'success': False,
                'error': 'Could not reach PreRat service',
            }
        except Exception as e:
            return {
                'success': False,
                'error': f'Failed to push checklist: {str(e)}',
            }

    @staticmethod
    def generate_dynamic_checklist(audit_type: str, audit_id: str = None) -> dict:
        """
        Generate dynamic checklist based on:
        - Current Ecobank Group policies
        - Global regulatory standards (ISO 27001, PCI DSS, SWIFT CSP, etc.)
        - PreRat inputs
        - Historical data
        
        Uses local AI to generate checklist items.
        
        Args:
            audit_type: Type of audit
            audit_id: Optional audit ID for context
            
        Returns:
            dict: Generated checklist
        """
        from ..agents.orchestrator import AgentOrchestrator

        audit = db.session.get(Audit, audit_id) if audit_id else None
        
        system_prompt = f"""You are a compliance checklist generator. 
Generate a comprehensive checklist for a {audit_type} audit.
The checklist should cover control areas from ISO 27001, PCI DSS, SWIFT CSP, and Ecobank policies.

Return a JSON object with this structure:
{{
    "sections": [
        {{
            "title": "string",
            "controls": [
                {{
                    "id": "string",
                    "description": "string",
                    "reference": "string (standard reference)",
                    "type": "preventive|detective|corrective"
                }}
            ]
        }}
    ]
}}"""

        try:
            orchestrator = AgentOrchestrator()
            result = orchestrator.run(
                agent_name='compliance_auditor',
                task_type='checklist_generation',
                context={
                    'audit_type': audit_type,
                    'department': audit.department if audit else None,
                },
                system_prompt=system_prompt,
            )
            
            return {
                'success': True,
                'checklist': result.get('checklist', {}),
                'generatedBy': 'AURA AI',
            }
            
        except Exception as e:
            logger.error(f'Failed to generate checklist: {e}')
            return {
                'success': False,
                'error': f'Checklist generation failed: {str(e)}',
            }

    @staticmethod
    def sync_risk_scores(audit_id: str, prerat_assessment_id: str):
        """
        Sync risk scores (Likelihood × Impact) from PreRat to AURA.
        
        Args:
            audit_id: Audit ID
            prerat_assessment_id: PreRat assessment ID
            
        Returns:
            dict: Synced risk scores
        """
        from ..models.prerat_sync import PreRatSync

        sync = PreRatSync.query.filter_by(
            audit_id=audit_id,
            assessment_id=prerat_assessment_id,
        ).first()
        
        if not sync:
            return {'success': False, 'error': 'PreRat sync not found'}
        
        audit = db.session.get(Audit, audit_id)
        if not audit:
            return {'success': False, 'error': 'Audit not found'}

        if sync.risk_score:
            audit.risk_level = 'critical' if sync.risk_score >= 4.0 else \
                          'high' if sync.risk_score >= 3.0 else \
                          'medium' if sync.risk_score >= 2.0 else 'low'
        
        if sync.top_risks:
            audit.audit_metadata = audit.audit_metadata or {}
            audit.audit_metadata['preratTopRisks'] = sync.top_risks
        
        if sync.recommendations:
            audit.audit_metadata = audit.audit_metadata or {}
            audit.audit_metadata['preratRecommendations'] = sync.recommendations
        
        audit.updated_at = datetime.utcnow()
        db.session.commit()
        
        return {
            'success': True,
            'riskScore': sync.risk_score,
            'topRisks': sync.top_risks,
            'recommendations': sync.recommendations,
        }

    @staticmethod
    def test_connection():
        """Test connection to PreRat service."""
        try:
            prerat_url = PreRatService.get_prerat_url()
            response = _http.get(f"{prerat_url}/health", timeout=5)

            if response.status_code == 200:
                return True, "PreRat connection successful"
            else:
                return False, f"PreRat returned status {response.status_code}"

        except _ConnError:
            return False, "Could not connect to PreRat service"
        except Exception as e:
            return False, f"PreRat connection failed: {str(e)}"
