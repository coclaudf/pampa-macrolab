"""Descarga de RIPTE oficial (`argentina.gob.ar` + histórico `datos.gob.ar`) y series complementarias."""

from __future__ import annotations

import argparse
import re
import time
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import pandas as pd
import requests
import urllib3
from bs4 import BeautifulSoup

from .config import (
    DATOS_GOB_SERIES,
    DEFAULT_CSV_PATH,
    DEFAULT_XLSX_PATH,
    HTTP_HEADERS,
    RIPTE_OFFICIAL_URL,
    SERIES_API_URL,
)

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

_MONTHS_ES = {
    "enero": 1, "ene": 1,
    "febrero": 2, "feb": 2,
    "marzo": 3, "mar": 3,
    "abril": 4, "abr": 4,
    "mayo": 5, "may": 5,
    "junio": 6, "jun": 6,
    "julio": 7, "jul": 7,
    "agosto": 8, "ago": 8,
    "septiembre": 9, "setiembre": 9, "sep": 9, "set": 9,
    "octubre": 10, "oct": 10,
    "noviembre": 11, "nov": 11,
    "diciembre": 12, "dic": 12,
}


def _emit(msg: str, progress_cb: Optional[Callable[[str], None]] = None) -> None:
    print(f"[RIPTE] {msg}", flush=True)
    if progress_cb is not None:
        progress_cb(msg)


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", s.lower()).strip()


def _parse_ar_money(raw: str) -> Optional[float]:
    if not raw:
        return None
    s = raw.replace("$", "").replace("\xa0", "").replace(" ", "").strip()
    if not s:
        return None
    # Formato argentino: 2.075.243,68
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def scrape_ripte_official(
    timeout: int = 20,
    retries: int = 2,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> pd.DataFrame:
    """Extrae la tabla HTML oficial de RIPTE desde `argentina.gob.ar/trabajo/seguridadsocial/ripte`."""
    html = None
    last_err: Optional[Exception] = None
    for attempt in range(1, retries + 1):
        try:
            _emit(f"Scrapeando RIPTE oficial en argentina.gob.ar (intento {attempt}/{retries})...", progress_cb)
            r = requests.get(RIPTE_OFFICIAL_URL, headers=HTTP_HEADERS, verify=False, timeout=timeout)
            r.raise_for_status()
            r.encoding = r.apparent_encoding or "utf-8"
            html = r.text
            break
        except Exception as exc:
            last_err = exc
            _emit(f"Fallo RIPTE oficial intento {attempt}/{retries}: {exc}", progress_cb)
            if attempt < retries:
                time.sleep(1.0)
    if html is None:
        raise RuntimeError(f"Error consultando RIPTE oficial: {last_err}")

    soup = BeautifulSoup(html, "html.parser")
    table = soup.find("table")
    if table is None:
        raise RuntimeError("No se encontró la tabla HTML de RIPTE en argentina.gob.ar.")

    rows = []
    for tr in table.find_all("tr"):
        cells = [td.get_text(" ", strip=True) for td in tr.find_all(["td", "th"])]
        if len(cells) < 2:
            continue
        mes_lbl = _norm(cells[0])
        m = re.match(r"^([a-z]+)\s*/\s*(\d{4})$", mes_lbl)
        if not m:
            continue
        mo_name, yr_str = m.group(1), m.group(2)
        mo = _MONTHS_ES.get(mo_name)
        if mo is None:
            continue
        val = _parse_ar_money(cells[1])
        if val is None:
            continue
        rows.append(
            {
                "fecha_ym": f"{int(yr_str):04d}-{mo:02d}",
                "salarios_nominal_ripte": round(val, 2),
                "fuente_ripte": "argentina.gob.ar",
            }
        )

    df = pd.DataFrame(rows, columns=["fecha_ym", "salarios_nominal_ripte", "fuente_ripte"])
    if not df.empty:
        df = df.sort_values("fecha_ym").drop_duplicates(subset=["fecha_ym"], keep="last").reset_index(drop=True)
    _emit(f"RIPTE oficial OK: {len(df)} meses ({df['fecha_ym'].min()} → {df['fecha_ym'].max()})" if not df.empty else "RIPTE oficial vacío.", progress_cb)
    return df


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
    params = {"ids": series_id, "start_date": start_date, "end_date": end_date, "limit": 5000}
    last_err: Optional[Exception] = None
    data = None
    for attempt in range(1, retries + 1):
        try:
            _emit(f"Consultando datos.gob.ar {col_name} ({series_id}, intento {attempt}/{retries})...", progress_cb)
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
    """Construye la serie combinando histórico `datos.gob.ar` + override oficial de RIPTE (`argentina.gob.ar`)."""
    start_d = f"{ym_from}-01"
    end_d = None if ym_to is None else pd.Period(ym_to, freq="M").to_timestamp(how="end").strftime("%Y-%m-%d")

    frames = []
    for spec in DATOS_GOB_SERIES:
        df_s = fetch_series(spec["id"], spec["col"], start_date=start_d, end_date=end_d, progress_cb=progress_cb)
        if spec["col"] == "salarios_nominal_ripte":
            df_s["fuente_ripte"] = "datos.gob.ar"
        if not df_s.empty:
            frames.append(df_s.set_index("fecha_ym"))

    base = pd.concat(frames, axis=1).sort_index() if frames else pd.DataFrame()

    # Sobreescribir meses recientes con la tabla oficial de argentina.gob.ar/trabajo/seguridadsocial/ripte
    try:
        df_of = scrape_ripte_official(progress_cb=progress_cb)
        if not df_of.empty:
            if ym_from:
                df_of = df_of[df_of["fecha_ym"] >= ym_from]
            if ym_to:
                df_of = df_of[df_of["fecha_ym"] <= ym_to]
            of_idx = df_of.set_index("fecha_ym")
            # Eliminar meses stale de datos.gob.ar que estén cubiertos por argentina.gob.ar
            base = of_idx.combine_first(base) if not base.empty else of_idx
            for ym in of_idx.index:
                base.loc[ym, "salarios_nominal_ripte"] = of_idx.loc[ym, "salarios_nominal_ripte"]
                base.loc[ym, "fuente_ripte"] = "argentina.gob.ar"
    except Exception as exc:
        _emit(f"Advertencia: no se pudo consultar RIPTE oficial ({exc}).", progress_cb)

    if base.empty:
        return pd.DataFrame(columns=["fecha_ym"])
    out = base.sort_index().reset_index().rename(columns={"index": "fecha_ym"})
    ordered = ["fecha_ym", "salarios_nominal_ripte", "fuente_ripte", "m2_privado_ref"]
    cols = [c for c in ordered if c in out.columns] + [c for c in out.columns if c not in ordered]
    return out[cols]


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
        prev_vals = s.iloc[:-1].tail(3)[col].tolist()
        if any(abs(float(last_val) - float(pv)) < 1e-4 for pv in prev_vals):
            checks.append(
                {
                    "check": f"Alerta valor repetido ({col})",
                    "estado": "WARN",
                    "detalle": f"Último {last_ym} = {last_val:,.2f} repite un valor reciente.",
                }
            )
        else:
            extra = ""
            if col == "salarios_nominal_ripte" and "fuente_ripte" in df.columns:
                src = df.loc[df["fecha_ym"] == last_ym, "fuente_ripte"].iloc[0]
                extra = f" (fuente: {src})"
            checks.append(
                {
                    "check": f"Último {col}",
                    "estado": "OK",
                    "detalle": f"{last_ym}: {last_val:,.2f}{extra}",
                }
            )
    return checks


def main() -> None:
    parser = argparse.ArgumentParser(description="CLI para RIPTE oficial (argentina.gob.ar + datos.gob.ar).")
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
