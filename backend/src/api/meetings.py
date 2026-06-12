"""
Meetings API endpoints
 Handles meeting minutes, management responses, and approval workflow
"""
import logging
import os
from flask import Blueprint, request, jsonify, g
from datetime import datetime
from ..models import db, Meeting, Approval, Audit, User
from ..middleware.auth import require_auth
from ..constants import MeetingType, ApprovalStatus, AuditStage, UserRole
from .access import audit_access_denied, can_access_audit
from ._helpers import api_error
from sqlalchemy.exc import IntegrityError

logger = logging.getLogger(__name__)

meetings_bp = Blueprint('meetings', __name__)

_ALLOWED_AUDIO_EXTENSIONS = frozenset({
    '.aac', '.aiff', '.flac', '.m4a', '.mp3', '.ogg', '.opus', '.wav', '.webm',
})
_MEETING_APPROVER_ROLES = frozenset({UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN})


def _live_meeting(meeting_id):
    meeting = db.session.get(Meeting, meeting_id)
    if not meeting or meeting.deleted_at is not None:
        return None
    return meeting


def _approval_state(audit, approvals):
    approver_ids = {a.approver_id for a in approvals}
    required_ids = {uid for uid in (audit.assigned_to, audit.created_by) if uid}
    has_required = len(required_ids) == 2 and required_ids.issubset(approver_ids)
    return {
        'approver_ids': list(approver_ids),
        'required_ids': required_ids,
        'auditor_approved': bool(audit.assigned_to and audit.assigned_to in approver_ids),
        'created_by_approved': bool(audit.created_by and audit.created_by in approver_ids),
        'has_required': has_required,
        'received': len(required_ids.intersection(approver_ids)),
    }


def _is_meeting_approver(user) -> bool:
    return user.role in _MEETING_APPROVER_ROLES


def _can_modify_meeting(user, meeting) -> bool:
    if meeting.status == 'approved':
        return False
    return (
        user.role in _MEETING_APPROVER_ROLES
        or meeting.created_by == user.id
    )


@meetings_bp.route('', methods=['GET'])
@require_auth
def list_meetings():
    """List meetings for an audit"""
    audit_id = request.args.get('audit_id')
    if not audit_id:
        return jsonify({'error': 'audit_id is required'}), 400
    audit = db.session.get(Audit, audit_id)
    if not audit or audit.deleted_at is not None:
        return jsonify({'error': 'Audit not found'}), 404
    if not can_access_audit(g.current_user, audit):
        return audit_access_denied()

    meetings = Meeting.query.filter(
        Meeting.audit_id == audit_id,
        Meeting.deleted_at.is_(None),
    ).order_by(Meeting.meeting_date.desc()).all()

    return jsonify({
        'meetings': [m.to_dict() for m in meetings]
    })


@meetings_bp.route('', methods=['POST'])
@require_auth
def create_meeting():
    """Create a new meeting record"""
    data = request.get_json(silent=True) or {}
    
    audit_id = data.get('audit_id')
    meeting_type = data.get('meeting_type')
    title = data.get('title')
    
    if not all([audit_id, meeting_type, title]):
        return jsonify({'error': 'audit_id, meeting_type, and title are required'}), 400

    if meeting_type not in MeetingType.values():
        return jsonify({'error': f'Invalid meeting_type. Must be one of: {MeetingType.values()}'}), 400

    audit = db.session.get(Audit, audit_id)
    if not audit or audit.deleted_at is not None:
        return jsonify({'error': 'Audit not found'}), 404
    if not can_access_audit(g.current_user, audit):
        return audit_access_denied()

    meeting = Meeting(
        audit_id=audit_id,
        meeting_type=meeting_type,
        title=title,
        minutes=data.get('minutes'),
        management_response=data.get('management_response'),
        responses_json=data.get('responses_json'),
        created_by=g.current_user.id,
        meeting_date=datetime.fromisoformat(data['meeting_date']) if data.get('meeting_date') else datetime.utcnow()
    )
    
    db.session.add(meeting)
    db.session.commit()
    
    return jsonify({'meeting': meeting.to_dict()}), 201


@meetings_bp.route('/<meeting_id>', methods=['GET'])
@require_auth
def get_meeting(meeting_id):
    """Get a single meeting"""
    meeting = _live_meeting(meeting_id)
    if not meeting:
        return jsonify({'error': 'Meeting not found'}), 404
    if not can_access_audit(g.current_user, meeting.audit):
        return audit_access_denied()
    
    return jsonify({'meeting': meeting.to_dict(include_details=True)})


@meetings_bp.route('/<meeting_id>', methods=['PUT'])
@require_auth
def update_meeting(meeting_id):
    """Update a meeting"""
    meeting = _live_meeting(meeting_id)
    if not meeting:
        return jsonify({'error': 'Meeting not found'}), 404
    if not can_access_audit(g.current_user, meeting.audit):
        return audit_access_denied()
    if meeting.status == 'approved':
        return jsonify({'error': 'Approved meeting minutes cannot be modified'}), 403
    if not _can_modify_meeting(g.current_user, meeting):
        return jsonify({'error': 'Only meeting creators, audit heads, or super admins can modify meeting minutes'}), 403

    data = request.get_json(silent=True) or {}
    
    if 'title' in data:
        meeting.title = data['title']
    if 'minutes' in data:
        meeting.minutes = data['minutes']
    if 'management_response' in data:
        meeting.management_response = data['management_response']
    if 'responses_json' in data:
        meeting.responses_json = data['responses_json']
    if 'meeting_date' in data:
        meeting.meeting_date = datetime.fromisoformat(data['meeting_date']) if data['meeting_date'] else meeting.meeting_date
    
    meeting.updated_at = datetime.utcnow()
    db.session.commit()
    
    return jsonify({'meeting': meeting.to_dict()})


@meetings_bp.route('/<meeting_id>', methods=['DELETE'])
@require_auth
def delete_meeting(meeting_id):
    """Soft delete a meeting"""
    meeting = _live_meeting(meeting_id)
    if not meeting:
        return jsonify({'error': 'Meeting not found'}), 404
    if not can_access_audit(g.current_user, meeting.audit):
        return audit_access_denied()
    if meeting.status == 'approved':
        return jsonify({'error': 'Approved meeting minutes cannot be deleted'}), 403
    if not _can_modify_meeting(g.current_user, meeting):
        return jsonify({'error': 'Only meeting creators, audit heads, or super admins can delete meeting minutes'}), 403

    meeting.deleted_at = datetime.utcnow()
    db.session.commit()
    
    return jsonify({'message': 'Meeting deleted'})


@meetings_bp.route('/types', methods=['GET'])
@require_auth
def list_meeting_types():
    """List all meeting types"""
    return jsonify({'meeting_types': MeetingType.values()})


# ── Approvals Endpoints ─────────────────────────────────────────────────────


@meetings_bp.route('/approvals', methods=['GET'])
@require_auth
def list_approvals():
    """List approvals for an audit"""
    audit_id = request.args.get('audit_id')
    stage = request.args.get('stage')
    
    if not audit_id:
        return jsonify({'error': 'audit_id is required'}), 400
    audit = db.session.get(Audit, audit_id)
    if not audit or audit.deleted_at is not None:
        return jsonify({'error': 'Audit not found'}), 404
    if not can_access_audit(g.current_user, audit):
        return audit_access_denied()

    query = Approval.query.filter_by(audit_id=audit_id)
    if stage:
        query = query.filter_by(stage=stage)
    
    approvals = query.order_by(Approval.created_at.desc()).all()
    
    return jsonify({
        'approvals': [a.to_dict() for a in approvals]
    })


@meetings_bp.route('/approvals', methods=['POST'])
@require_auth
def create_approval():
    """Create an approval record (initial request)"""
    data = request.get_json(silent=True) or {}
    
    audit_id = data.get('audit_id')
    stage = data.get('stage')
    approver_id = data.get('approver_id')
    
    if not all([audit_id, stage, approver_id]):
        return jsonify({'error': 'audit_id, stage, and approver_id are required'}), 400

    if stage not in AuditStage.values():
        return jsonify({'error': f'Invalid stage. Must be one of: {AuditStage.values()}'}), 400

    audit = db.session.get(Audit, audit_id)
    if not audit or audit.deleted_at is not None:
        return jsonify({'error': 'Audit not found'}), 404
    if not can_access_audit(g.current_user, audit):
        return audit_access_denied()
    required_approvers = {uid for uid in (audit.assigned_to, audit.created_by) if uid}
    if approver_id not in required_approvers:
        return jsonify({'error': 'Approver must be assigned to the audit approval workflow'}), 400
    if approver_id == g.current_user.id:
        return jsonify({'error': 'Approvers cannot create approval records for themselves'}), 403

    approval = Approval(
        audit_id=audit_id,
        stage=stage,
        approver_id=approver_id,
        status=ApprovalStatus.PENDING,
        comments=data.get('comments')
    )
    
    try:
        db.session.add(approval)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({'error': 'You have already submitted an approval for this stage'}), 409
    
    return jsonify({'approval': approval.to_dict()}), 201


@meetings_bp.route('/approvals/<approval_id>', methods=['POST'])
@require_auth
def respond_approval(approval_id):
    """Respond to an approval (approve or reject)"""
    approval = db.session.get(Approval, approval_id)
    if not approval or not approval.audit or approval.audit.deleted_at is not None:
        return jsonify({'error': 'Approval not found'}), 404
    if not can_access_audit(g.current_user, approval.audit):
        return audit_access_denied()
    if approval.approver_id != g.current_user.id and g.current_user.role != UserRole.SUPER_ADMIN:
        return jsonify({'error': 'Only the assigned approver can respond to this approval'}), 403

    data = request.get_json(silent=True) or {}
    action = data.get('action')
    
    if action not in ['approve', 'reject']:
        return jsonify({'error': 'action must be "approve" or "reject"'}), 400

    if action == 'approve':
        approval.status = ApprovalStatus.APPROVED
        approval.approved_at = datetime.utcnow()
    else:
        approval.status = ApprovalStatus.REJECTED
        approval.approved_at = datetime.utcnow()
    
    approval.comments = data.get('comments', approval.comments)
    db.session.commit()
    
    return jsonify({'approval': approval.to_dict()})


@meetings_bp.route('/approvals/check/<audit_id>/<stage>', methods=['GET'])
@require_auth
def check_stage_approval(audit_id, stage):
    """Check if a stage has required dual approvals"""
    audit = db.session.get(Audit, audit_id)
    if not audit or audit.deleted_at is not None:
        return jsonify({'error': 'Audit not found'}), 404
    if not can_access_audit(g.current_user, audit):
        return audit_access_denied()

    approvals = Approval.query.filter_by(
        audit_id=audit_id,
        stage=stage,
        status=ApprovalStatus.APPROVED
    ).all()
    
    state = _approval_state(audit, approvals)

    return jsonify({
        'stage': stage,
        'hasRequiredApprovals': state['has_required'],
        'approverIds': state['approver_ids'],
        'auditorApproved': state['auditor_approved'],
        'createdByApproved': state['created_by_approved'],
        'approvalsRequired': 2,
        'approvalsReceived': state['received'],
    })


@meetings_bp.route('/approvals/stages', methods=['GET'])
@require_auth
def list_stages():
    """List all audit stages"""
    return jsonify({'stages': AuditStage.values()})


@meetings_bp.route('/approvals/check/<audit_id>/<stage>', methods=['POST'])
@require_auth
def advance_stage(audit_id, stage):
    """
    Advance audit to next stage when dual approvals are received.
    Called after both Auditor + Audit Head approve a stage.
    """
    from ..constants import AuditStatus, AuditStage
    
    audit = (
        Audit.query
        .filter(Audit.id == audit_id, Audit.deleted_at.is_(None))
        .with_for_update()
        .first()
    )
    if not audit:
        return jsonify({'error': 'Audit not found'}), 404
    if not can_access_audit(g.current_user, audit):
        return audit_access_denied()
    
    approvals = (
        Approval.query
        .filter_by(
            audit_id=audit_id,
            stage=stage,
            status=ApprovalStatus.APPROVED
        )
        .with_for_update()
        .all()
    )
    
    state = _approval_state(audit, approvals)
    
    if not state['has_required']:
        return jsonify({
            'error': 'Dual approvals not yet received',
            'auditorApproved': state['auditor_approved'],
            'createdByApproved': state['created_by_approved'],
        }), 400
    
    stage_to_status = {
        AuditStage.PRE_SCOPING: AuditStatus.PLANNING,
        AuditStage.PRE_ENGAGEMENT: AuditStatus.PLANNING,
        AuditStage.DOCUMENT_REQUEST: AuditStatus.PLANNING,
        AuditStage.KICKOFF: AuditStatus.FIELDWORK,
        AuditStage.FIELDWORK: AuditStatus.FIELDWORK,
        AuditStage.FINDINGS: AuditStatus.REPORTING,
        AuditStage.DISCUSSIONS: AuditStatus.REPORTING,
        AuditStage.REPORT: AuditStatus.REPORTING,
        AuditStage.ECAP: AuditStatus.COMPLETED,
        AuditStage.COMPLETED: AuditStatus.COMPLETED,
    }
    
    new_status = stage_to_status.get(stage, audit.status)
    audit.status = new_status
    
    stage_to_progress = {
        AuditStage.PRE_SCOPING: 10,
        AuditStage.PRE_ENGAGEMENT: 20,
        AuditStage.DOCUMENT_REQUEST: 30,
        AuditStage.KICKOFF: 40,
        AuditStage.FIELDWORK: 60,
        AuditStage.FINDINGS: 75,
        AuditStage.DISCUSSIONS: 80,
        AuditStage.REPORT: 90,
        AuditStage.ECAP: 95,
        AuditStage.COMPLETED: 100,
    }
    audit.progress = stage_to_progress.get(stage, audit.progress)
    
    if stage == AuditStage.COMPLETED:
        audit.actual_completion_date = datetime.utcnow()
        
        try:
            from ..services.learning_service import LearningService
            LearningService.push_to_all(audit_id)
            logger.info(f'Learning insights synced for audit {audit_id}')
        except Exception as e:
            logger.warning(f'Failed to sync learning insights: {e}')
    
    audit.updated_at = datetime.utcnow()
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': f'Audit advanced to {new_status}',
        'newStatus': new_status,
        'progress': audit.progress,
    })


# ── Approval Notifications ─────────────────────────────────────────────────


@meetings_bp.route('/approvals/notify/<audit_id>/<stage>', methods=['POST'])
@require_auth
def notify_approval_needed(audit_id, stage):
    """
    Notify relevant users that approval is needed for a stage.
    Sends email to auditor and audit head.
    """
    from ..models import User
    from ..services.email_service import EmailService
    
    audit = db.session.get(Audit, audit_id)
    if not audit or audit.deleted_at is not None:
        return jsonify({'error': 'Audit not found'}), 404
    if not can_access_audit(g.current_user, audit):
        return audit_access_denied()
    
    approvals = Approval.query.filter_by(
        audit_id=audit_id,
        stage=stage,
        status=ApprovalStatus.PENDING
    ).all()
    
    pending_approvers = [a.approver_id for a in approvals]
    required_approvers = []
    
    if audit.assigned_to and audit.assigned_to not in pending_approvers:
        required_approvers.append(audit.assigned_to)
    if audit.created_by and audit.created_by not in pending_approvers:
        required_approvers.append(audit.created_by)
    
    sent_count = 0
    for approver_id in required_approvers:
        user = db.session.get(User, approver_id)
        if user and user.email:
            try:
                EmailService.send_approval_request(user, audit, stage)
                sent_count += 1
            except Exception as e:
                logger.warning(f'Failed to send approval notification: {e}')
    
    return jsonify({
        'success': True,
        'message': f'Approval notifications sent to {sent_count} approvers',
        'approversNotified': required_approvers,
    })


# ── Audio Transcription ─────────────────────────────────────────────────────


@meetings_bp.route('/<meeting_id>/transcribe', methods=['POST'])
@require_auth
def transcribe_meeting_audio(meeting_id):
    """
    Upload audio file and transcribe to meeting minutes.
    
    Upload: multipart/form-data with 'audio' file field
    Or URL: JSON body with 'audio_url'
    
    Response:
        {
            "success": true,
            "transcription": "...",
            "language": "en",
            "duration": 123.45
        }
    """
    meeting = _live_meeting(meeting_id)
    if not meeting:
        return jsonify({'error': 'Meeting not found'}), 404
    if not can_access_audit(g.current_user, meeting.audit):
        return audit_access_denied()
    
    audio_file = request.files.get('audio')
    audio_url = request.form.get('audio_url')
    language = request.form.get('language')
    
    if not audio_file and not audio_url:
        return jsonify({'error': 'audio file or audio_url is required'}), 400
    
    try:
        from ..services.transcription_service import TranscriptionService
        
        if audio_file:
            import tempfile
            
            suffix = os.path.splitext(audio_file.filename or '')[1].lower()
            if suffix not in _ALLOWED_AUDIO_EXTENSIONS:
                return jsonify({'error': 'Unsupported audio file type'}), 400
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as f:
                audio_file.save(f.name)
                temp_path = f.name
            
            result = TranscriptionService.transcribe_audio(temp_path, language=language)
            
            os.unlink(temp_path)
        else:
            result = TranscriptionService.transcribe_from_url(audio_url, language=language)
        
        if not result.get('success'):
            return jsonify(result), result.get('status_code', 500)
        
        transcription = result['text']
        
        existing_minutes = meeting.minutes or ''
        if existing_minutes:
            meeting.minutes = existing_minutes + '\n\n--- Transcription ---\n' + transcription
        else:
            meeting.minutes = transcription
        
        meeting.updated_at = datetime.utcnow()
        db.session.commit()
        
        return jsonify({
            'success': True,
            'meeting_id': meeting_id,
            'transcription': transcription,
            'language': result.get('language'),
            'duration': result.get('duration'),
            'minutes_updated': True,
        })
        
    except Exception as e:
        body, status = api_error(e, 'Transcription failed')
        return jsonify({'success': False, 'error': body['error']}), status


@meetings_bp.route('/<meeting_id>/transcribe-url', methods=['POST'])
@require_auth
def transcribe_from_url(meeting_id):
    """
    Transcribe audio from URL (for remote audio files).
    """
    meeting = _live_meeting(meeting_id)
    if not meeting:
        return jsonify({'error': 'Meeting not found'}), 404
    if not can_access_audit(g.current_user, meeting.audit):
        return audit_access_denied()
    
    data = request.get_json(silent=True) or {}
    audio_url = data.get('audio_url')
    language = data.get('language')
    
    if not audio_url:
        return jsonify({'error': 'audio_url is required'}), 400
    
    try:
        from ..services.transcription_service import TranscriptionService
        
        result = TranscriptionService.transcribe_from_url(audio_url, language=language)
        
        if not result.get('success'):
            return jsonify(result), result.get('status_code', 500)
        
        transcription = result['text']
        
        existing_minutes = meeting.minutes or ''
        if existing_minutes:
            meeting.minutes = existing_minutes + '\n\n--- Transcription ---\n' + transcription
        else:
            meeting.minutes = transcription
        
        meeting.updated_at = datetime.utcnow()
        db.session.commit()
        
        return jsonify({
            'success': True,
            'meeting_id': meeting_id,
            'transcription': transcription,
            'language': result.get('language'),
            'duration': result.get('duration'),
        })
        
    except Exception as e:
        body, status = api_error(e, 'URL transcription failed')
        return jsonify({'success': False, 'error': body['error']}), status


@meetings_bp.route('/<meeting_id>/approve', methods=['POST'])
@require_auth
def approve_meeting(meeting_id):
    """Approve meeting minutes."""
    meeting = _live_meeting(meeting_id)
    if not meeting:
        return jsonify({'error': 'Meeting not found'}), 404
    if not can_access_audit(g.current_user, meeting.audit):
        return audit_access_denied()
    if not _is_meeting_approver(g.current_user):
        return jsonify({'error': 'Only audit heads or super admins can approve meeting minutes'}), 403
    if meeting.created_by == g.current_user.id and g.current_user.role != UserRole.SUPER_ADMIN:
        return jsonify({'error': 'Meeting creators cannot approve their own minutes'}), 403

    data = request.get_json(silent=True) or {}
    meeting.status = 'approved'
    meeting.updated_at = datetime.utcnow()
    db.session.commit()
    return jsonify({'success': True, 'meeting_id': meeting_id, 'status': 'approved'}), 200


@meetings_bp.route('/<meeting_id>/reject', methods=['POST'])
@require_auth
def reject_meeting(meeting_id):
    """Reject meeting minutes."""
    meeting = _live_meeting(meeting_id)
    if not meeting:
        return jsonify({'error': 'Meeting not found'}), 404
    if not can_access_audit(g.current_user, meeting.audit):
        return audit_access_denied()
    if not _is_meeting_approver(g.current_user):
        return jsonify({'error': 'Only audit heads or super admins can reject meeting minutes'}), 403
    if meeting.created_by == g.current_user.id and g.current_user.role != UserRole.SUPER_ADMIN:
        return jsonify({'error': 'Meeting creators cannot reject their own minutes'}), 403

    data = request.get_json(silent=True) or {}
    meeting.status = 'rejected'
    meeting.updated_at = datetime.utcnow()
    db.session.commit()
    return jsonify({'success': True, 'meeting_id': meeting_id, 'status': 'rejected'}), 200
