# ─── AURA Backend — multi-stage build ────────────────────────────────────────
#
# Stage 1 (builder): installs all dependencies (including dev tools used at
#   build time) and pre-compiles .pyc files.
#
# Stage 2 (production): copies only the compiled packages and production
#   source code. mock_ad_service.py and tests/ are explicitly excluded so
#   they are never present in the production image.
#
# For local development, build with:
#   docker build --target builder -t aura-backend:dev .
# For production:
#   docker build -t aura-backend:latest .

# ── Stage 1: builder ──────────────────────────────────────────────────────────
FROM python:3.11-slim-bookworm AS builder

# System deps: gcc/g++ for C/C++ extensions (psycopg2-binary, chroma-hnswlib)
# libldap/libsasl omitted — auth uses USE_LOCAL_AUTH, no LDAP required
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    g++ \
    libpq-dev \
    curl \
    tesseract-ocr \
    tesseract-ocr-eng \
    poppler-utils \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /build

# Install production dependencies into /app/venv (same path as the production
# stage) so that script shebangs (e.g. #!/app/venv/bin/python3) remain valid
# after the COPY --from=builder step. Building into /build/venv and then
# copying to /app/venv would leave shebangs pointing at /build/venv/bin/python3
# which does not exist in the production container, causing
# "cannot execute: required file not found".
COPY requirements.txt .
RUN python -m venv /app/venv && \
    /app/venv/bin/pip install --no-cache-dir --upgrade pip && \
    /app/venv/bin/pip install --no-cache-dir torch \
        --index-url https://download.pytorch.org/whl/cpu && \
    /app/venv/bin/pip install --no-cache-dir -r requirements.txt

# Pre-download Faster Whisper model for airgapped deployment
RUN /app/venv/bin/python -c "from faster_whisper import WhisperModel; WhisperModel('base', device='auto', compute_type='int8'); print('Whisper base model cached')"

# Copy full source (including tests — needed only for this stage)
COPY . .

# Download Swagger UI assets at build time so /api/docs works on airgapped servers.
# CDN (unpkg.com) is unreachable on the production server; assets must be bundled
# into the image. curl is already installed above.
RUN mkdir -p src/static/swagger-ui && \
    curl -sLf "https://unpkg.com/swagger-ui-dist@5/swagger-ui.css" \
         -o src/static/swagger-ui/swagger-ui.css && \
    curl -sLf "https://unpkg.com/swagger-ui-dist@5/swagger-ui-bundle.js" \
         -o src/static/swagger-ui/swagger-ui-bundle.js && \
    echo "Swagger UI assets downloaded: $(du -sh src/static/swagger-ui/)"

# Pre-compile production source to .pyc — speeds up container startup
RUN /app/venv/bin/python -m compileall -q src/

# ── Stage 2: production ───────────────────────────────────────────────────────
FROM python:3.11-slim-bookworm AS production

# Runtime system libs only (no gcc/build tools, no LDAP)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    tesseract-ocr \
    poppler-utils \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Create the non-root user before any COPY so --chown can reference it.
# /app/uploads/forma is the intended volume mount point for ECAP output files.
RUN useradd -m -u 1001 aura && mkdir -p /app/uploads/forma

# Use --chown on every COPY so Docker sets ownership at transfer time,
# avoiding a separate chown -R layer that would duplicate the entire venv
# on disk (several GB for torch/ctranslate2) and exhaust the build host.
COPY --chown=aura:aura --from=builder /app/venv /app/venv

# Copy only production source — tests/ and mock service are intentionally omitted
COPY --chown=aura:aura --from=builder /build/src ./src
COPY --chown=aura:aura --from=builder /build/migrations ./migrations
COPY --chown=aura:aura --from=builder /build/requirements.txt ./requirements.txt
# Studio seed data — default agents and skills seeded into the volume on first boot
COPY --chown=aura:aura --from=builder /build/studio_defaults ./studio_defaults
# Initialisation scripts — run by entrypoint before gunicorn starts
COPY --chown=aura:aura --from=builder /build/scripts ./scripts
# Top-level routes package (agents_bp, skills_bp) imported by src/app.py
COPY --chown=aura:aura --from=builder /build/routes ./routes

# Copy entrypoint — handles fresh-DB bootstrap (db.create_all + stamp) vs
# normal upgrade path so flask db upgrade never runs against an empty schema.
COPY --chown=aura:aura entrypoint.sh /app/entrypoint.sh

# Remove mock auth service — it must not exist in the production image
RUN rm -f /app/src/services/mock_ad_service.py \
          /app/src/services/__pycache__/mock_ad_service.cpython-*.pyc \
    && chmod +x /app/entrypoint.sh

USER aura

ENV PATH="/app/venv/bin:$PATH" \
    PYTHONPATH="/app" \
    FLASK_APP="src.app:create_app" \
    FLASK_ENV="production"

EXPOSE 5000

ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["gunicorn", \
     "--bind", "0.0.0.0:5000", \
     "--workers", "4", \
     "--worker-class", "eventlet", \
     "--timeout", "120", \
     "--access-logfile", "-", \
     "--error-logfile", "-", \
     "src.app:create_app()"]
