"""Descarga diaria de Dólar CCL desde Ámbito Financiero (primaria) y ArgentinaDatos (fallback)."""

from __future__ import annotations

import time
from datetime import datetime
from typing import Callable, Optional

import pandas as pd
import requests
import urllib3

from .config import (
    HTTP_HEADERS,
    URL_AMBITO_CCL_TEMPLATE,
    URL_ARGENTINADATOS_CCL,
)

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


def _emit(msg: str, progress_cb: Optional[Callable[[str], None]] = None) -> None:
    print(f"[CCL] {msg}", flush=True)
    if progress_cb is not None:
        progress_cb(msg)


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


def fetch_ambito_ccl(
    desde: str = "2019-01-01",
    hasta: Optional[str] = None,
    timeout: int = 20,
    retries: int = 2,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> pd.DataFrame:
    """Consulta `mercados.ambito.com/dolarrava/cl/historico-general/{desde}/{hasta}`."""
    if hasta is None:
        hasta = datetime.today().strftime("%Y-%m-%d")
    url = URL_AMBITO_CCL_TEMPLATE.format(desde=desde, hasta=hasta)
    data = None
    last_err: Optional[Exception] = None
    for attempt in range(1, retries + 1):
        try:
            _emit(f"Consultando Ámbito CCL ({desde}→{hasta}, intento {attempt}/{retries})...", progress_cb)
            r = requests.get(url, headers=HTTP_HEADERS, verify=False, timeout=timeout)
            r.raise_for_status()
            data = r.json()
            break
        except Exception as exc:
            last_err = exc
            _emit(f"Fallo Ámbito intento {attempt}/{retries}: {exc}", progress_cb)
            if attempt < retries:
                time.sleep(1.0)
    if data is None:
        raise RuntimeError(f"Error consultando Ámbito CCL: {last_err}")

    if not isinstance(data, list) or len(data) <= 1:
        return pd.DataFrame(columns=["fecha", "tc_ccl", "fuente"])

    rows = []
    for item in data[1:]:
        if not isinstance(item, (list, tuple)) or len(item) < 2:
            continue
        dt = pd.to_datetime(str(item[0]).strip(), format="%d/%m/%Y", errors="coerce")
        if pd.isna(dt):
            dt = pd.to_datetime(str(item[0]).strip(), dayfirst=True, errors="coerce")
        val = _parse_ar_float(item[1])
        if pd.isna(dt) or val is None:
            continue
        rows.append({"fecha": dt.strftime("%Y-%m-%d"), "tc_ccl": val, "fuente": "ambito"})

    df = pd.DataFrame(rows, columns=["fecha", "tc_ccl", "fuente"])
    if not df.empty:
        df = df.sort_values("fecha").drop_duplicates(subset=["fecha"], keep="last").reset_index(drop=True)
    return df


def fetch_argentinadatos_ccl(
    desde: str = "2019-01-01",
    hasta: Optional[str] = None,
    timeout: int = 20,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> pd.DataFrame:
    """Fallback vía ArgentinaDatos (`venta` diaria)."""
    if hasta is None:
        hasta = datetime.today().strftime("%Y-%m-%d")
    _emit(f"Consultando ArgentinaDatos CCL (fallback)...", progress_cb)
    r = requests.get(URL_ARGENTINADATOS_CCL, headers=HTTP_HEADERS, verify=False, timeout=timeout)
    r.raise_for_status()
    data = r.json()
    df = pd.DataFrame(data)
    df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce").dt.strftime("%Y-%m-%d")
    df["tc_ccl"] = pd.to_numeric(df["venta"], errors="coerce")
    df["fuente"] = "argentinadatos"
    df = df.dropna(subset=["fecha", "tc_ccl"])
    df = df[(df["fecha"] >= desde) & (df["fecha"] <= hasta)]
    return df[["fecha", "tc_ccl", "fuente"]].sort_values("fecha").drop_duplicates(subset=["fecha"], keep="last").reset_index(drop=True)
