"""Configuración de series oficiales de `apis.datos.gob.ar`.

Series verificadas (dic-2026):
- `ripte` (`158.1_REPTE_0_0_5`): match exacto con `salarios_nominal` en `data/Base_de_datos.csv`
  (nota: suele tener ~2 meses de rezago; verificar valores repetidos al final).
- `m2_privado_ref` (`90.1_AMTMA_0_0_39`): M2 privado en millones de ARS (referencia).
"""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

DEFAULT_XLSX_PATH = DATA_DIR / "datos_gob_ar_mensual.xlsx"
DEFAULT_CSV_PATH = DATA_DIR / "datos_gob_ar_mensual.csv"

SERIES_API_URL = "https://apis.datos.gob.ar/series/api/series/"

DATOS_GOB_SERIES = [
    {
        "id": "158.1_REPTE_0_0_5",
        "col": "salarios_nominal_ripte",
        "label": "RIPTE — Remuneración imponible promedio (ARS, match exacto Base_de_datos)",
        "start_date": "2004-01-01",
    },
    {
        "id": "90.1_AMTMA_0_0_39",
        "col": "m2_privado_ref",
        "label": "M2 Privado (MM ARS, referencia datos.gob.ar)",
        "start_date": "2004-01-01",
    },
]

HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
}
