"""Configuración centralizada de series monetarias y cambiarias (API BCRA v4.0).

Mapeo exacto verificado contra `data/Base_de_datos.csv` (dic-2026):
- `reservas_usd`   <- ID 1  (promedio mensual * 1_000_000 -> USD unidades)
- `base_monetaria` <- ID 15 (promedio mensual, miles de ARS)
- `tasa_badlar`    <- ID 7  (promedio mensual, % TNA bancos privados)
- `tc_oficial`     <- ID 5  (promedio mensual, Com. "A" 3500, ARS/USD)

Series de referencia adicionales (NO reemplazan `m2_privado` sin validar):
- `m2_total_bcra`          <- ID 109 (M2 total, desde 2002-12)
- `m2_transacc_priv_bcra`  <- ID 197 (M2 transaccional privado, desde 2021-01)
"""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
CACHE_DIR = BASE_DIR / "cache"

DEFAULT_XLSX_PATH = DATA_DIR / "bcra_monetarias_mensual.xlsx"
DEFAULT_CSV_PATH = DATA_DIR / "bcra_monetarias_mensual.csv"

API_BCRA_BASE = "https://api.bcra.gob.ar/estadisticas/v4.0/Monetarias"

# (idVariable, nombre_columna_base, multiplicador_a_base_de_datos, descripcion)
BCRA_VARIABLES = [
    {
        "id": 1,
        "col": "reservas_usd",
        "mult": 1_000_000.0,
        "label": "Reservas Internacionales Brutas (USD unidades, prom. mensual)",
        "exact_match": True,
    },
    {
        "id": 15,
        "col": "base_monetaria",
        "mult": 1.0,
        "label": "Base Monetaria (miles ARS, prom. mensual)",
        "exact_match": True,
    },
    {
        "id": 7,
        "col": "tasa_badlar",
        "mult": 1.0,
        "label": "Tasa BADLAR Bancos Privados (% TNA, prom. mensual)",
        "exact_match": True,
    },
    {
        "id": 5,
        "col": "tc_oficial",
        "mult": 1.0,
        "label": "TC Mayorista Com. A 3500 (ARS/USD, prom. mensual)",
        "exact_match": True,
    },
    {
        "id": 109,
        "col": "m2_total_bcra",
        "mult": 1.0,
        "label": "M2 Total (referencia, miles ARS)",
        "exact_match": False,
    },
    {
        "id": 197,
        "col": "m2_transacc_priv_bcra",
        "mult": 1.0,
        "label": "M2 Transaccional Privado (referencia, desde 2021-01)",
        "exact_match": False,
    },
]

HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
}
