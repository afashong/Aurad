"""
Document Request List Service

Generates smart document request lists for audits by analyzing:
- Audit type, scope, and objectives
- Required documents per compliance standard (ISO 27001, PCI DSS, SWIFT CSP, etc.)
- Historical documents from previous audits
- Documents already submitted via ADERM (existing vs. missing)
- Staleness detection (requests current versions even if old copies exist)

The output is a prioritized, categorized list of documents that the auditor
reviews and approves before pushing to ADERM.
"""
import logging
from datetime import datetime, timedelta

from ..models import db, Audit, Document, PreRatSync
from ..models.finding import Finding
from ..constants import FindingStatus

logger = logging.getLogger(__name__)

# ── Document requirements per audit type / standard ─────────────────────────

# These map to the checklist items that AURA auto-generates based on
# the audit type and applicable regulatory standards.
_DOCUMENT_REQUIREMENTS = {
    "iso_27001": {
        "standard": "ISO 27001:2022",
        "categories": {
            "Information Security Policy": [
                "Information Security Policy document",
                "Information Security Objectives and KPIs",
                "Risk Assessment Methodology",
                "Risk Treatment Plan",
                "Statement of Applicability (SoA)",
            ],
            "Organizational Controls": [
                "Inventory of Information Assets",
                "Acceptable Use Policy",
                "Access Control Policy",
                "Role-Based Access Control Matrix",
                "Segregation of Duties Documentation",
            ],
            "Access Control": [
                "User Access Provisioning/De-provisioning Process",
                "Privileged Access Management Documentation",
                "Password Policy and Configuration Standards",
                "Multi-Factor Authentication Configuration",
                "Access Review Logs (quarterly/annual)",
            ],
            "Operations Security": [
                "Change Management Policy",
                "Change Logs (last 12 months)",
                "Backup Policy and Test Results",
                "Incident Management Policy and Incident Log",
                "Capacity and Performance Monitoring Reports",
            ],
            "Network Security": [
                "Network Architecture Diagram",
                "Firewall Rules and Configuration",
                "IDS/IPS Configuration and Alert Logs",
                "Penetration Test Reports (last 12 months)",
                "Vulnerability Scan Reports (last 6 months)",
            ],
        },
    },
    "pci_dss": {
        "standard": "PCI DSS v4.0",
        "categories": {
            "Network Security": [
                "Network Diagram Showing Cardholder Data Environment (CDE)",
                "Firewall Configuration Standards",
                "Router Configuration Standards",
            ],
            "Cardholder Data Protection": [
                "Data Flow Diagram for Cardholder Data",
                "Data Retention and Destruction Policy",
                "Encryption Key Management Policy",
            ],
            "Vulnerability Management": [
                "Vulnerability Management Policy",
                "Quarterly ASV Scan Reports",
                "Internal Penetration Test Reports",
                "External Penetration Test Reports",
            ],
            "Access Control": [
                "Access Control Policy for CDE",
                "Vendor Default Password Change Records",
                "Two-Factor Authentication Implementation Evidence",
            ],
            "Monitoring & Testing": [
                "Log Review Procedures and Evidence",
                "Intrusion Detection/Prevention Configuration",
                "File Integrity Monitoring Configuration",
            ],
        },
    },
    "swift_csp": {
        "standard": "SWIFT CSP 2024",
        "categories": {
            "Environment Security": [
                "SWIFT Architecture Diagram",
                "Segmentation Evidence for SWIFT Environment",
                "Firewall Rules for SWIFT Connectivity",
            ],
            "Access Management": [
                "SWIFT User Access List with Roles",
                "Joiner/Mover/Leaver Process Documentation",
                "Privileged Access Controls for SWIFT Infrastructure",
            ],
            "Transaction Security": [
                "SWIFT Alliance Message Flow Diagram",
                "Transaction Validation and Verification Controls",
                "Anomaly Detection Rules and Alert Logs",
            ],
        },
    },
    "general": {
        "standard": "Ecobank Group Internal Audit Standards",
        "categories": {
            "Governance": [
                "Departmental Organizational Chart",
                "Job Descriptions for Key Roles",
                "Performance Review Documentation (last cycle)",
            ],
            "Compliance": [
                "Regulatory Correspondence (last 12 months)",
                "Compliance Monitoring Reports",
                "Previous Audit Findings and Remediation Evidence",
            ],
            "Operations": [
                "Standard Operating Procedures",
                "Business Continuity Plan",
                "Disaster Recovery Test Results",
            ],
        },
    },
}

# Map audit_type slugs to document requirement keys
_AUDIT_TYPE_TO_STANDARD = {
    "it_audit": "iso_27001",
    "iso_27001": "iso_27001",
    "pci_dss": "pci_dss",
    "swift": "swift_csp",
    "swift_csp": "swift_csp",
    "retail_banking": "general",
    "hr_audit": "general",
    "finance_audit": "general",
    "operational_audit": "general",
    "compliance_audit": "general",
}


class DocumentRequestService:
    """Generate and manage smart document request lists."""

    @staticmethod
    def _get_standard_key(audit: Audit) -> str:
        """Determine which document requirement set applies to an audit."""
        audit_type = (audit.audit_type or "").lower()
        return _AUDIT_TYPE_TO_STANDARD.get(audit_type, "general")

    @staticmethod
    def _get_required_documents(audit: Audit) -> list[dict]:
        """
        Build the list of required documents based on audit type and scope.

        Returns a list of dicts:
            { "category": str, "documentName": str, "standard": str, "priority": str }
        """
        standard_key = DocumentRequestService._get_standard_key(audit)
        requirements = _DOCUMENT_REQUIREMENTS.get(standard_key, _DOCUMENT_REQUIREMENTS["general"])
        standard_name = requirements["standard"]

        result = []
        for category, doc_list in requirements["categories"].items():
            for doc_name in doc_list:
                result.append({
                    "category": category,
                    "documentName": doc_name,
                    "standard": standard_name,
                    "priority": "high",  # default; adjusted below
                })

        return result

    @staticmethod
    def _adjust_priorities(docs: list[dict], audit: Audit) -> list[dict]:
        """
        Adjust document priorities based on:
        - PreRat risk scores for specific areas
        - Previous audit findings in related categories
        - Known high-risk areas from historical data
        """
        # Check PreRat sync for risk insights
        prerat_syncs = PreRatSync.query.filter_by(audit_id=audit.id).all()
        risk_areas = set()
        for ps in prerat_syncs:
            if ps.top_risks:
                for risk in ps.top_risks:
                    area = risk.get("area", "").lower()
                    risk_areas.add(area)

        # Check previous findings for pattern detection
        past_findings = Finding.query.filter(
            Finding.audit_id != audit.id,  # exclude current audit
            Finding.status != FindingStatus.CLOSED,
        ).all()

        finding_categories = set()
        for f in past_findings:
            if f.category:
                finding_categories.add(f.category.lower())

        # Adjust priorities
        for doc in docs:
            doc_lower = doc["documentName"].lower()
            cat_lower = doc["category"].lower()

            # Boost to critical if matches PreRat high-risk area
            for risk_area in risk_areas:
                if risk_area in doc_lower or risk_area in cat_lower:
                    doc["priority"] = "critical"
                    doc["riskReason"] = f"Flagged by PreRat: {risk_area}"
                    break

            # Boost to high if matches unresolved finding category
            if doc["priority"] != "critical":
                for fc in finding_categories:
                    if fc in doc_lower or fc in cat_lower:
                        doc["priority"] = "high"
                        doc["findingReason"] = f"Related to open finding: {fc}"
                        break

        return docs

    @staticmethod
    def _get_existing_documents(audit: Audit) -> dict[str, dict]:
        """
        Get all documents already submitted for this audit.

        Returns a dict keyed by a normalized document name for matching.
        """
        existing = {}
        docs = Document.query.filter_by(audit_id=audit.id).all()
        for doc in docs:
            # Normalize name for fuzzy matching
            key = doc.original_filename.lower().strip()
            existing[key] = {
                "documentId": doc.id,
                "filename": doc.original_filename,
                "status": doc.status,
                "source": doc.source,
                "uploadedAt": doc.created_at.isoformat() if doc.created_at else None,
                "parsedAt": doc.parsed_at.isoformat() if doc.parsed_at else None,
                "classification": (doc.doc_metadata or {}).get("classification"),
            }
        return existing

    @staticmethod
    def _normalize_name(name: str) -> str:
        """Normalize a document name for comparison."""
        return name.lower().strip().replace("_", " ").replace("-", " ")

    @staticmethod
    def _match_document(required_name: str, existing_docs: dict[str, dict]) -> dict | None:
        """
        Check if a required document has a matching existing document.

        Uses exact match first, then substring match for fuzzy cases.
        """
        required_norm = DocumentRequestService._normalize_name(required_name)

        # Exact match
        if required_norm in existing_docs:
            return existing_docs[required_norm]

        # Substring match (required name is contained in existing or vice versa)
        for existing_norm, existing_info in existing_docs.items():
            if required_norm in existing_norm or existing_norm in required_norm:
                return existing_info

        return None

    @staticmethod
    def generate_request_list(audit_id: str) -> dict:
        """
        Generate a smart document request list for an audit.

        Analyzes:
        1. Required documents per audit type/standard
        2. Existing documents already submitted
        3. Historical documents from similar audits
        4. PreRat risk insights for priority adjustment

        Returns:
            {
                "auditId": str,
                "generatedAt": str,
                "standard": str,
                "totalRequired": int,
                "submitted": int,
                "missing": int,
                "outdated": int,
                "requestList": [
                    {
                        "category": str,
                        "documentName": str,
                        "standard": str,
                        "priority": "critical"|"high"|"medium",
                        "status": "missing"|"submitted"|"outdated",
                        "existingDocument": dict|None,
                        "reason": str,
                    }
                ],
            }
        """
        audit = db.session.get(Audit, audit_id)
        if not audit:
            return {"error": "Audit not found"}

        # Step 1: Get required documents
        required_docs = DocumentRequestService._get_required_documents(audit)

        # Step 2: Get existing documents
        existing_docs = DocumentRequestService._get_existing_documents(audit)

        # Step 3: Adjust priorities based on PreRat + findings
        required_docs = DocumentRequestService._adjust_priorities(required_docs, audit)

        # Step 4: Build the request list with status
        request_list = []
        submitted_count = 0
        missing_count = 0
        outdated_count = 0

        for req in required_docs:
            matched = DocumentRequestService._match_document(
                req["documentName"], existing_docs
            )

            if matched:
                # Check if the document is stale (older than 12 months)
                is_outdated = False
                if matched.get("uploadedAt"):
                    try:
                        upload_date = datetime.fromisoformat(matched["uploadedAt"])
                        if upload_date < datetime.utcnow() - timedelta(days=365):
                            is_outdated = True
                    except (ValueError, TypeError):
                        pass

                status = "outdated" if is_outdated else "submitted"
                reason = (
                    "Version is over 12 months old — current version required"
                    if is_outdated
                    else f"Submitted on {matched['uploadedAt'][:10] if matched.get('uploadedAt') else 'unknown'}"
                )

                if is_outdated:
                    outdated_count += 1
                else:
                    submitted_count += 1
            else:
                status = "missing"
                reason = "No matching document found"
                missing_count += 1

            entry = {
                "category": req["category"],
                "documentName": req["documentName"],
                "standard": req["standard"],
                "priority": req.get("priority", "medium"),
                "status": status,
                "existingDocument": matched,
                "reason": reason,
            }

            # Add risk reason if applicable
            if "riskReason" in req:
                entry["riskReason"] = req["riskReason"]
            if "findingReason" in req:
                entry["findingReason"] = req["findingReason"]

            request_list.append(entry)

        # Sort: critical first, then high, then medium
        priority_order = {"critical": 0, "high": 1, "medium": 2}
        request_list.sort(key=lambda x: priority_order.get(x["priority"], 3))

        standard_key = DocumentRequestService._get_standard_key(audit)
        standard_name = _DOCUMENT_REQUIREMENTS.get(standard_key, _DOCUMENT_REQUIREMENTS["general"])["standard"]

        return {
            "auditId": audit_id,
            "generatedAt": datetime.utcnow().isoformat() + "Z",
            "standard": standard_name,
            "totalRequired": len(request_list),
            "submitted": submitted_count,
            "missing": missing_count,
            "outdated": outdated_count,
            "requestList": request_list,
        }

    @staticmethod
    def get_missing_documents(audit_id: str) -> dict:
        """
        Get only the missing and outdated documents for an audit.

        A convenience wrapper around generate_request_list.
        """
        full = DocumentRequestService.generate_request_list(audit_id)
        if "error" in full:
            return full

        filtered = [
            doc for doc in full["requestList"]
            if doc["status"] in ("missing", "outdated")
        ]

        return {
            "auditId": audit_id,
            "totalMissing": len(filtered),
            "missingList": filtered,
        }

    @staticmethod
    def get_coverage_summary(audit_id: str) -> dict:
        """
        Get a coverage summary: how many required documents are satisfied
        vs. missing, broken down by category.
        """
        full = DocumentRequestService.generate_request_list(audit_id)
        if "error" in full:
            return full

        by_category = {}
        for doc in full["requestList"]:
            cat = doc["category"]
            if cat not in by_category:
                by_category[cat] = {"total": 0, "submitted": 0, "missing": 0, "outdated": 0}
            by_category[cat]["total"] += 1
            by_category[cat][doc["status"]] += 1

        # Calculate coverage percentage per category
        for cat_data in by_category.values():
            total = cat_data["total"]
            satisfied = cat_data["submitted"]
            cat_data["coveragePct"] = round((satisfied / total * 100), 1) if total else 0

        overall_coverage = round(
            (full["submitted"] / full["totalRequired"] * 100), 1
        ) if full["totalRequired"] else 0

        return {
            "auditId": audit_id,
            "overallCoveragePct": overall_coverage,
            "byCategory": by_category,
        }
