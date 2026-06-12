# AURA UAT Deployment Bundle

This bundle is for the six-month UAT run.

## Contents

- `aura-backend-uat-image.tar` - Docker image export for `aura-backend:uat`
- `aura-frontend-uat-image.tar` - Docker image export for `aura-frontend:uat`
- `aura-chroma-backup-uat-image.tar` - Docker image export for `aura-chroma-backup:uat`
- `init-ssl.sh` - PostgreSQL SSL initialization script
- `docker-compose.prod.yml` - production-style Compose stack
- `nginx.conf` - TLS reverse proxy configuration
- `ssl/` - TLS certificate placeholder directory
- `monitoring/` - Prometheus/Grafana/Alertmanager configuration
- `root.env.uat.template` - root `.env` values consumed by Compose
- `backend.env.uat.template` - backend `.env` values

## Required Images

This bundle includes the AURA backend, frontend, and Chroma backup image
exports.

## Satellite Routing Mode

This UAT bundle assumes Ollama and the satellite webapps already run on the
RHEL host, reachable from AURA containers through `host.docker.internal`:

- Ollama: `11434`
- ADERM: `3003`
- PreRat: `4000`
- ARat: `3006`
- Forma: `3005`

If you enable the optional `satellites` Compose profile, also build or load:

- `aura-aderm:uat`
- `aura-prerat:uat`
- `aura-forma:uat`
- `aura-arat:uat`

Do not mix these two modes without changing `nginx.conf` and the backend
`*_URL` settings together. In host-satellite mode, keep the defaults above. In
Compose-satellite mode, route to the Compose service names and their internal
ports.

## Load Included Image

```bash
docker load -i aura-backend-uat-image.tar
docker load -i aura-frontend-uat-image.tar
docker load -i aura-chroma-backup-uat-image.tar
docker image inspect aura-backend:uat
docker image inspect aura-frontend:uat
docker image inspect aura-chroma-backup:uat
```

## Configure

Copy the templates before editing:

```bash
cp root.env.uat.template .env
mkdir -p backend
cp backend.env.uat.template backend/.env
```

Replace every `CHANGE_ME`, `GENERATE_STRONG_RANDOM_KEY`, and `GENERATE_FERNET_KEY` value before starting UAT.

Generate `TOTP_ENCRYPTION_KEY` with:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

## SSL

`init-ssl.sh` is included at the bundle root. The production Compose file mounts it into PostgreSQL at:

```text
/docker-entrypoint-initdb.d/init-ssl.sh
```

Nginx expects these files under `ssl/`:

```text
ssl/fullchain.pem
ssl/privkey.pem
ssl/dhparam.pem
```

Use Ecobank/internal CA certificates for the six-month production-like UAT.

## Start

```bash
docker compose --env-file .env -f docker-compose.prod.yml up -d
```

## Required Smoke Test

Before the six-month UAT starts, run these checks from the UAT network:

```bash
docker compose --env-file .env -f docker-compose.prod.yml ps
curl -k https://10.4.138.29/health
curl -k https://10.4.138.29/api/v1/auth/verify
```

Expected result:

- `aura-backend`, `aura-frontend`, `aura-worker`, `aura-beat`, `db`, and `redis`
  are healthy.
- `/health` returns a minimal liveness response.
- `/api/v1/auth/verify` returns `401` without credentials, proving the API path
  routes through Nginx and still enforces authentication.

## Regression Tests

For targeted backend regressions, use `pytest-targeted.ini` so the global
coverage gate does not fail intentionally narrow test runs:

```bash
python -m pytest -c pytest-targeted.ini tests/test_auth.py tests/test_middleware.py tests/test_shipping_regressions.py -q
```

Run the full coverage suite before live production promotion:

```bash
python -m pytest
```
