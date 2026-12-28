"""Configuración del pipeline EPH — Tasa de desocupación abierta (`tasa_desempleo`).

Fuente oficial (espejada desde INDEC EPH por `datos.gob.ar`):
- `45.2_ECTDT_0_T_33` — *Tasa de desempleo total. En porcentaje.* (Total 31 aglomerados urbanos, trimestral).

Reglas estrictas de `docs/SPEC_M6_TANK_BM_LAB.md`:
- Escala **`0–100`** (ej. `7.6`, **no** decimal `0.076`): `datos.gob.ar` entrega decimal, por lo que se multiplica por `100`.
- **Imputación al cierre del trimestre:** `YYYY-01`→`YYYY-03`, `YYYY-04`→`YYYY-06`, `YYYY-07`→`YYYY-09`, `YYYY-10`→`YYYY-12`.
- Los meses intermedios permanecen **`NaN`** (misma convención que `pib_*`).
- En la emergencia estadística EPH (`2015Q4` y `2016Q1`, más cualquier trimestre no publicado), se deja **`NaN` explícito**.
"""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
CACHE_DIR = BASE_DIR / "cache"

DEFAULT_XLSX_PATH = DATA_DIR / "eph_desempleo_trimestral.xlsx"
DEFAULT_CSV_PATH = DATA_DIR / "eph_desempleo_trimestral.csv"

DATOS_GOB_API = "https://apis.datos.gob.ar/series/api/series/"
DESEMPLEO_SERIES_ID = "45.2_ECTDT_0_T_33"

HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
}
