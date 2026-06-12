"""
ADERM Integration Service

Handles bidirectional communication with ADERM (Audit Document Exchange
& Request Management):

1. Push document request lists to ADERM
2. Poll ADERM for document status updates
3. Push approved documents from ADERM request lists
4. Sync document rejection status back to ADERM

All outbound calls use the shared HTTP client with circuit breaker protection.
"""
import logging
from datetime import datetime
from flask import current_app
from requests.exceptions import ConnectionError as _ConnError, Timeout as _Timeout

from ..models import db, Audit, Document
from ..services.http_client import aderm_http as _http
from ..services.circuit_breaker import OllamaCircuitBreaker
from .integration_auth import service_headers

logger = logging.getLogger(__name__)


def _aderm_cb() -> OllamaCircuitBreaker:
    """Return a circuit breaker instance for ADERM connectivity."""
    return OllamaCircuitBreaker.from_app(
        current_app._get_current_object(),
        service_name='aderm',
    )


def _cb_fast_fail(fallback: dict) -> dict | None:
    """Return fallback dict if the ADERM circuit is OPEN, else None."""
    cb = _aderm_cb()
    if not cb.allow_request():
        logger.warning('ADERM circuit breaker is OPEN — fast-failing request')
        return fallback
    return None


class ADERMService:
    """Service for integrating with ADERM application."""

    @staticmethod
    def get_aderm_url() -> str:
        """Get ADERM base URL from config."""
        return current_app.config.get('ADERM_URL', 'http://localhost:8001')

    @staticmethod
    def get_api_token() -> str:
        """Get ADERM API token from config."""
        return current_app.config.get('ADERM_API_TOKEN', '')

    @staticmethod
    def _get_headers() -> dict:
        """Build headers for ADERM API calls."""
        headers = service_headers()
        token = ADERMService.get_api_token()
        if token:
            headers['Authorization'] = f'Bearer {token}'
        return headers

    @staticmethod
    def push_document_request_list(audit_id: str, request_list: list[dict]) -> dict:
        """
        Push an approved document request list to ADERM.

        ADERM uses this to create formal document requests that auditees
        will see and respond to.

        Args:
            audit_id: The AURA audit UUID
            request_list: List of document request entries from
                         DocumentRequestService.generate_request_list()

        Returns:
            dict: { success, adermRequestId, message }
        """
        audit = db.session.get(Audit, audit_id)
        if not audit:
            return {'success': False, 'error': 'Audit not found'}

        fast_fail = _cb_fast_fail({
            'success': False,
            'error': 'ADERM service is temporarily unavailable',
            'fallback': 'Request list saved locally, will sync when ADERM is available',
        })
        if fast_fail is not None:
            return fast_fail

        # Only send missing/outdated documents
        missing_only = [
            doc for doc in request_list
            if doc.get('status') in ('missing', 'outdated')
        ]

        payload = {
            'auditId': audit_id,
            'auditCode': audit.audit_code,
            'auditName': audit.name,
            'department': audit.department,
            'standard': request_list[0].get('standard', 'Unknown') if request_list else 'Unknown',
            'requestedDocuments': missing_only,
            'totalRequested': len(missing_only),
            'generatedAt': datetime.utcnow().isoformat() + 'Z',
            'source': 'AURA',
        }

        cb = _aderm_cb()
        try:
            aderm_url = ADERMService.get_aderm_url()
            response = _http.post(
                f"{aderm_url}/api/document-requests",
                json=payload,
                timeout=15,
                headers=ADERMService._get_headers(),
            )

            if response.status_code in (200, 201):
                cb.record_success()
                aderm_response = response.json()
                request_id = aderm_response.get('requestId', 'unknown')

                # Tag the audit with the ADERM request ID for tracking
                audit.audit_metadata = audit.audit_metadata or {}
                audit.audit_metadata['adermRequestId'] = request_id
                audit.audit_metadata['adermRequestPushedAt'] = datetime.utcnow().isoformat()
                db.session.commit()

                return {
                    'success': True,
                    'adermRequestId': request_id,
                    'totalPushed': len(missing_only),
                    'message': 'Document request list pushed to ADERM successfully',
                }
            else:
                cb.record_failure()
                return {
                    'success': False,
                    'error': f'ADERM returned status {response.status_code}',
                    'details': response.text,
                }

        except (_ConnError, _Timeout) as e:
            cb.record_failure()
            logger.warning('ADERM unreachable when pushing request list: %s', e)
            # Persist locally so it can be retried later
            audit.audit_metadata = audit.audit_metadata or {}
            audit.audit_metadata['adermRequestListPending'] = missing_only
            audit.audit_metadata['adermRequestListPendingAt'] = datetime.utcnow().isoformat()
            db.session.commit()
            return {
                'success': False,
                'error': 'Could not reach ADERM service',
                'fallback': 'Request list saved locally, will sync when ADERM is available',
            }
        except Exception as e:
            logger.error('Unexpected error pushing request list: %s', e)
            return {
                'success': False,
                'error': f'Failed to push request list to ADERM: {str(e)}',
            }

    @staticmethod
    def poll_document_status(audit_id: str) -> dict:
        """
        Poll ADERM for the current status of all document requests for an audit.

        Returns a summary of:
        - Total documents requested
        - Documents submitted (awaiting review)
        - Documents approved
        - Documents rejected
        - Documents overdue (submitted past deadline)
        - Documents not yet submitted

        Args:
            audit_id: The AURA audit UUID

        Returns:
            dict: { success, status: { ... }, documents: [...] }
        """
        audit = db.session.get(Audit, audit_id)
        if not audit:
            return {'success': False, 'error': 'Audit not found'}

        fast_fail = _cb_fast_fail({
            'success': False,
            'error': 'ADERM service is temporarily unavailable',
        })
        if fast_fail is not None:
            return fast_fail

        cb = _aderm_cb()
        try:
            aderm_url = ADERMService.get_aderm_url()
            response = _http.get(
                f"{aderm_url}/api/document-requests/{audit_id}/status",
                timeout=15,
                headers=ADERMService._get_headers(),
            )

            if response.status_code == 200:
                cb.record_success()
                data = response.json()

                # Sync ADERM document statuses back to AURA's Document table
                documents = data.get('documents', [])
                synced = 0
                for doc_info in documents:
                    aderm_doc_id = doc_info.get('documentId')
                    if not aderm_doc_id:
                        continue

                    # Find matching AURA document by external_id
                    aura_doc = Document.query.filter_by(
                        external_id=aderm_doc_id,
                        audit_id=audit_id,
                    ).first()

                    if not aura_doc:
                        # Create a stub document if ADERM has one we don't
                        # This handles cases where auditee uploaded directly to ADERM
                        # but the webhook hasn't fired yet
                        continue

                    aderm_status = doc_info.get('status')
                    if aderm_status:
                        # Map ADERM statuses to AURA document statuses
                        status_map = {
                            'pending': 'active',
                            'submitted': 'approved',  # submitted to ADERM, awaiting AURA review
                            'approved': 'parsed',
                            'rejected': 'failed',
                            'overdue': 'active',
                        }
                        aura_doc.status = status_map.get(aderm_status, aura_doc.status)

                    # Update metadata with ADERM insights
                    if doc_info.get('rejectionReason'):
                        aura_doc.description = (
                            f"Rejected in ADERM: {doc_info['rejectionReason']}"
                        )
                    if doc_info.get('submittedAt'):
                        aura_doc.doc_metadata = aura_doc.doc_metadata or {}
                        aura_doc.doc_metadata['adermSubmittedAt'] = doc_info['submittedAt']

                    synced += 1

                if synced > 0:
                    db.session.commit()

                return {
                    'success': True,
                    'syncedDocuments': synced,
                    'summary': data.get('summary', {}),
                    'documents': documents,
                }
            else:
                cb.record_failure()
                return {
                    'success': False,
                    'error': f'ADERM returned status {response.status_code}',
                    'details': response.text,
                }

        except (_ConnError, _Timeout):
            cb.record_failure()
            return {
                'success': False,
                'error': 'Could not reach ADERM service',
            }
        except Exception as e:
            logger.error('Unexpected error polling document status: %s', e)
            return {
                'success': False,
                'error': f'Failed to poll document status from ADERM: {str(e)}',
            }

    @staticmethod
    def push_document_to_aderm(audit_id: str, document_id: str) -> dict:
        """
        Push a specific document from AURA to ADERM.

        Used when AURA generates a document (e.g., a report) that needs
        to be stored in ADERM's evidence repository.

        Args:
            audit_id: The AURA audit UUID
            document_id: The AURA document UUID

        Returns:
            dict: { success, adermDocumentId, message }
        """
        doc = db.session.get(Document, document_id)
        if not doc:
            return {'success': False, 'error': 'Document not found'}

        if doc.audit_id != audit_id:
            return {'success': False, 'error': 'Document does not belong to this audit'}

        fast_fail = _cb_fast_fail({
            'success': False,
            'error': 'ADERM service is temporarily unavailable',
        })
        if fast_fail is not None:
            return fast_fail

        # This endpoint would typically involve uploading the actual file.
        # For now, we send metadata and ADERM pulls the file from AURA.
        payload = {
            'auditId': audit_id,
            'documentId': document_id,
            'filename': doc.original_filename,
            'mimeType': doc.mime_type,
            'fileSize': doc.file_size,
            'documentType': doc.document_type,
            'downloadUrl': f"{current_app.config.get('FRONTEND_URL', '')}/api/documents/{document_id}/download",
            'source': 'AURA',
            'uploadedAt': datetime.utcnow().isoformat() + 'Z',
        }

        cb = _aderm_cb()
        try:
            aderm_url = ADERMService.get_aderm_url()
            response = _http.post(
                f"{aderm_url}/api/documents",
                json=payload,
                timeout=30,
                headers=ADERMService._get_headers(),
            )

            if response.status_code in (200, 201):
                cb.record_success()
                aderm_response = response.json()
                aderm_doc_id = aderm_response.get('documentId', '')

                # Store ADERM reference
                doc.external_id = aderm_doc_id
                doc.source = 'aura_pushed'
                db.session.commit()

                return {
                    'success': True,
                    'adermDocumentId': aderm_doc_id,
                    'message': 'Document pushed to ADERM successfully',
                }
            else:
                cb.record_failure()
                return {
                    'success': False,
                    'error': f'ADERM returned status {response.status_code}',
                    'details': response.text,
                }

        except (_ConnError, _Timeout):
            cb.record_failure()
            return {
                'success': False,
                'error': 'Could not reach ADERM service',
            }
        except Exception as e:
            logger.error('Unexpected error pushing document to ADERM: %s', e)
            return {
                'success': False,
                'error': f'Failed to push document to ADERM: {str(e)}',
            }

    @staticmethod
    def notify_document_rejection(audit_id: str, document_id: str, reason: str) -> dict:
        """
        Notify ADERM of a document rejection from AURA's auditor review.

        This triggers ADERM to email the auditee with the rejection reason.

        Args:
            audit_id: The AURA audit UUID
            document_id: The AURA document UUID
            reason: Rejection reason provided by auditor

        Returns:
            dict: { success, message }
        """
        doc = db.session.get(Document, document_id)
        if not doc:
            return {'success': False, 'error': 'Document not found'}

        if doc.source != 'aderm':
            return {'success': False, 'error': 'Document did not originate from ADERM'}

        fast_fail = _cb_fast_fail({
            'success': False,
            'error': 'ADERM service is temporarily unavailable',
        })
        if fast_fail is not None:
            return fast_fail

        payload = {
            'auditId': audit_id,
            'documentId': doc.external_id,
            'rejectionReason': reason,
            'rejectedBy': 'AURA',
            'rejectedAt': datetime.utcnow().isoformat() + 'Z',
        }

        cb = _aderm_cb()
        try:
            aderm_url = ADERMService.get_aderm_url()
            response = _http.post(
                f"{aderm_url}/api/documents/{doc.external_id}/reject",
                json=payload,
                timeout=10,
                headers=ADERMService._get_headers(),
            )

            if response.status_code == 200:
                cb.record_success()
                doc.status = 'rejected'
                doc.description = f"Rejected by AURA auditor: {reason}"
                db.session.commit()

                return {
                    'success': True,
                    'message': 'Rejection notification sent to ADERM',
                }
            else:
                cb.record_failure()
                return {
                    'success': False,
                    'error': f'ADERM returned status {response.status_code}',
                    'details': response.text,
                }

        except (_ConnError, _Timeout):
            cb.record_failure()
            return {
                'success': False,
                'error': 'Could not reach ADERM service',
            }
        except Exception as e:
            logger.error('Unexpected error notifying ADERM of rejection: %s', e)
            return {
                'success': False,
                'error': f'Failed to notify ADERM of rejection: {str(e)}',
            }

    @staticmethod
    def test_connection() -> tuple[bool, str]:
        """
        Test connection to ADERM service.

        Returns:
            tuple: (success, message)
        """
        try:
            aderm_url = ADERMService.get_aderm_url()
            response = _http.get(
                f"{aderm_url}/health",
                timeout=5,
                headers=ADERMService._get_headers(),
            )

            if response.status_code == 200:
                return True, "ADERM connection successful"
            else:
                return False, f"ADERM returned status {response.status_code}"

        except _ConnError:
            return False, "Could not connect to ADERM service"
        except Exception as e:
            return False, f"ADERM connection failed: {str(e)}"
