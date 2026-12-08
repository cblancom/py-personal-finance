#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

usage() {
  cat <<'EOF'
Uso: scripts/restore.sh <archivo.dump> [--yes]

Restaura un respaldo creado por scripts/backup.sh. La API, la web y migrate
deben estar detenidos. Sin --yes, el script pide escribir RESTAURAR para
confirmar.
EOF
}

BACKUP_FILE="${1:-}"
ASSUME_YES=false
if [[ "${2:-}" == "--yes" ]]; then
  ASSUME_YES=true
fi

[[ -n "$BACKUP_FILE" ]] || {
  usage
  exit 1
}

if [[ "$BACKUP_FILE" != /* ]]; then
  BACKUP_FILE="$PWD/$BACKUP_FILE"
fi

cd "$REPO_ROOT"

ENV_FILE="${ENV_FILE:-.env.production}"
COMPOSE_FILE="${COMPOSE_FILE:-compose.prod.yaml}"
DB_SERVICE="${DB_SERVICE:-db}"

fail() {
  echo "restore: $*" >&2
  exit 1
}

log() {
  printf '%s %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*"
}

verify_checksum() {
  local file="$1"
  local checksum_file="$2"
  if command -v sha256sum >/dev/null 2>&1; then
    (cd "$(dirname "$file")" && sha256sum -c "$(basename "$checksum_file")")
  elif command -v shasum >/dev/null 2>&1; then
    (cd "$(dirname "$file")" && shasum -a 256 -c "$(basename "$checksum_file")")
  else
    return 1
  fi
}

command -v docker >/dev/null 2>&1 || fail "docker no está disponible"
[[ -f "$ENV_FILE" ]] || fail "no existe $ENV_FILE; créalo a partir de .env.production.example"
[[ -f "$COMPOSE_FILE" ]] || fail "no existe $COMPOSE_FILE"
[[ -f "$BACKUP_FILE" ]] || fail "no existe el archivo de respaldo: $BACKUP_FILE"

checksum_file="$BACKUP_FILE.sha256"
if [[ -f "$checksum_file" ]]; then
  verify_checksum "$BACKUP_FILE" "$checksum_file" >/dev/null ||
    fail "el checksum no coincide con $BACKUP_FILE"
  log "Checksum verificado"
fi

compose=(docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE")
"${compose[@]}" config -q || fail "la configuración de Docker Compose no es válida"

running="$("${compose[@]}" ps --services --filter status=running 2>/dev/null || true)"
grep -qx "$DB_SERVICE" <<<"$running" ||
  fail "el servicio $DB_SERVICE no está corriendo; levanta producción primero"

"${compose[@]}" exec -T "$DB_SERVICE" pg_restore --list <"$BACKUP_FILE" >/dev/null ||
  fail "el archivo no es un respaldo válido de pg_restore"

if grep -qx 'api' <<<"$running" || grep -qx 'web' <<<"$running" ||
  grep -qx 'migrate' <<<"$running"; then
  fail "detén api, web y migrate antes de restaurar: docker compose --env-file $ENV_FILE -f $COMPOSE_FILE stop api web migrate"
fi

if [[ "$ASSUME_YES" != true ]]; then
  echo "ATENCIÓN: esto reemplaza los datos actuales de la base de datos."
  read -r -p "Escribe RESTAURAR para continuar: " answer
  [[ "$answer" == "RESTAURAR" ]] || fail "restauración cancelada"
fi

log "Restaurando $BACKUP_FILE"
# Las variables se expanden dentro del contenedor, no en el host.
# shellcheck disable=SC2016
"${compose[@]}" exec -T "$DB_SERVICE" sh -c \
  'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner --no-privileges' \
  <"$BACKUP_FILE" ||
  fail "pg_restore falló"

log "Restauración completada"
log "Levanta la aplicación con: docker compose --env-file $ENV_FILE -f $COMPOSE_FILE up -d"
