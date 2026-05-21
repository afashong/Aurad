#!/bin/bash
# AURA Backend Entrypoint
#
# Handles two bootstrap cases cleanly:
#
#   Fresh database (first deploy / CI):
#     - Alembic's alembic_version table does not exist
#     - db.create_all() creates the full schema from ORM models
#     - flask db stamp head marks all migrations as applied
#     - Subsequent deploys follow the normal upgrade path
#
#   Existing database (subsequent deploys):
#     - alembic_version exists; flask db upgrade applies any pending migrations
#
# This pattern is the standard approach for Flask/Alembic projects that
# introduced migration management after the initial schema was created.
set -e

echo "[entrypoint] Detecting database state..."

HAS_ALEMBIC=$(python - <<'PYEOF'
import sys
try:
    from src.app import create_app
    from src.models import db
    from sqlalchemy import inspect as sa_inspect
    app = create_app()
    with app.app_context():
        inspector = sa_inspect(db.engine)
        print("yes" if "alembic_version" in inspector.get_table_names() else "no")
except Exception as exc:
    print(f"error: {exc}", file=sys.stderr)
    sys.exit(1)
PYEOF
)

if [ "$HAS_ALEMBIC" = "no" ]; then
    echo "[entrypoint] Fresh database — applying schema baseline via db.create_all()..."
    python - <<'PYEOF'
from src.app import create_app
from src.models import db
app = create_app()
with app.app_context():
    db.create_all()
    print("[entrypoint] Schema created from ORM models.")
PYEOF
    echo "[entrypoint] Stamping migration head..."
    flask db stamp head
    echo "[entrypoint] Seeding permissions and default admin user..."
    flask seed-db
    echo "[entrypoint] Baseline complete — all migrations marked as applied."
else
    echo "[entrypoint] Existing database — running pending migrations..."
    flask db upgrade
    echo "[entrypoint] Migrations complete."
fi

echo "[entrypoint] Initialising Skills & Agents Studio..."
python scripts/init_studio.py || echo "[entrypoint] WARNING: Studio init failed — continuing startup."

echo "[entrypoint] Starting application..."
exec "$@"
