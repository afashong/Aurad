"""
User Management API endpoints (Super Admin only)
"""
import hashlib
from datetime import datetime, timezone
from flask import Blueprint, request, jsonify, g
from sqlalchemy.exc import IntegrityError
from ..models import User, db
from ..models.audit import Audit
from ..models.report import Report
from ..models.finding import Finding
from ..models.report_template import ReportTemplate
from ..models.role_permission import RolePermission
from ..middleware.auth import require_auth, require_role, log_api_access
from ..extensions import limiter
from ..constants import UserRole
from ._helpers import api_error, safe_int
from ..schemas import CreateUserSchema, UpdateUserSchema


users_bp = Blueprint('users', __name__)


@users_bp.route('/team', methods=['GET'])
@require_auth
def get_team():
    """
    Get department colleagues for the current user.
    Available to all authenticated users.
    Returns active users in the same department, excluding self.
    Status is inferred from last_login recency.
    """
    user = g.current_user

    if not user.department:
        return jsonify({'users': []}), 200

    teammates = (
        User.query
        .filter(
            User.department == user.department,
            User.id != user.id,
            User.is_active == True,
        )
        .order_by(User.last_login.desc())
        .limit(10)
        .all()
    )

    def infer_status(u):
        if not u.last_login:
            return 'away'
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        mins = (now - u.last_login).total_seconds() / 60
        if mins < 30:
            return 'available'
        if mins < 120:
            return 'busy'
        return 'away'

    result = []
    for teammate in teammates:
        d = teammate.to_dict()
        d['status'] = infer_status(teammate)
        result.append(d)

    return jsonify({'users': result}), 200


@users_bp.route('', methods=['GET'])
@require_role([UserRole.SUPER_ADMIN])
def get_users():
    """
    Get all users (Super Admin only)

    Query parameters:
        - role: Filter by role
        - department: Filter by department
        - is_active: Filter by active status (true/false)
        - page: Page number
        - limit: Items per page
    """
    # Parse query parameters
    role = request.args.get('role')
    department = request.args.get('department')
    is_active = request.args.get('is_active')
    page = safe_int(request.args.get('page'), default=1, min_val=1)
    limit = safe_int(request.args.get('limit'), default=20, min_val=1, max_val=100)

    # Base query
    query = User.query

    # Apply filters
    if role:
        query = query.filter_by(role=role)
    if department:
        query = query.filter_by(department=department)
    if is_active is not None:
        query = query.filter_by(is_active=is_active.lower() == 'true')

    # Get total count
    total = query.count()

    # Paginate
    users = query.order_by(User.created_at.desc())\
        .offset((page - 1) * limit)\
        .limit(limit)\
        .all()

    # Log access
    log_api_access(
        resource_type='users',
        action='list',
        success=True,
        details={'count': len(users)}
    )

    return jsonify({
        'users': [user.to_dict() for user in users],
        'total': total,
        'page': page,
        'limit': limit
    }), 200


@users_bp.route('/<user_id>', methods=['GET'])
@require_role([UserRole.SUPER_ADMIN])
def get_user(user_id):
    """Get user by ID (Super Admin only)"""
    user = db.session.get(User, user_id)

    if not user:
        return jsonify({'error': 'User not found'}), 404

    # Log access
    log_api_access(
        resource_type='users',
        resource_id=user_id,
        action='read',
        success=True
    )

    return jsonify(user.to_dict()), 200


@users_bp.route('', methods=['POST'])
@limiter.limit("10 per minute")
@require_role([UserRole.SUPER_ADMIN])
def create_user():
    """
    Create new user (Super Admin only)

    Request body:
        {
            "username": "john.doe",
            "email": "john.doe@ecobank.com",
            "password": "temporary_password",
            "firstName": "John",
            "lastName": "Doe",
            "role": "auditor",
            "department": "Internal Audit"
        }
    """
    raw = request.get_json()
    if not raw:
        return jsonify({'error': 'Request body is required'}), 400

    from marshmallow import ValidationError as _VE
    try:
        data = CreateUserSchema().load(raw)
    except _VE as exc:
        return jsonify({'error': 'Validation failed', 'details': exc.messages}), 422

    try:
        # Check if username already exists
        existing = User.query.filter_by(username=data['username']).first()
        if existing:
            return jsonify({'error': 'Username already exists'}), 400

        # Create user
        user = User(
            username=data['username'],
            email=data['email'],
            first_name=data['firstName'],
            last_name=data['lastName'],
            role=data['role'],
            department=data.get('department'),
            is_active=data.get('isActive', True),
            avatar=data.get('avatar')
        )

        # Set password
        user.set_password(data['password'])

        db.session.add(user)
        db.session.commit()

        # Log creation
        log_api_access(
            resource_type='users',
            resource_id=user.id,
            action='create',
            success=True,
            details={'username': user.username, 'role': user.role}
        )

        return jsonify(user.to_dict()), 201

    except Exception as e:
        db.session.rollback()
        body, status = api_error(e, 'Failed to create user'); return jsonify(body), status  # Fixes: S5


@users_bp.route('/<user_id>', methods=['PUT'])
@require_role([UserRole.SUPER_ADMIN])
def update_user(user_id):
    """
    Update user (Super Admin only)

    Request body:
        {
            "firstName": "John",
            "lastName": "Doe",
            "role": "audit_head",
            "department": "Internal Audit",
            "isActive": true
        }
    """
    user = db.session.get(User, user_id)

    if not user:
        return jsonify({'error': 'User not found'}), 404
    if user.erased_at is not None:
        return jsonify({'error': 'Erased users cannot be updated'}), 409

    from marshmallow import ValidationError as _VE
    raw = request.get_json()
    if not raw:
        return jsonify({'error': 'Request body is required'}), 400

    try:
        data = UpdateUserSchema().load(raw)
    except _VE as exc:
        return jsonify({'error': 'Validation failed', 'details': exc.messages}), 422

    try:
        if 'firstName' in data:
            user.first_name = data['firstName']
        if 'lastName' in data:
            user.last_name = data['lastName']
        if 'email' in data:
            user.email = data['email']
        if 'role' in data:
            user.role = data['role']
        if 'department' in data:
            user.department = data['department']
        if 'isActive' in data:
            user.is_active = data['isActive']
        if 'avatar' in data:
            user.avatar = data['avatar']

        db.session.commit()

        # Log update
        log_api_access(
            resource_type='users',
            resource_id=user_id,
            action='update',
            success=True
        )

        return jsonify(user.to_dict()), 200

    except Exception as e:
        db.session.rollback()
        body, status = api_error(e, 'Failed to update user'); return jsonify(body), status  # Fixes: S5


@users_bp.route('/<user_id>', methods=['DELETE'])
@require_role([UserRole.SUPER_ADMIN])
def delete_user(user_id):
    """Delete user (Super Admin only)"""
    current_user = g.current_user

    # Prevent self-deletion
    if user_id == current_user.id:
        return jsonify({'error': 'You cannot delete your own account'}), 400

    user = db.session.get(User, user_id)

    if not user:
        return jsonify({'error': 'User not found'}), 404
    if user.erased_at is not None:
        return jsonify({'error': 'Erased users cannot be activated'}), 409

    try:
        username = user.username

        # Nullify nullable FK references so the DELETE doesn't hit constraint
        # violations in PostgreSQL. Non-nullable FKs (reports.created_by,
        # findings.created_by) are intentionally left â€” the records survive
        # without an active owner. If those constraints block deletion,
        # the IntegrityError below returns a clear 409.
        Audit.query.filter_by(assigned_to=user.id).update({'assigned_to': None})
        Audit.query.filter_by(created_by=user.id).update({'created_by': None})
        Report.query.filter_by(approved_by=user.id).update({'approved_by': None})
        ReportTemplate.query.filter_by(created_by=user.id).update({'created_by': None})
        Finding.query.filter_by(owner_id=user.id).update({'owner_id': None})
        db.session.flush()

        db.session.delete(user)
        db.session.commit()

        # Log deletion
        log_api_access(
            resource_type='users',
            resource_id=user_id,
            action='delete',
            success=True,
            details={'username': username}
        )

        return jsonify({'message': 'User deleted successfully'}), 200

    except IntegrityError:
        db.session.rollback()
        return jsonify({
            'error': 'Cannot delete user â€” they have linked records (reports or findings) that must be reassigned first.'
        }), 409
    except Exception as e:
        db.session.rollback()
        body, status = api_error(e, 'Failed to delete user'); return jsonify(body), status  # Fixes: S5


@users_bp.route('/<user_id>/deactivate', methods=['POST'])
@require_role([UserRole.SUPER_ADMIN])
def deactivate_user(user_id):
    """Deactivate user account (Super Admin only)"""
    current_user = g.current_user

    # Prevent self-deactivation
    if user_id == current_user.id:
        return jsonify({'error': 'You cannot deactivate your own account'}), 400

    user = db.session.get(User, user_id)

    if not user:
        return jsonify({'error': 'User not found'}), 404
    if user.erased_at is not None:
        return jsonify({'error': 'Erased users cannot be activated'}), 409

    try:
        user.is_active = False
        db.session.commit()

        # Log deactivation
        log_api_access(
            resource_type='users',
            resource_id=user_id,
            action='deactivate',
            success=True
        )

        return jsonify({
            'message': 'User deactivated successfully',
            'user': user.to_dict()
        }), 200

    except Exception as e:
        db.session.rollback()
        body, status = api_error(e, 'Failed to deactivate user'); return jsonify(body), status  # Fixes: S5


@users_bp.route('/<user_id>/erase', methods=['POST'])
@require_role([UserRole.SUPER_ADMIN])
def erase_user(user_id):
    """Erase user PII while preserving audit trail references."""
    current_user = g.current_user
    if user_id == current_user.id:
        return jsonify({'error': 'You cannot erase your own account'}), 400

    user = db.session.get(User, user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404
    if user.erased_at is not None:
        return jsonify({'error': 'User has already been erased'}), 409

    data = request.get_json(silent=True) or {}
    if data.get('confirm') != 'ERASE':
        return jsonify({'error': 'confirm must be ERASE'}), 400

    try:
        original_username = user.username
        user.erase_personal_data()
        db.session.commit()

        log_api_access(
            resource_type='users',
            resource_id=user_id,
            action='erase',
            success=True,
            details={
                'erasedUserId': user_id,
                'previousUsernameHash': hashlib.sha256(original_username.encode()).hexdigest(),
            }
        )

        return jsonify({
            'message': 'User personal data erased successfully',
            'user': user.to_dict(),
        }), 200

    except Exception as e:
        db.session.rollback()
        body, status = api_error(e, 'Failed to erase user'); return jsonify(body), status


@users_bp.route('/<user_id>/activate', methods=['POST'])
@require_role([UserRole.SUPER_ADMIN])
def activate_user(user_id):
    """Activate user account (Super Admin only)"""
    user = db.session.get(User, user_id)

    if not user:
        return jsonify({'error': 'User not found'}), 404
    if user.erased_at is not None:
        return jsonify({'error': 'Erased users cannot be activated'}), 409

    try:
        user.is_active = True
        db.session.commit()

        # Log activation
        log_api_access(
            resource_type='users',
            resource_id=user_id,
            action='activate',
            success=True
        )

        return jsonify({
            'message': 'User activated successfully',
            'user': user.to_dict()
        }), 200

    except Exception as e:
        db.session.rollback()
        body, status = api_error(e, 'Failed to activate user'); return jsonify(body), status  # Fixes: S5


@users_bp.route('/<user_id>/reset-password', methods=['POST'])
@require_role([UserRole.SUPER_ADMIN])
def reset_password(user_id):
    """
    Reset user password (Super Admin only)

    Request body:
        {
            "newPassword": "new_temporary_password"
        }
    """
    user = db.session.get(User, user_id)

    if not user:
        return jsonify({'error': 'User not found'}), 404
    if user.erased_at is not None:
        return jsonify({'error': 'Erased users cannot have passwords reset'}), 409

    data = request.get_json()

    if not data or 'newPassword' not in data:
        return jsonify({'error': 'newPassword is required'}), 400

    try:
        user.set_password(data['newPassword'])
        db.session.commit()

        # Log password reset
        log_api_access(
            resource_type='users',
            resource_id=user_id,
            action='reset_password',
            success=True
        )

        return jsonify({'message': 'Password reset successfully'}), 200

    except Exception as e:
        db.session.rollback()
        body, status = api_error(e, 'Failed to reset password'); return jsonify(body), status  # Fixes: S5


@users_bp.route('/permissions', methods=['GET'])
@require_auth
def get_permissions():
    """
    Return the permission set for the current user's role.
    Used by the frontend to gate UI elements without per-endpoint round-trips.
    """
    user = g.current_user
    role_value = user.role.value if hasattr(user.role, 'value') else str(user.role)
    perms = RolePermission.query.filter_by(role=role_value).all()
    permissions = [
        {'resource': p.resource, 'action': p.action}
        for p in perms
    ]
    return jsonify({'role': role_value, 'permissions': permissions}), 200
