import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from src.services.jwt_utils import jwt_decode, jwt_encode


def _rsa_key_pair():
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_key = private_key.public_key()
    return (
        private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        ).decode(),
        public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        ).decode(),
    )


def test_jwks_endpoint_returns_rs256_public_key(client, app, monkeypatch):
    private_key, public_key = _rsa_key_pair()
    monkeypatch.setitem(app.config, 'JWT_ALGORITHM', 'RS256')
    monkeypatch.setitem(app.config, 'JWT_CURRENT_KID', 'test-rs256')
    monkeypatch.setitem(app.config, 'JWT_PRIVATE_KEY', private_key)
    monkeypatch.setitem(app.config, 'JWT_PUBLIC_KEY', public_key)

    response = client.get('/.well-known/jwks.json')
    data = response.get_json()

    assert response.status_code == 200
    assert data['keys'][0]['kty'] == 'RSA'
    assert data['keys'][0]['alg'] == 'RS256'
    assert data['keys'][0]['kid'] == 'test-rs256'
    assert data['keys'][0]['use'] == 'sig'
    assert data['keys'][0]['n']
    assert data['keys'][0]['e']


def test_rs256_jwt_preserves_required_claim_names(app, monkeypatch):
    private_key, public_key = _rsa_key_pair()
    monkeypatch.setitem(app.config, 'JWT_ALGORITHM', 'RS256')
    monkeypatch.setitem(app.config, 'JWT_CURRENT_KID', 'test-rs256')
    monkeypatch.setitem(app.config, 'JWT_PRIVATE_KEY', private_key)
    monkeypatch.setitem(app.config, 'JWT_PUBLIC_KEY', public_key)

    with app.app_context():
        token = jwt_encode({
            'sub': 'user-123',
            'email': 'auditor@example.com',
            'role': 'auditor',
        })
        header = jwt.get_unverified_header(token)
        payload = jwt_decode(token)

    assert header['alg'] == 'RS256'
    assert header['kid'] == 'test-rs256'
    assert payload['sub'] == 'user-123'
    assert payload['email'] == 'auditor@example.com'
    assert payload['role'] == 'auditor'
