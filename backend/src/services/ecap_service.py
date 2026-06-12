"""
ECAP Forma Service
AI-driven mapping of findings to ECAP categories and template filling
"""
import logging
from datetime import datetime
from flask import current_app
from ..models import Audit, Finding, Report
from requests.exceptions import ConnectionError as _ConnError, Timeout as _Timeout
from .http_client import forma_http as _http
from .circuit_breaker import OllamaCircuitBreaker
from .integration_auth import service_headers

logger = logging.getLogger(__name__)


def _forma_cb() -> OllamaCircuitBreaker:
    """Return the Forma circuit breaker instance."""
    return OllamaCircuitBreaker.from_app(
        current_app._get_current_object(),
        service_name='forma',
    )


class ECAPFormaService:
    """Service for ECAP Forma integration"""

    ECAP_CATEGORIES = {
        'operational': ['Operational Risk', 'Process Failure', 'System Failure'],
        'financial': ['Financial Loss', 'Revenue Leakage', 'Compliance Cost'],
        'compliance': ['Regulatory Breach', 'Policy Violation', 'Control Deficiency'],
        ' reputational': ['Reputational Risk', 'Customer Impact', 'Market Perception'],
        'security': ['Security Breach', 'Data Loss', 'Access Control'],
        'technology': ['System Downtime', 'Integration Failure', 'Migration Issue'],
    }

    @staticmethod
    def get_forma_url():
        """Get Forma URL from config."""
        return current_app.config.get('FORMA_URL', 'http://localhost:8006')

    @staticmethod
    def map_findings_to_ecap(audit_id: str):
        """
        Use AI to intelligently map audit findings to ECAP categories.
        
        Args:
            audit_id: Audit ID
            
        Returns:
            dict: Mapped ECAP entries with category suggestions
        """
        audit = Audit.query.get(audit_id)
        if not audit:
            return {'success': False, 'error': 'Audit not found'}
        
        findings = Finding.query.filter(
            Finding.audit_id == audit_id,
            Finding.status != 'closed'
        ).order_by(Finding.severity.desc()).all()
        
        if not findings:
            return {'success': False, 'error': 'No open findings to map'}
        
        from ..agents.orchestrator import AgentOrchestrator
        
        findings_text = ""
        for i, f in enumerate(findings, 1):
            findings_text += f"""
{i}. [{f.severity.upper()}] {f.title}
   Category: {f.category}
   Description: {f.description}
   Control Ref: {f.control_reference}
"""
        
        system_prompt = f"""You are an ECAP mapping assistant. Map each audit finding to the correct ECAP exception report category.

Available ECAP Categories:
{ECAPFormaService.ECAP_CATEGORIES}

Findings to map:
{findings_text}

For each finding, determine:
1. The primary ECAP category (from the list above)
2. The exception type subcategory
3. Whether it's a new exception, recurring, or escalating
4. Suggested severity (based on audit finding severity + business impact)

Return a JSON array:
[
  {{
    "findingId": "uuid",
    "ecapCategory": "operational|financial|compliance|reputational|security|technology",
    "exceptionType": "string",
    "exceptionNature": "new|recurring|escalating",
    "mappedSeverity": "low|medium|high|critical",
    "rationale": "brief explanation"
  }}
]

Respond ONLY with valid JSON.
"""
        try:
            orchestrator = AgentOrchestrator()
            result = orchestrator.run(
                agent_name='compliance_auditor',
                task_type='ecap_mapping',
                context={'audit_id': audit_id},
                system_prompt=system_prompt,
            )
            
            mappings = result.get('mappings', [])
            
            return {
                'success': True,
                'mappings': mappings,
                'count': len(mappings),
            }
            
        except Exception as e:
            logger.error(f'ECAP mapping failed: {e}')
            return {
                'success': False,
                'error': f'Mapping failed: {str(e)}',
            }

    @staticmethod
    def push_to_forma(
        audit_id: str,
        mappings: list = None,
        template_id: str = None
    ):
        """
        Push mapped findings to Forma for ECAP generation.
        
        Args:
            audit_id: Audit ID
            mappings: Pre-mapped ECAP entries (if None, will generate)
            template_id: Optional Forma template ID
            
        Returns:
            dict: Forma job response
        """
        audit = Audit.query.get(audit_id)
        if not audit:
            return {'success': False, 'error': 'Audit not found'}
        
        if mappings is None:
            map_result = ECAPFormaService.map_findings_to_ecap(audit_id)
            if not map_result.get('success'):
                return map_result
            mappings = map_result.get('mappings', [])
        
        forma_payload = {
            'auditId': audit_id,
            'auditCode': audit.audit_code,
            'auditType': audit.audit_type,
            'department': audit.department,
            'exceptions': mappings,
            'templateId': template_id,
            'generatedAt': datetime.utcnow().isoformat(),
            'source': 'AURA',
        }
        
        try:
            forma_url = ECAPFormaService.get_forma_url()
            response = _http.post(
                f"{forma_url}/api/ecap/generate",
                json=forma_payload,
                timeout=30,
                headers=service_headers()
            )
            
            if response.status_code in (200, 201):
                return {
                    'success': True,
                    'formaJobId': response.json().get('jobId'),
                    'message': 'ECAP report generation initiated',
                }
            else:
                return {
                    'success': False,
                    'error': f'Forma returned status {response.status_code}',
                }
                
        except (_ConnError, _Timeout):
            return {
                'success': False,
                'error': 'Could not reach Forma service',
            }
        except Exception as e:
            return {
                'success': False,
                'error': f'Failed to push to Forma: {str(e)}',
            }

    @staticmethod
    def get_ecap_status(forma_job_id: str):
        """Get the status of an ECAP Forma job."""
        try:
            forma_url = ECAPFormaService.get_forma_url()
            response = _http.get(
                f"{forma_url}/api/jobs/{forma_job_id}",
                timeout=10,
                headers=service_headers(content_type=False),
            )
            
            if response.status_code == 200:
                return {
                    'success': True,
                    'job': response.json(),
                }
            else:
                return {
                    'success': False,
                    'error': f'Forma returned status {response.status_code}',
                }
                
        except Exception as e:
            return {
                'success': False,
                'error': str(e),
            }

    @staticmethod
    def test_connection():
        """Test connection to Forma service."""
        try:
            forma_url = ECAPFormaService.get_forma_url()
            response = _http.get(f"{forma_url}/health", timeout=5)
            
            if response.status_code == 200:
                return True, "Forma connection successful"
            else:
                return False, f"Forma returned status {response.status_code}"
                
        except _ConnError:
            return False, "Could not connect to Forma service"
        except Exception as e:
            return False, f"Forma connection failed: {str(e)}"
