"""Extractor automático de Términos del Intercambio (`tot`, base 2004=100).

Combina:
1. Histórico mensual de `data/Base_de_datos.csv` (o `data/tot_mensual.csv`).
2. Último informe mensual **ICA** del INDEC (`ica_cuadros_DD_MM_YY.xls`, hoja `c5`,
   fila `Terminos del intercambio`, `var. % i.a.`), aplicando:
       `tot[t] = tot[t - 12] * (1 + var_ia_pct / 100)`
3. Serie trimestral oficial de referencia (`82.2_ITI_2004_T_27`, `apis.datos.gob.ar`).
"""

from __future__ import annotations

import argparse
import re
import time
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional, Tuple

import pandas as pd
import requests
import urllib3
import xlrd

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
CACHE_DIR = BASE_DIR / "cache"
REPO_ROOT = BASE_DIR.parents[1]

BASE_DB_CSV = REPO_ROOT / "data" / "Base_de_datos.csv"
DEFAULT_XLSX_PATH = DATA_DIR / "tot_mensual.xlsx"
DEFAULT_CSV_PATH = DATA_DIR / "tot_mensual.csv"

URL_ICA_TEMPLATE = "https://www.indec.gob.ar/ftp/cuadros/economia/ica_cuadros_{dd:02d}_{mm:02d}_{yy:02d}.xls"
URL_TOT_QUARTERLY = "https://apis.datos.gob.ar/series/api/series/?ids=82.2_ITI_2004_T_27&start_date=2004-01-01&limit=500"

HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
}

_MONTHS_ES = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4,
    "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
    "septiembre": 9, "setiembre": 9, "octubre": 10,
    "noviembre": 11, "diciembre": 12,
}


def _emit(msg: str, progress_cb: Optional[Callable[[str], None]] = None) -> None:
    print(f"[TOT] {msg}", flush=True)
    if progress_cb is not None:
        progress_cb(msg)


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", s.lower()).strip()


def download_latest_ica(
    cache_dir: Path = CACHE_DIR,
    force: bool = False,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> Tuple[Path, str]:
    cache_dir.mkdir(parents=True, exist_ok=True)
    if not force:
        cached = sorted(cache_dir.glob("ica_cuadros_*.xls"), reverse=True)
        for p in cached:
            if p.stat().st_size > 100_000 and (time.time() - p.stat().st_mtime) / 3600.0 < 12.0:
                _emit(f"Usando caché local: {p.name}", progress_cb)
                return p, p.name

    today = datetime.today()
    yr, mo = today.year, today.month
    # INDEC publica ICA entre el 17 y el 22 de cada mes
    for _ in range(3):
        for dd in [19, 20, 18, 21, 17, 22, 16, 23]:
            url = URL_ICA_TEMPLATE.format(dd=dd, mm=mo, yy=yr % 100)
            dest = cache_dir / f"ica_cuadros_{dd:02d}_{mo:02d}_{yr % 100:02d}.xls"
            try:
                _emit(f"Probando {dest.name}...", progress_cb)
                r = requests.get(url, headers=HTTP_HEADERS, verify=False, timeout=10, stream=True)
                cl = int(r.headers.get("Content-Length") or 0)
                if r.status_code == 200 and cl > 100_000:
                    dest.write_bytes(r.content)
                    _emit(f"Descargado OK: {dest.name} ({len(r.content) // 1024} KB)", progress_cb)
                    return dest, url
            except Exception:
                continue
        mo -= 1
        if mo == 0:
            mo = 12
            yr -= 1

    cached = sorted(cache_dir.glob("ica_cuadros_*.xls"), reverse=True)
    if cached:
        _emit(f"Usando caché previo: {cached[0].name}", progress_cb)
        return cached[0], cached[0].name
    raise RuntimeError("No se encontró `ica_cuadros_DD_MM_YY.xls` en INDEC.")


def parse_ica_tot_var_ia(xls_path: Path) -> Tuple[str, float, Optional[float]]:
    """Devuelve `(fecha_ym, var_ia_mensual_pct, var_ia_acum_pct)` desde la hoja `c5`."""
    wb = xlrd.open_workbook(str(xls_path))
    sh = wb.sheet_by_name("c5")
    title = _norm(str(sh.cell_value(0, 0)))

    # Detectar mes de referencia en el título (ej. "octubre de 2026")
    ym = ""
    for name, num in _MONTHS_ES.items():
        m = re.search(rf"{name}\s+de\s+(\d{{4}})", title)
        if m:
            ym = f"{int(m.group(1)):04d}-{num:02d}"
            break
    if not ym:
        raise ValueError(f"No se pudo detectar el mes de referencia en c5: {title!r}")

    for r in range(5, sh.nrows):
        lbl = _norm(str(sh.cell_value(r, 0)))
        if "terminos del intercambio" in lbl:
            var_m = float(sh.cell_value(r, 2))
            var_acc = float(sh.cell_value(r, 5)) if isinstance(sh.cell_value(r, 5), (int, float)) else None
            return ym, round(var_m, 4), (round(var_acc, 4) if var_acc is not None else None)
    raise ValueError("No se encontró la fila 'Terminos del intercambio' en hoja c5.")


def load_base_tot() -> pd.DataFrame:
    if DEFAULT_CSV_PATH.exists():
        df = pd.read_csv(DEFAULT_CSV_PATH)
        if "fecha_ym" in df.columns and "tot" in df.columns:
            return df
    if BASE_DB_CSV.exists():
        b = pd.read_csv(BASE_DB_CSV, sep=None, engine="python")
        if "fecha" in b.columns and "tot" in b.columns:
            out = b[["fecha", "tot"]].dropna().rename(columns={"fecha": "fecha_ym"}).copy()
            out["fecha_ym"] = out["fecha_ym"].astype(str).str.slice(0, 7)
            out["fuente"] = "Base_de_datos.csv"
            out["var_ia_pct"] = pd.NA
            return out.sort_values("fecha_ym").reset_index(drop=True)
    return pd.DataFrame(columns=["fecha_ym", "tot", "var_ia_pct", "fuente"])


def fetch_quarterly_tot_ref(timeout: int = 15) -> pd.DataFrame:
    try:
        r = requests.get(URL_TOT_QUARTERLY, headers=HTTP_HEADERS, verify=False, timeout=timeout)
        r.raise_for_status()
        rows = r.json().get("data", [])
        if not rows:
            return pd.DataFrame()
        df = pd.DataFrame(rows, columns=["fecha", "tot_trimestral_oficial"])
        df["trimestre"] = pd.to_datetime(df["fecha"]).dt.to_period("Q").astype(str)
        return df[["trimestre", "tot_trimestral_oficial"]]
    except Exception:
        return pd.DataFrame()


def build_tot(force_download: bool = False, progress_cb: Optional[Callable[[str], None]] = None) -> Tuple[pd.DataFrame, pd.DataFrame, str]:
    df = load_base_tot()
    ica_path, src = download_latest_ica(force=force_download, progress_cb=progress_cb)
    ym, var_ia_m, var_ia_acc = parse_ica_tot_var_ia(ica_path)
    _emit(f"ICA {ym}: var. % i.a. ToT = {var_ia_m:+.2f}%", progress_cb)

    ym_prev_yr = str(pd.Period(ym, freq="M") - 12)
    idx = df.set_index("fecha_ym") if not df.empty else pd.DataFrame()
    if ym_prev_yr in idx.index:
        tot_prev = float(idx.loc[ym_prev_yr, "tot"])
        tot_new = round(tot_prev * (1.0 + var_ia_m / 100.0), 3)
        _emit(f"Proyección exacta {ym}: {tot_prev:.3f} × (1 + {var_ia_m:.4f}%) = {tot_new:.3f}", progress_cb)
        new_row = pd.DataFrame(
            [{"fecha_ym": ym, "tot": tot_new, "var_ia_pct": var_ia_m, "fuente": ica_path.name}]
        )
        df = pd.concat([df[df["fecha_ym"] != ym], new_row], ignore_index=True).sort_values("fecha_ym").reset_index(drop=True)
    else:
        _emit(f"Advertencia: falta {ym_prev_yr} en histórico para encadenar {ym}.", progress_cb)

    df_q = fetch_quarterly_tot_ref()
    return df, df_q, src


def save_outputs(df_m: pd.DataFrame, df_q: Optional[pd.DataFrame] = None) -> Tuple[Path, Path]:
    DEFAULT_XLSX_PATH.parent.mkdir(parents=True, exist_ok=True)
    df_m.to_csv(DEFAULT_CSV_PATH, index=False, encoding="utf-8")
    with pd.ExcelWriter(DEFAULT_XLSX_PATH, engine="openpyxl") as writer:
        df_m.to_excel(writer, index=False, sheet_name="ToT_Mensual")
        if df_q is not None and not df_q.empty:
            df_q.to_excel(writer, index=False, sheet_name="ToT_Trimestral_Oficial")
    return DEFAULT_XLSX_PATH, DEFAULT_CSV_PATH


def main() -> None:
    parser = argparse.ArgumentParser(description="CLI para Términos del Intercambio (ToT — INDEC ICA).")
    parser.add_argument("--force", action="store_true", help="Fuerza re-descarga")
    args = parser.parse_args()

    df_m, df_q, src = build_tot(force_download=args.force)
    xlsx_p, _ = save_outputs(df_m, df_q)
    print(f"Guardado: {xlsx_p} ({len(df_m)} meses desde {src}, {len(df_q)} trimestres ref.)")
    print(df_m.tail(6).to_string(index=False))


if __name__ == "__main__":
    main()
