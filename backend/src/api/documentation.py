"""
Editable in-app documentation pages.

Authenticated users can read published documentation. Super admins can create,
update, publish/unpublish, and delete pages from the admin portal.
"""
from flask import Blueprint, jsonify, request, g
from sqlalchemy import or_

from ..constants import UserRole
from ..middleware.auth import require_auth, require_role, log_api_access
from ..models import DocumentationPage, db
from ..models.documentation_page import make_slug
from ._helpers import safe_int


documentation_bp = Blueprint('documentation', __name__)


DEFAULT_AURA_GUIDE = """# How to use AURA

## What AURA is for

AURA helps internal audit teams plan audits, manage evidence, run AI-assisted
analysis, track findings, prepare reports, and work with connected audit
satellite applications.

## Daily workflow

1. Open the dashboard to review active audits, compliance status, pending
   approvals, meetings, and overdue document requests.
2. Use Audits to create or open an audit engagement.
3. Add planning details, scope, objectives, assigned auditors, and target dates.
4. Use Meetings to record planning, fieldwork, and reporting discussions.
5. Use Evidence and Document Requests to collect, review, approve, or reject
   supporting documents.
6. Use Findings to draft, validate, resolve, and close audit issues.
7. Use Reports and Templates to generate management-ready audit reports.
8. Use Chat and AI workflows for controlled audit assistance over approved
   AURA knowledge and audit data.

## ADERM inside the AURA workflow

ADERM is the document and evidence repository connected to AURA. Use it when an
audit requires approved evidence, source documents, or document status updates.

- Push document requests from AURA when evidence is required.
- Review ADERM-approved documents from the linked audit record.
- Rejected documents should be corrected in ADERM and resubmitted.
- AURA ingests approved ADERM documents into the relevant audit collection for
  search and AI-assisted analysis.

## Good audit hygiene

- Keep audit scope and objectives specific.
- Attach evidence to the correct audit.
- Do not upload personal or unrelated files.
- Review AI-generated text before using it in formal audit work.
- Use approvals for key stage gates and final reports.
"""


def _is_admin():
    return getattr(g.current_user, 'role', None) == UserRole.SUPER_ADMIN


def _ensure_default_page():
    existing = DocumentationPage.query.filter_by(slug='how-to-use-aura').first()
    if existing:
        return existing

    page = DocumentationPage(
        slug='how-to-use-aura',
        title='How to use AURA',
        summary='User guide for the AURA web application and ADERM document workflow.',
        category='Getting Started',
        content=DEFAULT_AURA_GUIDE,
        display_order=1,
        is_published=True,
    )
    db.session.add(page)
    db.session.commit()
    return page


def _page_query():
    query = DocumentationPage.query
    if not _is_admin():
        query = query.filter(DocumentationPage.is_published.is_(True))
    return query


def _validate_payload(data, *, partial=False):
    errors = {}
    title = (data.get('title') or '').strip()
    content = (data.get('content') or '').strip()

    if not partial or 'title' in data:
        if not title:
            errors['title'] = 'Title is required'
        elif len(title) > 255:
            errors['title'] = 'Title must be 255 characters or fewer'

    if not partial or 'content' in data:
        if not content:
            errors['content'] = 'Content is required'
        elif len(content) > 100_000:
            errors['content'] = 'Content must be 100000 characters or fewer'

    if 'slug' in data and data.get('slug') and make_slug(data['slug']) != data['slug']:
        errors['slug'] = 'Slug may contain only lowercase letters, numbers, and hyphens'

    return errors


@documentation_bp.route('', methods=['GET'])
@require_auth
def list_pages():
    """List documentation pages for the in-app Documentation tab."""
    _ensure_default_page()

    search = (request.args.get('q') or '').strip()
    category = (request.args.get('category') or '').strip()
    include_content = request.args.get('include_content', 'false').lower() == 'true'
    page = safe_int(request.args.get('page'), default=1, min_val=1)
    limit = safe_int(request.args.get('limit'), default=50, min_val=1, max_val=100)

    query = _page_query()
    if category:
        query = query.filter(DocumentationPage.category == category)
    if search:
        pattern = f'%{search}%'
        query = query.filter(or_(
            DocumentationPage.title.ilike(pattern),
            DocumentationPage.summary.ilike(pattern),
            DocumentationPage.content.ilike(pattern),
        ))

    total = query.count()
    rows = (
        query
        .order_by(DocumentationPage.display_order.asc(), DocumentationPage.title.asc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )

    log_api_access(
        resource_type='documentation',
        action='list',
        success=True,
        details={'count': len(rows), 'search': bool(search), 'category': category or None},
    )
    return jsonify({
        'pages': [row.to_dict(include_content=include_content) for row in rows],
        'total': total,
        'page': page,
        'limit': limit,
    }), 200


@documentation_bp.route('/<slug>', methods=['GET'])
@require_auth
def get_page(slug):
    """Get one documentation page by slug."""
    _ensure_default_page()
    page = _page_query().filter_by(slug=slug).first()
    if not page:
        return jsonify({'error': 'Documentation page not found'}), 404

    log_api_access(
        resource_type='documentation',
        resource_id=page.id,
        action='read',
        success=True,
        details={'slug': slug},
    )
    return jsonify({'page': page.to_dict(include_content=True)}), 200


@documentation_bp.route('', methods=['POST'])
@require_role([UserRole.SUPER_ADMIN])
def create_page():
    """Create a documentation page. Super admin only."""
    data = request.get_json(silent=True) or {}
    errors = _validate_payload(data)
    if errors:
        return jsonify({'error': 'Validation failed', 'details': errors}), 422

    slug = data.get('slug') or make_slug(data['title'])
    if DocumentationPage.query.filter_by(slug=slug).first():
        return jsonify({'error': 'Documentation slug already exists'}), 409

    page = DocumentationPage(
        slug=slug,
        title=data['title'].strip(),
        summary=(data.get('summary') or '').strip() or None,
        category=(data.get('category') or 'General').strip()[:80] or 'General',
        content=data['content'].strip(),
        is_published=bool(data.get('isPublished', True)),
        display_order=safe_int(data.get('displayOrder'), default=100, min_val=0, max_val=10000),
        created_by=g.current_user.id,
        updated_by=g.current_user.id,
    )
    db.session.add(page)
    db.session.commit()

    log_api_access(
        resource_type='documentation',
        resource_id=page.id,
        action='create',
        success=True,
        details={'slug': page.slug},
    )
    return jsonify({'page': page.to_dict(include_content=True)}), 201


@documentation_bp.route('/<slug>', methods=['PUT', 'PATCH'])
@require_role([UserRole.SUPER_ADMIN])
def update_page(slug):
    """Update a documentation page. Super admin only."""
    page = DocumentationPage.query.filter_by(slug=slug).first()
    if not page:
        return jsonify({'error': 'Documentation page not found'}), 404

    data = request.get_json(silent=True) or {}
    errors = _validate_payload(data, partial=True)
    if errors:
        return jsonify({'error': 'Validation failed', 'details': errors}), 422

    if 'slug' in data and data.get('slug') and data['slug'] != page.slug:
        new_slug = data['slug']
        if DocumentationPage.query.filter(DocumentationPage.slug == new_slug, DocumentationPage.id != page.id).first():
            return jsonify({'error': 'Documentation slug already exists'}), 409
        page.slug = new_slug
    if 'title' in data:
        page.title = data['title'].strip()
    if 'summary' in data:
        page.summary = (data.get('summary') or '').strip() or None
    if 'category' in data:
        page.category = (data.get('category') or 'General').strip()[:80] or 'General'
    if 'content' in data:
        page.content = data['content'].strip()
    if 'isPublished' in data:
        page.is_published = bool(data['isPublished'])
    if 'displayOrder' in data:
        page.display_order = safe_int(data.get('displayOrder'), default=page.display_order, min_val=0, max_val=10000)
    page.updated_by = g.current_user.id

    db.session.commit()
    log_api_access(
        resource_type='documentation',
        resource_id=page.id,
        action='update',
        success=True,
        details={'slug': page.slug},
    )
    return jsonify({'page': page.to_dict(include_content=True)}), 200


@documentation_bp.route('/<slug>', methods=['DELETE'])
@require_role([UserRole.SUPER_ADMIN])
def delete_page(slug):
    """Delete a documentation page. Super admin only."""
    page = DocumentationPage.query.filter_by(slug=slug).first()
    if not page:
        return jsonify({'error': 'Documentation page not found'}), 404

    db.session.delete(page)
    db.session.commit()
    log_api_access(
        resource_type='documentation',
        resource_id=page.id,
        action='delete',
        success=True,
        details={'slug': slug},
    )
    return jsonify({'message': 'Documentation page deleted'}), 200
