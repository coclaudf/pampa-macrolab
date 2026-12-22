"""Descarga de Riesgo País (EMBI+ Argentina) desde ArgentinaDatos API y Ámbito Financiero.

Fuentes:
1. ArgentinaDatos API (primaria para histórico completo desde 1999-01-22 y `/ultimo`).
2. Ámbito Financiero (`historico-general/{desde}/{hasta}`), ideal para actualización
   incremental rápida de rangos cortos y como fallback automático.
"""

from __future__ import annotations

import time
from datetime import datetime
from typing import Optional

import pandas as pd
import requests
import urllib3

from .config import (
    DAILY_COLUMNS,
    HTTP_HEADERS,
    URL_AMBITO_RANGE_TEMPLATE,
    URL_ARGENTINADATOS_FULL,
    URL_ARGENTINADATOS_LAST,
)

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


def _get_json(url: str, timeout: int = 20, retries: int = 3):
    last_err: Optional[Exception] = None
    for attempt in range(1, retries + 1):
        try:
            resp = requests.get(url, headers=HTTP_HEADERS, verify=False, timeout=timeout)
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:
            last_err = exc
            if attempt < retries:
                time.sleep(1.0 * attempt)
    raise RuntimeError(f"Error consultando {url}: {last_err}")


def _parse_ar_float(raw) -> Optional[float]:
    if raw is None or raw == "":
        return None
    if isinstance(raw, (int, float)):
        return float(raw)
    s = str(raw).strip().replace(" ", "")
    if not s:
        return None
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def fetch_argentinadatos_full(timeout: int = 25) -> pd.DataFrame:
    """Descarga la serie diaria completa desde 1999-01-22 vía ArgentinaDatos API."""
    data = _get_json(URL_ARGENTINADATOS_FULL, timeout=timeout)
    if not isinstance(data, list) or not data:
        return pd.DataFrame(columns=DAILY_COLUMNS)
    df = pd.DataFrame(data)
    df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce").dt.strftime("%Y-%m-%d")
    df["EMBI_pbs"] = pd.to_numeric(df["valor"], errors="coerce")
    df["fuente"] = "argentinadatos"
    df = df.dropna(subset=["fecha", "EMBI_pbs"])
    df = df[DAILY_COLUMNS].sort_values("fecha").drop_duplicates(subset=["fecha"], keep="last").reset_index(drop=True)
    return df


def fetch_argentinadatos_last(timeout: int = 15) -> pd.DataFrame:
    """Obtiene únicamente el último dato publicado en ArgentinaDatos API."""
    data = _get_json(URL_ARGENTINADATOS_LAST, timeout=timeout)
    if not isinstance(data, dict) or "fecha" not in data:
        return pd.DataFrame(columns=DAILY_COLUMNS)
    val = _parse_ar_float(data.get("valor"))
    dt = pd.to_datetime(data.get("fecha"), errors="coerce")
    if val is None or pd.isna(dt):
        return pd.DataFrame(columns=DAILY_COLUMNS)
    return pd.DataFrame(
        [{"fecha": dt.strftime("%Y-%m-%d"), "EMBI_pbs": val, "fuente": "argentinadatos_ultimo"}],
        columns=DAILY_COLUMNS,
    )


def fetch_ambito_range(
    desde: str,
    hasta: Optional[str] = None,
    timeout: int = 20,
) -> pd.DataFrame:
    """Descarga un rango diario específico desde Ámbito Financiero (`YYYY-MM-DD`)."""
    if hasta is None:
        hasta = datetime.today().strftime("%Y-%m-%d")
    url = URL_AMBITO_RANGE_TEMPLATE.format(desde=desde, hasta=hasta)
    data = _get_json(url, timeout=timeout)
    if not isinstance(data, list) or len(data) <= 1:
        return pd.DataFrame(columns=DAILY_COLUMNS)

    rows = []
    for item in data[1:]:
        if not isinstance(item, (list, tuple)) or len(item) < 2:
            continue
        dt = pd.to_datetime(str(item[0]).strip(), format="%d-%m-%Y", errors="coerce")
        if pd.isna(dt):
            dt = pd.to_datetime(str(item[0]).strip(), dayfirst=True, errors="coerce")
        val = _parse_ar_float(item[1])
        if pd.isna(dt) or val is None:
            continue
        rows.append(
            {
                "fecha": dt.strftime("%Y-%m-%d"),
                "EMBI_pbs": val,
                "fuente": "ambito",
            }
        )
    df = pd.DataFrame(rows, columns=DAILY_COLUMNS)
    if not df.empty:
        df = df.sort_values("fecha").drop_duplicates(subset=["fecha"], keep="last").reset_index(drop=True)
    return df
