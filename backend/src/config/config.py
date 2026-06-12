import os
from datetime import timedelta
from dotenv import load_dotenv

load_dotenv()

class Config:
    """Base configuration"""

    # Flask
    SECRET_KEY = os.getenv('SECRET_KEY', 'dev-secret-key-change-in-production')
    FLASK_ENV = os.getenv('FLASK_ENV', 'development')
    DEBUG = os.getenv('FLASK_DEBUG', 'False').lower() == 'true'

    # JWT
    JWT_SECRET_KEY = os.getenv('JWT_SECRET_KEY', 'dev-jwt-secret-change-in-production')
    JWT_ALGORITHM = os.getenv('JWT_ALGORITHM', 'HS256')
    JWT_CURRENT_KID = os.getenv('JWT_CURRENT_KID', 'aura-rs256-v1')
    JWT_PRIVATE_KEY = os.getenv('JWT_PRIVATE_KEY', '')
    JWT_PUBLIC_KEY = os.getenv('JWT_PUBLIC_KEY', '')
    # Access token: short-lived (15 min default). Refresh token rotates it transparently.
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(seconds=int(os.getenv('JWT_ACCESS_TOKEN_EXPIRES', 900)))
    # Refresh token: long-lived (8 h default). Stored in HttpOnly cookie only.
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(seconds=int(os.getenv('JWT_REFRESH_TOKEN_EXPIRES', 28800)))
    JWT_TOKEN_LOCATION = ['headers']
    JWT_HEADER_NAME = 'Authorization'
    JWT_HEADER_TYPE = 'Bearer'

    # Database
    SQLALCHEMY_DATABASE_URI = os.getenv(
        'DATABASE_URL',
        'postgresql://aura_user:aura_password@host.docker.internal:5432/aura_db'
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ECHO = DEBUG

    # CORS â€” Fixes: S6 â€” default to HTTPS; Nginx handles TLS termination
    CORS_ORIGINS = os.getenv('CORS_ORIGINS', 'https://aura.example.com').split(',')
    CORS_SUPPORTS_CREDENTIALS = True

    # Active Directory
    AD_SERVER = os.getenv('AD_SERVER', 'ldap://ad.example.internal')
    AD_BASE_DN = os.getenv('AD_BASE_DN', 'DC=example,DC=internal')
    AD_SERVICE_ACCOUNT = os.getenv('AD_SERVICE_ACCOUNT', '')
    AD_SERVICE_PASSWORD = os.getenv('AD_SERVICE_PASSWORD', '')
    AD_USE_SSL = os.getenv('AD_USE_SSL', 'True').lower() == 'true'

    # AD Security Groups â€” authoritative role mapping (full distinguished names)
    AD_GROUP_SUPER_ADMINS = os.getenv(
        'AD_GROUP_SUPER_ADMINS',
        'CN=AURA-SuperAdmins,OU=Security Groups,DC=example,DC=internal',
    )
    AD_GROUP_AUDIT_HEADS = os.getenv(
        'AD_GROUP_AUDIT_HEADS',
        'CN=AURA-Audit-Heads,OU=Security Groups,DC=example,DC=internal',
    )
    AD_GROUP_AUDITORS = os.getenv(
        'AD_GROUP_AUDITORS',
        'CN=AURA-Auditors,OU=Security Groups,DC=example,DC=internal',
    )

    # Mock Authentication â€” OFF by default. Set USE_MOCK_AUTH=True in .env for local dev.
    USE_MOCK_AUTH = os.getenv('USE_MOCK_AUTH', 'False').lower() == 'true'
    # Local DB auth â€” verifies bcrypt hashes directly; use in CI/load-test
    # environments where neither LDAP nor the mock fixture service is available.
    USE_LOCAL_AUTH = os.getenv('USE_LOCAL_AUTH', 'False').lower() == 'true'
    ALLOW_LOCAL_AUTH_PROD = os.getenv('ALLOW_LOCAL_AUTH_PROD', 'False').lower() == 'true'

    # Ollama / AI Models
    OLLAMA_API_URL = os.getenv('OLLAMA_API_URL', 'http://host.docker.internal:11434')
    # 3-tier model split: fast (routing/orchestration), analyst (doc/anomaly/evidence), brain (compliance/risk/reports)
    AGENT_MODEL_FAST = os.getenv('AGENT_MODEL_FAST', 'qwen2.5:7b-instruct')
    AGENT_MODEL_ANALYST = os.getenv('AGENT_MODEL_ANALYST', 'qwen2.5:14b-instruct')
    AGENT_MODEL_BRAIN = os.getenv('AGENT_MODEL_BRAIN', 'qwen2.5:32b-instruct')
    DOCKER_SOCKET = os.getenv('DOCKER_SOCKET', 'unix:///var/run/docker.sock')
    # CHROMA_PERSIST_DIR is defined below alongside FORMA_UPLOAD_DIR

    # Email configuration. Production deployments must provide the approved
    # internal SMTP relay and sender address through environment variables.
    SMTP_HOST    = os.getenv('SMTP_HOST',    'smtp.example.internal')
    SMTP_PORT    = int(os.getenv('SMTP_PORT', '25'))
    SMTP_USER    = os.getenv('SMTP_USERNAME', '')       # empty â€” IP whitelisted
    SMTP_PASSWORD = os.getenv('SMTP_PASSWORD', '')      # empty â€” IP whitelisted
    # Fixes: S6 â€” default TLS on; override to false only for known IP-whitelisted relays
    SMTP_USE_TLS  = os.getenv('SMTP_USE_TLS',  'true').lower() == 'true'
    SMTP_USE_SSL  = os.getenv('SMTP_USE_SSL',  'false').lower() == 'true'
    SMTP_TIMEOUT  = int(os.getenv('SMTP_TIMEOUT',  '30'))
    SMTP_MAX_RETRIES = int(os.getenv('SMTP_MAX_RETRIES', '3'))
    # Sender display name + address
    _smtp_from_name  = os.getenv('SMTP_FROM_NAME',  'AURA Audit Intelligence Platform')
    _smtp_from_email = os.getenv('SMTP_FROM_EMAIL', 'aura@example.com')
    SMTP_FROM = f"{_smtp_from_name} <{_smtp_from_email}>"

    # Frontend URL (for email links) â€” Fixes: S6 â€” default HTTPS
    FRONTEND_URL = os.getenv('FRONTEND_URL', 'https://aura.example.com')

    # External Application URLs (backend-to-backend â€” via host.docker.internal)
    ADERM_URL  = os.getenv('ADERM_URL',  'http://host.docker.internal:3003')
    PRERAT_URL = os.getenv('PRERAT_URL', 'http://host.docker.internal:4000')
    FORMA_URL  = os.getenv('FORMA_URL',  'http://host.docker.internal:3005')
    ARAT_URL   = os.getenv('ARAT_URL',   'http://host.docker.internal:3006')

    # ADERM webhook shared secret â€” ADERM must send this in X-ADERM-Secret header
    ADERM_WEBHOOK_SECRET = os.getenv('ADERM_WEBHOOK_SECRET', 'change-me-in-production')

    # PreRat webhook shared secret â€” PreRat must send this in X-PreRat-Secret header
    PRERAT_WEBHOOK_SECRET = os.getenv('PRERAT_WEBHOOK_SECRET', 'change-me-in-production')
    FORMA_WEBHOOK_SECRET = os.getenv('FORMA_WEBHOOK_SECRET', 'change-me-in-production')

    # ChromaDB vector store persistence directory.
    # In Docker this path must be on a named persistent volume (see docker-compose.yml).
    # Losing this volume erases all ingested RAG documents (audit evidence, policies,
    # regulations) and requires a full re-ingest to restore AI search capability.
    CHROMA_PERSIST_DIR = os.getenv('CHROMA_PERSIST_DIR', '/app/chroma_db')

    # Forma: directory for uploaded source files and generated ECAP outputs.
    # In Docker this path must be on a named persistent volume (see docker-compose.yml).
    # /tmp is NOT used â€” it is on the root filesystem, world-writable, and non-persistent.
    FORMA_UPLOAD_DIR = os.getenv('FORMA_UPLOAD_DIR', '/app/uploads/forma')
    # How long ECAP output files and source uploads are retained on disk.
    # After this many days the files are deleted and the FormaJob is marked
    # 'archived'. ECAP files contain sensitive exception data â€” keep this value
    # as short as operational needs allow.
    FORMA_FILE_RETENTION_DAYS = int(os.getenv('FORMA_FILE_RETENTION_DAYS', 30))

    # SSO token signing key â€” dedicated key for cross-app JWT tokens.
    # Using a separate key from JWT_SECRET_KEY isolates trust domains: a
    # compromise of an integrated app's SSO key does not grant the attacker
    # the ability to forge AURA access tokens, and vice-versa.
    # Generate: python -c "import secrets; print(secrets.token_hex(32))"
    SSO_SECRET_KEY = os.getenv('SSO_SECRET_KEY', '')

    # Ollama circuit breaker â€” protects the heavy Celery queue from being
    # flooded with retrying tasks when Ollama is unavailable.
    OLLAMA_CB_FAILURE_THRESHOLD = int(os.getenv('OLLAMA_CB_FAILURE_THRESHOLD', 5))
    OLLAMA_CB_FAILURE_WINDOW    = int(os.getenv('OLLAMA_CB_FAILURE_WINDOW', 60))
    OLLAMA_CB_COOLDOWN          = int(os.getenv('OLLAMA_CB_COOLDOWN', 120))

    # How old (in seconds) a webhook timestamp header may be before the
    # request is rejected as a replay.  300 s = 5 minutes is the industry
    # standard (Stripe, GitHub, Slack all use this window).
    WEBHOOK_TIMESTAMP_TOLERANCE = int(os.getenv('WEBHOOK_TIMESTAMP_TOLERANCE', 300))

    # TOTP secret encryption key â€” Fernet (AES-128-CBC + HMAC-SHA256).
    # Generate with: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
    # Leave empty in development to skip encryption (logs a warning). Required in production.
    TOTP_ENCRYPTION_KEY = os.getenv('TOTP_ENCRYPTION_KEY', '')

    # Computer Vision (OpenCV) â€” document tampering detection.
    # opencv-python-headless is installed; set OPENCV_ENABLED=true to activate.
    # Disabled by default so headless environments without libGL don't error.
    OPENCV_ENABLED = os.getenv('OPENCV_ENABLED', 'false').lower() == 'true'

    # Re-authentication for sensitive operations (seconds)
    # Users must confirm password within this window for sensitive actions
    REAUTH_TIMEOUT_SECONDS = int(os.getenv('REAUTH_TIMEOUT_SECONDS', '300'))  # 5 minutes
    REAUTH_USE_REDIS = os.getenv('REAUTH_USE_REDIS', 'False').lower() == 'true'

    # Email OTP login. Codes are hashed at rest, expire after this TTL, and are
    # consumed on successful login.
    OTP_TTL_MINUTES = int(os.getenv('OTP_TTL_MINUTES', '30'))
    OTP_MAX_ATTEMPTS = int(os.getenv('OTP_MAX_ATTEMPTS', '5'))
    LOG_OTP_IN_NON_PRODUCTION = os.getenv('LOG_OTP_IN_NON_PRODUCTION', 'False').lower() == 'true'

    # Shared secret for integrated apps calling /integrations/verify-sso.
    # All integrated apps (ADERM, PreRat, ARat, Forma) must send this in
    # X-Integration-Secret header when verifying SSO tokens server-to-server.
    INTEGRATION_SHARED_SECRET = os.getenv('INTEGRATION_SHARED_SECRET', 'change-me-in-production')

    # Celery / Redis
    REDIS_URL = os.getenv('REDIS_URL', 'redis://host.docker.internal:6379/0')
    CELERY_BROKER_URL = os.getenv('CELERY_BROKER_URL', REDIS_URL)
    CELERY_RESULT_BACKEND = os.getenv('CELERY_RESULT_BACKEND', REDIS_URL)
    CACHE_REDIS_URL = os.getenv('CACHE_REDIS_URL', REDIS_URL)
    RATE_LIMIT_REDIS_URL = os.getenv('RATE_LIMIT_REDIS_URL', REDIS_URL)
    SESSION_REDIS_URL = os.getenv('SESSION_REDIS_URL', RATE_LIMIT_REDIS_URL)
    HEALTH_REQUIRE_REDIS = os.getenv('HEALTH_REQUIRE_REDIS', 'False').lower() == 'true'
    HEALTH_REQUIRE_CELERY = os.getenv('HEALTH_REQUIRE_CELERY', 'False').lower() == 'true'

    # Rate limiter â€” shared across all gunicorn workers via Redis
    RATELIMIT_STORAGE_URI = RATE_LIMIT_REDIS_URL
    RATELIMIT_HEADERS_ENABLED = True   # expose X-RateLimit-* response headers

    # Application Settings
    MAX_UPLOAD_SIZE = int(os.getenv('MAX_UPLOAD_SIZE', 52428800))
    AUDIT_LOG_RETENTION_DAYS = int(os.getenv('AUDIT_LOG_RETENTION_DAYS', 365))

    # Database connection pool â€” sized for gunicorn multi-worker deployments.
    # pool_recycle prevents stale connections being reused after the DB server
    # closes idle connections (MySQL/PG default: 8h). pool_pre_ping detects
    # broken connections before handing them to the application.
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_size': 10,
        'max_overflow': 20,
        'pool_recycle': 1800,
        'pool_pre_ping': True,
    }

    # Pagination
    DEFAULT_PAGE_SIZE = 20
    MAX_PAGE_SIZE = 100

    # â”€â”€ Skills & Agents Studio â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    STUDIO_BASE_PATH = os.getenv('STUDIO_PATH', '/app/studio')

    # Agent paths
    AGENTS_PATH          = os.path.join(STUDIO_BASE_PATH, 'agents')
    CORE_AGENTS_PATH     = os.path.join(AGENTS_PATH, 'core')
    CUSTOM_AGENTS_PATH   = os.path.join(AGENTS_PATH, 'custom')
    DISABLED_AGENTS_PATH = os.path.join(AGENTS_PATH, 'disabled')

    # Skills paths
    SKILLS_PATH     = os.path.join(STUDIO_BASE_PATH, 'skills')
    FRAMEWORKS_PATH = os.path.join(SKILLS_PATH, 'frameworks')
    PROCEDURES_PATH = os.path.join(SKILLS_PATH, 'procedures')
    TEMPLATES_PATH  = os.path.join(SKILLS_PATH, 'templates')

    # Prompts paths
    PROMPTS_PATH         = os.path.join(STUDIO_BASE_PATH, 'prompts')
    SYSTEM_PROMPTS_PATH  = os.path.join(PROMPTS_PATH, 'system_prompts')
    TASK_PROMPTS_PATH    = os.path.join(PROMPTS_PATH, 'task_prompts')

    # Agent runtime settings
    MAX_AGENTS       = int(os.getenv('MAX_AGENTS', 20))
    MAX_PROMPT_LENGTH = int(os.getenv('MAX_PROMPT_LENGTH', 5000))
    ALLOWED_TOOLS    = [
        'chromadb_search',
        'statistical_analysis',
        'compliance_checker',
        'evidence_linker',
        'document_classifier',
    ]


class DevelopmentConfig(Config):
    """Development configuration"""
    DEBUG = True
    TESTING = False
    SQLALCHEMY_ECHO = os.getenv('SQLALCHEMY_ECHO', 'false').lower() == 'true'

    def __init__(self):
        import logging as _logging
        _log = _logging.getLogger(__name__)
        _weak_defaults = {
            'SECRET_KEY': 'dev-secret-key-change-in-production',
            'JWT_SECRET_KEY': 'dev-jwt-secret-change-in-production',
        }
        for attr, default in _weak_defaults.items():
            if getattr(self, attr, None) == default:
                _log.warning(
                    'SECURITY WARNING: %s is still the default dev value. '
                    'Do not point this config at real data without overriding it.',
                    attr,
                )


def _require_env(name: str) -> str:
    """Raise at import time if a required production env var is missing."""
    # Skip in non-production environments (testing, development)
    flask_env = os.getenv('FLASK_ENV', 'development')
    if flask_env != 'production':
        return os.getenv(name, '')
    
    val = os.environ.get(name)
    if not val:
        raise ValueError(f"Environment variable '{name}' must be set in production")
    return val


_INSECURE_DEFAULT = 'change-me-in-production'


def _require_secret(name: str) -> str:
    """
    Require an env var AND assert it is not the known insecure default.
    Prevents deployments that forgot to override a secret in .env.example.
    """
    val = _require_env(name)
    if val == _INSECURE_DEFAULT:
        raise ValueError(
            f"Environment variable '{name}' is still set to the insecure "
            f"default value '{_INSECURE_DEFAULT}'. Set a strong random secret "
            f"before starting the production server."
        )
    return val


class ProductionConfig(Config):
    """Production configuration"""
    DEBUG = False
    TESTING = False
    USE_MOCK_AUTH = False

    # These will raise ValueError at server startup if the env vars are not set
    # or still contain the default placeholder, preventing insecure deployments.
    SECRET_KEY = _require_env('SECRET_KEY')
    JWT_ALGORITHM = os.getenv('JWT_ALGORITHM', 'RS256')
    JWT_SECRET_KEY = os.getenv('JWT_SECRET_KEY', '')
    if JWT_ALGORITHM not in ('RS256', 'ES256'):
        JWT_SECRET_KEY = _require_env('JWT_SECRET_KEY')
        JWT_CURRENT_KID = os.getenv('JWT_CURRENT_KID', 'v1')
        JWT_PRIVATE_KEY = ''
        JWT_PUBLIC_KEY = ''
    else:
        JWT_CURRENT_KID = _require_env('JWT_CURRENT_KID')
        JWT_PRIVATE_KEY = _require_env('JWT_PRIVATE_KEY')
        JWT_PUBLIC_KEY = _require_env('JWT_PUBLIC_KEY')

    # Enforce TLS for PostgreSQL.  sslmode=require prevents plaintext connections
    # and Man-in-the-Middle attacks on the database link.  If the operator forgets
    # to set it we append it automatically rather than silently connecting in
    # cleartext â€” failing loudly on a bad cert is better than a silent MitM.
    _db_url = _require_env('DATABASE_URL')
    if 'sslmode=' not in _db_url:
        SQLALCHEMY_DATABASE_URI = (
            _db_url + ('&' if '?' in _db_url else '?') + 'sslmode=require'
        )
    else:
        SQLALCHEMY_DATABASE_URI = _db_url
    del _db_url

    SSO_SECRET_KEY = _require_env('SSO_SECRET_KEY')
    TOTP_ENCRYPTION_KEY = _require_env('TOTP_ENCRYPTION_KEY')
    REAUTH_USE_REDIS = True
    HEALTH_REQUIRE_REDIS = os.getenv('HEALTH_REQUIRE_REDIS', 'True').lower() == 'true'
    HEALTH_REQUIRE_CELERY = os.getenv('HEALTH_REQUIRE_CELERY', 'True').lower() == 'true'
    if USE_LOCAL_AUTH and not ALLOW_LOCAL_AUTH_PROD:
        raise ValueError(
            'USE_LOCAL_AUTH must be false in production unless '
            'ALLOW_LOCAL_AUTH_PROD=true is explicitly set for break-glass.'
        )
    if LOG_OTP_IN_NON_PRODUCTION:
        raise ValueError('LOG_OTP_IN_NON_PRODUCTION must be false in production')

    # Webhook and integration secrets â€” must be rotated from defaults
    ADERM_WEBHOOK_SECRET = _require_secret('ADERM_WEBHOOK_SECRET')
    PRERAT_WEBHOOK_SECRET = _require_secret('PRERAT_WEBHOOK_SECRET')
    FORMA_WEBHOOK_SECRET = _require_secret('FORMA_WEBHOOK_SECRET')
    INTEGRATION_SHARED_SECRET = _require_secret('INTEGRATION_SHARED_SECRET')
    ADERM_JWT_SECRET = _require_secret('ADERM_JWT_SECRET')
    PRERAT_JWT_SECRET = _require_secret('PRERAT_JWT_SECRET')
    FORMA_JWT_SECRET = _require_secret('FORMA_JWT_SECRET')
    ARAT_JWT_SECRET = _require_secret('ARAT_JWT_SECRET')


class TestingConfig(Config):
    """Testing configuration"""
    FLASK_ENV = 'testing'
    TESTING = True
    # Use a dedicated test database override when CI needs a real Postgres
    # container. Do not read DATABASE_URL here: local/UAT .env files often point
    # at production-like databases and must not bleed into unit tests.
    SQLALCHEMY_DATABASE_URI = os.getenv('TEST_DATABASE_URL', 'sqlite:///:memory:')
    SQLALCHEMY_ENGINE_OPTIONS = {}
    USE_MOCK_AUTH = True
    # Disable rate limiting in tests
    RATELIMIT_ENABLED = False
    # Use in-memory limiter in tests so Redis is not required
    RATELIMIT_STORAGE_URI = 'memory://'
    # Fixed test keys â€” never use in production
    SSO_SECRET_KEY = 'test-sso-signing-key-do-not-use-in-production-replace-me'
    TOTP_ENCRYPTION_KEY = 'ZmDfcTF7_60GrrY167zsiPd67pEvs0aGOv2oasOM1Pg='
    JWT_SECRET_KEY = 'ci-jwt-secret'
    JWT_ALGORITHM = 'HS256'
    # Use /tmp for ChromaDB so CI runners (which have no /app) can write
    CHROMA_PERSIST_DIR = '/tmp/chroma_test'
    # Use /tmp for Studio so CI runners don't need the volume mount
    STUDIO_BASE_PATH     = '/tmp/aura_studio_test'
    AGENTS_PATH          = '/tmp/aura_studio_test/agents'
    CORE_AGENTS_PATH     = '/tmp/aura_studio_test/agents/core'
    CUSTOM_AGENTS_PATH   = '/tmp/aura_studio_test/agents/custom'
    DISABLED_AGENTS_PATH = '/tmp/aura_studio_test/agents/disabled'
    SKILLS_PATH          = '/tmp/aura_studio_test/skills'
    FRAMEWORKS_PATH      = '/tmp/aura_studio_test/skills/frameworks'
    PROCEDURES_PATH      = '/tmp/aura_studio_test/skills/procedures'
    TEMPLATES_PATH       = '/tmp/aura_studio_test/skills/templates'
    PROMPTS_PATH         = '/tmp/aura_studio_test/prompts'
    SYSTEM_PROMPTS_PATH  = '/tmp/aura_studio_test/prompts/system_prompts'
    TASK_PROMPTS_PATH    = '/tmp/aura_studio_test/prompts/task_prompts'


config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': DevelopmentConfig
}
