# Py Personal Finance

Finanzas personales en local, sin registro ni nube: registra tus ingresos y
gastos, clasifícalos como necesarios, no necesarios o inversión y entiende tu
balance mes a mes.

![Panel principal de Py Personal Finance](docs/images/dashboard.webp)

![Versión](https://img.shields.io/badge/versi%C3%B3n-1.3.0-2f6f62)
![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![CI](https://github.com/cblancom/py-personal-finance/actions/workflows/ci.yml/badge.svg)

Aplicación de un solo usuario, pensada para ejecutarse en tu equipo. No incluye
autenticación ni multiusuario y todos los importes se muestran en pesos
colombianos (COP).

## Índice

- [Qué puedes hacer](#qué-puedes-hacer)
- [Primeros pasos](#primeros-pasos)
- [Guía de uso](#guía-de-uso)
- [Modos de ejecución](#modos-de-ejecución)
- [Arquitectura](#arquitectura)
- [Desarrollo](#desarrollo)
- [Estado del proyecto](#estado-del-proyecto)
- [Documentación](#documentación)
- [Seguridad y privacidad](#seguridad-y-privacidad)

## Qué puedes hacer

- Registrar, editar y eliminar **ingresos**, con un tipo opcional.
- Registrar, editar y eliminar **gastos** clasificados como `NECESARIO`,
  `NO_NECESARIO` o `INVERSION`.
- Consultar el **balance global**, los totales y el desglose de gastos por tipo.
- Planificar el mes con un **balance mensual de cuatro columnas**: ingresos,
  gastos necesarios, gastos no necesarios e inversión.
- Asignar **porcentajes mensuales** a cada rubro y ver el arrastre entre meses y
  años.
- Comparar la evolución anual de los gastos con **gráficas de barras o líneas**
  y una tabla de datos.
- **Importar** ingresos o gastos desde CSV/XLSX y revisar los registros
  pendientes.
- **Exportar** ingresos o gastos en CSV/XLSX como respaldo reimportable.
- Trabajar con estados de carga, error, listas vacías y confirmaciones antes de
  eliminar.

## Primeros pasos

### Requisitos

Para el flujo principal solo necesitas **Docker con Docker Compose**.

Para desarrollar sin contenedores también necesitas Python 3.13 con `uv` y
Node.js 20 con `npm`.

### Arrancar con Docker

```bash
cp .env.example .env
docker compose up --build -d
docker compose ps
```

Espera a que los servicios aparezcan como `healthy` y abre
[`http://localhost:3001`](http://localhost:3001).

| Servicio | URL |
|---|---|
| Interfaz web | http://localhost:3001 |
| API | http://localhost:8000 |
| Documentación OpenAPI | http://localhost:8000/docs |
| Salud de la API | http://localhost:8000/api/health |
| PostgreSQL | `localhost:5433` (solo localhost) |

Este entorno publica la API, OpenAPI y PostgreSQL en localhost. No lo ejecutes
al mismo tiempo que la entrega de producción: ambos usan el puerto `3001`.

Para detener los servicios sin borrar los datos:

```bash
docker compose down
```

`docker compose down -v` elimina el volumen de PostgreSQL y requiere
autorización explícita.

### Cargar datos de ejemplo

El repositorio incluye un script que crea ingresos, gastos, porcentajes
mensuales y una importación con filas pendientes. Es útil para probar la
interfaz con datos similares a los de las capturas de este README. Solo necesita
Python 3 y la biblioteca estándar.

```bash
python3 scripts/seed_demo.py
```

Por defecto carga el año actual y el anterior; `--year` permite elegir otro. El
script se conecta a `http://127.0.0.1:3001` (la web) para funcionar tanto en
desarrollo como en producción local. Si solo tienes la API levantada, usa
`--api-url http://127.0.0.1:8000`.

Se niega a ejecutarse si la base ya tiene movimientos o pendientes. No lo uses
sobre una base con datos reales; `--force` permite añadir los datos de todas
formas. Consulta [`docs/DESARROLLO.md`](docs/DESARROLLO.md#datos-de-ejemplo)
para más opciones.

### Si algo no arranca

```bash
docker compose ps
docker compose logs api web
curl -i http://localhost:8000/api/health
```

La solución de problemas detallada está en
[`docs/OPERACION.md`](docs/OPERACION.md#solución-de-problemas) y
[`docs/DESARROLLO.md`](docs/DESARROLLO.md#solución-de-problemas).

## Guía de uso

La interfaz es una sola página con tres pestañas principales —
**Ingresos**, **Gastos** y **Balance mensual** — y dos vistas auxiliares:
**Importar/Exportar** y **Pendientes**.

### Resumen

La parte superior muestra el balance global, el total de ingresos, el total de
gastos y el desglose por tipo. El balance se calcula como
`ingresos - gastos` y puede ser negativo.

El resumen es global: no se filtra por mes. Para el detalle mensual, usa la
pestaña **Balance mensual**.

### Gráfica de gastos

![Gráfica de gastos por mes en modo de líneas](docs/images/grafica-lineas.webp)

La gráfica compara los gastos de los doce meses del año seleccionado. Puedes
alternar entre **barras apiladas** y **líneas** por tipo de gasto, cambiar de
año y abrir **Ver datos** para consultar la tabla equivalente.

Solo incluye gastos; los ingresos no aparecen en esta gráfica.

### Ingresos

![Formulario y listado de ingresos](docs/images/ingresos.webp)

Cada ingreso tiene fecha, descripción, valor y un **tipo opcional**:

- **Sin tipo:** el ingreso forma la base que se reparte con los porcentajes
  mensuales.
- **Con tipo:** el ingreso se suma directamente al disponible de ese rubro y no
  se pondera por porcentajes.

La lista se ordena por fecha descendente y luego por id descendente. Puedes
editar un ingreso para reemplazar sus cuatro campos o eliminarlo con
confirmación.

### Gastos

![Formulario y listado de gastos](docs/images/gastos.webp)

Cada gasto tiene fecha, descripción, valor y un **tipo obligatorio**:
`NECESARIO`, `NO_NECESARIO` o `INVERSION`. La edición reemplaza los cuatro
campos y la eliminación pide confirmación.

Los gastos alimentan el resumen, la gráfica y las columnas del balance mensual.

### Balance mensual

![Balance mensual con porcentajes, columnas y arrastre](docs/images/balance-mensual.webp)

Selecciona un año y un mes, o deja el mes en **Todos** para ver el balance anual
agregado. La vista mensual muestra cuatro columnas: **Ingresos**, **Gastos
necesarios**, **Gastos no necesarios** e **Inversión**.

Cada rubro de gasto muestra porcentaje, monto asignado, arrastre, ingresos
tipados, disponible, gastado y restante. Las reglas principales son:

- `disponible = asignado + arrastre + ingresos_tipados`.
- `restante = disponible - gastado`; puede ser negativo.
- El monto asignado se calcula solo con los ingresos **sin tipo** del mes.
- El restante de **necesarios** se transfiere al disponible de **no necesarios**
  del mes siguiente.
- No necesarios e inversión se arrastran de forma independiente.
- Diciembre pasa a enero del año siguiente sin reiniciar los saldos.
- Los porcentajes deben sumar como máximo 100; lo que falte se muestra como
  dinero sin asignar.

Puedes guardar los porcentajes de cada mes con **Guardar porcentajes**. La vista
anual usa el porcentaje ponderado por los ingresos sin tipo del año.

### Importar/Exportar

![Importación de archivos y exportación de respaldos](docs/images/importar-exportar.webp)

La vista **Importar/Exportar** acepta archivos `.csv` y `.xlsx` de hasta 10 MiB
y 5.000 filas. Cada archivo contiene un solo tipo de movimiento: ingreso o
gasto. Las filas completas se incorporan a la contabilidad; las incompletas,
inválidas o posiblemente duplicadas quedan en **Pendientes**.

Para gastos, la columna de tipo se normaliza a `NECESARIO`, `NO_NECESARIO` o
`INVERSION`; también se acepta `Categoría` como alias. Para ingresos, la
categoría es opcional: un valor válido se convierte en tipo, el vacío deja el
ingreso sin tipo y un valor desconocido deja la fila pendiente.

La exportación genera archivos compatibles con la importación:

- Ingresos: `Fecha,Descripcion,Valor,Categoria`.
- Gastos: `Fecha,Descripcion,Valor,Tipo de gasto`.
- CSV en UTF-8 con BOM o XLSX con una hoja `Ingresos`/`Gastos`.

La exportación incluye solo movimientos guardados. No es un backup completo de
PostgreSQL y reimportar el mismo archivo en la misma base duplica los
movimientos; la restauración esperada es sobre una base limpia.

En [`docs/demo/`](docs/demo/) hay archivos CSV de ejemplo, incluido uno con
errores intencionales para probar los pendientes.

### Pendientes

![Bandeja de pendientes con errores y acciones](docs/images/pendientes.webp)

El botón **Pendientes** muestra cuántas filas están esperando revisión. Cada
pendiente conserva los datos disponibles y los errores detectados. Puedes:

- Corregir fecha, descripción, valor y tipo.
- **Guardar** los cambios para revalidar la fila.
- **Contabilizar** cuando la fila ya es válida.
- **Descartar** una fila o usar **Descartar todo**.

Los pendientes no afectan el resumen, la gráfica ni el balance hasta que se
contabilizan. Si eliminas un movimiento importado, la fila conserva el estado
`IMPORTADO` y no se reencola automáticamente.

### Flujo mensual recomendado

1. Registra los ingresos del mes. Usa un tipo si quieres asignar el dinero
   directamente a un rubro.
2. Registra los gastos o impórtalos desde una hoja de cálculo.
3. Revisa la bandeja de pendientes y contabiliza lo que corresponda.
4. Ajusta los porcentajes del mes en **Balance mensual**.
5. Revisa el restante, el arrastre y la gráfica para comparar la evolución.

### En el móvil

<img src="docs/images/movil.webp" alt="Vista móvil del resumen y la gráfica" width="320">

La interfaz apila el resumen, la gráfica, las pestañas y los formularios en una
sola columna en pantallas pequeñas.

## Modos de ejecución

| Modo | Cuándo usarlo | Comando principal | Web | API | PostgreSQL |
|---|---|---|---|---|---|
| **Uso diario** | Quieres usar la app, no desarrollar | `docker compose --env-file .env.production -f compose.prod.yaml up --build -d` | `127.0.0.1:3001` | A través de Nginx | Interno |
| **Desarrollo** | Quieres modificar el código con recarga | `docker compose up --build -d` | `localhost:3001` | `localhost:8000` | `localhost:5433` |
| **Híbrido** | Quieres depurar solo la API o el frontend | PostgreSQL en Docker + procesos locales | `localhost:5173` | `localhost:8000` | `localhost:5433` |
| **Solo API** | Automatizar o integrar sin interfaz | API local con `uvicorn` | — | `localhost:8000` | Docker o local |

Desarrollo y producción local comparten el puerto `3001`. Detén uno antes de
levantar el otro.

### Uso diario: producción local

La entrega de producción compila el frontend, lo sirve con Nginx y publica
únicamente la web en `127.0.0.1:3001`. La API y PostgreSQL quedan dentro de la
red de Docker y OpenAPI no se publica.

```bash
cp -n .env.production.example .env.production
chmod 600 .env.production
# Edita .env.production: usa una contraseña real y la misma en DATABASE_URL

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

Para detener producción conservando los datos:

```bash
docker compose --env-file .env.production -f compose.prod.yaml down
```

El detalle de variables, respaldo y reinicio está en
[`docs/OPERACION.md`](docs/OPERACION.md).

### Desarrollo

```bash
docker compose up --build -d
docker compose exec api uv run pytest
(cd backend && uv run ruff check . && uv run ruff format --check .)
(cd frontend && npm run lint && npm run typecheck && npm run test && npm run build)
```

La guía completa —backend y frontend locales, pruebas, migraciones y estructura—
está en [`docs/DESARROLLO.md`](docs/DESARROLLO.md).

### Solo API

```bash
cd backend
uv run --env-file ../.env uvicorn app.main:app --reload --port 8000
```

La documentación interactiva queda en
[`http://localhost:8000/docs`](http://localhost:8000/docs).

## Arquitectura

```mermaid
flowchart LR
  U["Navegador"] -->|"3001"| W["React 19<br/>Vite (dev) / Nginx (prod)"]
  W -->|"/api"| A["FastAPI<br/>SQLAlchemy + Pydantic"]
  A --> M["Alembic"]
  A --> D[("PostgreSQL 16")]
```

| Capa | Tecnología | Notas |
|---|---|---|
| Backend | Python 3.13, FastAPI, SQLAlchemy 2, Pydantic v2, Alembic | API REST síncrona; importes con `Decimal` |
| Base de datos | PostgreSQL 16 | Columnas `NUMERIC`; migraciones con Alembic |
| Frontend | React 19, TypeScript, Vite, Recharts | SPA; consume `/api` por mismo origen |
| Pruebas | pytest, Vitest, Testing Library | Unitarias e integración |
| Infraestructura | Docker, Docker Compose, Nginx | Desarrollo y producción local |

El frontend nunca accede directamente a PostgreSQL: todo pasa por la API. No se
habilita CORS porque el frontend consume `/api` mediante el proxy de mismo
origen. Los importes se transportan como strings decimales para preservar la
precisión.

## Desarrollo

Comandos rápidos:

| Objetivo | Comando |
|---|---|
| Suite completa en Docker | `docker compose exec api uv run pytest` |
| Backend local | `cd backend && uv sync && uv run pytest` |
| Calidad backend | `cd backend && uv run ruff check . && uv run ruff format --check .` |
| Frontend | `cd frontend && npm ci && npm run test` |
| Calidad frontend | `cd frontend && npm run lint && npm run typecheck` |
| Migraciones | `docker compose exec api uv run alembic upgrade head` |

El CI de GitHub Actions (`.github/workflows/ci.yml`) ejecuta estas mismas
comprobaciones, aplica migraciones sobre PostgreSQL, construye las imágenes de
producción y prueba el ciclo de respaldo y restauración en cada push o pull
request a `main`.

El proyecto usa el flujo SDD: especificación → clarificación → plan → tareas →
implementación → validación. Las reglas operativas están en
[`AGENTS.md`](AGENTS.md) y los principios estables en
[`constitution.md`](constitution.md).

## Estado del proyecto

| Campo | Valor |
|---|---|
| Versión actual | **1.3.0** |
| Especificaciones validadas | 001–012 |
| Última entrega | Exportación CSV/XLSX (012) |
| Interfaz | Resumen, gráfica, ingresos, gastos, balance mensual, importar/exportar y pendientes |
| Estado | MVP+ estable para uso local |

El índice completo, el alcance y las decisiones están en
[`specs/README.md`](specs/README.md). Cada funcionalidad conserva su
`spec.md`, `plan.md` y `tasks.md`.

Siguientes pasos posibles: autenticación y aislamiento por usuario, búsqueda y
filtros, categorías configurables, presupuestos y metas, movimientos
recurrentes, y CI/observabilidad. La autenticación es obligatoria antes de
exponer la aplicación a Internet.

## Documentación

- [`docs/API.md`](docs/API.md): referencia de la API REST, ejemplos y reglas de
  importación, exportación y balance.
- [`docs/OPERACION.md`](docs/OPERACION.md): producción local, variables de
  entorno, respaldo y solución de problemas.
- [`docs/DESARROLLO.md`](docs/DESARROLLO.md): desarrollo local, pruebas,
  migraciones, estructura y datos de ejemplo.
- [`docs/demo/`](docs/demo/): archivos CSV de ejemplo para importar.
- [`specs/README.md`](specs/README.md): índice y estado de las especificaciones.
- [`AGENTS.md`](AGENTS.md): instrucciones operativas y comandos.
- [`constitution.md`](constitution.md): principios del proyecto.

## Seguridad y privacidad

- La aplicación está pensada para ejecutarse en local. No tiene autenticación:
  no la expongas a Internet ni a la LAN.
- `.env` y `.env.production` están ignorados por Git. No versiones secretos ni
  datos financieros reales.
- Las capturas de este README usan datos ficticios generados con
  `scripts/seed_demo.py`.
- Los respaldos se pueden automatizar con `scripts/backup.sh` y restaurar con
  `scripts/restore.sh`. Consulta
  [`docs/OPERACION.md`](docs/OPERACION.md#respaldo-de-producción).
- `docker compose down` conserva los datos. `down -v` elimina el volumen y
  requiere autorización explícita.
