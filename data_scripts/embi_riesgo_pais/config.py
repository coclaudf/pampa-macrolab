"""Configuración centralizada del pipeline EMBI+ / Riesgo País Argentina."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
CACHE_DIR = BASE_DIR / "cache"

DEFAULT_XLSX_PATH = DATA_DIR / "embi_argentina_historico.xlsx"
DEFAULT_CSV_DIARIO_PATH = DATA_DIR / "embi_argentina_diario.csv"
DEFAULT_CSV_MENSUAL_PATH = DATA_DIR / "embi_argentina_mensual.csv"

# Endpoints oficiales/públicos verificados (dic-2026)
URL_ARGENTINADATOS_FULL = "https://api.argentinadatos.com/v1/finanzas/indices/riesgo-pais"
URL_ARGENTINADATOS_LAST = "https://api.argentinadatos.com/v1/finanzas/indices/riesgo-pais/ultimo"
URL_AMBITO_RANGE_TEMPLATE = (
    "https://mercados.ambito.com/riesgopais/historico-general/{desde}/{hasta}"
)

DAILY_COLUMNS = ["fecha", "EMBI_pbs", "fuente"]
MONTHLY_COLUMNS = [
    "fecha_ym",
    "EMBI_promedio",
    "EMBI_cierre",
    "EMBI_min",
    "EMBI_max",
    "EMBI_mediana",
    "dias_con_dato",
]
QUARTERLY_COLUMNS = [
    "fecha_yq",
    "EMBI_promedio",
    "EMBI_cierre",
    "EMBI_min",
    "EMBI_max",
    "dias_con_dato",
]

HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
}
