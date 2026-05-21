# AURA Deployment Guide — Linux Server (Air-Gapped)

This guide covers deploying AURA on an air-gapped Linux server (Ubuntu 22.04 / RHEL 9 / Debian 12).
All required Python packages are pre-bundled in `backend/offline_packages_linux/` — no internet needed on the target.

---

## Prerequisites

- Python 3.11
- PostgreSQL 15+
- Redis 7+
- Ollama (with models pre-pulled on an internet-connected machine and transferred)
- Nginx (for reverse proxy + frontend serving)
- `git` (to clone/copy the repo)

---

## 1. Transfer Files to the Air-Gapped Server

Copy the entire project to the server (USB, internal file share, etc.):

```bash
# On server — extract or copy project
cp -r /media/usb/AURA-UI /opt/aura
cd /opt/aura
```

---

## 2. Python Setup

```bash
# Install Python 3.11 (if not present — use offline .deb/.rpm from USB)
python3.11 --version

# Create virtual environment
cd /opt/aura/backend
python3.11 -m venv venv
source venv/bin/activate
```

### Install Python packages (fully offline)

All 158 wheels are in `backend/offline_packages_linux/` — no PyPI access needed:

```bash
pip install --no-index --find-links=offline_packages_linux -r requirements.txt
```

> **Note:** If you add new packages to `requirements.txt`, re-run `download_linux_packages.ps1`
> on an internet-connected Windows machine, commit the updated `offline_packages_linux/`,
> then re-run the command above on the server.

---

## 3. Environment Configuration

```bash
cp /opt/aura/backend/.env.example /opt/aura/backend/.env
nano /opt/aura/backend/.env
```

Key values to set:

```env
FLASK_ENV=production
SECRET_KEY=<run: python -c "import secrets; print(secrets.token_hex(32))">
JWT_SECRET_KEY=<run: python -c "import secrets; print(secrets.token_hex(32))">

DATABASE_URL=postgresql://aura_user:StrongPassword@localhost:5432/aura_db

CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/0

OLLAMA_API_URL=http://localhost:11434

USE_MOCK_AUTH=false
AD_SERVER=ldap://dc01.ecobank.com
AD_BASE_DN=DC=ecobank,DC=com
AD_USE_SSL=true
AD_SERVICE_ACCOUNT=svc_aura@ecobank.com
AD_SERVICE_PASSWORD=<service-account-password>

MAIL_SERVER=smtp.ecobank.com
MAIL_PORT=587
MAIL_USE_TLS=true
MAIL_USERNAME=aura@ecobank.com
MAIL_PASSWORD=<mail-password>

CORS_ORIGINS=https://aura.ecobank.com

ADMIN_EMAIL=admin@ecobank.com
ADMIN_PASSWORD=<strong-password>
```

---

## 4. PostgreSQL Setup

```bash
# Create database and user
sudo -u postgres psql <<EOF
CREATE DATABASE aura_db;
CREATE USER aura_user WITH ENCRYPTED PASSWORD 'StrongPassword';
GRANT ALL PRIVILEGES ON DATABASE aura_db TO aura_user;
EOF

# Run migrations and seed
cd /opt/aura/backend
source venv/bin/activate
flask db upgrade
flask seed-db
```

---

## 5. Redis

```bash
# Start Redis (install offline from .deb/.rpm if needed)
sudo systemctl enable --now redis-server
redis-cli ping  # should return PONG
```

---

## 6. Ollama Setup (Air-Gapped)

On an internet-connected machine, pull and export the models:

```bash
# Pull models
ollama pull qwen2.5:7b-instruct
ollama pull qwen2.5:14b-instruct
ollama pull qwen2.5:32b-instruct

# Copy the Ollama model store to USB
# Linux model path: ~/.ollama/models
tar -czf ollama-models.tar.gz ~/.ollama/models
```

On the air-gapped server:

```bash
# Extract models
tar -xzf /media/usb/ollama-models.tar.gz -C ~/

# Install Ollama binary from USB (download installer offline)
# https://ollama.com/download/linux (download on internet machine)
curl -fsSL https://ollama.com/install.sh | sh  # or install the .deb offline

# Start Ollama
sudo systemctl enable --now ollama
ollama list  # verify models are present
```

---

## 7. Systemd Services

### Backend (Gunicorn + eventlet)

```bash
sudo nano /etc/systemd/system/aura-backend.service
```

```ini
[Unit]
Description=AURA Backend API
After=network.target postgresql.service redis.service

[Service]
User=aura
WorkingDirectory=/opt/aura/backend
ExecStart=/opt/aura/backend/venv/bin/gunicorn \
    --worker-class eventlet \
    --workers 1 \
    --bind 0.0.0.0:5000 \
    --timeout 300 \
    "src.app:create_app()"
EnvironmentFile=/opt/aura/backend/.env
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

### Celery Worker

```bash
sudo nano /etc/systemd/system/aura-celery.service
```

```ini
[Unit]
Description=AURA Celery Worker
After=network.target redis.service

[Service]
User=aura
WorkingDirectory=/opt/aura/backend
ExecStart=/opt/aura/backend/venv/bin/celery \
    -A src.app:celery_app worker \
    -Q heavy,default -c 2 --loglevel=info
EnvironmentFile=/opt/aura/backend/.env
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

### Celery Beat (deadline reminders)

```bash
sudo nano /etc/systemd/system/aura-celery-beat.service
```

```ini
[Unit]
Description=AURA Celery Beat Scheduler
After=network.target redis.service

[Service]
User=aura
WorkingDirectory=/opt/aura/backend
ExecStart=/opt/aura/backend/venv/bin/celery \
    -A src.app:celery_app beat --loglevel=info
EnvironmentFile=/opt/aura/backend/.env
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

```bash
# Enable and start all services
sudo systemctl daemon-reload
sudo systemctl enable --now aura-backend aura-celery aura-celery-beat
sudo systemctl status aura-backend
```

---

## 8. Nginx (Frontend + Reverse Proxy)

```bash
sudo nano /etc/nginx/sites-available/aura
```

```nginx
server {
    listen 80;
    server_name aura.ecobank.com;

    # Frontend (pre-built dist/ committed to git)
    root /opt/aura/dist;
    index index.html;

    # SPA fallback
    location / {
        try_files $uri $uri/ /index.html;
    }

    # Backend API proxy
    location /api/ {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_read_timeout 600s;  # long timeout for LLM calls
    }

    # WebSocket (Socket.IO)
    location /socket.io/ {
        proxy_pass http://127.0.0.1:5000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_read_timeout 600s;
    }

    # SSE streaming (AI chat)
    location /api/chat/ {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_buffering off;
        proxy_cache off;
        proxy_read_timeout 600s;
        proxy_set_header X-Accel-Buffering no;
    }
}
```

```bash
sudo ln -s /etc/nginx/sites-available/aura /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

---

## 9. Service Account

```bash
# Create dedicated user
sudo useradd -r -s /bin/false -d /opt/aura aura
sudo chown -R aura:aura /opt/aura
```

---

## Post-Deployment Checks

```bash
# Backend health
curl http://localhost:5000/health

# Test login
curl -s -X POST http://localhost:5000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"samuel.acheampong","password":"dev123"}' | python3 -m json.tool

# Celery worker
sudo journalctl -u aura-celery -n 50

# Backend logs
sudo journalctl -u aura-backend -f
```

---

## Updating (Air-Gapped)

```bash
# Stop services
sudo systemctl stop aura-backend aura-celery aura-celery-beat

# Copy new code from USB
cp -r /media/usb/AURA-UI/. /opt/aura/

# Re-install any new Python packages
cd /opt/aura/backend
source venv/bin/activate
pip install --no-index --find-links=offline_packages_linux -r requirements.txt

# Run any new migrations
flask db upgrade

# Restart
sudo systemctl start aura-backend aura-celery aura-celery-beat
```

---

## Security Checklist (Linux)

- [ ] `SECRET_KEY` and `JWT_SECRET_KEY` set to random values
- [ ] `.env` file permissions: `chmod 600 /opt/aura/backend/.env`
- [ ] Services run as `aura` user (not root)
- [ ] Firewall: only ports 80/443 open externally; 5000/6379 internal only
- [ ] PostgreSQL configured for localhost connections only (`pg_hba.conf`)
- [ ] CORS restricted to production domain
- [ ] SSL certificate configured in Nginx for HTTPS
- [ ] `USE_MOCK_AUTH=false` in production
