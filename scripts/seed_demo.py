#!/usr/bin/env python3
"""Carga datos ficticios de demostración en una instalación local.

El script usa solo la biblioteca estándar y llama a la API HTTP. Por defecto
se conecta a través de la web (http://127.0.0.1:3001) para funcionar tanto en
desarrollo como en producción local. Se niega a ejecutarse si la base ya
contiene movimientos o pendientes, salvo que se use --force.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import urllib.error
import urllib.request
from datetime import date

DEFAULT_API_URL = "http://127.0.0.1:3001"
PENDING_CSV_NAME = "gastos-con-pendientes.csv"

INCOME_ROWS = (
    ("Salario", 25, 8_500_000, None),
    ("Freelance", 10, 1_200_000, None),
    ("Bono de inversión", 15, 500_000, "INVERSION"),
    ("Reembolso médico", 8, 180_000, "NECESARIO"),
)

EXPENSE_ROWS = (
    ("Arriendo", 1, 2_200_000, "NECESARIO"),
    ("Mercado", 5, 780_000, "NECESARIO"),
    ("Servicios públicos", 10, 320_000, "NECESARIO"),
    ("Transporte", 12, 260_000, "NECESARIO"),
    ("Restaurantes", 15, 380_000, "NO_NECESARIO"),
    ("Entretenimiento", 18, 220_000, "NO_NECESARIO"),
    ("Compras", 20, 280_000, "NO_NECESARIO"),
    ("Aporte a inversión", 22, 1_000_000, "INVERSION"),
)

OCCASIONAL_EXPENSES = {
    2: (("Salud", 8, 120_000, "NECESARIO"),),
    6: (("Viaje", 28, 900_000, "NO_NECESARIO"),),
    10: (("Salud", 8, 120_000, "NECESARIO"),),
    12: (("Viaje", 28, 900_000, "NO_NECESARIO"),),
}

FREELANCE_MONTHS = {2, 4, 6, 8, 10, 12}
TYPED_INCOME_MONTHS = {
    "Bono de inversión": {3, 9},
    "Reembolso médico": {5},
}


def money(amount: int) -> str:
    return f"{amount:.2f}"


def build_pending_csv(year: int) -> bytes:
    rows = [
        ("Fecha", "Descripción", "Valor", "Tipo de gasto"),
        (f"{year}-10-03", "Café de la esquina", "18000", "NO_NECESARIO"),
        ("", "Domicilio", "25000", "NECESARIO"),
        (f"{year}-10-04", "", "32000", "NECESARIO"),
        (f"{year}-10-06", "Taxi nocturno", "abc", "NO_NECESARIO"),
        (f"{year}-10-07", "Regalo cumpleaños", "85000", ""),
        (f"{year}-10-09", "Salida al cine", "45000", "OCIO"),
        (f"{year}-10-03", "Café de la esquina", "18000", "NO_NECESARIO"),
        (f"{year}-10-11", "Parqueadero", "", "NECESARIO"),
    ]
    lines = [",".join(row) for row in rows]
    return ("\n".join(lines) + "\n").encode("utf-8")


def request_json(
    base_url: str,
    method: str,
    path: str,
    payload: dict[str, object] | None = None,
) -> object:
    data = None
    headers = {"Accept": "application/json"}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"

    request = urllib.request.Request(
        f"{base_url}{path}",
        data=data,
        headers=headers,
        method=method,
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            body = response.read()
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"{method} {path} devolvió {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(
            f"No se pudo conectar con {base_url}. ¿Está la aplicación levantada?"
        ) from exc

    return json.loads(body) if body else None


def list_json(base_url: str, path: str) -> list[object]:
    return request_json(base_url, "GET", path)  # type: ignore[return-value]


def upload_pending_csv(base_url: str, year: int) -> dict[str, object]:
    boundary = "----py-personal-finance-demo"
    content = build_pending_csv(year)
    parts = [
        f"--{boundary}\r\n".encode(),
        (
            'Content-Disposition: form-data; name="archivo"; '
            f'filename="{PENDING_CSV_NAME}"\r\n'
        ).encode(),
        b"Content-Type: text/csv\r\n\r\n",
        content,
        b"\r\n",
        f"--{boundary}\r\n".encode(),
        b'Content-Disposition: form-data; name="tipo_movimiento"\r\n\r\n',
        b"GASTO\r\n",
        f"--{boundary}--\r\n".encode(),
    ]
    body = b"".join(parts)
    request = urllib.request.Request(
        f"{base_url}/api/importaciones",
        data=body,
        headers={
            "Accept": "application/json",
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            f"POST /api/importaciones devolvió {exc.code}: {detail}"
        ) from exc


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--api-url",
        default=DEFAULT_API_URL,
        help=f"URL base de la aplicación (por defecto: {DEFAULT_API_URL})",
    )
    parser.add_argument(
        "--year",
        type=int,
        default=date.today().year,
        help="Año principal de los datos; también se carga el año anterior",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Añade los datos aunque la base ya tenga movimientos",
    )
    parser.add_argument(
        "--skip-pending",
        action="store_true",
        help="No crea la importación de ejemplo con filas pendientes",
    )
    return parser.parse_args()


def ensure_empty(base_url: str, force: bool) -> None:
    incomes = list_json(base_url, "/api/ingresos")
    expenses = list_json(base_url, "/api/gastos")
    pending = request_json(base_url, "GET", "/api/importaciones/pendientes/count")
    pending_count = int(pending["pendientes"]) if isinstance(pending, dict) else 0

    if (incomes or expenses or pending_count) and not force:
        print(
            "La base ya contiene movimientos o pendientes. "
            "Usa --force si quieres añadir los datos de demostración de todos modos.",
            file=sys.stderr,
        )
        raise SystemExit(2)


def seed_year(
    base_url: str,
    year: int,
    rng: random.Random,
) -> tuple[int, int]:
    incomes_created = 0
    expenses_created = 0

    for month in range(1, 13):
        for description, day, amount, income_type in INCOME_ROWS:
            if description == "Freelance" and month not in FREELANCE_MONTHS:
                continue
            if (
                description in TYPED_INCOME_MONTHS
                and month not in TYPED_INCOME_MONTHS[description]
            ):
                continue

            payload: dict[str, object] = {
                "fecha": date(year, month, day).isoformat(),
                "descripcion": description,
                "valor": money(amount),
            }
            if income_type is not None:
                payload["tipo"] = income_type
            request_json(base_url, "POST", "/api/ingresos", payload)
            incomes_created += 1

        monthly_expenses = list(EXPENSE_ROWS)
        monthly_expenses.extend(OCCASIONAL_EXPENSES.get(month, ()))
        for description, day, base_amount, expense_type in monthly_expenses:
            variation = 0
            if description in {"Mercado", "Servicios públicos", "Transporte"}:
                variation = rng.randrange(0, 120_001)
            elif description in {"Restaurantes", "Entretenimiento", "Compras"}:
                variation = rng.randrange(0, 200_001)

            request_json(
                base_url,
                "POST",
                "/api/gastos",
                {
                    "fecha": date(year, month, day).isoformat(),
                    "descripcion": description,
                    "tipo": expense_type,
                    "valor": money(base_amount + variation),
                },
            )
            expenses_created += 1

        request_json(
            base_url,
            "PUT",
            f"/api/balance-mensual/asignaciones/{year}/{month}",
            {
                "porcentajes": {
                    "NECESARIO": "50.00",
                    "NO_NECESARIO": "30.00",
                    "INVERSION": "20.00",
                }
            },
        )

    return incomes_created, expenses_created


def print_import_result(result: dict[str, object]) -> None:
    print(
        "Importación de ejemplo: "
        f"{result['total_filas']} filas, "
        f"{result['filas_importadas']} importadas, "
        f"{result['filas_pendientes']} pendientes, "
        f"{result['filas_descartadas']} descartadas."
    )


def main() -> int:
    args = parse_args()
    base_url = args.api_url.rstrip("/")

    if not 1900 <= args.year <= 2100:
        print("--year debe estar entre 1900 y 2100.", file=sys.stderr)
        return 1

    try:
        health = request_json(base_url, "GET", "/api/health")
        if not isinstance(health, dict) or health.get("status") != "ok":
            print(f"La API no está disponible en {base_url}.", file=sys.stderr)
            return 1

        ensure_empty(base_url, args.force)

        rng = random.Random(args.year)
        total_incomes = 0
        total_expenses = 0
        for year in (args.year - 1, args.year):
            print(f"Cargando datos de {year}...")
            incomes, expenses = seed_year(base_url, year, rng)
            total_incomes += incomes
            total_expenses += expenses

        print(f"Creados {total_incomes} ingresos y {total_expenses} gastos.")

        if not args.skip_pending:
            result = upload_pending_csv(base_url, args.year)
            print_import_result(result)
    except RuntimeError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(f"Datos de demostración listos en {base_url}")
    print("Son datos ficticios; no uses esta base como si fuera información real.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
