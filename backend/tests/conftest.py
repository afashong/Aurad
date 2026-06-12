"""
Pytest configuration and shared fixtures for the AURA test suite.

All tests use:
  - An in-memory SQLite database (no external Postgres required for unit tests)
  - USE_MOCK_AUTH=True so no LDAP/AD dependency
  - A seeded super-admin user and an auditor user available via fixtures

Run the full suite:
    pytest backend/tests/ -v

Run excluding integration tests (no Ollama/ChromaDB required):
    pytest backend/tests/ -v -m "not integration"
"""
import pytest
from src.app import create_app
from src.models import db as _db
from src.models.user import User
from src.models.role_permission import RolePermission
from src.constants import UserRole


@pytest.fixture(scope='session')
def app():
    """
    Application instance configured for testing.

    Uses SQLite in-memory database and mock authentication so the suite
    runs without any external services.
    """
    application = create_app('testing')
    with application.app_context():
        _db.create_all()
        RolePermission.seed_default_permissions()
        yield application
        _db.session.remove()
        _db.drop_all()
        _db.engine.dispose()


@pytest.fixture(scope='function')
def db(app):
    """
    Database session scoped to each test function.

    Compatible with SQLAlchemy 2.x — uses table cleanup instead of
    session.bind (which was removed in SQLAlchemy 2.0).
    """
    with app.app_context():
        yield _db
        # Tear down: delete all rows except role_permissions (seeded once)
        _db.session.remove()
        for table in reversed(_db.metadata.sorted_tables):
            if table.name != 'role_permissions':
                _db.session.execute(table.delete())
        _db.session.commit()


@pytest.fixture(scope='function')
def client(app, db):
    """Flask test client that shares the test DB state."""
    with app.test_client() as c:
        yield c


@pytest.fixture(scope='function')
def admin_user(db):
    """A super_admin User seeded into the test database."""
    existing = _db.session.query(User).filter_by(username='test.admin').first()
    if existing:
        existing.failed_login_attempts = 0
        existing.locked_until = None
        _db.session.commit()
        return existing
    user = User(
        username='test.admin',
        email='test.admin@ecobank.com',
        first_name='Test',
        last_name='Admin',
        role=UserRole.SUPER_ADMIN,
        department='IT',
        is_active=True,
        failed_login_attempts=0,
        locked_until=None,
    )
    user.set_password('AdminP@ss123')
    _db.session.add(user)
    _db.session.commit()
    return user


@pytest.fixture(scope='function')
def auditor_user(db):
    """An auditor User seeded into the test database."""
    existing = _db.session.query(User).filter_by(username='test.auditor').first()
    if existing:
        existing.failed_login_attempts = 0
        existing.locked_until = None
        _db.session.commit()
        return existing
    user = User(
        username='test.auditor',
        email='test.auditor@ecobank.com',
        first_name='Test',
        last_name='Auditor',
        role=UserRole.AUDITOR,
        department='Internal Audit',
        is_active=True,
        failed_login_attempts=0,
        locked_until=None,
    )
    user.set_password('AuditorP@ss123')
    _db.session.add(user)
    _db.session.commit()
    return user


def _login(client, username, password):
    """Helper: POST /api/v1/auth/login and return the response."""
    return client.post('/api/v1/auth/login', json={
        'username': username,
        'password': password,
    })


def _auth_header(token):
    """Helper: build Authorization header dict from a JWT string."""
    return {'Authorization': f'Bearer {token}'}


def _get_token(client, user, password):
    """Helper: log in a fixture user and return the access token."""
    resp = _login(client, user.username, password)
    data = resp.get_json() or {}
    return data.get('token') or data.get('accessToken')


@pytest.fixture
def token(client, admin_user):
    """Generate a valid JWT token for the admin user."""
    resp = _login(client, admin_user.username, 'AdminP@ss123')
    data = resp.get_json() or {}
    assert resp.status_code == 200, f"Login failed: {data}"
    return data.get('token')


@pytest.fixture
def auditor_token(client, auditor_user):
    """Generate a valid JWT token for the auditor user."""
    resp = _login(client, auditor_user.username, 'AuditorP@ss123')
    data = resp.get_json() or {}
    assert resp.status_code == 200, f"Login failed: {data}"
    return data.get('token')
