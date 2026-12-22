"""Configuración centralizada del pipeline de Resultado Primario MECON (Cuenta AIF Base Caja)."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
CACHE_DIR = BASE_DIR / "cache"

DEFAULT_XLSX_PATH = DATA_DIR / "resultado_primario_mecon_2004_2026.xlsx"
DEFAULT_CSV_PATH = DATA_DIR / "resultado_primario_mecon_2004_2026.csv"

MECON_YEAR_URL_TEMPLATE = "https://www.mecon.gob.ar/onp/ejecucion/{year}"

OUTPUT_COLUMNS = [
    "fecha_ym",
    "Año",
    "Mes",
    "Resultado_Primario_MM_ARS",
    "Concepto_Fila_XIV",
    "Hoja_Origen",
    "Columna_Total_Idx",
    "URL_Fuente",
]

RESUMEN_ANUAL_COLUMNS = [
    "Año",
    "Meses_Informados",
    "Suma_Anual_MM_ARS",
    "Promedio_Mensual_MM_ARS",
    "Minimo_Mensual_MM_ARS",
    "Maximo_Mensual_MM_ARS",
]

MONTH_ABBR_ES = {
    1: ["ene", "enero", "jan"],
    2: ["feb", "febrero"],
    3: ["mar", "marzo"],
    4: ["abr", "abril", "apr"],
    5: ["may", "mayo"],
    6: ["jun", "junio"],
    7: ["jul", "julio"],
    8: ["ago", "agosto", "aug"],
    9: ["sep", "set", "septiembre", "setiembre"],
    10: ["oct", "octubre"],
    11: ["nov", "noviembre"],
    12: ["dic", "diciembre", "dec"],
}

HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "*/*",
}
