#!/bin/bash
# Generates a self-signed TLS certificate for PostgreSQL.
# Runs once on first container initialisation via docker-entrypoint-initdb.d/.
# On subsequent starts the certs already exist in the named volume.
set -e

CERT_DIR=/var/lib/postgresql/data/certs

if [ -f "$CERT_DIR/server.crt" ] && [ -f "$CERT_DIR/server.key" ]; then
    echo "SSL certs already exist in $CERT_DIR — skipping generation."
    exit 0
fi

mkdir -p "$CERT_DIR"

openssl req -new -x509 -days 3650 -nodes -text \
    -out  "$CERT_DIR/server.crt" \
    -keyout "$CERT_DIR/server.key" \
    -subj "/C=GH/O=Ecobank/CN=aura-db"

# Postgres rejects key files that are group- or world-readable.
chmod 600 "$CERT_DIR/server.key"
chown postgres:postgres "$CERT_DIR/server.key" "$CERT_DIR/server.crt"

echo "SSL certificate generated at $CERT_DIR"
