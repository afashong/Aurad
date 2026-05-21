"""
Local database authentication service.

Verifies credentials directly against the bcrypt-hashed password stored
in the User table. Intended for CI load-test environments where neither
LDAP/AD nor the mock fixture service is available.

Enable by setting USE_LOCAL_AUTH=True in the environment.
Must NOT be used in production deployments that require AD/LDAP.
"""
import uuid
from datetime import datetime

from flask import current_app

from ..models import User, db
from .jwt_utils import jwt_encode


class LocalDBAuthService:
    """Authenticates against bcrypt hashes stored in the local database."""

    @staticmethod
    def authenticate(username: str, password: str) -> dict:
        """
        Verify username or email + password against the database.

        Raises:
            ValueError: on invalid credentials or inactive account
        """
        user = User.query.filter(
            (User.username == username) | (User.email == username)
        ).first()

        if not user or not user.check_password(password):
            raise ValueError("Invalid credentials")

        if not user.is_active:
            raise ValueError("Account is inactive")

        user.update_last_login()
        db.session.commit()

        token = LocalDBAuthService.generate_token(user)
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
        from .jwt_utils import jwt_decode
        return jwt_decode(token)

    @staticmethod
    def get_user_from_token(token: str):
        try:
            payload = LocalDBAuthService.verify_token(token)
            return db.session.get(User, payload["sub"])
        except Exception:
            return None
