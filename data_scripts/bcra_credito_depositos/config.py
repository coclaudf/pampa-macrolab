"""Configuración del pipeline de crédito privado y depósitos en USD (API BCRA v4.0).

Series oficiales verificadas contra Sección 1.2 de `docs/SPEC_M6_TANK_BM_LAB.md`:
- `credito_privado_ars`    <- ID 117 (`ML`, `En millones de ARS`, prom. mensual)
- `credito_privado_usd`    <- ID 125 (`ME`, `En millones de USD`, prom. mensual)
- `depositos_privados_usd` <- ID 108 (`ME`, `En millones de USD`, prom. mensual)

Todos los endpoints son públicos (sin clave API) y tienen datos diarios desde `2002-12-31`.
"""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
CACHE_DIR = BASE_DIR / "cache"

DEFAULT_XLSX_PATH = DATA_DIR / "bcra_credito_depositos_mensual.xlsx"
DEFAULT_CSV_PATH = DATA_DIR / "bcra_credito_depositos_mensual.csv"

API_BCRA_BASE = "https://api.bcra.gob.ar/estadisticas/v4.0/Monetarias"

CREDITO_VARIABLES = [
    {
        "id": 117,
        "col": "credito_privado_ars",
        "mult": 1.0,
        "label": "Préstamos al sector privado en pesos (millones ARS, prom. mensual)",
        "unit": "millones ARS",
    },
    {
        "id": 125,
        "col": "credito_privado_usd",
        "mult": 1.0,
        "label": "Préstamos al sector privado en moneda extranjera (millones USD, prom. mensual)",
        "unit": "millones USD",
    },
    {
        "id": 108,
        "col": "depositos_privados_usd",
        "mult": 1.0,
        "label": "Depósitos del sector privado en moneda extranjera (millones USD, prom. mensual)",
        "unit": "millones USD",
    },
]

HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
}
