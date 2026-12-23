"""Configuración centralizada de Dólar CCL y Brecha Cambiaria.

Verificado 100.00% contra `data/Base_de_datos.csv` (dic-2026):
- `tc_ccl`: promedio mensual de **Ámbito Financiero** (`dolarrava/cl/historico-general`).
- `brecha_ccl`: `(tc_ccl / tc_oficial) - 1` en decimal (ej. `0.092515` = 9,25%).
- Fallback: ArgentinaDatos API (`/cotizaciones/dolares/contadoconliqui`).
"""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
CACHE_DIR = BASE_DIR / "cache"

DEFAULT_XLSX_PATH = DATA_DIR / "ccl_brecha_historico.xlsx"
DEFAULT_CSV_DIARIO_PATH = DATA_DIR / "ccl_diario.csv"
DEFAULT_CSV_MENSUAL_PATH = DATA_DIR / "ccl_brecha_mensual.csv"

# Referencia al CSV de tc_oficial generado por `bcra_monetarias`
BCRA_MONETARIAS_CSV = BASE_DIR.parent / "bcra_monetarias" / "data" / "bcra_monetarias_mensual.csv"

URL_AMBITO_CCL_TEMPLATE = (
    "https://mercados.ambito.com/dolarrava/cl/historico-general/{desde}/{hasta}"
)
URL_ARGENTINADATOS_CCL = (
    "https://api.argentinadatos.com/v1/cotizaciones/dolares/contadoconliqui"
)

HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
}
