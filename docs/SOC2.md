# AURA SOC 2 Controls Documentation

This document maps AURA controls to SOC 2 Trust Services Criteria (TSC).

## Overview

AURA is designed to meet SOC 2 Type II compliance for:
- **Security** (Common Criteria)
- **Availability**
- **Confidentiality**

## Control Categories

### 1. Access Control (CC6.1)

#### User Authentication
| Control | Implementation | Evidence |
|---------|----------------|----------|
| Multi-factor authentication | TOTP 2FA (optional) | `/api/auth/2fa/*` endpoints |
| Password requirements | bcrypt hash, complexity validation | `user.set_password()` |
| Session timeout | JWT 8-hour expiry | `JWT_ACCESS_TOKEN_EXPIRES` |
| Failed login lockout | Account lock after 5 attempts | `locked_until` field in User model |

#### Authorization
| Control | Implementation | Evidence |
|---------|----------------|----------|
| Role-based access control | 4 roles: super_admin, audit_head, auditor, readonly | `require_role()` middleware |
| Permission matrix | RolePermission table | Seeded on startup |
| API-level enforcement | `@require_permission` decorator | All blueprints |

### 2. System Security (CC6.7, CC6.8)

#### Data Protection
| Control | Implementation | Evidence |
|---------|----------------|----------|
| Encryption in transit | HTTPS/TLS | Reverse proxy (IIS/Nginx) |
| Encryption at rest | PostgreSQL TDE (optional) | DB configuration |
| Secure cookies | HttpOnly, Secure, SameSite | `make_response()` in auth.py |
| Input validation | marshmallow schemas | `src/schemas/*.py` |

#### Vulnerability Management
| Control | Implementation | Evidence |
|---------|----------------|----------|
| Dependency scanning | npm audit, pip-audit in CI | CI pipeline |
| SAST scanning | bandit in CI | `.github/workflows/` |
| Dependency updates | Dependabot (optional) | GitHub settings |

### 3. Change Management (CC8.1)

| Control | Implementation | Evidence |
|---------|----------------|----------|
| Version control | Git | `.git/` |
| Code review | GitHub PRs | GitHub branch protection |
| CI pipeline | GitHub Actions | `.github/workflows/ci.yml` |
| Automated tests | pytest + vitest | `tests/`, `src/__tests__/` |

### 4. Monitoring (CC7.2)

| Control | Implementation | Evidence |
|---------|----------------|----------|
| Audit logging | AuditAccessLog table | `log_api_access()` in middleware |
| Access logging | Every API call logged | `audit_access_logs` table |
| Security event logging | Separate endpoint | `/api/system/audit-logs/security-events` |
| Error tracking | Sentry integration | `sentry_sdk.init()` in app.py |

### 5. Availability (A1.1)

| Control | Implementation | Evidence |
|---------|----------------|----------|
| Health checks | `/health` endpoint | `system.py` |
| Health monitoring | Prometheus metrics | `/metrics` endpoint |
| Backup | pg_dump scripts | External process |
| Disaster recovery | Documented in DEPLOYMENT.md | `docs/DEPLOYMENT.md` |

### 6. Confidentiality (C1.1)

| Control | Implementation | Evidence |
|---------|----------------|----------|
| Data classification | Audit log classification marker | `dataClassification` added to audit-log details |
| PII handling | Audit logs, no PII in metrics | Central log/audit redaction enabled |
| Data retention | Configurable | `AUDIT_LOG_RETENTION_DAYS` |
| Secure deletion | Soft deletes | `deleted_at` columns |

## Evidence Collection

| Evidence Type | Location | Frequency |
|---------------|----------|-----------|
| Access logs | `audit_access_logs` table | Real-time |
| Security events | Query `/api/system/audit-logs/security-events` | On demand |
| System metrics | Prometheus `/metrics` | Continuous |
| Backup verification | External test | Daily |
| Penetration testing | External | Quarterly |
| User access review | Export from DB | Quarterly |

## Gaps and Remediation

| Gap | Target Date | Notes |
|-----|-------------|-------|
| DB encryption at rest | Future | Requires PostgreSQL TDE |
| PII masking in logs | Future | Add log filter |
| Formal data classification | Future | Add column to models |
| GDPR right-to-erasure | Future | Add `/users/<id>/erase` |

## Audit Preparation

1. **Evidence collection**: Run queries against audit_access_logs
2. **Access review**: Export user list and roles
3. **Pen test**: Schedule external assessment
4. **Remediation**: Address gaps above
5. **Documentation**: Review and update this file
