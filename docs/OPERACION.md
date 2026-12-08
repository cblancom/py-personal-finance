# Operación — Py Personal Finance

Guía para ejecutar la aplicación en modo de uso diario, respaldar los datos y
resolver problemas del entorno local.

La aplicación está pensada para ejecutarse en local. No incluye autenticación y
no debe exponerse a Internet ni a la LAN.

## Contenido

- [Entrega de producción local](#entrega-de-producción-local)
- [Respaldo de producción](#respaldo-de-producción)
- [Variables de entorno](#variables-de-entorno)
- [Solución de problemas](#solución-de-problemas)

## Entrega de producción local

La entrega de producción usa `compose.prod.yaml`: compila el frontend, lo sirve
con Nginx y publica únicamente la web en `127.0.0.1:3001`. La API y PostgreSQL
quedan dentro de la red de Docker.

| Servicio | URL |
|---|---|
| Interfaz web | http://127.0.0.1:3001 |
| API a través de Nginx | http://127.0.0.1:3001/api/... |
| Salud de Nginx | http://127.0.0.1:3001/healthz |
| Salud de la API | http://127.0.0.1:3001/api/health |
| OpenAPI | No disponible |
| PostgreSQL | No publicado en el host |

OpenAPI se publica solo en desarrollo. En producción, `/docs` y
`/openapi.json` no se reenvían a la API; la ruta `/docs` del puerto `3001`
devuelve la aplicación React por el fallback SPA.

### Preparar el entorno

Detén primero el entorno de desarrollo, porque ambos usan el puerto `3001`:

```bash
docker compose down
```

Crea el archivo de producción a partir de la plantilla y cambia la contraseña:

```bash
cp -n .env.production.example .env.production
chmod 600 .env.production
```

`.env.production` está ignorado por Git. `DATABASE_URL` debe usar la misma
contraseña que `POSTGRES_PASSWORD`; si contiene caracteres especiales,
codifícalos en la URL. Los valores de ejemplo no sirven para uso real.

| Variable | Obligatoria | Uso |
|---|---|---|
| `POSTGRES_DB` | No; por defecto `personal_finance` | Nombre de la base de datos |
| `POSTGRES_USER` | No; por defecto `personal_finance` | Usuario de PostgreSQL |
| `POSTGRES_PASSWORD` | Sí | Contraseña de PostgreSQL; no uses el valor de ejemplo |
| `DATABASE_URL` | Sí | URL interna `postgresql+psycopg://...@db:5432/...` |
| `WEB_PORT` | No; por defecto `3001` | Puerto publicado solo en `127.0.0.1` |

### Construir y arrancar

```bash
docker compose --env-file .env.production -f compose.prod.yaml up --build -d
docker compose --env-file .env.production -f compose.prod.yaml ps
```

El servicio `migrate` aplica Alembic y termina antes de que arranque `api`. Si
falla, la API no arranca.

Comprobaciones:

```bash
curl -fsS http://127.0.0.1:3001/healthz
curl -fsS http://127.0.0.1:3001/api/health
WEB_PORT=3001 ./scripts/smoke.sh
```

La prueba de humo comprueba la web, Nginx, el proxy de la API, el resumen y el
fallback SPA sin modificar datos.

### Estado y logs

```bash
docker compose --env-file .env.production -f compose.prod.yaml ps
docker compose --env-file .env.production -f compose.prod.yaml logs -f
```

### Detener y reiniciar

```bash
docker compose --env-file .env.production -f compose.prod.yaml down
docker compose --env-file .env.production -f compose.prod.yaml up -d
```

`down` conserva el volumen. No uses `down -v` salvo que quieras borrar los datos
y tengas autorización explícita.

Para volver al entorno de desarrollo, detén producción y vuelve a levantar el
Compose de desarrollo:

```bash
docker compose --env-file .env.production -f compose.prod.yaml down
docker compose up -d
```

### Diferencias con desarrollo

| Desarrollo | Producción local |
|---|---|
| `compose.yaml` | `compose.prod.yaml` |
| Vite con recarga y código montado | Nginx con frontend compilado |
| API con `--reload` y dependencias de prueba | API sin recarga y solo dependencias de ejecución |
| Web `3001`, API `8000` y PostgreSQL `5433` en localhost | Solo web `3001` en `127.0.0.1` |
| Migraciones manuales | Servicio `migrate` antes de la API |

La entrega es local y no debe exponerse a Internet ni a la LAN. TLS y
autenticación quedan fuera del alcance.

## Respaldo de producción

La entrega de producción conserva los datos en el volumen
`py-personal-finance-prod_postgres_data`.

### Respaldo automatizado

`scripts/backup.sh` crea un respaldo en formato custom de PostgreSQL, lo verifica
con `pg_restore --list` y guarda un checksum SHA-256 junto al archivo. Requiere
que el Compose de producción esté levantado y `.env.production` configurado:

```bash
./scripts/backup.sh
```

El resultado queda en `backups/` por defecto:

```text
backups/
├── py-personal-finance-20261207T030000Z.dump
└── py-personal-finance-20261207T030000Z.dump.sha256
```

El script conserva los últimos **30 días** por defecto y elimina los respaldos
más antiguos. Se puede configurar con variables de entorno:

| Variable | Valor por defecto | Uso |
|---|---|---|
| `ENV_FILE` | `.env.production` | Archivo de variables de producción |
| `COMPOSE_FILE` | `compose.prod.yaml` | Compose de producción |
| `DB_SERVICE` | `db` | Servicio de PostgreSQL en Compose |
| `BACKUP_DIR` | `backups` | Directorio de respaldos |
| `BACKUP_RETENTION_DAYS` | `30` | Días que se conservan los respaldos |
| `BACKUP_PREFIX` | `py-personal-finance` | Prefijo de los archivos |

El directorio `backups/` está ignorado por Git y por el contexto de Docker.

#### Programar el respaldo

Con `cron`, desde la raíz del repositorio:

```cron
0 3 * * * cd /ruta/a/py-personal-finance && ./scripts/backup.sh >> "$HOME/py-personal-finance-backup.log" 2>&1
```

También se puede usar un timer de systemd de usuario:

```ini
# ~/.config/systemd/user/py-personal-finance-backup.service
[Unit]
Description=Respaldo de Py Personal Finance

[Service]
Type=oneshot
WorkingDirectory=/ruta/a/py-personal-finance
ExecStart=/ruta/a/py-personal-finance/scripts/backup.sh
```

```ini
# ~/.config/systemd/user/py-personal-finance-backup.timer
[Unit]
Description=Timer de respaldo de Py Personal Finance

[Timer]
OnCalendar=*-*-* 03:00:00
Persistent=true

[Install]
WantedBy=timers.target
```

```bash
systemctl --user daemon-reload
systemctl --user enable --now py-personal-finance-backup.timer
```

Los respaldos locales no protegen contra la pérdida del disco. Copia
periódicamente `backups/` a otro disco o a un almacenamiento externo, y guarda
`.env.production` por separado en un lugar seguro.

### Restauración

Detén la API, la web y el servicio de migraciones antes de restaurar:

```bash
docker compose --env-file .env.production -f compose.prod.yaml stop api web migrate
./scripts/restore.sh backups/py-personal-finance-20261207T030000Z.dump
docker compose --env-file .env.production -f compose.prod.yaml up -d
```

`restore.sh` verifica el checksum (si existe), valida el archivo con
`pg_restore --list`, pide escribir `RESTAURAR` y reemplaza los datos con
`pg_restore --clean --if-exists`. En automatización se puede usar `--yes`, pero
solo en un entorno controlado. Espera el formato custom generado por
`backup.sh`; para un `.sql` plano, restáuralo manualmente con `psql`.

Al volver a levantar la aplicación, el servicio `migrate` aplica las
migraciones pendientes. Comprueba la restauración con:

```bash
WEB_PORT=3001 ./scripts/smoke.sh
```

### Respaldo manual

Si no puedes usar el script:

```bash
docker compose --env-file .env.production -f compose.prod.yaml exec -T db \
  sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom --no-owner --no-privileges' \
  > respaldo.dump
```

La exportación CSV/XLSX de la interfaz sirve como respaldo de movimientos, pero
no sustituye un `pg_dump`: no incluye asignaciones mensuales, pendientes, lotes
de importación ni historial. Para una restauración completa, usa el respaldo de
PostgreSQL.

## Variables de entorno

La entrega de producción usa `.env.production`; la tabla de variables
obligatorias está en [Preparar el entorno](#preparar-el-entorno). No uses los
valores de ejemplo en producción.

Las variables de desarrollo (`.env.example`) y el detalle de `DATABASE_URL`,
`TEST_DATABASE_URL` y `VITE_API_PROXY_TARGET` están en
[`DESARROLLO.md`](DESARROLLO.md#variables-de-entorno).

## Solución de problemas

### La entrega de producción no arranca

```bash
docker compose --env-file .env.production -f compose.prod.yaml ps -a
docker compose --env-file .env.production -f compose.prod.yaml logs migrate api web
docker compose --env-file .env.production -f compose.prod.yaml config -q
```

Comprueba que el entorno de desarrollo esté detenido y que
`POSTGRES_PASSWORD` y `DATABASE_URL` estén definidos. Si `migrate` falla, la API
no arranca por diseño.

### OpenAPI no funciona en producción

Es esperado. La documentación OpenAPI está disponible solo en desarrollo. Para
consultarla, detén producción y levanta el Compose de desarrollo:

```bash
docker compose --env-file .env.production -f compose.prod.yaml down
docker compose up -d
```

Después abre `http://localhost:8000/docs`. En producción, `/docs` en el puerto
`3001` devuelve la aplicación React, no OpenAPI.

### La interfaz muestra "No se pudieron cargar los datos"

En desarrollo:

```bash
docker compose ps
curl -i http://localhost:8000/api/health
docker compose logs api
```

Si PostgreSQL está detenido, la API responde `503`; es el comportamiento
esperado.

En producción, usa `http://127.0.0.1:3001/api/health` y revisa los logs de `api`
y `web` con `compose.prod.yaml`.

### Un puerto está ocupado

En desarrollo, cambia `API_PORT`, `WEB_PORT` o `DB_PORT` en `.env` y vuelve a
levantar:

```bash
docker compose up -d
```

En producción, cambia `WEB_PORT` en `.env.production` y vuelve a levantar el
Compose de producción.

### Se perdió la base de datos

Evita `docker compose down -v` salvo que quieras borrar el volumen.
`docker compose down` conserva los datos. Si necesitas recuperar información,
restaura el último `pg_dump` en un entorno controlado.
