"""
Meeting Streaming API
Real-time anomaly detection during meetings
"""
import logging
from flask import Blueprint, request, jsonify, g
from datetime import datetime
from ..models import Meeting, Audit, db
from ..middleware.auth import require_auth
from ..api.websocket import push_meeting_anomaly, push_meeting_update
from .access import audit_access_denied, can_access_audit

logger = logging.getLogger(__name__)

streaming_bp = Blueprint('streaming', __name__)


def _load_accessible_meeting(meeting_id):
    meeting = db.session.get(Meeting, meeting_id)
    if not meeting or meeting.deleted_at is not None:
        return None, None, (jsonify({'error': 'Meeting not found'}), 404)
    audit = db.session.get(Audit, meeting.audit_id)
    if not audit or audit.deleted_at is not None:
        return None, None, (jsonify({'error': 'Audit not found'}), 404)
    if not can_access_audit(g.current_user, audit):
        return None, None, audit_access_denied()
    return meeting, audit, None


@streaming_bp.route('/start/<meeting_id>', methods=['POST'])
@require_auth
def start_streaming(meeting_id):
    """
    Start real-time anomaly streaming for a meeting.
    
    Enables the AnomalyDetector to push anomalies to meeting participants.
    """
    meeting, audit, error = _load_accessible_meeting(meeting_id)
    if error:
        return error
    
    meeting_type = meeting.meeting_type
    
    push_meeting_update(meeting_id, {
        'status': 'streaming_started',
        'meeting_id': meeting_id,
        'meeting_type': meeting_type,
        'audit_code': audit.audit_code,
        'timestamp': datetime.utcnow().isoformat(),
    })
    
    return jsonify({
        'success': True,
        'meeting_id': meeting_id,
        'status': 'streaming_started',
        'meeting_type': meeting_type,
    })


@streaming_bp.route('/stop/<meeting_id>', methods=['POST'])
@require_auth
def stop_streaming(meeting_id):
    """Stop streaming for a meeting."""
    meeting, _, error = _load_accessible_meeting(meeting_id)
    if error:
        return error
    
    push_meeting_update(meeting_id, {
        'status': 'streaming_stopped',
        'meeting_id': meeting_id,
        'timestamp': datetime.utcnow().isoformat(),
    })
    
    return jsonify({
        'success': True,
        'meeting_id': meeting_id,
        'status': 'streaming_stopped',
    })


@streaming_bp.route('/trigger/<meeting_id>', methods=['POST'])
@require_auth
def trigger_anomaly_check(meeting_id):
    """
    Trigger immediate anomaly detection for meeting context.
    Useful during meetings to ask "what anomalies do you see?"
    """
    meeting, audit, error = _load_accessible_meeting(meeting_id)
    if error:
        return error
    
    push_meeting_update(meeting_id, {
        'status': 'analyzing',
        'message': 'Running anomaly detection...',
        'timestamp': datetime.utcnow().isoformat(),
    })
    
    try:
        from ..agents.anomaly_detector import AnomalyDetectorAgent
        
        agent = AnomalyDetectorAgent()
        
        context = {
            'audit_id': audit.id,
            'audit_type': audit.audit_type,
            'department': audit.department,
            'scope': audit.scope,
            'meeting_type': meeting.meeting_type,
            'minseverity': request.args.get('minseverity', 'medium'),
        }
        
        anomalies = agent.detect_for_audit(context)
        
        # Push each anomaly to meeting room
        for anomaly in anomalies:
            push_meeting_anomaly(meeting_id, {
                'anomaly': anomaly,
                'timestamp': datetime.utcnow().isoformat(),
            })
        
        push_meeting_update(meeting_id, {
            'status': 'analysis_complete',
            'anomaly_count': len(anomalies),
            'timestamp': datetime.utcnow().isoformat(),
        })
        
        return jsonify({
            'success': True,
            'meeting_id': meeting_id,
            'anomaly_count': len(anomalies),
            'anomalies': anomalies[:10],
        })
        
    except Exception:
        logger.exception('Anomaly detection failed')
        
        push_meeting_update(meeting_id, {
            'status': 'analysis_error',
            'error': 'Anomaly detection failed',
            'timestamp': datetime.utcnow().isoformat(),
        })
        
        return jsonify({
            'success': False,
            'error': 'Anomaly detection failed',
        })


@streaming_bp.route('/history/<meeting_id>', methods=['GET'])
@require_auth
def get_streaming_history(meeting_id):
    """Get anomaly detection history for a meeting."""
    meeting, _, error = _load_accessible_meeting(meeting_id)
    if error:
        return error
    
    # Get responses from meeting responses_json if any were captured
    history = meeting.responses_json or {}
    
    return jsonify({
        'success': True,
        'meeting_id': meeting_id,
        'history': history,
        'meeting_type': meeting.meeting_type,
    })


@streaming_bp.route('/stats/<meeting_id>', methods=['GET'])
@require_auth
def get_meeting_stats(meeting_id):
    """Get real-time statistics for a meeting session."""
    meeting = Meeting.query.get(meeting_id)
    if not meeting:
        return jsonify({'error': 'Meeting not found'}), 404
    
    audit = Audit.query.get(meeting.audit_id)
    
    responses = meeting.responses_json or {}
    anomaly_count = responses.get('anomaly_count', 0)
    
    push_meeting_update(meeting_id, {
        'status': 'stats_requested',
        'timestamp': datetime.utcnow().isoformat(),
    })
    
    return jsonify({
        'success': True,
        'meeting_id': meeting_id,
        'meeting_type': meeting.meeting_type,
        'audit_code': audit.audit_code if audit else None,
        'anomaly_count': anomaly_count,
        'minutes_length': len(meeting.minutes or ''),
    })
