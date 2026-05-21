"""
WebSocket event handlers for real-time push notifications.
Rooms: user_{user_id} for personal events, role_{role} for role-wide broadcasts.
Meeting rooms: meeting_{meeting_id} for live meeting anomaly streaming.
"""
from flask import request
from flask_socketio import join_room, leave_room, emit
from ..extensions import socketio
from ..middleware.auth import decode_token
from ..constants import UserRole


@socketio.on('connect', namespace='/aura')
def on_connect(auth):
    # Prefer auth dict (socket.io-client v4 auth option — not in URL/query string)
    token = (auth or {}).get('token') or request.args.get('token')
    if not token:
        return False  # Reject unauthenticated connections
    try:
        payload = decode_token(token)
        user_id = payload.get('sub')
        role = payload.get('role', UserRole.AUDITOR)
        join_room(f'user_{user_id}')
        join_room(f'role_{role}')
        emit('connected', {'status': 'ok', 'user_id': user_id})
    except Exception:
        return False  # Reject invalid tokens


@socketio.on('disconnect', namespace='/aura')
def on_disconnect():
    pass  # Flask-SocketIO cleans up rooms automatically


# ── Meeting Room: Real-time Anomaly Streaming ─────────────────────────────


@socketio.on('join_meeting', namespace='/aura')
def on_join_meeting(data):
    """User joins a meeting room for live anomaly streaming."""
    meeting_id = data.get('meeting_id')
    token = data.get('token')
    
    if not meeting_id or not token:
        return
    
    try:
        payload = decode_token(token)
        user_id = payload.get('sub')
        join_room(f'meeting_{meeting_id}')
        emit('meeting_joined', {
            'meeting_id': meeting_id,
            'user_id': user_id,
            'status': 'joined'
        })
    except Exception:
        emit('meeting_error', {'error': 'Invalid token'})


@socketio.on('leave_meeting', namespace='/aura')
def on_leave_meeting(data):
    """User leaves a meeting room."""
    meeting_id = data.get('meeting_id')
    if meeting_id:
        leave_room(f'meeting_{meeting_id}')


def push_meeting_anomaly(meeting_id: str, anomaly: dict):
    """
    Push anomaly detected during meeting to all participants.
    Call this from AnomalyDetectorAgent during live analysis.
    """
    socketio.emit('anomaly_detected', anomaly, room=f'meeting_{meeting_id}', namespace='/aura')


def push_meeting_update(meeting_id: str, update: dict):
    """
    Push real-time update to meeting participants.
    """
    socketio.emit('meeting_update', update, room=f'meeting_{meeting_id}', namespace='/aura')


def push_event(event: str, data: dict, user_id: str = None, role: str = None):
    """
    Emit a push event to a specific user or role room.
    Call this from Celery tasks or API handlers.
    """
    if user_id:
        socketio.emit(event, data, room=f'user_{user_id}', namespace='/aura')
    if role:
        socketio.emit(event, data, room=f'role_{role}', namespace='/aura')
