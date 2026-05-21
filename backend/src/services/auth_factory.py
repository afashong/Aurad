"""
Auth service factory.
Returns MockADService (dev/test) or ProductionADService (prod) based on
USE_MOCK_AUTH in the active Flask app config. Use this everywhere instead
of importing either service directly.
"""
from flask import current_app


def get_auth_service():
    """
    Must be called inside a Flask application context.
    Returns the class (not an instance) — all services expose only
    @staticmethod methods so no instantiation is needed.

    Priority:
      1. USE_LOCAL_AUTH=True  → LocalDBAuthService (bcrypt against DB;
                                 for CI/load-test where neither LDAP nor
                                 the mock fixture service is available)
      2. USE_MOCK_AUTH=True   → MockADService (dev/test with fixture users)
      3. default              → ProductionADService (real LDAP/AD)
    """
    if current_app.config.get('USE_LOCAL_AUTH'):
        from .local_db_auth import LocalDBAuthService
        return LocalDBAuthService
    if current_app.config.get('USE_MOCK_AUTH', True):
        from .mock_ad_service import MockADService
        return MockADService
    else:
        from .ad_service_production import ProductionADService
        return ProductionADService
