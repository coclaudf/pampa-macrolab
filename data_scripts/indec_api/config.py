"""Configuración centralizada del pipeline API-INDEC (`https://api.indec.gob.ar`).

IMPORTANTE:
- La clave `INDEC_API_KEY` **nunca** debe hardcodearse ni subirse a GitHub.
  Se lee desde variable de entorno, archivo `.env` local (ignorado por git)
  o el campo contraseña de la app Streamlit.
- `indice_salarios` se almacena por separado (`indec_salarios_*`) porque en
  `data/Base_de_datos.csv` la columna `salarios_nominal` corresponde a **RIPTE**.
"""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
CACHE_DIR = BASE_DIR / "cache"

API_BASE_URL = "https://api.indec.gob.ar/v1"
CATALOG_BASE_URL = "https://api.indec.gob.ar/api/datasets"

# Slugs oficiales verificados en /api/datasets (dic-2026)
DATASETS = {
    "ipc_nacional": {
        "label": "IPC Nacional (desde dic-2016)",
        "start_ym": "2016-12",
        "maps_to": [
            "ipc_m",
            "ipc_nucleo_m",
            "ipc_regulados_m",
            "ipc_bienes_m",
            "ipc_servicios_m",
        ],
        "output_xlsx": DATA_DIR / "indec_ipc_nacional.xlsx",
        "output_csv": DATA_DIR / "indec_ipc_nacional.csv",
    },
    "estimador-mensual-de-actividad-economica-nivel-general": {
        "label": "EMAE Nivel General (desde ene-2004)",
        "start_ym": "2004-01",
        "maps_to": ["emae_desestac"],
        "output_xlsx": DATA_DIR / "indec_emae_ng.xlsx",
        "output_csv": DATA_DIR / "indec_emae_ng.csv",
    },
    "ipi_manufacturero": {
        "label": "IPI Manufacturero (desde ene-2016)",
        "start_ym": "2016-01",
        "maps_to": ["ipi_manufacturero"],
        "output_xlsx": DATA_DIR / "indec_ipi_manufacturero.xlsx",
        "output_csv": DATA_DIR / "indec_ipi_manufacturero.csv",
    },
    "indice_salarios": {
        "label": "Índice de Salarios INDEC (≠ RIPTE)",
        "start_ym": "2016-10",
        "maps_to": ["indec_salarios_ng"],
        "note": "No sobreescribir `salarios_nominal` de Base_de_datos.csv (ese campo es RIPTE).",
        "output_xlsx": DATA_DIR / "indec_salarios.xlsx",
        "output_csv": DATA_DIR / "indec_salarios.csv",
    },
}

DEFAULT_HEADER_MODES = [
    "apikey + Bearer (recomendado PostgREST)",
    "Solo apikey",
    "Solo X-API-Key",
    "Solo Authorization: Bearer",
]

HTTP_HEADERS_BASE = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
}
