"""Extractor automático de EMAE e IPI Manufacturero (desestacionalizados) desde INDEC FTP.

No requiere clave API. Actualiza directamente:
- `emae_desestac`     <- `sh_emae_mensual_base2004.xls` (hoja `Tabla`, col 4: Serie Desestacionalizada)
- `ipi_manufacturero` <- `sh_ipi_manufacturero_{YYYY}.xls` (hoja `Cuadro 1`, col 7: Serie Desestacionalizada)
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
DEFAULT_XLSX_PATH = DATA_DIR / "indec_emae_ipi_mensual.xlsx"
DEFAULT_CSV_PATH = DATA_DIR / "indec_emae_ipi_mensual.csv"

URL_EMAE = "https://www.indec.gob.ar/ftp/cuadros/economia/sh_emae_mensual_base2004.xls"
URL_IPI_TEMPLATE = "https://www.indec.gob.ar/ftp/cuadros/economia/sh_ipi_manufacturero_{yyyy}.xls"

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
    print(f"[EMAE/IPI] {msg}", flush=True)
    if progress_cb is not None:
        progress_cb(msg)


def _norm(val: object) -> str:
    s = unicodedata.normalize("NFKD", str(val or "")).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", s.lower()).strip()


def _download_cached(
    url: str,
    dest: Path,
    force: bool = False,
    max_age_hours: float = 12.0,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and not force and dest.stat().st_size > 20_000:
        if (time.time() - dest.stat().st_mtime) / 3600.0 < max_age_hours:
            _emit(f"Usando caché local: {dest.name}", progress_cb)
            return dest

    _emit(f"Descargando {dest.name}...", progress_cb)
    r = requests.get(url, headers=HTTP_HEADERS, verify=False, timeout=25)
    if r.status_code == 200 and len(r.content) > 20_000:
        tmp = dest.with_suffix(".xls.tmp")
        tmp.write_bytes(r.content)
        tmp.replace(dest)
        _emit(f"Descargado OK: {dest.name} ({len(r.content) // 1024} KB)", progress_cb)
        return dest
    if dest.exists():
        _emit(f"Usando caché previo: {dest.name}", progress_cb)
        return dest
    raise RuntimeError(f"No se pudo descargar {url} (HTTP {r.status_code}, {len(r.content)}B)")


def parse_emae(xls_path: Path) -> pd.DataFrame:
    wb = xlrd.open_workbook(str(xls_path))
    sh = wb.sheet_by_name("Tabla") if "Tabla" in wb.sheet_names() else wb.sheet_by_index(0)
    rows = []
    cur_year: Optional[int] = None
    for r in range(4, sh.nrows):
        yr_raw = sh.cell_value(r, 0)
        if isinstance(yr_raw, (int, float)) and 1990 <= yr_raw <= 2040:
            cur_year = int(yr_raw)
        elif isinstance(yr_raw, str):
            m = re.match(r"^(\d{4})", yr_raw.strip())
            if m:
                cur_year = int(m.group(1))
        mo_lbl = _norm(sh.cell_value(r, 1))
        mo = _MONTHS_ES.get(mo_lbl)
        if cur_year and mo:
            v_desest = sh.cell_value(r, 4)
            v_orig = sh.cell_value(r, 2)
            if isinstance(v_desest, (int, float)):
                rows.append(
                    {
                        "fecha_ym": f"{cur_year:04d}-{mo:02d}",
                        "emae_desestac": round(float(v_desest), 4),
                        "emae_original": round(float(v_orig), 4) if isinstance(v_orig, (int, float)) else None,
                    }
                )
    return pd.DataFrame(rows).drop_duplicates(subset=["fecha_ym"], keep="last").sort_values("fecha_ym").reset_index(drop=True)


def parse_ipi(xls_path: Path) -> pd.DataFrame:
    wb = xlrd.open_workbook(str(xls_path))
    sh = wb.sheet_by_name("Cuadro 1") if "Cuadro 1" in wb.sheet_names() else wb.sheet_by_index(1)
    rows = []
    cur_year: Optional[int] = None
    for r in range(6, sh.nrows):
        yr_raw = sh.cell_value(r, 1)
        if isinstance(yr_raw, (int, float)) and 2000 <= yr_raw <= 2040:
            cur_year = int(yr_raw)
        elif isinstance(yr_raw, str):
            m = re.match(r"^(\d{4})", yr_raw.strip())
            if m:
                cur_year = int(m.group(1))
        mo_lbl = _norm(sh.cell_value(r, 2))
        mo = _MONTHS_ES.get(mo_lbl)
        if cur_year and mo:
            v_orig = sh.cell_value(r, 3)
            v_desest = sh.cell_value(r, 7)
            if isinstance(v_desest, (int, float)):
                rows.append(
                    {
                        "fecha_ym": f"{cur_year:04d}-{mo:02d}",
                        "ipi_manufacturero": round(float(v_desest), 4),
                        "ipi_original": round(float(v_orig), 4) if isinstance(v_orig, (int, float)) else None,
                    }
                )
    return pd.DataFrame(rows).drop_duplicates(subset=["fecha_ym"], keep="last").sort_values("fecha_ym").reset_index(drop=True)


def build_emae_ipi(
    force_download: bool = False,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> pd.DataFrame:
    p_emae = _download_cached(URL_EMAE, CACHE_DIR / "sh_emae_mensual_base2004.xls", force=force_download, progress_cb=progress_cb)
    df_emae = parse_emae(p_emae)

    # Probar año actual y año anterior para IPI manufacturero
    yr_now = datetime.today().year
    p_ipi = None
    for yr in (yr_now, yr_now - 1):
        try:
            url_i = URL_IPI_TEMPLATE.format(yyyy=yr)
            p_ipi = _download_cached(url_i, CACHE_DIR / f"sh_ipi_manufacturero_{yr}.xls", force=force_download, progress_cb=progress_cb)
            break
        except Exception:
            continue

    if p_ipi is not None:
        df_ipi = parse_ipi(p_ipi)
        merged = df_emae.merge(df_ipi, on="fecha_ym", how="outer").sort_values("fecha_ym").reset_index(drop=True)
    else:
        merged = df_emae

    cols = ["fecha_ym", "emae_desestac", "ipi_manufacturero", "emae_original", "ipi_original"]
    return merged[[c for c in cols if c in merged.columns]]


def save_outputs(df: pd.DataFrame) -> Tuple[Path, Path]:
    DEFAULT_XLSX_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(DEFAULT_CSV_PATH, index=False, encoding="utf-8")
    df.to_excel(DEFAULT_XLSX_PATH, index=False, sheet_name="EMAE_IPI_Mensual")
    return DEFAULT_XLSX_PATH, DEFAULT_CSV_PATH


def main() -> None:
    parser = argparse.ArgumentParser(description="CLI para EMAE e IPI Manufacturero (INDEC FTP).")
    parser.add_argument("--force", action="store_true", help="Fuerza re-descarga")
    args = parser.parse_args()

    df = build_emae_ipi(force_download=args.force)
    xlsx_p, _ = save_outputs(df)
    print(f"Guardado: {xlsx_p} ({len(df)} meses, último: {df['fecha_ym'].max()})")
    print(df.tail(6).to_string(index=False))


if __name__ == "__main__":
    main()
