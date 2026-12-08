#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$REPO_ROOT"

ENV_FILE="${ENV_FILE:-.env.production}"
COMPOSE_FILE="${COMPOSE_FILE:-compose.prod.yaml}"
DB_SERVICE="${DB_SERVICE:-db}"
BACKUP_DIR="${BACKUP_DIR:-backups}"
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-30}"
PREFIX="${BACKUP_PREFIX:-py-personal-finance}"

fail() {
  echo "backup: $*" >&2
  exit 1
}

log() {
  printf '%s %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*"
}

checksum() {
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$1"
  elif command -v shasum >/dev/null 2>&1; then
    shasum -a 256 "$1"
  else
    return 1
  fi
}

command -v docker >/dev/null 2>&1 || fail "docker no está disponible"
[[ -f "$ENV_FILE" ]] || fail "no existe $ENV_FILE; créalo a partir de .env.production.example"
[[ -f "$COMPOSE_FILE" ]] || fail "no existe $COMPOSE_FILE"
[[ "$RETENTION_DAYS" =~ ^[0-9]+$ ]] || fail "BACKUP_RETENTION_DAYS debe ser un número entero"

compose=(docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE")
"${compose[@]}" config -q || fail "la configuración de Docker Compose no es válida"

running="$("${compose[@]}" ps --services --filter status=running 2>/dev/null || true)"
grep -qx "$DB_SERVICE" <<<"$running" ||
  fail "el servicio $DB_SERVICE no está corriendo; levanta producción primero"

mkdir -p "$BACKUP_DIR"
umask 077

timestamp="$(date -u +%Y%m%dT%H%M%SZ)"
backup_file="$BACKUP_DIR/$PREFIX-$timestamp.dump"
tmp_file="$backup_file.tmp"

cleanup() {
  rm -f "$tmp_file"
}
trap cleanup EXIT

log "Creando respaldo en $backup_file"
# Las variables se expanden dentro del contenedor, no en el host.
# shellcheck disable=SC2016
"${compose[@]}" exec -T "$DB_SERVICE" sh -c \
  'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom --no-owner --no-privileges' \
  >"$tmp_file" ||
  fail "pg_dump falló"

[[ -s "$tmp_file" ]] || fail "pg_dump generó un archivo vacío"

"${compose[@]}" exec -T "$DB_SERVICE" pg_restore --list <"$tmp_file" >/dev/null ||
  fail "el respaldo no se pudo verificar con pg_restore"

mv "$tmp_file" "$backup_file"
if (
  cd "$BACKUP_DIR"
  checksum "$(basename "$backup_file")" >"$(basename "$backup_file").sha256"
); then
  log "Checksum guardado en $backup_file.sha256"
else
  rm -f "$backup_file.sha256"
  log "No hay herramienta de checksum disponible; se omite el archivo .sha256"
fi

log "Respaldo verificado: $(du -h "$backup_file" | cut -f1)"

while IFS= read -r old_file; do
  log "Eliminado por retención: $old_file"
done < <(
  find "$BACKUP_DIR" -maxdepth 1 -type f -name "$PREFIX-*.dump*" \
    -mtime +"$RETENTION_DAYS" -print -delete
)

log "Respaldo completado"
