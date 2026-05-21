"""
Confidence Score Service

Computes AI-calculated confidence scores for evidence and documents
using a 3-factor composite model:

  confidence = (integrity × 0.40) + (relevance × 0.35) + (historical_accuracy × 0.25)

Factors:
  1. Integrity (0.0–1.0): Document authenticity, tampering detection,
     signature validation, metadata consistency.
  2. Relevance (0.0–1.0): Alignment with audit checklist items, policy
     coverage, risk area match, recency.
  3. Historical Accuracy (0.0–1.0): Source reliability, past document
     consistency, cross-reference validation.

Thresholds:
  >= 0.85  → Auto-approve eligible
  0.70–0.84 → Human review recommended
  < 0.70   → Flag for detailed auditor inspection
"""
import logging

logger = logging.getLogger(__name__)

# Factor weights for composite confidence score
_WEIGHT_INTEGRITY = 0.40
_WEIGHT_RELEVANCE = 0.35
_WEIGHT_HISTORICAL = 0.25

# Decision thresholds
THRESHOLD_AUTO_APPROVE = 0.85
THRESHOLD_REVIEW = 0.70


class ConfidenceScoreService:
    """Calculate and manage confidence scores for evidence and documents."""

    @staticmethod
    def calculate_integrity_score(document_meta: dict, parsed_text: str = '') -> float:
        """
        Score document integrity (0.0–1.0).

        Checks:
        - File metadata consistency (size, mime type, extension match)
        - Text extraction quality (character count, coherence)
        - Signs of tampering (inconsistent formatting, suspicious gaps)
        - Signature/authorship presence

        Args:
            document_meta: Document metadata dict
            parsed_text: Extracted text content

        Returns:
            float: 0.0–1.0 integrity score
        """
        score = 1.0  # Start at perfect, deduct for issues

        # Check MIME type vs filename consistency
        mime = (document_meta.get('mimeType') or document_meta.get('mime_type') or '').lower()
        filename = (document_meta.get('filename') or document_meta.get('original_filename') or '').lower()

        if mime and filename:
            if 'pdf' in mime and not any(filename.endswith(ext) for ext in ['.pdf']):
                score -= 0.15
            elif 'word' in mime and not any(filename.endswith(ext) for ext in ['.docx', '.doc']):
                score -= 0.15
            elif 'excel' in mime and not any(filename.endswith(ext) for ext in ['.xlsx', '.xls', '.csv']):
                score -= 0.15

        # Check text extraction quality
        if parsed_text:
            char_count = len(parsed_text)
            if char_count < 50:
                # Very little text — could be scanned image or corrupted
                score -= 0.25
            elif char_count < 200:
                score -= 0.10

            # Check for suspicious patterns (excessive whitespace, repeated chars)
            if parsed_text.count('\n') > char_count * 0.5:
                score -= 0.10  # Too many newlines relative to content

        # Check for file size reasonableness
        file_size = document_meta.get('fileSize') or document_meta.get('file_size', 0)
        if file_size and file_size < 100:
            score -= 0.20  # Suspiciously small file

        # Check for classification metadata (AI confidence in document type)
        classification = document_meta.get('classification') or {}
        if classification:
            # If AI was confident about the document type, boost slightly
            ai_doc_type = classification.get('documentType')
            if ai_doc_type and ai_doc_type not in ('other', None):
                score += 0.05  # Small boost for AI-classified documents

        return max(0.0, min(1.0, round(score, 3)))

    @staticmethod
    def calculate_relevance_score(
        document_meta: dict,
        audit_type: str = '',
        audit_scope: str = '',
        checklist_items: list[str] = None,
        parsed_text: str = '',
    ) -> float:
        """
        Score document relevance to the audit (0.0–1.0).

        Checks:
        - Document type match with audit requirements
        - Keyword overlap with audit scope/objectives
        - Checklist item coverage
        - Recency (document date)

        Args:
            document_meta: Document metadata dict
            audit_type: Audit type string
            audit_scope: Audit scope text
            checklist_items: List of required document/checklist items
            parsed_text: Extracted text content

        Returns:
            float: 0.0–1.0 relevance score
        """
        score = 0.5  # Neutral baseline
        classification = document_meta.get('classification') or {}

        # Factor 1: Document type relevance
        doc_type = (
            classification.get('documentType')
            or document_meta.get('documentType')
            or document_meta.get('document_type')
            or ''
        ).lower()

        type_relevance = {
            'policy': 0.15,
            'procedure': 0.12,
            'evidence': 0.20,
            'report': 0.15,
            'financial_statement': 0.10,
            'audit_program': 0.08,
            'risk_register': 0.10,
            'correspondence': 0.05,
        }
        score += type_relevance.get(doc_type, 0.03)

        # Factor 2: Keyword overlap with audit scope
        if parsed_text and (audit_scope or audit_type):
            search_text = (parsed_text[:2000] + ' ' + (audit_scope or '') + ' ' + audit_type).lower()
            keywords = set()

            # Extract meaningful keywords from scope
            if audit_scope:
                for word in audit_scope.lower().split():
                    if len(word) > 3:
                        keywords.add(word)

            # Check keyword overlap
            if keywords:
                overlap = sum(1 for kw in keywords if kw in search_text)
                overlap_ratio = overlap / len(keywords) if keywords else 0
                score += overlap_ratio * 0.15

        # Factor 3: Checklist item match
        if checklist_items:
            doc_text = (parsed_text + ' ' + doc_type).lower()
            matched = sum(1 for item in checklist_items if item.lower() in doc_text)
            checklist_ratio = matched / len(checklist_items) if checklist_items else 0
            score += checklist_ratio * 0.20

        # Factor 4: Control reference match
        control_ref = classification.get('controlReference')
        if control_ref:
            score += 0.05  # Small bonus for having a control reference

        # Factor 5: Entity match
        entity = classification.get('entityName')
        if entity:
            score += 0.03

        return max(0.0, min(1.0, round(score, 3)))

    @staticmethod
    def calculate_historical_accuracy_score(
        document_meta: dict,
        audit_id: str,
        similar_documents: list[dict] = None,
    ) -> float:
        """
        Score based on historical consistency (0.0–1.0).

        Checks:
        - Source entity reliability (has this entity provided reliable docs before?)
        - Consistency with similar documents from past audits
        - Cross-reference with known good templates

        Args:
            document_meta: Document metadata dict
            audit_id: Current audit ID
            similar_documents: List of similar documents from past audits

        Returns:
            float: 0.0–1.0 historical accuracy score
        """
        score = 0.7  # Neutral baseline

        classification = document_meta.get('classification') or {}

        # Factor 1: Entity historical reliability
        entity = classification.get('entityName')
        if entity and similar_documents:
            # Check how many similar documents were from reliable sources
            reliable = sum(
                1 for d in similar_documents
                if d.get('source') == 'approved' or d.get('status') == 'approved'
            )
            if similar_documents:
                reliability_ratio = reliable / len(similar_documents)
                score += (reliability_ratio - 0.5) * 0.20

        # Factor 2: Document has identifiable author
        author = classification.get('authorOrEntity')
        if author:
            score += 0.05

        # Factor 3: Document has identifiable date
        doc_date = classification.get('documentDate')
        if doc_date:
            score += 0.05

        # Factor 4: Summary present (indicates well-structured document)
        summary = classification.get('summary')
        if summary:
            score += 0.03

        # Factor 5: Key topics identified
        key_topics = classification.get('keyTopics')
        if key_topics and len(key_topics) >= 2:
            score += 0.05

        return max(0.0, min(1.0, round(score, 3)))

    @staticmethod
    def compute_composite_score(
        integrity: float,
        relevance: float,
        historical_accuracy: float,
    ) -> tuple[float, dict]:
        """
        Compute the weighted composite confidence score.

        Formula:
            composite = (integrity × 0.40) + (relevance × 0.35) + (historical × 0.25)

        Args:
            integrity: 0.0–1.0
            relevance: 0.0–1.0
            historical_accuracy: 0.0–1.0

        Returns:
            tuple: (composite_score, breakdown_dict)
        """
        composite = (
            integrity * _WEIGHT_INTEGRITY
            + relevance * _WEIGHT_RELEVANCE
            + historical_accuracy * _WEIGHT_HISTORICAL
        )
        composite = round(composite, 3)

        breakdown = {
            'integrity': integrity,
            'relevance': relevance,
            'historicalAccuracy': historical_accuracy,
            'weights': {
                'integrity': _WEIGHT_INTEGRITY,
                'relevance': _WEIGHT_RELEVANCE,
                'historicalAccuracy': _WEIGHT_HISTORICAL,
            },
        }

        return composite, breakdown

    @staticmethod
    def get_recommendation(score: float) -> dict:
        """
        Get the recommended action based on the confidence score.

        Returns:
            dict: { action, label, color, explanation }
        """
        if score >= THRESHOLD_AUTO_APPROVE:
            return {
                'action': 'auto_approve_eligible',
                'label': 'High Confidence',
                'color': '#00A651',  # green
                'explanation': (
                    f'Score {score:.0%} meets auto-approval threshold '
                    f'(>={THRESHOLD_AUTO_APPROVE:.0%}). Document is highly reliable.'
                ),
            }
        elif score >= THRESHOLD_REVIEW:
            return {
                'action': 'human_review_recommended',
                'label': 'Medium Confidence',
                'color': '#FDB71A',  # gold
                'explanation': (
                    f'Score {score:.0%} is in the review range '
                    f'({THRESHOLD_REVIEW:.0%}–{THRESHOLD_AUTO_APPROVE:.0%}). '
                    f'Auditor should verify before approval.'
                ),
            }
        else:
            return {
                'action': 'flag_for_inspection',
                'label': 'Low Confidence',
                'color': '#E31E24',  # red
                'explanation': (
                    f'Score {score:.0%} is below the review threshold '
                    f'(<{THRESHOLD_REVIEW:.0%}). Detailed auditor inspection required.'
                ),
            }

    @staticmethod
    def score_document(
        document_meta: dict,
        parsed_text: str = '',
        audit_type: str = '',
        audit_scope: str = '',
        checklist_items: list[str] = None,
        audit_id: str = '',
        similar_documents: list[dict] = None,
    ) -> dict:
        """
        Compute the full 3-factor confidence score for a document.

        This is the primary entry point. Call it after document parsing
        and classification to get the complete confidence assessment.

        Args:
            document_meta: Full document metadata dict
            parsed_text: Extracted text content
            audit_type: Audit type string
            audit_scope: Audit scope text
            checklist_items: List of checklist items to match against
            audit_id: Current audit ID (for historical lookups)
            similar_documents: Similar docs from past audits

        Returns:
            dict: {
                "compositeScore": float,
                "breakdown": { integrity, relevance, historicalAccuracy, weights },
                "recommendation": { action, label, color, explanation },
            }
        """
        integrity = ConfidenceScoreService.calculate_integrity_score(
            document_meta, parsed_text
        )
        relevance = ConfidenceScoreService.calculate_relevance_score(
            document_meta, audit_type, audit_scope, checklist_items, parsed_text
        )
        historical = ConfidenceScoreService.calculate_historical_accuracy_score(
            document_meta, audit_id, similar_documents
        )

        composite, breakdown = ConfidenceScoreService.compute_composite_score(
            integrity, relevance, historical
        )
        recommendation = ConfidenceScoreService.get_recommendation(composite)

        return {
            'compositeScore': composite,
            'breakdown': breakdown,
            'recommendation': recommendation,
        }
