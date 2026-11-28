#!/usr/bin/env sh
# Dump the production DB to backups/chapterlab-<timestamp>.dump (custom format).
# Usage: SOURCE_URL='postgresql://...' deploy/backup.sh
# Runs pg_dump in Docker so no local Postgres client is needed (image major >= Neon server).
set -eu
: "${SOURCE_URL:?set SOURCE_URL to the database to back up}"
mkdir -p backups
out="backups/chapterlab-$(date -u +%Y%m%dT%H%M%SZ).dump"
docker run --rm ${DOCKER_NET:+--network $DOCKER_NET} -e SRC="$SOURCE_URL" -v "$PWD/backups:/backups" postgres:18 \
  sh -c 'pg_dump --format=custom --no-owner --no-privileges "$SRC"' > "$out"
echo "backup written: $out ($(wc -c < "$out") bytes)"
