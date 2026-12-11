#!/usr/bin/env sh
set -eu

PROJECT_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)"
BACKUP_DIR="${BACKUP_DIR:-$PROJECT_ROOT/backups}"
[ -f "$PROJECT_ROOT/.env" ] || { echo ".env not found" >&2; exit 1; }
if [ -z "${BACKUP_AGE_RECIPIENT:-}" ]; then
  BACKUP_AGE_RECIPIENT="$(sed -n 's/^BACKUP_AGE_RECIPIENT=//p' "$PROJECT_ROOT/.env" | head -n 1 | tr -d '\r')"
  BACKUP_AGE_RECIPIENT=${BACKUP_AGE_RECIPIENT#\"}
  BACKUP_AGE_RECIPIENT=${BACKUP_AGE_RECIPIENT%\"}
  BACKUP_AGE_RECIPIENT=${BACKUP_AGE_RECIPIENT#\'}
  BACKUP_AGE_RECIPIENT=${BACKUP_AGE_RECIPIENT%\'}
fi
case "$BACKUP_AGE_RECIPIENT" in
  age1*) ;;
  *) echo "Set BACKUP_AGE_RECIPIENT in .env to an age public key (age1...)." >&2; exit 1 ;;
esac
command -v docker >/dev/null 2>&1 || { echo "docker is required" >&2; exit 1; }
command -v age >/dev/null 2>&1 || { echo "age is required for encrypted backups" >&2; exit 1; }
mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"
umask 077
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
DB_TMP="$(mktemp "$BACKUP_DIR/.db-$STAMP.XXXXXX")"
MEDIA_TMP="$(mktemp "$BACKUP_DIR/.media-$STAMP.XXXXXX")"
trap 'rm -f "$DB_TMP" "$MEDIA_TMP"' EXIT HUP INT TERM

compose() {
  docker compose --project-directory "$PROJECT_ROOT" --env-file "$PROJECT_ROOT/.env" \
    -f "$PROJECT_ROOT/infrastructure/docker-compose.yml" -p microstar-store "$@"
}

# Store plaintext only in mode-0600 temporary files, encrypt, then remove them.
compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -Fc "$POSTGRES_DB"' > "$DB_TMP"
test -s "$DB_TMP"
age -r "$BACKUP_AGE_RECIPIENT" -o "$BACKUP_DIR/microstar-$STAMP.dump.age" "$DB_TMP"

docker run --rm --network none --read-only -v microstar-store_microstar_media:/data:ro alpine:3.21 tar -czf - -C /data . > "$MEDIA_TMP"
age -r "$BACKUP_AGE_RECIPIENT" -o "$BACKUP_DIR/microstar-media-$STAMP.tar.gz.age" "$MEDIA_TMP"
chmod 600 "$BACKUP_DIR/microstar-$STAMP.dump.age" "$BACKUP_DIR/microstar-media-$STAMP.tar.gz.age"
printf 'Encrypted PostgreSQL and media backups created in %s\n' "$BACKUP_DIR"
