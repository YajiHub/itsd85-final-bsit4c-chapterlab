#!/usr/bin/env sh
# Restore a Compose backup into a NEW database inside the db container and print row counts,
# so the restore can be checked without touching the live database.
#   deploy/compose-restore.sh ~/backups/db_2026-11-29_021500.sql [target_db]
# To replace the live database instead, stop the api, drop and recreate $POSTGRES_DB, then run
# this with target_db set to it and start the api again.
set -eu
PROJECT="${PROJECT:-chapterlab}"
dump="${1:?pass the .sql backup file}"
target="${2:-chapterlab_restore}"
dc() { docker compose -p "$PROJECT" exec -T db "$@"; }
dc sh -c "dropdb -U \"\$POSTGRES_USER\" --if-exists $target && createdb -U \"\$POSTGRES_USER\" $target"
dc sh -c "psql -q -v ON_ERROR_STOP=1 -U \"\$POSTGRES_USER\" $target" < "$dump"
dc sh -c "psql -U \"\$POSTGRES_USER\" -d $target -c \"
  SELECT 'users' AS table_name, count(*) FROM users UNION ALL SELECT 'lessons', count(*) FROM lessons
  UNION ALL SELECT 'lesson_materials', count(*) FROM lesson_materials
  UNION ALL SELECT 'study_packs', count(*) FROM study_packs UNION ALL SELECT 'questions', count(*) FROM questions
  UNION ALL SELECT 'attempts', count(*) FROM attempts UNION ALL SELECT 'attempt_items', count(*) FROM attempt_items
  UNION ALL SELECT 'review_cards', count(*) FROM review_cards
  UNION ALL SELECT 'generation_runs', count(*) FROM generation_runs ORDER BY 1;\""
