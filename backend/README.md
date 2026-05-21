# AURA Backend API

Enterprise Audit Intelligence Platform - Backend API with Role-Based Access Control (RBAC)

## Overview

AURA Backend is a Flask-based REST API that provides authentication, authorization, audit management, and infrastructure monitoring for the AURA platform. It features:

- **JWT-based authentication** with Microsoft Active Directory integration
- **Role-Based Access Control (RBAC)** with three user roles
- **Comprehensive audit logging** for security and compliance
- **Infrastructure monitoring** (Ollama/Qwen models, Docker, PostgreSQL, Vector DB)
- **Integration endpoints** for external web applications

## Architecture

```
backend/
├── src/
│   ├── api/              # API endpoints (blueprints)
│   │   ├── auth.py       # Authentication endpoints
│   │   ├── audits.py     # Audit CRUD operations
│   │   ├── users.py      # User management (Super Admin)
│   │   ├── reports.py    # Report management & approval
│   │   └── system.py     # System monitoring & audit logs
│   ├── models/           # Database models (SQLAlchemy)
│   │   ├── user.py
│   │   ├── audit.py
│   │   ├── report.py
│   │   ├── document.py
│   │   ├── role_permission.py
│   │   └── audit_access_log.py
│   ├── middleware/       # Authentication & authorization
│   │   └── auth.py       # JWT verification, role decorators
│   ├── services/         # Business logic
│   │   └── mock_ad_service.py  # AD authentication (mock for dev)
│   ├── config/           # Configuration
│   │   └── config.py     # Environment-based config
│   └── app.py           # Flask app factory
├── requirements.txt      # Python dependencies
├── .env.example         # Environment variables template
└── run.py               # Application entry point
```

## User Roles & Permissions

### 1. Auditor (Standard User)
- View and manage assigned audits
- Generate reports
- Upload documents
- Access tools: ADERM, PreRat, ARat, Forma, Policy Library
- **Cannot**: Access HR/Finance audits, approve reports, manage users

### 2. Audit Head (Manager/Supervisor)
- All Auditor permissions PLUS:
- **Exclusive**: Access HR and Finance audits
- **Exclusive**: Approve/reject audit reports
- View all department audits
- Assign audits to team members
- View team performance analytics

### 3. Super Admin (System Administrator)
- All Audit Head permissions PLUS:
- **Exclusive**: User management (create, edit, deactivate users)
- **Exclusive**: Infrastructure monitoring
- **Exclusive**: System configuration
- **Exclusive**: View system audit logs
- **Exclusive**: LLM model management

## Setup Instructions

### Prerequisites

- Python 3.9+
- PostgreSQL 13+
- Docker (for containerized services)
- Ollama with Qwen models (for AI features)
- Vector DB (Qdrant) for embeddings

### 1. Install Dependencies

```bash
cd backend
python -m venv venv

# Windows
venv\Scripts\activate

# Linux/Mac
source venv/bin/activate

pip install -r requirements.txt
```

### 2. Configure Environment

Copy `.env.example` to `.env` and configure:

```bash
cp .env.example .env
```

Edit `.env`:

```env
# Flask Configuration
FLASK_ENV=development
FLASK_DEBUG=True
SECRET_KEY=your-secret-key-change-in-production
JWT_SECRET_KEY=your-jwt-secret-key-change-in-production

# Database Configuration
DATABASE_URL=postgresql://aura_user:aura_password@localhost:5432/aura_db

# CORS Configuration
CORS_ORIGINS=http://localhost:5173,http://localhost:3000

# Active Directory Configuration (Production)
AD_SERVER=ldap://ecobank-dc.internal
AD_BASE_DN=DC=ecobank,DC=com
AD_SERVICE_ACCOUNT=CN=aura-service-account,OU=Service Accounts,DC=ecobank,DC=com
AD_SERVICE_PASSWORD=change-in-production
USE_MOCK_AUTH=True  # Set to False in production

# Monitoring Configuration
OLLAMA_API_URL=http://localhost:11434
DOCKER_SOCKET=unix:///var/run/docker.sock
VECTOR_DB_URL=http://localhost:6333
```

### 3. Initialize Database

```bash
# Create PostgreSQL database
createdb aura_db
createuser aura_user -P  # Enter password when prompted

# Initialize database schema
flask db init
flask db migrate -m "Initial migration"
flask db upgrade

# Seed initial data (permissions, default admin user)
flask seed-db
```

### 4. Run Development Server

```bash
python run.py
```

API will be available at: `http://localhost:5000`

## API Endpoints

### Authentication

#### POST `/api/auth/login`
Authenticate user and get JWT token

**Request:**
```json
{
  "username": "michael.yorke",
  "password": "dev123"
}
```

**Response:**
```json
{
  "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "user": {
    "id": "uuid",
    "username": "michael.yorke",
    "email": "michael.yorke@ecobank.com",
    "firstName": "Michael",
    "lastName": "Yorke",
    "role": "auditor",
    "department": "Internal Audit",
    "isActive": true
  }
}
```

#### GET `/api/auth/verify`
Verify JWT token validity

**Headers:**
```
Authorization: Bearer <token>
```

#### POST `/api/auth/logout`
Logout user (logs event for audit trail)

#### GET `/api/auth/me`
Get current user profile

#### POST `/api/auth/onboarding`
Complete user onboarding

### Audits

#### GET `/api/audits`
Get audits (role-filtered)

**Query Parameters:**
- `type`: Filter by audit type (retail_banking, hr_audit, finance_audit, etc.)
- `status`: Filter by status (planning, fieldwork, reporting, completed)
- `page`: Page number (default: 1)
- `limit`: Items per page (default: 20, max: 100)

**Role Filtering:**
- **Auditor**: Only assigned audits
- **Audit Head**: All department audits
- **Super Admin**: All audits

#### GET `/api/audits/hr`
Get HR audits (Audit Head & Super Admin only)

#### GET `/api/audits/finance`
Get Finance audits (Audit Head & Super Admin only)

#### GET `/api/audits/my`
Get current user's assigned audits

#### POST `/api/audits`
Create new audit

#### PUT `/api/audits/<audit_id>`
Update audit

#### DELETE `/api/audits/<audit_id>`
Delete audit (Super Admin only)

### Reports

#### GET `/api/reports`
Get reports (role-filtered)

#### GET `/api/reports/pending-approvals`
Get reports pending approval (Audit Head & Super Admin only)

#### POST `/api/reports`
Create new report

#### POST `/api/reports/<report_id>/submit`
Submit report for approval

#### POST `/api/reports/<report_id>/approve`
Approve report (Audit Head & Super Admin only)

#### POST `/api/reports/<report_id>/reject`
Reject report with reason (Audit Head & Super Admin only)

### User Management (Super Admin Only)

#### GET `/api/users`
Get all users with filters

#### POST `/api/users`
Create new user

#### PUT `/api/users/<user_id>`
Update user

#### DELETE `/api/users/<user_id>`
Delete user

#### POST `/api/users/<user_id>/deactivate`
Deactivate user account

#### POST `/api/users/<user_id>/activate`
Activate user account

#### POST `/api/users/<user_id>/reset-password`
Reset user password

### System & Monitoring (Super Admin Only)

#### GET `/api/system/health`
Get overall system health status

**Response:**
```json
{
  "ollama": {
    "status": "healthy",
    "models_loaded": 3,
    "details": {
      "qwen2.5:72b": "running",
      "qwen2.5:14b": "running",
      "qwen2.5:7b": "running"
    }
  },
  "docker": {
    "status": "healthy",
    "containers": {"healthy": 8, "total": 8}
  },
  "postgres": {
    "status": "healthy",
    "connections": 45,
    "uptime": "99.8%"
  },
  "vectordb": {
    "status": "healthy",
    "embeddings": "1.2M",
    "size": "8.4 GB"
  }
}
```

#### GET `/api/system/infrastructure/ollama`
Get detailed Ollama/Qwen models status

#### GET `/api/system/infrastructure/docker`
Get Docker containers status

#### GET `/api/system/infrastructure/postgres`
Get PostgreSQL database metrics

#### GET `/api/system/infrastructure/vectordb`
Get Vector DB status

#### GET `/api/system/audit-logs`
Get system audit logs with filters

**Query Parameters:**
- `action`: Filter by action type
- `resource_type`: Filter by resource type
- `user_id`: Filter by user ID
- `success`: Filter by success status (true/false)
- `limit`: Number of logs (default: 100, max: 500)
- `from_date`: Start date (ISO format)
- `to_date`: End date (ISO format)

#### GET `/api/system/audit-logs/security-events`
Get security-related events (failed logins, unauthorized access)

#### GET `/api/system/statistics`
Get system-wide statistics

## External Web App Integration

AURA integrates with four external web applications:

### 1. ADERM (Audit Document & Evidence Repository Management)
- **Purpose**: Document and evidence management for audits
- **Access**: All roles
- **Integration**: SSO with JWT token passthrough

### 2. PreRat (Pre-Risk Assessment Tool)
- **Purpose**: Pre-audit risk assessment and planning
- **Access**: All roles
- **Integration**: SSO with JWT token passthrough

### 3. ARat (Audit Risk Assessment Tool)
- **Purpose**: Detailed audit risk analysis during fieldwork
- **Access**: All roles
- **Integration**: SSO with JWT token passthrough

### 4. Forma (Template Filler for ECAP)
- **Purpose**: Automated template filling for audit reports
- **Access**: All roles
- **Integration**: SSO with JWT token passthrough

### Integration Endpoints (To be implemented)

```python
# Add to src/api/integrations.py

@integrations_bp.route('/aderm/sso', methods=['POST'])
@require_auth
def aderm_sso():
    """Generate SSO token for ADERM"""
    pass

@integrations_bp.route('/prerat/sso', methods=['POST'])
@require_auth
def prerat_sso():
    """Generate SSO token for PreRat"""
    pass

@integrations_bp.route('/arat/sso', methods=['POST'])
@require_auth
def arat_sso():
    """Generate SSO token for ARat"""
    pass

@integrations_bp.route('/forma/sso', methods=['POST'])
@require_auth
def forma_sso():
    """Generate SSO token for Forma"""
    pass
```

## Authentication Middleware

### Available Decorators

#### `@require_auth`
Requires valid JWT token, populates `g.current_user`

```python
@app.route('/protected')
@require_auth
def protected_route():
    user = g.current_user  # Current authenticated user
    return jsonify(user.to_dict())
```

#### `@require_role(['role1', 'role2'])`
Requires user to have one of the specified roles

```python
@app.route('/admin-only')
@require_role(['super_admin'])
def admin_route():
    return jsonify({'message': 'Admin access granted'})
```

#### `@require_permission('resource', 'action')`
Checks granular permission from role_permissions table

```python
@app.route('/hr-audits')
@require_permission('audits', 'access_hr')
def hr_audits():
    return jsonify({'audits': get_hr_audits()})
```

## Audit Logging

All API actions are automatically logged to `audit_access_logs` table:

```python
from ..middleware.auth import log_api_access

log_api_access(
    resource_type='audits',
    resource_id=audit_id,
    action='create',
    success=True,
    details={'audit_code': 'AUD-2024-089'}
)
```

Logged information:
- User ID and username
- Resource type and ID
- Action performed
- Success/failure status
- IP address
- User agent
- Timestamp
- Additional details (JSON)

## Microsoft Active Directory Integration

### Development Mode (Mock Authentication)

For development, the system uses a mock AD service with predefined test users:

**Test Credentials:**
```
Username: michael.yorke   | Password: dev123 | Role: Auditor
Username: gabriel.kukuia  | Password: dev123 | Role: Audit Head
Username: admin.super     | Password: dev123 | Role: Super Admin
Username: madi.emmanuel   | Password: dev123 | Role: Auditor
Username: ebenezer.kwaa   | Password: dev123 | Role: Audit Head
```

### Production Mode (Real AD Integration)

To enable production AD authentication:

1. **Install LDAP library:**
```bash
pip install ldap3
```

2. **Configure `.env`:**
```env
USE_MOCK_AUTH=False
AD_SERVER=ldap://ecobank-dc.internal
AD_BASE_DN=DC=ecobank,DC=com
AD_SERVICE_ACCOUNT=CN=aura-service-account,OU=Service Accounts,DC=ecobank,DC=com
AD_SERVICE_PASSWORD=your-ad-service-password
AD_USE_SSL=True
```

3. **AD Group Mappings:**
- `CN=AURA-Auditors,OU=Security Groups,DC=ecobank,DC=com` → `auditor`
- `CN=AURA-Audit-Heads,OU=Security Groups,DC=ecobank,DC=com` → `audit_head`
- `CN=AURA-SuperAdmins,OU=Security Groups,DC=ecobank,DC=com` → `super_admin`

4. **Implement Production AD Service:**

Edit `src/services/mock_ad_service.py` and implement the `ADService` class using ldap3:

```python
from ldap3 import Server, Connection, ALL

class ADService:
    @staticmethod
    def authenticate(username, password):
        # Connect to AD server
        server = Server(cfg.AD_SERVER, get_info=ALL, use_ssl=cfg.AD_USE_SSL)

        # Bind with service account
        conn = Connection(server, cfg.AD_SERVICE_ACCOUNT, cfg.AD_SERVICE_PASSWORD)
        if not conn.bind():
            raise ValueError('Failed to connect to AD')

        # Search for user
        search_filter = f'(sAMAccountName={username})'
        conn.search(cfg.AD_BASE_DN, search_filter, attributes=['memberOf', 'mail', 'givenName', 'sn'])

        if not conn.entries:
            raise ValueError('User not found')

        user_dn = conn.entries[0].entry_dn

        # Verify password
        user_conn = Connection(server, user_dn, password)
        if not user_conn.bind():
            raise ValueError('Invalid password')

        # Get user groups and map to role
        groups = conn.entries[0].memberOf.values
        role = map_groups_to_role(groups)

        # Create/update user in database
        # Generate JWT token
        # Return user info and token
```

## Database Models

### User
- id, username, email, first_name, last_name
- role (auditor, audit_head, super_admin)
- department, is_active, avatar
- Onboarding fields (employee_id, experience, bio, certifications, skills, etc.)
- Timestamps (created_at, updated_at, last_login)

### Audit
- id, audit_code, name, audit_type, status, phase, progress
- assigned_to, created_by, department
- description, objectives, scope, findings_count, risk_level
- Dates (start_date, target_completion_date, actual_completion_date)
- tags, metadata

### Report
- id, title, report_type, status
- audit_id, created_by, approved_by
- content, executive_summary, findings, recommendations
- Approval workflow (submitted_at, approved_at, rejection_reason)

### Document
- id, filename, file_path, file_size, mime_type, document_type
- audit_id, uploaded_by
- description, tags, metadata

### RolePermission
- id, role, resource, action
- Defines granular permissions for each role

### AuditAccessLog
- id, user_id, resource_type, resource_id, action
- success, ip_address, user_agent, details, error_message
- timestamp

## CLI Commands

```bash
# Initialize database
flask db init
flask db migrate -m "Migration message"
flask db upgrade

# Seed database with permissions and default admin
flask seed-db

# Reset database (WARNING: destroys all data)
flask reset-db
```

## Security Considerations

1. **JWT Token Security**
   - Tokens expire after 8 hours (configurable)
   - Stored in Authorization header (not cookies for now)
   - Secret keys must be strong and kept secure

2. **Password Hashing**
   - Using bcrypt for password hashing
   - Salt rounds: 12 (default)

3. **CORS Configuration**
   - Only whitelisted origins in `.env`
   - Credentials support enabled

4. **SQL Injection Prevention**
   - Using SQLAlchemy ORM
   - Parameterized queries throughout

5. **Audit Logging**
   - All authentication attempts logged
   - All privileged actions logged
   - Failed access attempts flagged

## Development Workflow

1. **Create a new API endpoint:**
   - Add route to appropriate blueprint in `src/api/`
   - Add authentication decorator (`@require_auth`, `@require_role`, or `@require_permission`)
   - Implement business logic
   - Add audit logging with `log_api_access()`
   - Test with Postman/curl

2. **Add a new database model:**
   - Create model in `src/models/`
   - Import in `src/models/__init__.py`
   - Create migration: `flask db migrate -m "Add new model"`
   - Apply migration: `flask db upgrade`

3. **Add new permission:**
   - Update `RolePermission.seed_default_permissions()` in `src/models/role_permission.py`
   - Run: `flask seed-db`

## Testing

```bash
# Run tests (to be implemented)
pytest

# Run with coverage
pytest --cov=src tests/
```

## Deployment

### Production Checklist

- [ ] Set `FLASK_ENV=production` in `.env`
- [ ] Set `USE_MOCK_AUTH=False` and configure real AD
- [ ] Generate strong `SECRET_KEY` and `JWT_SECRET_KEY`
- [ ] Configure PostgreSQL with strong password
- [ ] Set up SSL/TLS for HTTPS
- [ ] Configure firewall rules
- [ ] Set up database backups
- [ ] Configure monitoring and alerting
- [ ] Set up log rotation for audit logs
- [ ] Review and restrict CORS origins
- [ ] Enable rate limiting (to be implemented)
- [ ] Set up reverse proxy (Nginx/Apache)
- [ ] Configure gunicorn/uwsgi for production WSGI server

### Recommended Production Stack

```
[Internet]
    ↓
[Nginx Reverse Proxy with SSL]
    ↓
[Gunicorn WSGI Server]
    ↓
[Flask Application]
    ↓
[PostgreSQL Database]
```

## Troubleshooting

### Database Connection Issues
```bash
# Check PostgreSQL is running
pg_isready -h localhost -p 5432

# Test connection
psql -h localhost -U aura_user -d aura_db
```

### JWT Token Issues
- Verify `JWT_SECRET_KEY` matches between runs
- Check token expiration time
- Ensure Authorization header format: `Bearer <token>`

### Permission Denied Errors
- Verify role_permissions table is seeded
- Check user role assignment
- Review audit logs for denied access attempts

## Support

For issues or questions:
- Internal Audit Team: audit-team@ecobank.com
- IT Support: it-support@ecobank.com

## License

Proprietary - Ecobank Group Internal Use Only
