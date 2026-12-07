# API — Py Personal Finance

Referencia de la API REST de Py Personal Finance. Todos los endpoints viven bajo
`/api`.

| Entorno | URL base | OpenAPI |
|---|---|---|
| Desarrollo | `http://localhost:8000` | `http://localhost:8000/docs` |
| Desarrollo a través de la web | `http://localhost:3001` | No |
| Producción local | `http://127.0.0.1:3001` | No |

En producción, Nginx reenvía `/api` a FastAPI y no publica `/docs` ni
`/openapi.json`. La ruta `/docs` del puerto `3001` devuelve la aplicación React
por el fallback SPA.

## Contenido

- [Convenciones](#convenciones)
- [Salud](#salud)
- [Ingresos](#ingresos)
- [Gastos](#gastos)
- [Resumen](#resumen)
- [Importación](#importación)
- [Exportación](#exportación)
- [Balance mensual](#balance-mensual)
- [Gráficas](#gráficas)

## Convenciones

- El contrato externo está en español: rutas, campos JSON, tablas y columnas.
- Las fechas se transportan en ISO 8601 (`YYYY-MM-DD`).
- Los importes se transportan como strings decimales con dos decimales para
  preservar la precisión. Nunca se usa `float`.
- Las listas de ingresos y gastos se ordenan por `fecha DESC, id DESC`.
- `PUT` reemplaza el recurso completo; no es una actualización parcial.
- Los errores de validación devuelven `422`; un recurso inexistente devuelve
  `404`.
- Los endpoints que no devuelven cuerpo responden `204`.
- No hay CORS: el frontend consume `/api` mediante el proxy de mismo origen.

## Salud

`GET /api/health`

```json
{
  "status": "ok",
  "database": "ok"
}
```

Si PostgreSQL no está disponible, responde `503` con:

```json
{
  "status": "degraded",
  "database": "unavailable"
}
```

## Ingresos

Base: `/api/ingresos`.

| Método | Ruta | Resultado |
|---|---|---|
| `POST` | `/api/ingresos` | `201` con el ingreso creado |
| `GET` | `/api/ingresos` | `200` con la lista |
| `GET` | `/api/ingresos/{income_id}` | `200` o `404` |
| `PUT` | `/api/ingresos/{income_id}` | `200` con reemplazo completo, `404` o `422` |
| `DELETE` | `/api/ingresos/{income_id}` | `204` o `404` |

Ejemplo de creación:

```bash
curl -X POST http://localhost:8000/api/ingresos \
  -H 'Content-Type: application/json' \
  -d '{"fecha":"2026-10-21","descripcion":"Salario","tipo":"NO_NECESARIO","valor":"1500.50"}'
```

Respuesta:

```json
{
  "fecha": "2026-10-21",
  "descripcion": "Salario",
  "tipo": "NO_NECESARIO",
  "valor": "1500.50",
  "id": 1
}
```

Campos:

| Campo | Tipo | Reglas |
|---|---|---|
| `fecha` | fecha ISO | Obligatoria |
| `descripcion` | string | Se recorta; entre 1 y 200 caracteres |
| `tipo` | enum o `null` | Opcional: `NECESARIO`, `NO_NECESARIO`, `INVERSION` o `null` |
| `valor` | decimal | Mayor que 0; máximo 12 dígitos y 2 decimales |

`tipo` define cómo participa el ingreso en el balance mensual:

- Sin tipo (`null`): forma la base porcentual del mes.
- Con tipo: se suma directamente al disponible del rubro correspondiente en el
  mes de la fecha.

La antigua columna `categoria` fue reemplazada por `tipo` mediante la migración
destructiva `0008_add_income_type`. Los valores históricos que no coincidían con
un tipo se perdieron.

## Gastos

Base: `/api/gastos`.

| Método | Ruta | Resultado |
|---|---|---|
| `POST` | `/api/gastos` | `201` con el gasto creado |
| `GET` | `/api/gastos` | `200` con la lista |
| `GET` | `/api/gastos/{expense_id}` | `200` o `404` |
| `PUT` | `/api/gastos/{expense_id}` | `200` con reemplazo completo, `404` o `422` |
| `DELETE` | `/api/gastos/{expense_id}` | `204` o `404` |

Ejemplo de creación:

```bash
curl -X POST http://localhost:8000/api/gastos \
  -H 'Content-Type: application/json' \
  -d '{"fecha":"2026-10-21","descripcion":"Mercado","tipo":"NECESARIO","valor":"120.50"}'
```

Respuesta:

```json
{
  "fecha": "2026-10-21",
  "descripcion": "Mercado",
  "tipo": "NECESARIO",
  "valor": "120.50",
  "id": 1
}
```

`tipo` es obligatorio y distingue mayúsculas. Valores válidos:

- `NECESARIO`
- `NO_NECESARIO`
- `INVERSION`

La edición reemplaza los cuatro campos.

## Resumen

`GET /api/resumen` devuelve los totales globales, el balance y el desglose de
gastos por tipo. No acepta parámetros ni filtros.

```json
{
  "total_ingresos": "5000.00",
  "total_gastos": "1500.50",
  "balance": "3499.50",
  "gastos_por_tipo": {
    "NECESARIO": "1000.00",
    "NO_NECESARIO": "300.50",
    "INVERSION": "200.00"
  }
}
```

Reglas:

- `balance = total_ingresos - total_gastos`; puede ser negativo.
- `gastos_por_tipo` incluye siempre los tres tipos, con `"0.00"` cuando no hay
  movimientos.
- `total_gastos` coincide con la suma del desglose.
- Todos los importes son strings con dos decimales.
- El resumen es global; no se filtra por mes.

## Importación

La importación acepta archivos `.csv` y `.xlsx` de hasta **10 MiB** y **5.000
filas**. Cada archivo contiene un solo tipo de movimiento: `INGRESO` o `GASTO`.

### Cargar un archivo

`POST /api/importaciones` con `multipart/form-data`:

| Campo | Valor |
|---|---|
| `archivo` | Archivo CSV o XLSX |
| `tipo_movimiento` | `INGRESO` o `GASTO` |

Respuesta `201`:

```json
{
  "id": 1,
  "nombre_archivo": "movimientos.csv",
  "tipo_archivo": "CSV",
  "tipo_movimiento": "GASTO",
  "tamano_bytes": 1200,
  "total_filas": 20,
  "filas_importadas": 17,
  "filas_pendientes": 3,
  "filas_descartadas": 0,
  "created_at": "2026-10-29T12:00:00Z"
}
```

Las filas completas se incorporan a la contabilidad. Las filas incompletas,
inválidas o posiblemente duplicadas quedan pendientes. Los pendientes no
afectan el resumen.

Si se elimina un gasto o ingreso importado, la fila de importación conserva el
estado `IMPORTADO` y su referencia al movimiento queda nula; no se reencola
automáticamente.

### Columnas y normalización

Columnas requeridas: `Fecha`, `Descripción` y `Valor`. La columna de tipo es
opcional según el tipo de movimiento.

- Para gastos, `Tipo de gasto` se normaliza a `NECESARIO`, `NO_NECESARIO` o
  `INVERSION`; `Categoría` se acepta como alias de la misma columna.
- Para ingresos, `Categoría`/`Tipo` se interpreta como tipo opcional: los
  valores válidos se normalizan, el vacío deja el ingreso sin tipo y un valor
  desconocido deja la fila pendiente con un error en `tipo`.
- El texto original se conserva en `filas_importacion.categoria` para auditoría.
- Se aceptan fechas `YYYY-MM-DD` y `DD/MM/YYYY`.
- Se aceptan importes con coma o punto decimal.

### Errores de carga

- `413`: archivo demasiado grande.
- `415`: extensión o tipo de contenido no permitido.
- `422`: archivo vacío, cabeceras faltantes, codificación no válida o estructura
  incorrecta.

### Consultar y gestionar pendientes

| Método | Ruta | Resultado |
|---|---|---|
| `GET` | `/api/importaciones/pendientes` | Lista los pendientes |
| `GET` | `/api/importaciones/pendientes/count` | `{"pendientes": n}` |
| `PUT` | `/api/importaciones/pendientes/{id}` | Actualiza fecha, descripción, valor y tipo |
| `POST` | `/api/importaciones/pendientes/{id}/contabilizar` | Revalida y crea el movimiento |
| `DELETE` | `/api/importaciones/pendientes/{id}` | Descarta lógicamente el pendiente |
| `DELETE` | `/api/importaciones/pendientes` | Descarta todos y devuelve `{"descartados": n}` |

En gastos se envía `tipo_gasto`; en ingresos, `tipo`. La contabilización
devuelve `404` si no existe, `409` si ya fue contabilizado o descartado y `422`
si todavía tiene errores. El descarte global es idempotente y no crea ni elimina
movimientos.

## Exportación

La vista **Importar/Exportar** permite descargar los ingresos o gastos guardados
en un formato compatible con la importación.

| Método | Ruta |
|---|---|
| `GET` | `/api/exportaciones/ingresos?formato=csv\|xlsx` |
| `GET` | `/api/exportaciones/gastos?formato=csv\|xlsx` |

Los archivos se descargan como adjuntos:

- Ingresos: `Fecha,Descripcion,Valor,Categoria`. `Categoria` contiene el tipo
  opcional o queda vacía.
- Gastos: `Fecha,Descripcion,Valor,Tipo de gasto`.
- Fechas ISO `YYYY-MM-DD` y valores con dos decimales.
- CSV en UTF-8 con BOM, delimitador coma y decimal con punto.
- XLSX con una hoja `Ingresos` o `Gastos`.

La exportación incluye solo movimientos guardados. No incluye asignaciones
mensuales, pendientes, lotes de importación, IDs ni historial. No sustituye un
backup completo de PostgreSQL. Reimportar un archivo en la misma base duplica
los movimientos; la restauración esperada es sobre una base limpia.

## Balance mensual

La vista mensual muestra cuatro columnas: ingresos, gastos necesarios, gastos no
necesarios e inversión. Cada columna incluye sus movimientos con fecha,
descripción y valor; las tres columnas de gasto/inversión muestran además el
monto asignado, el arrastre, los ingresos tipados, el disponible y el restante.

Los ingresos con tipo se suman directamente al disponible de su rubro y no se
reparten por porcentajes. Los ingresos sin tipo forman la base porcentual y el
monto sin asignar. El restante de necesarios pasa al disponible de no necesarios
del mes siguiente. No necesarios e inversión se arrastran de forma independiente.
Los saldos positivos y negativos se conservan, y diciembre pasa a enero del año
siguiente sin reinicio.

### Consultar el balance

| Método | Ruta | Resultado |
|---|---|---|
| `GET` | `/api/balance-mensual?anio=2026&mes=10` | Balance del mes con movimientos |
| `GET` | `/api/balance-mensual?anio=2026` | Balance anual agregado, sin movimientos |
| `GET` | `/api/balance-mensual` | Balance anual del año actual |
| `GET` | `/api/balance-mensual/periodos` | `{"anio_actual": 2026, "anios": [2026, 2025]}` |

Cada rubro incluye `porcentaje`, `asignado`, `arrastre`, `ingresos_tipados`,
`disponible`, `gastado` y `restante`. Los importes y porcentajes son strings con
dos decimales.

Invariantes:

- `disponible = asignado + arrastre + ingresos_tipados`.
- `restante = disponible - gastado`; puede ser negativo.
- El monto asignado se calcula solo con los ingresos sin tipo del mes y el
  porcentaje correspondiente.
- La tabla anual muestra `Asignado`, `Arrastre`, `Ingresos tipados`,
  `Disponible`, `Gastado` y `Restante`.

### Guardar porcentajes mensuales

`PUT /api/balance-mensual/asignaciones/{anio}/{mes}`:

```json
{
  "porcentajes": {
    "NECESARIO": "50.00",
    "NO_NECESARIO": "30.00",
    "INVERSION": "20.00"
  }
}
```

Cada porcentaje debe estar entre 0 y 100, con máximo dos decimales. La suma no
puede superar 100; si es menor, el resto se muestra como dinero sin asignar. El
monto asignado se calcula solo con los ingresos sin tipo del mes y el porcentaje
correspondiente; el disponible añade el arrastre y los ingresos tipados, y el
restante es el disponible menos el gasto real. La vista anual usa el porcentaje
ponderado por los ingresos sin tipo del año.

## Gráficas

La pantalla principal incluye una gráfica de gastos mensuales entre el resumen y
los formularios. El usuario puede alternar entre barras apiladas y tres líneas
continuas para necesarios, no necesarios e inversión.

`GET /api/graficos/gastos-mensuales?anio=2026`

El parámetro `anio` es opcional; si falta, se usa el año actual. La respuesta
contiene los doce meses, incluso sin movimientos, con los tres tipos de gasto
como strings decimales:

```json
{
  "anio": 2026,
  "meses": [
    {
      "mes": 1,
      "gastos_por_tipo": {
        "NECESARIO": "100.00",
        "NO_NECESARIO": "50.00",
        "INVERSION": "20.00"
      }
    }
  ]
}
```

La serie se agrega en SQL y no incluye ingresos. Los años inválidos devuelven
`422`.
