"""
Access-scope helpers for RAG metadata and ChromaDB filters.

Unscoped vector chunks are treated as inaccessible. Global policy/framework
chunks must be explicitly marked with scope=global.
"""
from __future__ import annotations

from typing import Any, Iterable

from ..constants import UserRole
from ..models import Audit


GLOBAL_COLLECTIONS = frozenset({
    'audit_policies',
    'audit_procedures',
    'control_frameworks',
    'regulations',
})

AUDIT_SCOPED_COLLECTIONS = frozenset({
    'past_audits',
    'evidence_library',
    'risk_assessments',
    'audit_documents',
})


def _role_value(role: Any) -> str:
    return role.value if hasattr(role, 'value') else str(role)


def _clean(value: Any) -> str:
    if value is None:
        return ''
    return str(value).strip()


def normalise_chunk_metadata(
    metadata: dict[str, Any] | None,
    collection_name: str | None = None,
    default_department: str | None = None,
) -> dict[str, Any]:
    """Return Chroma-safe metadata with mandatory access-scope fields."""
    cleaned = dict(metadata or {})
    collection = _clean(collection_name or cleaned.get('collection') or 'audit_documents')
    audit_id = _clean(cleaned.get('audit_id') or cleaned.get('auditId'))
    department = _clean(cleaned.get('department') or default_department)
    source_type = _clean(cleaned.get('source_type') or cleaned.get('document_type') or cleaned.get('type') or collection)
    classification = _clean(cleaned.get('classification') or 'internal')
    scope = _clean(cleaned.get('scope')).lower()

    if not scope:
        scope = 'global' if collection in GLOBAL_COLLECTIONS and not audit_id else 'audit'

    if scope == 'global':
        audit_id = audit_id or 'global'
        department = department or 'global'
    elif scope == 'department':
        audit_id = audit_id or 'department'

    cleaned.update({
        'collection': collection,
        'audit_id': audit_id,
        'department': department,
        'classification': classification,
        'source_type': source_type,
        'scope': scope,
    })
    return cleaned


def normalise_metadata_list(
    metadatas: list[dict[str, Any]] | None,
    count: int,
    collection_name: str | None = None,
) -> list[dict[str, Any]]:
    raw = metadatas or [{} for _ in range(count)]
    return [
        normalise_chunk_metadata(raw[i] if i < len(raw) else {}, collection_name)
        for i in range(count)
    ]


def _assigned_audit_ids(user: Any) -> list[str]:
    return [
        row[0]
        for row in Audit.query.with_entities(Audit.id)
        .filter(Audit.assigned_to == user.id)
        .all()
    ]


def _in_filter(field: str, values: Iterable[str]) -> dict[str, Any] | None:
    clean_values = sorted({v for v in values if v})
    if not clean_values:
        return None
    if len(clean_values) == 1:
        return {field: clean_values[0]}
    return {field: {'$in': clean_values}}


def build_rag_access_filter(user: Any) -> dict[str, Any]:
    """Build a Chroma where filter for the authenticated user's RAG access."""
    role = _role_value(user.role)

    if role == UserRole.SUPER_ADMIN.value:
        return {'scope': {'$in': ['global', 'department', 'audit']}}

    clauses: list[dict[str, Any]] = [{'scope': 'global'}]

    if role == UserRole.AUDIT_HEAD.value:
        department = _clean(getattr(user, 'department', None))
        if department:
            clauses.append({'$and': [{'scope': 'department'}, {'department': department}]})
            clauses.append({'$and': [{'scope': 'audit'}, {'department': department}]})
    else:
        audit_filter = _in_filter('audit_id', _assigned_audit_ids(user))
        if audit_filter:
            clauses.append({'$and': [{'scope': 'audit'}, audit_filter]})

    return clauses[0] if len(clauses) == 1 else {'$or': clauses}
