"""Configuración de series oficiales para RIPTE y `apis.datos.gob.ar`.

Fuentes verificadas (dic-2026):
- **RIPTE (`salarios_nominal_ripte`)**:
  - Primario (meses recientes, 2025-01 → hoy): scraping de la tabla HTML oficial en
    `https://www.argentina.gob.ar/trabajo/seguridadsocial/ripte` (actualizado a `2026-10`).
  - Histórico (2004-01 → 2024-12): `apis.datos.gob.ar` serie `158.1_REPTE_0_0_5`.
    *(Nota: esa API de datos.gob.ar tiene rezago y errores en meses recientes de 2026,
    por eso siempre se sobreescribe con la tabla oficial de argentina.gob.ar).*
- **M2 Privado (`m2_privado_ref`)**:
  - La serie EXACTA de `Base_de_datos.csv` ahora se construye en `data_scripts/bcra_monetarias/`
    desde **`panhis.xls`** (`M2[K] + M1[K] + M1[I]`). Se deja `90.1_AMTMA_0_0_39` solo como referencia.
"""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

DEFAULT_XLSX_PATH = DATA_DIR / "datos_gob_ar_mensual.xlsx"
DEFAULT_CSV_PATH = DATA_DIR / "datos_gob_ar_mensual.csv"

SERIES_API_URL = "https://apis.datos.gob.ar/series/api/series/"
RIPTE_OFFICIAL_URL = "https://www.argentina.gob.ar/trabajo/seguridadsocial/ripte"

DATOS_GOB_SERIES = [
    {
        "id": "158.1_REPTE_0_0_5",
        "col": "salarios_nominal_ripte",
        "label": "RIPTE (histórico datos.gob.ar + actualización oficial argentina.gob.ar)",
        "start_date": "2004-01-01",
    },
    {
        "id": "90.1_AMTMA_0_0_39",
        "col": "m2_privado_ref",
        "label": "M2 Privado (MM ARS, solo referencia; usar bcra_monetarias/panhis.xls)",
        "start_date": "2004-01-01",
    },
]

HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/json,*/*",
}
