#!/usr/bin/env sh
# Back up the Compose stack's database (D4). Run daily on the host (Git Bash from Task Scheduler,
# or cron on Linux): cd <checkout> && deploy/compose-backup.sh >> ~/backups/backup.log 2>&1
# Plain SQL dump, as in the course guide section 7.7. Keeps the newest 14 files.
set -eu
PROJECT="${PROJECT:-chapterlab}"
DIR="${BACKUP_DIR:-$HOME/backups}"
mkdir -p "$DIR"
out="$DIR/db_$(date -u +%F_%H%M%S).sql"
docker compose -p "$PROJECT" exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > "$out"
echo "backup written: $out ($(wc -c < "$out") bytes)"
ls -1t "$DIR"/db_*.sql | tail -n +15 | xargs -r rm --
