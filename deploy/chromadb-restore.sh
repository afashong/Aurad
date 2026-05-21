#!/usr/bin/env bash
# ─── AURA — ChromaDB Restore Procedure ────────────────────────────────────────
# Usage:
#   ./deploy/chromadb-restore.sh [snapshot-file]
#
# Without an argument, lists available snapshots and exits.
# With a snapshot file path (relative to the backup volume), performs the
# restore and restarts the backend service.
#
# Examples:
#   ./deploy/chromadb-restore.sh                     # list snapshots
#   ./deploy/chromadb-restore.sh daily/chroma_20260401_030000.tar.gz
#
# Prerequisites: Docker + docker compose must be available.
# Run from the repository root (where docker-compose.yml lives).
# ──────────────────────────────────────────────────────────────────────────────
set -euo pipefail

COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.yml}"
BACKUP_VOLUME="aura_backup_data"      # matches the named volume in docker-compose.yml
CHROMA_VOLUME="aura_chroma_data"      # target volume to restore into
BACKUP_SUBDIR="chroma"                # subdirectory inside the backup volume

# ── List mode ─────────────────────────────────────────────────────────────────
if [[ $# -eq 0 ]]; then
  echo "Available ChromaDB snapshots:"
  docker run --rm \
    -v "${BACKUP_VOLUME}:/backups:ro" \
    alpine \
    sh -c "find /backups/${BACKUP_SUBDIR} -name '*.tar.gz' -printf '%T+ %p\n' | sort -r"
  echo ""
  echo "Usage: $0 <daily|weekly>/chroma_YYYYMMDD_HHMMSS.tar.gz"
  exit 0
fi

SNAPSHOT_PATH="$1"

# ── Safety checks ─────────────────────────────────────────────────────────────
echo "==> Target snapshot: ${BACKUP_SUBDIR}/${SNAPSHOT_PATH}"
echo ""
echo "WARNING: This will REPLACE all ChromaDB data. All ingested RAG documents"
echo "         will be rolled back to the snapshot date."
echo ""
read -r -p "Type 'restore' to confirm: " CONFIRM
if [[ "${CONFIRM}" != "restore" ]]; then
  echo "Aborted."
  exit 1
fi

# ── Stop backend to prevent writes during restore ─────────────────────────────
echo "==> Stopping backend service..."
docker compose -f "${COMPOSE_FILE}" stop backend

# ── Restore ───────────────────────────────────────────────────────────────────
echo "==> Restoring from ${BACKUP_SUBDIR}/${SNAPSHOT_PATH} ..."
docker run --rm \
  -v "${BACKUP_VOLUME}:/backups:ro" \
  -v "${CHROMA_VOLUME}:/dest" \
  alpine \
  sh -c "rm -rf /dest/* && tar -xzf /backups/${BACKUP_SUBDIR}/${SNAPSHOT_PATH} -C /dest && echo 'Restore complete.'"

# ── Restart backend ───────────────────────────────────────────────────────────
echo "==> Starting backend service..."
docker compose -f "${COMPOSE_FILE}" start backend

echo ""
echo "==> Done. Verify the restore:"
echo "    docker compose exec backend flask shell -c \"from src.ai.simple_retriever import AIService; print(AIService().list_collections())\""
