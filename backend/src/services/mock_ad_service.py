"""
Mock Active Directory Service — development / testing only.

NEVER use in production. The startup guard in create_app() will raise
RuntimeError if USE_MOCK_AUTH=True and FLASK_ENV=production.

User fixture data lives in backend/tests/fixtures/users.py (excluded from
the production Docker image). All identities are Faker-generated synthetic
data — no real staff names are stored in source control.
"""
import uuid
from datetime import datetime
from flask import current_app
from .jwt_utils import jwt_encode, jwt_decode

from ..models import User, db


def _load_mock_users() -> dict:
    """
    Import fixture data from the dev-only tests package.
    Raises ImportError with a clear message if the tests package is not
    available (e.g., inside the production container — which should never
    reach here due to the startup guard, but defence in depth).
    """
    try:
        from tests.fixtures.users import MOCK_USERS  # noqa: PLC0415
        return MOCK_USERS
    except ImportError as exc:
        raise ImportError(
            "tests.fixtures.users is not available. "
            "Install requirements-dev.txt and ensure the tests/ directory "
            "is on the Python path. "
            "This service must NOT be enabled in production."
        ) from exc


class MockADService:
    """Mock AD authentication service for development and automated testing."""

    @staticmethod
    def _users() -> dict:
        """Lazy-load fixture data so import of this module doesn't fail at
        collection time when tests/ is not on sys.path."""
        return _load_mock_users()

    @staticmethod
    def authenticate(username: str, password: str) -> dict:
        """
        Authenticate against the synthetic fixture user table.

        Args:
            username: AD-style username (e.g. 'jane.doe')
            password: Plain-text password

        Returns:
            dict with 'token' and 'user' keys

        Raises:
            ValueError: on bad credentials
        """
        users = MockADService._users()
        mock_user = users.get(username)

        if not mock_user or mock_user["password"] != password:
            raise ValueError("Invalid credentials")

        # Provision or fetch the user record
        user = User.query.filter_by(username=username).first()
        if not user:
            user = User(
                username=username,
                email=mock_user["email"],
                first_name=mock_user["first_name"],
                last_name=mock_user["last_name"],
                role=mock_user["role"],
                department=mock_user["department"],
                is_active=True,
            )
            user.set_password(password)
            db.session.add(user)
            db.session.commit()

        user.update_last_login()
        token = MockADService.generate_token(user)
        return {"token": token, "user": user.to_dict()}

    @staticmethod
    def generate_token(user) -> str:
        payload = {
            "sub": user.id,
            "username": user.username,
            "role": user.role,
            "email": user.email,
            "jti": str(uuid.uuid4()),
            "iat": datetime.utcnow(),
            "exp": datetime.utcnow() + current_app.config["JWT_ACCESS_TOKEN_EXPIRES"],
        }
        return jwt_encode(payload)

    @staticmethod
    def verify_token(token: str) -> dict:
        # Fixes: S4 — token fragments must not appear in logs
        result = jwt_decode(token)
        return result

    @staticmethod
    def get_user_from_token(token: str):
        try:
            payload = MockADService.verify_token(token)
            return db.session.get(User, payload["sub"])
        except Exception:
            return None
