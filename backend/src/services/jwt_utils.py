"""
JWT encode / decode helpers with kid-based key versioning and JWKS support.

JWT_SECRET_KEY accepts two formats:

  Plain string (legacy / single-key):
      JWT_SECRET_KEY=some-long-secret

  Key map (multi-key, supports zero-downtime rotation):
      JWT_SECRET_KEY={"v2": "<new_key>", "v1": "<old_key>"}
      JWT_CURRENT_KID=v2

When a key map is used:
  - Tokens are signed with the key identified by JWT_CURRENT_KID.
  - Verification looks up the kid from the token header and picks the
    matching key from the map, so tokens signed with older keys remain
    valid until their TTL expires.
  - Once all tokens signed with an old kid have expired, remove that
    entry from the map and restart. See backend/docs/secret-rotation.md.

Backward compatibility:
  - Tokens without a kid header (issued before this feature) are verified
    using the first key in the map (or the plain string if no map).
  - Plain-string JWT_SECRET_KEY continues to work unchanged.
"""
import json
import logging
import base64
from typing import Dict

import jwt as _jwt
from flask import current_app
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa

logger = logging.getLogger(__name__)
ASYMMETRIC_JWT_ALGORITHMS = {'RS256', 'ES256'}


def _parse_key_config() -> tuple[Dict[str, str], str]:
    """Parse JWT_SECRET_KEY and JWT_CURRENT_KID from the Flask config.

    Returns:
        (key_map, current_kid)
        key_map     — dict of kid → secret string
        current_kid — the kid to use when signing new tokens
    """
    raw = current_app.config['JWT_SECRET_KEY']

    # Try to parse as a JSON key map
    if isinstance(raw, str) and raw.strip().startswith('{'):
        try:
            key_map = json.loads(raw)
            if not isinstance(key_map, dict) or not key_map:
                raise ValueError('JWT key map must be a non-empty JSON object')
            current_kid = current_app.config.get('JWT_CURRENT_KID') or next(iter(key_map))
            if current_kid not in key_map:
                raise ValueError(
                    f'JWT_CURRENT_KID "{current_kid}" not found in JWT_SECRET_KEY map. '
                    f'Available kids: {list(key_map.keys())}'
                )
            return key_map, current_kid
        except (json.JSONDecodeError, ValueError) as exc:
            logger.error('JWT_SECRET_KEY JSON parse failed — falling back to plain string: %s', exc)

    # Plain string — wrap in a single-entry map under kid "v1"
    return {'v1': str(raw)}, 'v1'


def _configured_algorithm() -> str:
    return current_app.config.get('JWT_ALGORITHM', 'HS256')


def _normalize_pem(value: str) -> str:
    return (value or '').replace('\\n', '\n').strip()


def _asymmetric_key_config() -> tuple[str, str, str, str]:
    algorithm = _configured_algorithm()
    if algorithm not in ASYMMETRIC_JWT_ALGORITHMS:
        raise ValueError(f'Unsupported asymmetric JWT algorithm: {algorithm}')

    private_key = _normalize_pem(current_app.config.get('JWT_PRIVATE_KEY', ''))
    public_key = _normalize_pem(current_app.config.get('JWT_PUBLIC_KEY', ''))
    kid = current_app.config.get('JWT_CURRENT_KID') or 'aura-rs256-v1'

    if not private_key:
        raise ValueError('JWT_PRIVATE_KEY is required for asymmetric JWT signing')
    if not public_key:
        raise ValueError('JWT_PUBLIC_KEY is required for asymmetric JWT verification')

    return algorithm, kid, private_key, public_key


def _b64url_uint(value: int) -> str:
    raw = value.to_bytes((value.bit_length() + 7) // 8, 'big')
    return base64.urlsafe_b64encode(raw).rstrip(b'=').decode('ascii')


def jwt_encode(payload: dict) -> str:
    """Sign *payload* with the current key and embed the kid in the header.

    Drop-in replacement for::

        jwt.encode(payload, current_app.config['JWT_SECRET_KEY'], algorithm='HS256')
    """
    algorithm = _configured_algorithm()
    if algorithm in ASYMMETRIC_JWT_ALGORITHMS:
        algorithm, current_kid, private_key, _ = _asymmetric_key_config()
        return _jwt.encode(
            payload,
            private_key,
            algorithm=algorithm,
            headers={'kid': current_kid, 'alg': algorithm},
        )

    key_map, current_kid = _parse_key_config()
    return _jwt.encode(
        payload,
        key_map[current_kid],
        algorithm=algorithm,
        headers={'kid': current_kid, 'alg': algorithm},
    )


def jwt_decode(token: str) -> dict:
    """Decode and verify *token*, selecting the key by the token's kid header.

    Verification strategy:
    1. Peek at the unverified header to read the kid.
    2. Look up the key in the map.
    3. If kid is absent (legacy token) or not in the map, fall back to the
       *first* key in the map (the oldest key, which signed legacy tokens).

    Raises:
        jwt.InvalidTokenError  — on signature failure, expiry, or malformed token
    """
    algorithm = _configured_algorithm()

    if algorithm in ASYMMETRIC_JWT_ALGORITHMS:
        _, _, _, public_key = _asymmetric_key_config()
        return _jwt.decode(token, public_key, algorithms=[algorithm])

    key_map, _ = _parse_key_config()

    try:
        header = _jwt.get_unverified_header(token)
        kid = header.get('kid')
    except _jwt.DecodeError:
        kid = None

    if kid and kid in key_map:
        signing_key = key_map[kid]
    else:
        # Legacy token or unknown kid — try the first (oldest) key in the map
        signing_key = next(iter(key_map.values()))
        if kid:
            logger.debug('JWT kid "%s" not in key map — falling back to first key', kid)

    return _jwt.decode(token, signing_key, algorithms=[algorithm])


def public_jwks() -> dict:
    """Return a JWKS document for configured RS256/ES256 access-token keys."""
    algorithm = _configured_algorithm()
    if algorithm not in ASYMMETRIC_JWT_ALGORITHMS:
        return {'keys': []}

    _, kid, _, public_key_pem = _asymmetric_key_config()
    public_key = serialization.load_pem_public_key(public_key_pem.encode())

    if isinstance(public_key, rsa.RSAPublicKey):
        numbers = public_key.public_numbers()
        return {
            'keys': [{
                'kty': 'RSA',
                'use': 'sig',
                'kid': kid,
                'alg': algorithm,
                'n': _b64url_uint(numbers.n),
                'e': _b64url_uint(numbers.e),
            }]
        }

    if isinstance(public_key, ec.EllipticCurvePublicKey):
        numbers = public_key.public_numbers()
        curve_name = {
            'secp256r1': 'P-256',
        }.get(public_key.curve.name)
        if algorithm != 'ES256' or curve_name != 'P-256':
            raise ValueError('ES256 requires a P-256 public key')
        return {
            'keys': [{
                'kty': 'EC',
                'use': 'sig',
                'kid': kid,
                'alg': algorithm,
                'crv': curve_name,
                'x': _b64url_uint(numbers.x),
                'y': _b64url_uint(numbers.y),
            }]
        }

    raise ValueError('Unsupported JWT public key type')
