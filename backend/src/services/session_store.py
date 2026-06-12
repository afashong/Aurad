"""
Redis session store for JWT token caching.

Eliminates database hit on every authenticated request by caching
token validation results in Redis.

This significantly improves performance under load by reducing
database connection pool pressure.
"""
import json
import time
import redis
from flask import current_app


class RedisSessionStore:
    """Redis-backed session cache for JWT tokens."""
    
    def __init__(self, redis_url: str = None):
        self.redis_url = redis_url or 'redis://localhost:6379/0'
        self._client = None
    
    @property
    def client(self) -> redis.Redis:
        if self._client is None:
            self._client = redis.from_url(self.redis_url, decode_responses=True)
        return self._client
    
    def _key(self, jti: str) -> str:
        return f"aura:token:{jti}"
    
    def get(self, jti: str) -> dict | None:
        """Get cached token data."""
        try:
            data = self.client.get(self._key(jti))
            if data:
                return json.loads(data)
        except redis.RedisError:
            pass  # Fall back to DB on Redis failure
        return None
    
    def set(self, jti: str, user_data: dict, ttl_seconds: int = 3600):
        """Cache token data with TTL."""
        try:
            self.client.setex(
                self._key(jti),
                ttl_seconds,
                json.dumps(user_data)
            )
        except redis.RedisError:
            pass  # Cache is optional
    
    def delete(self, jti: str):
        """Remove token from cache (on logout/revocation)."""
        try:
            self.client.delete(self._key(jti))
        except redis.RedisError:
            pass
    
    def is_healthy(self) -> bool:
        """Check Redis connectivity."""
        try:
            return self.client.ping()
        except redis.RedisError:
            return False


# Global instance
_session_store = None


def get_session_store() -> RedisSessionStore:
    """Get or create the session store instance."""
    global _session_store
    if _session_store is None:
        redis_url = current_app.config.get('SESSION_REDIS_URL', 'redis://localhost:6379/3')
        _session_store = RedisSessionStore(redis_url)
    return _session_store


def cache_token(jti: str, user_id: int, username: str, role: str, exp: int):
    """Cache token validation result in Redis."""
    ttl = int(exp - time.time())
    if ttl > 0:
        get_session_store().set(jti, {
            'user_id': user_id,
            'username': username,
            'role': role,
            'exp': exp,
        }, ttl_seconds=min(ttl, 3600))


def get_cached_token(jti: str) -> dict | None:
    """Get cached token validation result."""
    return get_session_store().get(jti)


def invalidate_token(jti: str):
    """Remove token from cache (logout/revocation)."""
    get_session_store().delete(jti)


def is_session_store_healthy() -> bool:
    """Check if session store is available."""
    try:
        return get_session_store().is_healthy()
    except Exception:
        return False
