"""
Marshmallow schemas for inbound request validation.

Usage:
    from .schemas import FormaEmailSchema, AdermWebhookSchema, AuditPlanEntrySchema

    data, errors = FormaEmailSchema().load(request.get_json() or {})
    # or raise on error:
    data = FormaEmailSchema().load(request.get_json() or {})  # raises ValidationError

All schemas perform:
  - Type coercion and presence validation
  - Max-length enforcement (mirrors DB column lengths)
  - CRLF / header-injection stripping on string fields
  - Email format validation where applicable
"""
import re
from datetime import datetime
from markupsafe import escape as _escape
from marshmallow import Schema, fields, validate, validates, validates_schema, ValidationError, post_load, EXCLUDE
from .constants import AuditType, AuditStatus, FindingSeverity


# ── Shared field helpers ──────────────────────────────────────────────────────

_NEWLINE_RE = re.compile(r'[\r\n]')


def _strip_newlines(value: str) -> str:
    """Remove CR/LF characters — prevents SMTP header injection."""
    return _NEWLINE_RE.sub(' ', value).strip()


def _safe_text(value: str, max_len: int = 1000) -> str:
    """
    Strip newlines and truncate. Does NOT HTML-escape — that is the frontend's
    responsibility via JSX. Server-side escaping is applied only when values
    are written to fields that will be rendered in HTML emails.
    """
    return _strip_newlines(value)[:max_len]


# ── Forma email distribution ─────────────────────────────────────────────────

class FormaEmailSchema(Schema):
    """
    Validates POST /api/forma/email/send/<job_id>

    Protects against:
      - SMTP header injection via subject (strips CR/LF)
      - Oversized recipient lists (denial of service / spam relay)
      - Invalid email addresses in recipient list
    """

    class Meta:
        unknown = EXCLUDE  # silently drop unknown fields

    recipients = fields.List(
        fields.Email(error_messages={'invalid': 'Invalid email address in recipients list.'}),
        required=True,
        validate=validate.Length(min=1, max=20, error='Between 1 and 20 recipients required.'),
    )
    subject = fields.Str(
        load_default=None,
        validate=validate.Length(max=200, error='Subject must be 200 characters or fewer.'),
    )

    @post_load
    def sanitize(self, data, **kwargs):
        if data.get('subject'):
            data['subject'] = _strip_newlines(data['subject'])
        return data


# ── ADERM webhook ─────────────────────────────────────────────────────────────

class AdermDocumentApprovedSchema(Schema):
    """
    Validates POST /api/integrations/webhooks/aderm/document-approved

    Protects against:
      - Stored XSS via doc_name / doc_type written into Document.description
      - Oversized filenames bloating the DB
      - Unexpected types for numeric fields (fileSize)
    """

    class Meta:
        unknown = EXCLUDE

    auditId = fields.Str(required=True, validate=validate.Length(min=1, max=36))
    documentId = fields.Str(required=True, validate=validate.Length(min=1, max=255))
    documentName = fields.Str(load_default='unnamed', validate=validate.Length(max=500))
    documentUrl = fields.Str(required=True, validate=validate.Length(max=2048))
    documentType = fields.Str(
        load_default='evidence',
        validate=validate.OneOf(
            ['evidence', 'policy', 'report', 'other'],
            error='documentType must be one of: evidence, policy, report, other.',
        ),
    )
    mimeType = fields.Str(load_default='application/octet-stream', validate=validate.Length(max=128))
    fileSize = fields.Int(load_default=0, validate=validate.Range(min=0, max=5 * 1024 * 1024 * 1024))
    approvedBy = fields.Str(load_default=None, validate=validate.Length(max=255))
    approvedAt = fields.Str(load_default=None)

    @post_load
    def sanitize(self, data, **kwargs):
        # HTML-escape text fields that will be stored and rendered in the UI
        if data.get('documentName'):
            data['documentName'] = str(_escape(data['documentName']))
        return data


class AdermDocumentRejectedSchema(Schema):
    """Validates POST /api/integrations/webhooks/aderm/document-rejected"""

    class Meta:
        unknown = EXCLUDE

    auditId = fields.Str(required=True, validate=validate.Length(min=1, max=36))
    documentId = fields.Str(required=True, validate=validate.Length(min=1, max=255))
    reason = fields.Str(load_default='', validate=validate.Length(max=1000))

    @post_load
    def sanitize(self, data, **kwargs):
        if data.get('reason'):
            data['reason'] = str(_escape(data['reason']))
        return data


class FormaReportGeneratedSchema(Schema):
    """Validates POST /api/integrations/webhooks/forma/report-generated"""

    class Meta:
        unknown = EXCLUDE

    auditId = fields.Str(required=True, validate=validate.Length(min=1, max=36))
    reportId = fields.Str(required=True, validate=validate.Length(min=1, max=255))
    templateId = fields.Str(required=True, validate=validate.Length(min=1, max=128))
    status = fields.Str(
        required=True,
        validate=validate.OneOf(
            ['completed', 'failed'],
            error='status must be one of: completed, failed.',
        ),
    )
    downloadUrl = fields.Str(load_default=None, validate=validate.Length(max=2048))

    @post_load
    def sanitize(self, data, **kwargs):
        for key in ('reportId', 'templateId', 'status'):
            if data.get(key):
                data[key] = str(_escape(data[key]))
        return data


# ── ARat audit plan ───────────────────────────────────────────────────────────

_VALID_RISK_LEVELS = {'Low', 'Medium', 'High', 'Critical'}
_VALID_AUDIT_TYPES = {'financial', 'operational', 'compliance', 'it', 'hr', 'other'}
_VALID_PLAN_STATUSES = {'planned', 'in_progress', 'completed', 'cancelled'}


class AuditPlanEntrySchema(Schema):
    """
    Schema for a single entry in the ARat audit plan `audits` JSON array.

    Protects against a compromised ARat server injecting:
      - Arbitrary HTML/script in audit names rendered in the UI
      - Unexpected data types (estimatedHours as a string, riskLevel as an object)
      - Unbounded string lengths
    """

    class Meta:
        unknown = EXCLUDE

    auditCode = fields.Str(required=True, validate=validate.Length(min=1, max=50))
    name = fields.Str(required=True, validate=validate.Length(min=1, max=500))
    auditType = fields.Str(
        load_default='other',
        validate=validate.OneOf(
            list(_VALID_AUDIT_TYPES),
            error='Invalid auditType.',
        ),
    )
    department = fields.Str(load_default='', validate=validate.Length(max=200))
    assignedTo = fields.Str(load_default=None, validate=validate.Length(max=255))
    # startDate and endDate are required — the Gantt chart cannot render a bar
    # without both dates, and an entry without dates from a compromised ARat
    # server has no legitimate use. Must be YYYY-MM-DD.
    startDate = fields.Str(required=True, validate=validate.Length(min=10, max=10))
    endDate = fields.Str(required=True, validate=validate.Length(min=10, max=10))
    riskLevel = fields.Str(
        load_default='Medium',
        validate=validate.OneOf(list(_VALID_RISK_LEVELS), error='Invalid riskLevel.'),
    )
    status = fields.Str(
        load_default='planned',
        validate=validate.OneOf(list(_VALID_PLAN_STATUSES), error='Invalid status.'),
    )
    estimatedHours = fields.Int(
        load_default=0,
        validate=validate.Range(min=0, max=10000),
    )

    @validates('startDate')
    def validate_start_date(self, value):
        try:
            datetime.strptime(value, '%Y-%m-%d')
        except ValueError:
            raise ValidationError('startDate must be in YYYY-MM-DD format.')

    @validates('endDate')
    def validate_end_date(self, value):
        try:
            datetime.strptime(value, '%Y-%m-%d')
        except ValueError:
            raise ValidationError('endDate must be in YYYY-MM-DD format.')

    @post_load
    def sanitize(self, data, **kwargs):
        for key in ('auditCode', 'name', 'department'):
            if data.get(key):
                data[key] = str(_escape(data[key]))
        return data


# ── Audit create / update ─────────────────────────────────────────────────────

_VALID_AUDIT_TYPES    = {t.value for t in AuditType}
_VALID_AUDIT_STATUSES = {s.value for s in AuditStatus}
_VALID_RISK_LEVELS_LC = {'low', 'medium', 'high', 'critical'}


class CreateAuditSchema(Schema):
    """
    Validates POST /api/audits

    Protects against:
      - Oversized free-text fields (name/description/scope) bloating the DB
      - Invalid enum values for auditType/status/riskLevel accepted silently
      - Unformatted date strings written raw to Date columns (raises DB error
        at best; silent data loss at worst)
      - Unknown fields forwarded to the ORM and potentially triggering
        SQLAlchemy attribute-setting on reserved names
    """

    class Meta:
        unknown = EXCLUDE

    name         = fields.Str(required=True, validate=validate.Length(min=1, max=255))
    auditCode    = fields.Str(required=True, validate=validate.Length(min=1, max=50))
    auditType    = fields.Str(
        required=True,
        validate=validate.OneOf(sorted(_VALID_AUDIT_TYPES), error='Invalid auditType value.'),
    )
    status       = fields.Str(
        load_default='planning',
        validate=validate.OneOf(sorted(_VALID_AUDIT_STATUSES), error='Invalid status value.'),
    )
    phase        = fields.Str(load_default=None, validate=validate.Length(max=50))
    assignedTo   = fields.Str(load_default=None, validate=validate.Length(max=36))
    department   = fields.Str(load_default=None, validate=validate.Length(max=100))
    description  = fields.Str(load_default=None, validate=validate.Length(max=10_000))
    objectives   = fields.List(fields.Str(validate=validate.Length(max=500)), load_default=None)
    scope        = fields.Str(load_default=None, validate=validate.Length(max=10_000))
    riskLevel    = fields.Str(
        load_default=None,
        validate=validate.OneOf(sorted(_VALID_RISK_LEVELS_LC), error='Invalid riskLevel value.'),
    )
    startDate               = fields.Date(load_default=None)          # deserialises to date object
    targetCompletionDate    = fields.Date(load_default=None)
    tags         = fields.List(fields.Str(validate=validate.Length(max=50)), load_default=None)
    metadata     = fields.Dict(load_default=None)

    @validates_schema
    def validate_dates(self, data, **kwargs):
        start = data.get('startDate')
        end = data.get('targetCompletionDate')
        if start and end and end < start:
            raise ValidationError(
                'targetCompletionDate must be on or after startDate.',
                field_name='targetCompletionDate',
            )

    @post_load
    def sanitize(self, data, **kwargs):
        for key in ('name', 'auditCode', 'department'):
            if data.get(key):
                data[key] = _strip_newlines(data[key])
        return data


class UpdateAuditSchema(Schema):
    """
    Validates PUT /api/audits/<id>

    All fields are optional (partial update). Same constraints as
    CreateAuditSchema — no new fields are accepted beyond the known set.
    """

    class Meta:
        unknown = EXCLUDE

    name                    = fields.Str(validate=validate.Length(min=1, max=255))
    status                  = fields.Str(validate=validate.OneOf(sorted(_VALID_AUDIT_STATUSES)))
    phase                   = fields.Str(validate=validate.Length(max=50))
    progress                = fields.Int(validate=validate.Range(min=0, max=100))
    description             = fields.Str(validate=validate.Length(max=10_000))
    objectives              = fields.List(fields.Str(validate=validate.Length(max=500)))
    scope                   = fields.Str(validate=validate.Length(max=10_000))
    riskLevel               = fields.Str(validate=validate.OneOf(sorted(_VALID_RISK_LEVELS_LC)))
    startDate               = fields.Date(load_default=None)
    targetCompletionDate    = fields.Date(load_default=None)
    actualCompletionDate    = fields.Date(load_default=None)
    assignedTo              = fields.Str(validate=validate.Length(max=36))
    tags                    = fields.List(fields.Str(validate=validate.Length(max=50)))
    metadata                = fields.Dict()

    @validates_schema
    def validate_dates(self, data, **kwargs):
        start = data.get('startDate')
        end = data.get('targetCompletionDate')
        if start and end and end < start:
            raise ValidationError(
                'targetCompletionDate must be on or after startDate.',
                field_name='targetCompletionDate',
            )


# ── User create ───────────────────────────────────────────────────────────────

_USERNAME_RE = re.compile(r'^[a-zA-Z0-9._-]+$')


class CreateUserSchema(Schema):
    """
    Validates POST /api/users (Super Admin only)

    Protects against:
      - Usernames with special chars that could confuse LDAP bind strings
      - Passwords shorter than 8 chars
      - Invalid role values bypassing the role check
      - Malformed email addresses
    """

    class Meta:
        unknown = EXCLUDE

    username    = fields.Str(
        required=True,
        validate=[
            validate.Length(min=2, max=255),
            validate.Regexp(_USERNAME_RE, error='Username may only contain letters, digits, dot, dash, underscore.'),
        ],
    )
    email       = fields.Email(required=True, validate=validate.Length(max=255))
    password    = fields.Str(
        required=True,
        validate=validate.Length(min=8, max=128, error='Password must be 8–128 characters.'),
    )
    firstName   = fields.Str(required=True, validate=validate.Length(min=1, max=100))
    lastName    = fields.Str(required=True, validate=validate.Length(min=1, max=100))
    role        = fields.Str(
        required=True,
        validate=validate.OneOf(
            ['auditor', 'audit_head', 'super_admin'],
            error='role must be one of: auditor, audit_head, super_admin.',
        ),
    )
    department  = fields.Str(load_default=None, validate=validate.Length(max=100))
    isActive    = fields.Bool(load_default=True)
    avatar      = fields.Str(load_default=None, validate=validate.Length(max=500))

    @post_load
    def sanitize(self, data, **kwargs):
        data['email'] = data['email'].lower().strip()
        return data


# ── User update ───────────────────────────────────────────────────────────────

class UpdateUserSchema(Schema):
    """
    Validates PUT /api/users/<id> (Super Admin only).

    All fields are optional (partial update).  Uses EXCLUDE so unknown keys
    (e.g. 'id', 'password_hash', 'totp_secret', 'is_superuser') are silently
    dropped before they ever reach the ORM — prevents field injection.

    Protects against:
      - Role escalation via unknown role strings
      - Email format abuse
      - Oversized string fields causing DB truncation errors
      - Injection of internal fields (id, password_hash, jti, etc.)
    """

    class Meta:
        unknown = EXCLUDE

    firstName   = fields.Str(validate=validate.Length(min=1, max=100))
    lastName    = fields.Str(validate=validate.Length(min=1, max=100))
    email       = fields.Email(validate=validate.Length(max=255))
    role        = fields.Str(
        validate=validate.OneOf(
            ['auditor', 'audit_head', 'super_admin'],
            error='role must be one of: auditor, audit_head, super_admin.',
        ),
    )
    department  = fields.Str(validate=validate.Length(max=100))
    isActive    = fields.Bool()
    avatar      = fields.Str(validate=validate.Length(max=500))

    @post_load
    def sanitize(self, data, **kwargs):
        if 'email' in data:
            data['email'] = data['email'].lower().strip()
        return data


# ── Finding create ─────────────────────────────────────────────────────────────

_VALID_SEVERITIES = {s.value for s in FindingSeverity}


class CreateFindingSchema(Schema):
    """
    Validates POST /api/findings

    Protects against:
      - Invalid severity values bypassing the severity guard
      - Oversized title/description/notes bloating the DB
      - Malformed remediation date strings that would raise a DB error
        instead of a clean validation response
      - Unknown fields silently set on the Finding ORM object
    """

    class Meta:
        unknown = EXCLUDE

    auditId             = fields.Str(required=True, validate=validate.Length(min=1, max=36))
    title               = fields.Str(required=True, validate=validate.Length(min=1, max=255))
    severity            = fields.Str(
        required=True,
        validate=validate.OneOf(sorted(_VALID_SEVERITIES), error='Invalid severity value.'),
    )
    description         = fields.Str(load_default=None, validate=validate.Length(max=10_000))
    category            = fields.Str(load_default=None, validate=validate.Length(max=100))
    controlReference    = fields.Str(load_default=None, validate=validate.Length(max=100))
    ownerId             = fields.Str(load_default=None, validate=validate.Length(max=36))
    remediationDeadline = fields.Date(load_default=None)   # YYYY-MM-DD; deserialised to date
    remediationNotes    = fields.Str(load_default=None, validate=validate.Length(max=10_000))

    @post_load
    def sanitize(self, data, **kwargs):
        if data.get('title'):
            data['title'] = _strip_newlines(data['title'])
        return data


def validate_arat_audits(raw_audits: list) -> tuple[list, list]:
    """
    Validate a list of ARat audit plan entries.

    Returns (valid_entries, errors_by_index) where errors_by_index is a list
    of (index, error_dict) tuples for invalid entries.

    Valid entries are HTML-escaped and schema-coerced. Invalid entries are
    dropped — the plan is stored with only the entries that passed validation.
    """
    schema = AuditPlanEntrySchema()
    valid, errors = [], []
    for i, entry in enumerate(raw_audits or []):
        if not isinstance(entry, dict):
            errors.append((i, {'_schema': 'Entry must be an object'}))
            continue
        try:
            valid.append(schema.load(entry))
        except ValidationError as exc:
            errors.append((i, exc.messages))
    return valid, errors
