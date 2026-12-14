"""
Carga flexible, detección de frecuencia y limpieza numérica de series macroeconómicas.
Soporta:
  - Presets del repositorio (data/Base_de_datos.csv y data/dataset_maestro_ar.csv)
  - Selección de archivos en cualquier carpeta local del usuario
  - Carga directa (drag & drop / buffer) en formato CSV o Excel (.xlsx/.xls)
"""
from __future__ import annotations

import io
import os
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATASETS: Dict[str, Path] = {
    "Base Mensual DSGE (data/Base_de_datos.csv)": REPO_ROOT / "data" / "Base_de_datos.csv",
    "Dataset Maestro Trimestral DSGE (data/dataset_maestro_ar.csv)": REPO_ROOT / "data" / "dataset_maestro_ar.csv",
    "FAE SPNF Mensual BCRA (data/fae_spnf_mensual.csv)": REPO_ROOT / "data" / "fae_spnf_mensual.csv",
    "FAE SPNF Trimestral BCRA (data/fae_spnf_trimestral.csv)": REPO_ROOT / "data" / "fae_spnf_trimestral.csv",
}


def list_local_data_files(folder_path: str) -> List[Path]:
    """Lista archivos CSV y Excel dentro de una carpeta local."""
    p = Path(folder_path).expanduser()
    if not p.exists() or not p.is_dir():
        return []
    exts = {".csv", ".xlsx", ".xls"}
    return sorted(
        [f for f in p.iterdir() if f.is_file() and f.suffix.lower() in exts],
        key=lambda x: x.name.lower(),
    )


def _detect_csv_separator(sample_text: str) -> str:
    first_line = sample_text.splitlines()[0] if sample_text.splitlines() else ""
    counts = {sep: first_line.count(sep) for sep in (";", ",", "\t")}
    best_sep = max(counts, key=counts.get)
    return best_sep if counts[best_sep] > 0 else ","


def _parse_date_column(col: pd.Series) -> Tuple[pd.DatetimeIndex, str]:
    """
    Convierte una columna de fechas (YYYY-MM, YYYYQn, YYYY-MM-DD, etc.) en
    DatetimeIndex y devuelve la frecuencia inferida ('M' o 'Q').
    """
    s = col.astype(str).str.strip()
    # 1. Formato trimestral tipo 2020Q1 o 2020-Q1
    q_pattern = re.compile(r"^\d{4}[- ]?[Qq][1-4]$")
    if s.dropna().head(10).map(lambda x: bool(q_pattern.match(x))).mean() > 0.7:
        s_norm = s.str.upper().str.replace("-", "", regex=False).str.replace(" ", "", regex=False)
        periods = pd.PeriodIndex(s_norm, freq="Q")
        return periods.to_timestamp(how="end").normalize(), "Q"

    # 2. Formato mensual tipo 2004-01 o 2004/01
    m_pattern = re.compile(r"^\d{4}[-/]\d{1,2}$")
    if s.dropna().head(10).map(lambda x: bool(m_pattern.match(x))).mean() > 0.7:
        dt = pd.to_datetime(s, format="mixed", errors="coerce")
        return pd.DatetimeIndex(dt), "M"

    # 3. Formato fecha general
    dt = pd.to_datetime(s, errors="coerce", format="mixed")
    valid = dt.dropna()
    if len(valid) >= 3:
        diffs = valid.diff().dropna().dt.days.median()
        freq = "Q" if diffs >= 70 else "M"
    else:
        freq = "M"
    return pd.DatetimeIndex(dt), freq


def _clean_numeric_series(s: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(s):
        return pd.to_numeric(s, errors="coerce")
    cleaned = (
        s.astype(str)
        .str.strip()
        .replace({"": np.nan, "nan": np.nan, "NaN": np.nan, "None": np.nan, "-": np.nan})
    )
    # Soportar formato argentino/europeo (1.234,56 o 12,34)
    sample = cleaned.dropna().head(30)
    if len(sample) > 0 and sample.str.contains(",", regex=False).any():
        if sample.str.contains(r"\.", regex=True).any():
            # Ej. "1.234,56" -> quitar puntos de miles y cambiar coma a punto
            cleaned = cleaned.str.replace(".", "", regex=False).str.replace(",", ".", regex=False)
        else:
            cleaned = cleaned.str.replace(",", ".", regex=False)
    return pd.to_numeric(cleaned, errors="coerce")


def load_macro_dataframe(
    source: Union[str, Path, io.BytesIO],
    filename: Optional[str] = None,
    sheet_name: Union[str, int] = 0,
    date_col: Optional[str] = None,
) -> Tuple[pd.DataFrame, Dict[str, object]]:
    """
    Carga un CSV o Excel macroeconómico, normaliza columnas numéricas,
    asigna índice temporal y devuelve (df, metadata).
    """
    name = filename or (Path(source).name if isinstance(source, (str, Path)) else "archivo_cargado.csv")
    ext = Path(name).suffix.lower()

    if ext in (".xlsx", ".xls"):
        df_raw = pd.read_excel(source, sheet_name=sheet_name)
    else:
        if isinstance(source, (str, Path)):
            raw_bytes = Path(source).read_bytes()
        else:
            raw_bytes = source.getvalue() if hasattr(source, "getvalue") else source.read()
        try:
            text = raw_bytes.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw_bytes.decode("latin-1")
        sep = _detect_csv_separator(text[:4096])
        df_raw = pd.read_csv(io.StringIO(text), sep=sep)

    df_raw.columns = [str(c).strip() for c in df_raw.columns]

    # Detectar columna de fecha
    if date_col and date_col in df_raw.columns:
        chosen_date_col = date_col
    else:
        candidates = ["fecha", "trimestre", "date", "periodo", "period", "mes", "quarter", "time"]
        chosen_date_col = next((c for c in df_raw.columns if c.lower() in candidates), df_raw.columns[0])

    dt_idx, inferred_freq = _parse_date_column(df_raw[chosen_date_col])
    df = df_raw.drop(columns=[chosen_date_col]).copy()
    for col in df.columns:
        df[col] = _clean_numeric_series(df[col])

    # Filtrar columnas totalmente vacías
    valid_cols = [c for c in df.columns if df[c].notna().sum() >= 6]
    df = df[valid_cols].copy()

    if dt_idx.notna().sum() >= len(df) * 0.8:
        df.index = dt_idx
        df = df[df.index.notna()].sort_index()
        df = df[~df.index.duplicated(keep="last")]
    else:
        inferred_freq = "Q" if len(df) < 120 else "M"

    meta: Dict[str, object] = {
        "source_name": name,
        "date_col": chosen_date_col,
        "inferred_freq": inferred_freq,
        "n_rows": len(df),
        "n_cols": len(df.columns),
        "start_date": str(df.index.min().date()) if isinstance(df.index, pd.DatetimeIndex) and len(df) else "N/A",
        "end_date": str(df.index.max().date()) if isinstance(df.index, pd.DatetimeIndex) and len(df) else "N/A",
    }
    return df, meta


def extract_clean_series(
    df: pd.DataFrame,
    col: str,
    dataset_freq: str = "M",
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> Tuple[pd.Series, str]:
    """
    Extrae una serie limpia (sin NaNs en extremos ni huecos estructurales trimestrales).
    Si el dataset es mensual pero la columna solo trae observaciones trimestrales
    (ej. pib_total en Base_de_datos.csv), detecta automáticamente frecuencia 'Q'.
    """
    s = df[col].copy()
    if isinstance(s.index, pd.DatetimeIndex):
        if start_date:
            s = s.loc[s.index >= pd.to_datetime(start_date)]
        if end_date:
            s = s.loc[s.index <= pd.to_datetime(end_date)]

    s_valid = s.dropna()
    eff_freq = dataset_freq

    if isinstance(s_valid.index, pd.DatetimeIndex) and len(s_valid) >= 6:
        median_days = float(s_valid.index.to_series().diff().dropna().dt.days.median())
        if median_days >= 70:
            eff_freq = "Q"
        elif median_days <= 35:
            eff_freq = "M"

    s_valid.name = col
    return s_valid.astype(float), eff_freq


def get_excel_sheets(source: Union[str, Path, io.BytesIO]) -> List[str]:
    try:
        xl = pd.ExcelFile(source)
        return list(xl.sheet_names)
    except Exception:
        return []
