#!/usr/bin/env sh
# Restore a dump into a SEPARATE database and print row counts for comparison.
# Usage: TARGET_URL='postgresql://.../chapterlab_restore' deploy/restore.sh backups/<file>.dump
# Never point TARGET_URL at the production database.
set -eu
: "${TARGET_URL:?set TARGET_URL to an empty restore database}"
dump="${1:?pass the dump file}"
docker run --rm ${DOCKER_NET:+--network $DOCKER_NET} -i -e DST="$TARGET_URL" postgres:18 \
  sh -c 'pg_restore --no-owner --no-privileges --clean --if-exists -d "$DST"' < "$dump"
docker run --rm ${DOCKER_NET:+--network $DOCKER_NET} -e DST="$TARGET_URL" postgres:18 psql "$TARGET_URL" -c "
  SELECT 'users' t, count(*) FROM users UNION ALL SELECT 'lessons', count(*) FROM lessons
  UNION ALL SELECT 'study_packs', count(*) FROM study_packs UNION ALL SELECT 'questions', count(*) FROM questions
  UNION ALL SELECT 'attempts', count(*) FROM attempts UNION ALL SELECT 'generation_runs', count(*) FROM generation_runs;"
