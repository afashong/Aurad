import pytest

from src.services.transcription_service import TranscriptionService, validate_remote_audio_url


def _resolve_to(ip_address):
    return [(None, None, None, None, (ip_address, 443))]


def test_validate_remote_audio_url_requires_https():
    with pytest.raises(ValueError, match='https'):
        validate_remote_audio_url('http://media.example.com/meeting.mp3')


def test_validate_remote_audio_url_rejects_private_addresses(monkeypatch):
    monkeypatch.setattr(
        'src.services.url_security.socket.getaddrinfo',
        lambda *args, **kwargs: _resolve_to('10.0.0.5'),
    )

    with pytest.raises(ValueError, match='non-public'):
        validate_remote_audio_url('https://media.example.com/meeting.mp3')


def test_validate_remote_audio_url_rejects_localhost(monkeypatch):
    monkeypatch.setattr(
        'src.services.url_security.socket.getaddrinfo',
        lambda *args, **kwargs: _resolve_to('127.0.0.1'),
    )

    with pytest.raises(ValueError, match='non-public'):
        validate_remote_audio_url('https://localhost/meeting.mp3')


def test_validate_remote_audio_url_accepts_public_https(monkeypatch):
    monkeypatch.setattr(
        'src.services.url_security.socket.getaddrinfo',
        lambda *args, **kwargs: _resolve_to('8.8.8.8'),
    )

    validate_remote_audio_url('https://media.example.com/meeting.mp3')


def test_transcribe_from_url_returns_client_error_for_invalid_url():
    result = TranscriptionService.transcribe_from_url('http://media.example.com/meeting.mp3')

    assert result['success'] is False
    assert result['status_code'] == 400
    assert 'https' in result['error']


def test_transcribe_from_url_rejects_internal_https_url():
    result = TranscriptionService.transcribe_from_url('https://127.0.0.1/admin.mp3')

    assert result['success'] is False
    assert result['status_code'] == 400
