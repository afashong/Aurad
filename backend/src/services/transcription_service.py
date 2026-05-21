"""
Transcription Service using Faster Whisper
Speech-to-text for meeting audio files
"""
import logging
import os
import ipaddress
import socket
from pathlib import Path
from threading import Lock
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

_model_cache = {}
_model_lock = Lock()
MAX_REMOTE_AUDIO_BYTES = 100 * 1024 * 1024
REMOTE_AUDIO_CHUNK_SIZE = 1024 * 1024
_SAFE_AUDIO_URL_ERRORS = frozenset({
    'audio_url must use https',
    'audio_url must include a hostname',
    'audio_url must not include credentials',
    'audio_url hostname could not be resolved',
    'audio_url hostname resolves to a non-public address',
})


def validate_remote_audio_url(audio_url: str) -> None:
    """Require public HTTPS URLs before fetching remote audio."""
    parsed = urlparse(audio_url or '')
    if parsed.scheme != 'https':
        raise ValueError('audio_url must use https')
    if not parsed.hostname:
        raise ValueError('audio_url must include a hostname')
    if parsed.username or parsed.password:
        raise ValueError('audio_url must not include credentials')

    try:
        addr_infos = socket.getaddrinfo(parsed.hostname, parsed.port or 443, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise ValueError('audio_url hostname could not be resolved') from exc

    for info in addr_infos:
        ip = ipaddress.ip_address(info[4][0])
        if not ip.is_global:
            raise ValueError('audio_url hostname resolves to a non-public address')


def _suffix_from_url(audio_url: str) -> str:
    suffix = Path(urlparse(audio_url).path).suffix.lower()
    return suffix if suffix in {'.mp3', '.wav', '.m4a', '.flac', '.ogg', '.webm'} else '.mp3'


def _is_whisper_available() -> bool:
    """Check if Faster Whisper is configured and available."""
    from flask import current_app
    if not current_app.config.get('WHISPER_ENABLED', False):
        logger.info('Whisper STT is disabled')
        return False
    
    try:
        import faster_whisper
        return True
    except ImportError:
        logger.warning('faster-whisper not installed')
        return False


def _get_cached_model(model_size: str, compute_type: str = 'default'):
    """Get or initialize a cached Faster Whisper model."""
    cache_key = f"{model_size}:{compute_type}"
    
    with _model_lock:
        if cache_key not in _model_cache:
            logger.info(f'Loading Faster Whisper model: {model_size}')
            from faster_whisper import WhisperModel
            _model_cache[cache_key] = WhisperModel(
                model_size,
                device='auto',
                compute_type=compute_type,
            )
            logger.info(f'Model {model_size} loaded and cached')
        return _model_cache[cache_key]


class TranscriptionService:
    """Faster Whisper-based transcription service for meeting audio"""
    
    @staticmethod
    def preload_model(model_size: str = None) -> dict:
        """
        Pre-load and cache Whisper model at startup.
        Call this from a Celery on_init or Flask before_first_request.
        
        Args:
            model_size: Model size (tiny, base, small, medium, large-v3)
            
        Returns:
            dict: { success, message }
        """
        from flask import current_app
        model_size = model_size or current_app.config.get('WHISPER_MODEL', 'base')
        
        try:
            _get_cached_model(model_size)
            return {
                'success': True,
                'message': f'Model {model_size} preloaded successfully',
                'model': model_size,
            }
        except Exception:
            logger.exception('Failed to preload transcription model')
            return {'success': False, 'error': 'Failed to preload transcription model'}
    
    @staticmethod
    def transcribe_audio(audio_path: str, language: str = None, model: str = None) -> dict:
        """
        Transcribe audio file using Faster Whisper.
        
        Args:
            audio_path: Path to audio file (.mp3, .wav, .m4a, .flac)
            language: Optional language code (e.g., 'en', 'fr')
            model: Whisper model size (tiny, base, small, medium, large-v3)
            
        Returns:
            dict: { success, text, language, duration }
        """
        if not _is_whisper_available():
            return {'success': False, 'error': 'Whisper not enabled'}
        
        try:
            from flask import current_app
            
            model_size = model or current_app.config.get('WHISPER_MODEL', 'base')
            whisper_model = _get_cached_model(model_size)
            
            logger.info(f'Transcribing: {audio_path}')
            segments, info = whisper_model.transcribe(
                audio_path,
                language=language,
                beam_size=5,
                vad_filter=True,
            )
            
            text_segments = []
            for segment in segments:
                text_segments.append(segment.text)
            
            full_text = ' '.join(text_segments)
            
            return {
                'success': True,
                'text': full_text.strip(),
                'language': info.language,
                'duration': info.duration,
            }
            
        except Exception:
            logger.exception('Transcription failed')
            return {'success': False, 'error': 'Transcription failed'}
    
    @staticmethod
    def transcribe_with_timestamps(audio_path: str, language: str = None) -> dict:
        """
        Transcribe audio with timestamps for each segment.
        Useful for generating minutes with time markers.
        """
        if not _is_whisper_available():
            return {'success': False, 'error': 'Whisper not enabled'}
        
        try:
            from flask import current_app
            model_size = current_app.config.get('WHISPER_MODEL', 'base')
            whisper_model = _get_cached_model(model_size)
            
            segments, info = whisper_model.transcribe(
                audio_path,
                language=language,
                beam_size=5,
                vad_filter=True,
            )
            
            result_segments = []
            for segment in segments:
                result_segments.append({
                    'start': segment.start,
                    'end': segment.end,
                    'text': segment.text.strip(),
                })
            
            full_text = ' '.join(s['text'] for s in result_segments)
            
            return {
                'success': True,
                'text': full_text.strip(),
                'segments': result_segments,
                'language': info.language,
                'duration': info.duration,
            }
            
        except Exception:
            logger.exception('Transcription with timestamps failed')
            return {'success': False, 'error': 'Transcription failed'}
    
    @staticmethod
    def transcribe_from_url(audio_url: str, language: str = None) -> dict:
        """
        Download and transcribe audio from URL.
        """
        try:
            validate_remote_audio_url(audio_url)
        except ValueError as e:
            message = e.args[0] if e.args and e.args[0] in _SAFE_AUDIO_URL_ERRORS else 'Invalid audio URL'
            return {'success': False, 'error': message, 'status_code': 400}

        if not _is_whisper_available():
            return {'success': False, 'error': 'Whisper not enabled'}
        
        temp_path = None
        try:
            import requests
            import tempfile
            
            response = requests.get(audio_url, timeout=60, stream=True, allow_redirects=False)
            response.raise_for_status()

            content_length = response.headers.get('Content-Length')
            if content_length and int(content_length) > MAX_REMOTE_AUDIO_BYTES:
                return {'success': False, 'error': 'Remote audio file is too large', 'status_code': 413}
            
            total_bytes = 0
            suffix = _suffix_from_url(audio_url)
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as f:
                temp_path = f.name
                for chunk in response.iter_content(chunk_size=REMOTE_AUDIO_CHUNK_SIZE):
                    if not chunk:
                        continue
                    total_bytes += len(chunk)
                    if total_bytes > MAX_REMOTE_AUDIO_BYTES:
                        return {'success': False, 'error': 'Remote audio file is too large', 'status_code': 413}
                    f.write(chunk)
                temp_path = f.name
            
            result = TranscriptionService.transcribe_audio(temp_path, language)
            return result
            
        except Exception:
            logger.exception('URL transcription failed')
            return {'success': False, 'error': 'URL transcription failed'}
        finally:
            if temp_path and os.path.exists(temp_path):
                os.unlink(temp_path)
