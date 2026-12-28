"""Configuración del pipeline SIPA — Empleo Asalariado Privado y Monotributo (desestacionalizados).

Fuente primaria (más fresca, ej. 2026-09):
- Página oficial Secretaría de Trabajo / Capital Humano:
  `https://www.argentina.gob.ar/trabajo/estadisticas/situacion-y-evolucion-del-trabajo-registrado`
- Planilla Excel: `trabajoregistrado_YYMM_estadisticas.xlsx`, hoja **`T.2.2`** (series desestacionalizadas, en miles de personas).
  - `empleo_asalariado_privado`: "Empleo asalariado en el sector privado"
  - `empleo_monotributo`: "Trabajo Independientes Monotributo" (puro, excluye Monotributo Social)

Fuente de backfill histórico (2009-01 → 2011-12) y respaldo:
- `datos.gob.ar`:
  - `152.1_TL_SIN_EST_2009_M_13` (`empleo_asalariado_privado`, desde 2009-01, miles de personas, sin estacionalidad)
  - `151.1_IPENDIETAC_2012_M_36` (`empleo_monotributo`, desde 2012-01, miles de personas, sin estacionalidad)
"""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
CACHE_DIR = BASE_DIR / "cache"

DEFAULT_XLSX_PATH = DATA_DIR / "sipa_empleo_mensual.xlsx"
DEFAULT_CSV_PATH = DATA_DIR / "sipa_empleo_mensual.csv"

SIPA_PAGE_URL = "https://www.argentina.gob.ar/trabajo/estadisticas/situacion-y-evolucion-del-trabajo-registrado"
DATOS_GOB_API = "https://apis.datos.gob.ar/series/api/series/"

BACKFILL_IDS = {
    "empleo_asalariado_privado": "152.1_TL_SIN_EST_2009_M_13",
    "empleo_monotributo": "151.1_IPENDIETAC_2012_M_36",
}

HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
}
