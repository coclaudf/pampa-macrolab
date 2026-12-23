"""Descarga, actualización incremental y CLI para `apis.datos.gob.ar` (RIPTE y otras series)."""

from __future__ import annotations

import argparse
import time
from datetime import datetime
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import pandas as pd
import requests
import urllib3

from .config import (
    DATOS_GOB_SERIES,
    DEFAULT_CSV_PATH,
    DEFAULT_XLSX_PATH,
    HTTP_HEADERS,
    SERIES_API_URL,
)

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


def _emit(msg: str, progress_cb: Optional[Callable[[str], None]] = None) -> None:
    print(f"[DATOS_GOB] {msg}", flush=True)
    if progress_cb is not None:
        progress_cb(msg)


def fetch_series(
    series_id: str,
    col_name: str,
    start_date: str = "2004-01-01",
    end_date: Optional[str] = None,
    timeout: int = 20,
    retries: int = 2,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> pd.DataFrame:
    if end_date is None:
        end_date = datetime.today().strftime("%Y-%m-%d")
    params = {
        "ids": series_id,
        "start_date": start_date,
        "end_date": end_date,
        "limit": 5000,
    }
    last_err: Optional[Exception] = None
    data = None
    for attempt in range(1, retries + 1):
        try:
            _emit(f"Consultando {col_name} ({series_id}, {start_date}→{end_date}, intento {attempt}/{retries})...", progress_cb)
            r = requests.get(SERIES_API_URL, params=params, headers=HTTP_HEADERS, verify=False, timeout=timeout)
            r.raise_for_status()
            data = r.json()
            break
        except Exception as exc:
            last_err = exc
            _emit(f"Fallo {series_id} intento {attempt}/{retries}: {exc}", progress_cb)
            if attempt < retries:
                time.sleep(1.0)
    if data is None:
        raise RuntimeError(f"Error consultando {series_id}: {last_err}")

    rows = data.get("data", [])
    if not rows:
        return pd.DataFrame(columns=["fecha_ym", col_name])
    df = pd.DataFrame(rows, columns=["fecha", col_name])
    df["fecha_ym"] = pd.to_datetime(df["fecha"]).dt.strftime("%Y-%m")
    df[col_name] = pd.to_numeric(df[col_name], errors="coerce")
    return df[["fecha_ym", col_name]].drop_duplicates(subset=["fecha_ym"], keep="last").sort_values("fecha_ym").reset_index(drop=True)


def build_datos_gob(
    ym_from: str = "2004-01",
    ym_to: Optional[str] = None,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> pd.DataFrame:
    start_d = f"{ym_from}-01"
    end_d = None if ym_to is None else pd.Period(ym_to, freq="M").to_timestamp(how="end").strftime("%Y-%m-%d")
    frames = []
    for spec in DATOS_GOB_SERIES:
        df_s = fetch_series(spec["id"], spec["col"], start_date=start_d, end_date=end_d, progress_cb=progress_cb)
        if not df_s.empty:
            frames.append(df_s.set_index("fecha_ym"))
    if not frames:
        return pd.DataFrame(columns=["fecha_ym"])
    return pd.concat(frames, axis=1).sort_index().reset_index().rename(columns={"index": "fecha_ym"})


def load_existing(path: Path = DEFAULT_XLSX_PATH) -> pd.DataFrame:
    path = Path(path)
    if not path.exists():
        return pd.DataFrame()
    df = pd.read_excel(path) if path.suffix.lower() in (".xlsx", ".xls") else pd.read_csv(path)
    if "fecha_ym" in df.columns:
        df["fecha_ym"] = df["fecha_ym"].astype(str).str.slice(0, 7)
    return df


def merge_monthly(existing: pd.DataFrame, new_df: pd.DataFrame) -> pd.DataFrame:
    if existing.empty:
        return new_df.sort_values("fecha_ym").reset_index(drop=True)
    if new_df.empty:
        return existing.sort_values("fecha_ym").reset_index(drop=True)
    combined = new_df.set_index("fecha_ym").combine_first(existing.set_index("fecha_ym")).sort_index().reset_index()
    return combined.rename(columns={"index": "fecha_ym"})


def save_outputs(df: pd.DataFrame, xlsx_path: Path = DEFAULT_XLSX_PATH, csv_path: Path = DEFAULT_CSV_PATH) -> Tuple[Path, Path]:
    xlsx_path = Path(xlsx_path)
    csv_path = Path(csv_path)
    xlsx_path.parent.mkdir(parents=True, exist_ok=True)
    df_out = df.sort_values("fecha_ym").drop_duplicates(subset=["fecha_ym"], keep="last").reset_index(drop=True)
    df_out.to_csv(csv_path, index=False, encoding="utf-8")
    df_out.to_excel(xlsx_path, index=False, sheet_name="Datos_Gob_Mensual")
    return xlsx_path, csv_path


def run_sanity_checks(df: pd.DataFrame) -> List[Dict[str, str]]:
    if df.empty:
        return [{"check": "Serie no vacía", "estado": "FAIL", "detalle": "DataFrame vacío."}]
    checks: List[Dict[str, str]] = []
    for spec in DATOS_GOB_SERIES:
        col = spec["col"]
        if col not in df.columns:
            continue
        s = df[["fecha_ym", col]].dropna()
        if s.empty:
            continue
        last_ym, last_val = s.iloc[-1]["fecha_ym"], s.iloc[-1][col]
        # Alertar si el último dato repite exactamente el valor de algún mes reciente (rezago/placeholder)
        prev_vals = s.iloc[:-1].tail(3)[col].tolist()
        if any(abs(float(last_val) - float(pv)) < 1e-4 for pv in prev_vals):
            checks.append(
                {
                    "check": f"Alerta valor repetido ({col})",
                    "estado": "WARN",
                    "detalle": f"Último {last_ym} = {last_val:,.2f} repite un valor reciente en la API oficial.",
                }
            )
        else:
            checks.append(
                {
                    "check": f"Último {col}",
                    "estado": "OK",
                    "detalle": f"{last_ym}: {last_val:,.2f}",
                }
            )
    return checks


def main() -> None:
    parser = argparse.ArgumentParser(description="CLI para series de apis.datos.gob.ar (RIPTE, M2 priv. ref).")
    parser.add_argument("--desde", default="2004-01", help="Mes inicial YYYY-MM")
    parser.add_argument("--hasta", default=None, help="Mes final YYYY-MM")
    parser.add_argument("--merge", action="store_true", help="Fusiona con histórico local")
    args = parser.parse_args()

    new_df = build_datos_gob(ym_from=args.desde, ym_to=args.hasta)
    final_df = merge_monthly(load_existing(), new_df) if args.merge else new_df
    xlsx_p, csv_p = save_outputs(final_df)
    print(f"Guardado: {xlsx_p} ({len(final_df)} meses) y {csv_p}")
    for chk in run_sanity_checks(final_df):
        print(f"[{chk['estado']}] {chk['check']}: {chk['detalle']}")


if __name__ == "__main__":
    main()
