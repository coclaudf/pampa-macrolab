"""Descarga paginada de series diarias desde la API v4.0 del BCRA con logging en vivo."""

from __future__ import annotations

import time
from datetime import datetime
from typing import Callable, Dict, List, Optional

import pandas as pd
import requests
import urllib3

from .config import API_BCRA_BASE, BCRA_VARIABLES, HTTP_HEADERS

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


def _emit(msg: str, progress_cb: Optional[Callable[[str], None]] = None) -> None:
    print(f"[BCRA] {msg}", flush=True)
    if progress_cb is not None:
        progress_cb(msg)


def fetch_bcra_variable(
    id_variable: int,
    desde: str = "2004-01-01",
    hasta: Optional[str] = None,
    limit: int = 3000,
    timeout: int = 15,
    retries: int = 2,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> pd.DataFrame:
    """Consulta paginada a `api.bcra.gob.ar/estadisticas/v4.0/Monetarias/{idVariable}`."""
    if hasta is None:
        hasta = datetime.today().strftime("%Y-%m-%d")

    all_rows: List[dict] = []
    offset = 0
    while True:
        params = {"desde": desde, "hasta": hasta, "limit": limit, "offset": offset}
        url = f"{API_BCRA_BASE}/{id_variable}"
        resp_data = None
        last_err: Optional[Exception] = None
        for attempt in range(1, retries + 1):
            try:
                _emit(
                    f"Consultando ID={id_variable} ({desde}→{hasta}, offset={offset}, intento {attempt}/{retries})...",
                    progress_cb,
                )
                r = requests.get(url, params=params, headers=HTTP_HEADERS, verify=False, timeout=timeout)
                r.raise_for_status()
                resp_data = r.json()
                break
            except Exception as exc:
                last_err = exc
                _emit(f"Fallo ID={id_variable} intento {attempt}/{retries}: {exc}", progress_cb)
                if attempt < retries:
                    time.sleep(1.0)

        if resp_data is None:
            raise RuntimeError(f"Error consultando BCRA ID={id_variable}: {last_err}")

        results = resp_data.get("results", [])
        if not results:
            break
        detalle = results[0].get("detalle", [])
        if not detalle:
            break
        all_rows.extend(detalle)
        if len(detalle) < limit:
            break
        offset += limit

    if not all_rows:
        return pd.DataFrame(columns=["fecha", "valor"])

    df = pd.DataFrame(all_rows)
    df["fecha"] = pd.to_datetime(df["fecha"])
    df["valor"] = pd.to_numeric(df["valor"], errors="coerce")
    df = df.dropna(subset=["fecha"]).drop_duplicates(subset=["fecha"], keep="last")
    return df.sort_values("fecha").reset_index(drop=True)


def fetch_selected_variables(
    var_specs: Optional[List[dict]] = None,
    desde: str = "2004-01-01",
    hasta: Optional[str] = None,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> Dict[str, pd.DataFrame]:
    """Descarga las variables seleccionadas y devuelve `{col: DataFrame(fecha, valor)}`."""
    specs = var_specs if var_specs is not None else BCRA_VARIABLES
    out: Dict[str, pd.DataFrame] = {}
    for spec in specs:
        df = fetch_bcra_variable(
            id_variable=spec["id"],
            desde=desde,
            hasta=hasta,
            progress_cb=progress_cb,
        )
        out[spec["col"]] = df
    return out
