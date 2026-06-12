"""Minimal data classification helpers for audit logging and policy checks."""
from __future__ import annotations

PUBLIC = 'public'
INTERNAL = 'internal'
CONFIDENTIAL = 'confidential'
RESTRICTED = 'restricted'

_RESTRICTED_RESOURCES = {
    'authentication',
    'user',
    'users',
    'audit_logs',
    'system',
}
_CONFIDENTIAL_RESOURCES = {
    'audit',
    'audits',
    'finding',
    'findings',
    'evidence',
    'reports',
    'forma',
    'document',
    'documents',
    'integration',
}


def classify_resource(resource_type: str | None) -> str:
    key = (resource_type or '').strip().lower()
    if key in _RESTRICTED_RESOURCES:
        return RESTRICTED
    if key in _CONFIDENTIAL_RESOURCES:
        return CONFIDENTIAL
    return INTERNAL


def ensure_classification(details, resource_type: str | None):
    classification = classify_resource(resource_type)
    if details is None:
        return {'dataClassification': classification}
    if isinstance(details, dict):
        details = dict(details)
        details.setdefault('dataClassification', classification)
        return details
    return {
        'dataClassification': classification,
        'value': details,
    }
