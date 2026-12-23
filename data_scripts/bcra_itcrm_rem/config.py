"""Configuración centralizada para ITCRM (`tcr`) y REM (`rem_ipc_exp`) del BCRA."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
CACHE_DIR = BASE_DIR / "cache"

DEFAULT_ITCRM_XLSX = DATA_DIR / "itcrm_mensual.xlsx"
DEFAULT_ITCRM_CSV = DATA_DIR / "itcrm_mensual.csv"
DEFAULT_REM_XLSX = DATA_DIR / "rem_ipc_mensual.xlsx"
DEFAULT_REM_CSV = DATA_DIR / "rem_ipc_mensual.csv"

URL_ITCRM = "https://www.bcra.gob.ar/archivos/Pdfs/PublicacionesEstadisticas/itcrm-serie.xlsx"
URL_ITCRM_PAGE = "https://www.bcra.gob.ar/indices-de-tipo-de-cambio-multilateral/"
URL_REM_PAGE = "https://www.bcra.gob.ar/PublicacionesEstadisticas/Relevamiento_Expectativas_de_Mercado.asp"
URL_REM_HISTORICO = (
    "https://www.bcra.gob.ar/archivos/Pdfs/PublicacionesEstadisticas/informes/"
    "relevamiento-expectativas-mercado-historico.xlsx"
)

# Factor constante de re-expresión verificado contra `data/Base_de_datos.csv` (2026-02..2026-07)
DEFAULT_TCR_REBASE_FACTOR = 1.2089054

HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "*/*",
}
