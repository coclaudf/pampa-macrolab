"""Configuración centralizada del pipeline RIN BCRA."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
CACHE_DIR = BASE_DIR / "cache"

DEFAULT_XLSX_PATH = DATA_DIR / "rin_bcra_mensual_2004_2026.xlsx"
DEFAULT_CSV_PATH = DATA_DIR / "rin_bcra_mensual_2004_2026.csv"

# URLs oficiales del BCRA
URL_SERIE_ANUAL_ACTUAL = (
    "https://www.bcra.gob.ar/archivos/Pdfs/PublicacionesEstadisticas/"
    "estados-resumidos-activos-pasivos-bcra-serie-anual-1998-actualidad.xls"
)
URL_SERIE_ANUAL_LEGACY = (
    "https://www.bcra.gob.ar/archivos/Pdfs/PublicacionesEstadisticas/Serieanual.xls"
)
URL_BALBCRHIS = (
    "https://www.bcra.gob.ar/archivos/Pdfs/PublicacionesEstadisticas/balbcrhis.xls"
)
URL_PAGE_BALANCES = "https://www.bcra.gob.ar/estados-resumidos-activos-pasivos-semanales/"

API_BCRA_BASE = "https://api.bcra.gob.ar/estadisticas/v4.0/Monetarias"

# Variables oficiales de la API Monetaria v4.0 del BCRA
API_VARIABLES = {
    75: "Reservas_Brutas_API_USD",
    76: "Prestamos_BIS_REPO_USD",
    84: "TC_API_84",
    158: "Titulos_ME_API_158_USD",
}

# Variables opcionales de referencia/auditoría
API_VARIABLES_AUDIT = {
    1: "Reservas_Int_Base_USD",
    74: "Reservas_Int_Stock_Ref_USD",
    83: "TC_Ref_Com3500_Alt",
}

# Desde octubre 2014 el Swap PBOC/China se refleja en "OTROS PASIVOS" del balance semanal
SWAP_CUTOFF_YM = "2014-10"

# Esquema canónico de columnas (debe preservar compatibilidad con el Excel histórico)
OUTPUT_COLUMNS = [
    "fecha_ym",
    "fecha_corte_balance",
    "TC_Aplicado",
    "TC_API_84",
    "TC_Implicito_Balance",
    "Reservas_Brutas_USD",
    "Reservas_Brutas_API_USD",
    "Encajes_ME_USD",
    "Swap_y_Otras_Oblig_ME_USD",
    "Otros_Pasivos_Contable_USD",
    "Prestamos_BIS_REPO_USD",
    "Org_Int_y_Conv_ME_USD",
    "Otros_Depositos_SEDESA_ME_USD",
    "Depositos_Gobierno_ME_USD",
    "Titulos_ME_BOPREAL_USD",
    "Titulos_ME_API_158_USD",
    "RIN_Liquidez_BCRA",
    "RIN_Neta_Tesoro",
    "RIN_Neta_Tesoro_sin_BOPREAL",
]

RESUMEN_ANUAL_COLUMNS = [
    "Año",
    "fecha_ym",
    "Reservas_Brutas_USD",
    "Encajes_ME_USD",
    "Swap_y_Otras_Oblig_ME_USD",
    "Org_Int_y_Conv_ME_USD",
    "Prestamos_BIS_REPO_USD",
    "Depositos_Gobierno_ME_USD",
    "Titulos_ME_BOPREAL_USD",
    "RIN_Liquidez_BCRA",
    "RIN_Neta_Tesoro",
    "RIN_Neta_Tesoro_sin_BOPREAL",
]

HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "*/*",
}
