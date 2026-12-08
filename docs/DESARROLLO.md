# Desarrollo — Py Personal Finance

Guía para desarrollar la aplicación sin depender del flujo de producción.

## Contenido

- [Requisitos](#requisitos)
- [Desarrollo con Docker](#desarrollo-con-docker)
- [Backend local](#backend-local)
- [Frontend local](#frontend-local)
- [Datos de ejemplo](#datos-de-ejemplo)
- [Pruebas y calidad](#pruebas-y-calidad)
- [Migraciones](#migraciones)
- [Variables de entorno](#variables-de-entorno)
- [Estructura](#estructura)
- [Solución de problemas](#solución-de-problemas)

## Requisitos

- Python 3.13 y `uv`.
- Node.js 20 y `npm`.
- Docker y Docker Compose.
- PostgreSQL 16 (recomendado en Docker).

## Desarrollo con Docker

El flujo principal usa `compose.yaml` y publica la API, OpenAPI y PostgreSQL en
localhost:

```bash
cp .env.example .env
docker compose up --build -d
docker compose ps
```

| Servicio | URL |
|---|---|
| Interfaz web | http://localhost:3001 |
| API | http://localhost:8000 |
| Documentación OpenAPI | http://localhost:8000/docs |
| Salud de la API | http://localhost:8000/api/health |
| PostgreSQL | `localhost:5433` (solo localhost) |

No ejecutes este Compose al mismo tiempo que la entrega de producción: ambos
usan el puerto `3001`.

Para detener los servicios sin borrar datos:

```bash
docker compose down
```

`docker compose down -v` elimina el volumen de PostgreSQL y requiere
autorización explícita.

## Backend local

Con PostgreSQL en Docker y el archivo `.env` en la raíz:

```bash
docker compose up db -d
cp .env.example .env
cd backend
uv sync
uv run --env-file ../.env uvicorn app.main:app --reload --port 8000
```

El comando requiere `DATABASE_URL`. Puedes exportarla directamente en lugar de
usar `--env-file`:

```bash
DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5433/personal_finance \
  uv run uvicorn app.main:app --reload --port 8000
```

## Frontend local

```bash
cd frontend
npm ci
npm run dev
```

Vite escucha en `http://localhost:5173` y redirige `/api` a
`http://localhost:8000` por defecto. Para apuntar a otro backend:

```bash
VITE_API_PROXY_TARGET=http://localhost:8001 npm run dev
```

Dentro de Docker Compose el proxy apunta a `http://api:8000`.

## Datos de ejemplo

`scripts/seed_demo.py` carga datos ficticios a través de la API. Sirve para
probar la interfaz con datos similares a los de las capturas de `docs/images/`.

```bash
python3 scripts/seed_demo.py --year 2026
```

Por defecto se conecta a `http://127.0.0.1:3001` (la web de Docker) para
funcionar tanto en desarrollo como en producción local. Si ejecutas el frontend
con `npm run dev`, usa `--api-url http://127.0.0.1:5173` o directamente
`http://127.0.0.1:8000`. Opciones:

| Opción | Uso |
|---|---|
| `--api-url` | URL base; por ejemplo `http://127.0.0.1:8000` si solo tienes la API |
| `--year` | Año principal; también carga el año anterior |
| `--force` | Añade los datos aunque la base ya tenga movimientos |
| `--skip-pending` | No crea la importación de ejemplo con pendientes |

El script crea dos años de movimientos (aproximadamente 42 ingresos y 200
gastos), porcentajes mensuales `50/30/20` y un lote de importación con 8 filas:
1 importada y 7 pendientes. Se niega a ejecutarse si la base ya contiene
movimientos o pendientes, salvo que uses `--force`.

No lo ejecutes sobre una base con datos reales. Las capturas del README se
generaron con estos datos ficticios.

También hay archivos CSV de ejemplo en `docs/demo/`:

- `ingresos-ejemplo.csv`
- `gastos-ejemplo.csv`
- `gastos-con-pendientes.csv` (incluye errores intencionales)

### Capturas

Las imágenes de `docs/images/` se generaron con los datos de ejemplo en una base
desechable y se guardaron en WebP. Si actualizas la interfaz, regenera las
capturas con datos ficticios y evita incluir información real.

## Pruebas y calidad

### Backend

```bash
cd backend
uv sync
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

Las pruebas unitarias no necesitan PostgreSQL. Las de integración cubren
ingresos, gastos y resumen; usan `TEST_DATABASE_URL`, crean o reutilizan
`personal_finance_test`, ejecutan migraciones, limpian `ingresos` y `gastos`
entre casos y se omiten si la variable no está configurada.

Suite completa con Docker Compose:

```bash
docker compose exec api uv run pytest
```

Suite completa en local, usando el `.env` de la raíz:

```bash
cd backend
uv run --env-file ../.env pytest
```

Sin `TEST_DATABASE_URL`, `uv run pytest` ejecuta solo las unitarias y omite las
de integración.

### Frontend

```bash
cd frontend
npm ci
npm run lint
npm run typecheck
npm run test
npm run build
```

Las pruebas del frontend simulan `fetch`; no requieren la API en ejecución.

### Integración continua

`.github/workflows/ci.yml` se ejecuta en cada push y pull request a `main`, y
también manualmente con `workflow_dispatch`. Tiene tres trabajos:

- **Backend**: levanta PostgreSQL 16, instala dependencias con `uv`, ejecuta
  `ruff`, aplica migraciones y corre `pytest`.
- **Frontend**: instala con `npm ci`, ejecuta lint, typecheck, pruebas y build.
- **Producción y respaldos**: valida ambos Compose, levanta la entrega de
  producción, carga datos de ejemplo, ejecuta el smoke test, crea un respaldo,
  lo restaura y comprueba que los datos sobrevivieron.

El badge de estado está en el README. Para reproducir el CI en local, usa los
mismos comandos de las secciones anteriores.

## Migraciones

Alembic es la única vía para modificar el esquema. La revisión base `0001` no
crea tablas de dominio; solo registra la versión en `alembic_version`.

Con Docker Compose de desarrollo:

```bash
docker compose exec api uv run alembic upgrade head
docker compose exec api uv run alembic current
docker compose exec api uv run alembic downgrade -1
```

Para crear una migración después de modificar modelos:

```bash
docker compose exec api uv run alembic revision --autogenerate -m "describe change"
docker compose exec api uv run alembic upgrade head
```

Revisa siempre el archivo generado antes de aplicarlo. No se usa
`Base.metadata.create_all()`.

En producción, el servicio `migrate` ejecuta `alembic upgrade head` antes de
arrancar la API. Para volver a aplicarlo o consultar la revisión actual:

```bash
docker compose --env-file .env.production -f compose.prod.yaml run --rm migrate
docker compose --env-file .env.production -f compose.prod.yaml exec -T api alembic current
```

En local:

```bash
cd backend
uv run --env-file ../.env alembic upgrade head
```

## Variables de entorno

`.env` está ignorado por Git. `.env.example` contiene únicamente valores de
desarrollo.

| Variable | Valor por defecto | Uso |
|---|---|---|
| `POSTGRES_DB` | `personal_finance` | Nombre de la base de datos |
| `POSTGRES_USER` | `postgres` | Usuario de PostgreSQL |
| `POSTGRES_PASSWORD` | `postgres` | Contraseña local de desarrollo |
| `DB_PORT` | `5433` | Puerto de PostgreSQL en localhost |
| `API_PORT` | `8000` | Puerto de la API en localhost |
| `WEB_PORT` | `3001` | Puerto de la interfaz en localhost |
| `DATABASE_URL` | URL a `localhost:5433` | Backend ejecutado fuera de Docker |
| `TEST_DATABASE_URL` | URL a `localhost:5433/personal_finance_test` | Base aislada para pruebas de integración; se crea automáticamente |
| `VITE_API_PROXY_TARGET` | `http://localhost:8000` | Proxy de Vite; Compose usa `http://api:8000` |

La configuración de producción se documenta en
[`OPERACION.md`](OPERACION.md#variables-de-entorno).

## Estructura

```text
.
├── backend/
│   ├── app/                # FastAPI, configuración, sesión, rutas y servicios
│   ├── alembic/            # Migraciones
│   ├── tests/              # Pruebas unitarias e integración
│   ├── pyproject.toml
│   └── uv.lock
├── frontend/
│   ├── src/                # Componentes, cliente API, tipos y utilidades
│   ├── package.json
│   └── package-lock.json
├── docker/
│   ├── Dockerfile.api
│   ├── Dockerfile.web
│   └── nginx.conf
├── docs/
│   ├── API.md
│   ├── OPERACION.md
│   ├── DESARROLLO.md
│   ├── demo/               # CSV de ejemplo
│   └── images/             # Capturas del README
├── scripts/
│   ├── seed_demo.py        # Datos ficticios para demos
│   └── smoke.sh
├── specs/                  # Especificaciones SDD
├── compose.yaml
├── compose.prod.yaml
├── .env.example
├── .env.production.example
├── .dockerignore
├── constitution.md
├── AGENTS.md
└── README.md
```

`legacy/` no forma parte de este checkout. Si existe localmente, está ignorado
por Git y queda fuera de alcance: no se modifica, no se importa y no se usa como
base de código.

## Solución de problemas

### El backend local indica que falta `DATABASE_URL`

Copia `.env.example` a `.env` o pasa el archivo explícitamente:

```bash
uv run --env-file ../.env uvicorn app.main:app --reload --port 8000
```

### `npm ci` falla

El `package-lock.json` no coincide con `package.json`. Actualiza el lock y revisa
el diff:

```bash
cd frontend
npm install
```

### Las pruebas de integración se omiten

Configura `TEST_DATABASE_URL` o ejecuta la suite dentro de Docker:

```bash
docker compose exec api uv run pytest
```

La base de test no debe ser la misma que `DATABASE_URL`; el fixture aborta si
coinciden.

### La interfaz muestra "No se pudieron cargar los datos"

```bash
docker compose ps
curl -i http://localhost:8000/api/health
docker compose logs api
```

Si PostgreSQL está detenido, la API responde `503`; es el comportamiento
esperado.
