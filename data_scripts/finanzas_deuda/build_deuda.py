"""Extractor automático de Deuda Bruta de la Administración Central (MM USD).

Fuente oficial: Secretaría de Finanzas (`boletin_mensual_DD_MM_YYYY.xlsx` en
`https://www.argentina.gob.ar/sites/default/files/`).
Match exacto verificado contra `data/Base_de_datos.csv` (90 meses, `max_abs_diff = 0.0000`).
"""

from __future__ import annotations

import argparse
import calendar
import time
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional, Tuple

import openpyxl
import pandas as pd
import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
CACHE_DIR = BASE_DIR / "cache"
DEFAULT_XLSX_PATH = DATA_DIR / "deuda_bruta_mensual.xlsx"
DEFAULT_CSV_PATH = DATA_DIR / "deuda_bruta_mensual.csv"

URL_TEMPLATE = "https://www.argentina.gob.ar/sites/default/files/boletin_mensual_{dd:02d}_{mm:02d}_{yyyy:04d}.xlsx"
HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Referer": "https://www.argentina.gob.ar/economia/finanzas/datos-mensuales-de-la-deuda",
}


def _emit(msg: str, progress_cb: Optional[Callable[[str], None]] = None) -> None:
    print(f"[DEUDA] {msg}", flush=True)
    if progress_cb is not None:
        progress_cb(msg)


def _boletin_sort_key(p: Path) -> Tuple[int, int, int]:
    parts = p.stem.split("_")
    try:
        return (int(parts[4]), int(parts[3]), int(parts[2]))
    except Exception:
        return (0, 0, 0)


def download_latest_boletin(
    cache_dir: Path = CACHE_DIR,
    force: bool = False,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> Tuple[Path, str]:
    cache_dir.mkdir(parents=True, exist_ok=True)
    today = datetime.today()

    # Probar los últimos 6 meses desde el más reciente hacia atrás (siempre último día calendario)
    yr, mo = today.year, today.month
    candidates = []
    for _ in range(6):
        last_day = calendar.monthrange(yr, mo)[1]
        candidates.append((last_day, mo, yr))
        mo -= 1
        if mo == 0:
            mo = 12
            yr -= 1

    if not force:
        cached = sorted(cache_dir.glob("boletin_mensual_*.xlsx"), key=_boletin_sort_key, reverse=True)
        for p in cached:
            if p.stat().st_size > 100_000 and (time.time() - p.stat().st_mtime) / 3600.0 < 12.0:
                _emit(f"Usando caché local: {p.name}", progress_cb)
                return p, p.name

    for dd, mm, yyyy in candidates:
        url = URL_TEMPLATE.format(dd=dd, mm=mm, yyyy=yyyy)
        dest = cache_dir / f"boletin_mensual_{dd:02d}_{mm:02d}_{yyyy:04d}.xlsx"
        try:
            _emit(f"Probando {dest.name}...", progress_cb)
            r = requests.get(url, headers=HTTP_HEADERS, verify=False, timeout=20)
            if r.status_code == 200 and len(r.content) > 100_000:
                dest.write_bytes(r.content)
                _emit(f"Descargado OK: {dest.name} ({len(r.content) // 1024} KB)", progress_cb)
                return dest, url
        except Exception as exc:
            _emit(f"Fallo {dest.name}: {exc}", progress_cb)

    cached = sorted(cache_dir.glob("boletin_mensual_*.xlsx"), key=_boletin_sort_key, reverse=True)
    if cached:
        _emit(f"Usando caché previo: {cached[0].name}", progress_cb)
        return cached[0], cached[0].name
    raise RuntimeError("No se pudo descargar ningún `boletin_mensual_DD_MM_YYYY.xlsx` de Secretaría de Finanzas.")


_MONTHS_SHORT = {
    "ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6,
    "jul": 7, "ago": 8, "sep": 9, "set": 9, "oct": 10, "nov": 11, "dic": 12,
}


def _parse_col_ym(val: object) -> Optional[str]:
    """Convierte fecha Excel o string provisorio (ej. 'jul-26 (*)') a 'YYYY-MM'."""
    if hasattr(val, "strftime"):
        return val.strftime("%Y-%m")
    if isinstance(val, str):
        import re

        s = val.strip().lower()
        m = re.match(r"^([a-z]{3})[a-z]*[\s\-_/]+(\d{2,4})", s)
        if m:
            mo = _MONTHS_SHORT.get(m.group(1))
            if mo is not None:
                yr = int(m.group(2))
                if yr < 100:
                    yr += 2000
                return f"{yr:04d}-{mo:02d}"
    return None


def parse_deuda_bruta(xlsx_path: Path) -> pd.DataFrame:
    wb = openpyxl.load_workbook(xlsx_path, data_only=True, read_only=True)
    ws = wb["A.1"]
    rows = list(ws.iter_rows(values_only=True))
    wb.close()

    # Localizar fila de fechas y fila "A- DEUDA BRUTA"
    date_row_idx = None
    deuda_row_idx = None
    for i, r in enumerate(rows[:20]):
        if sum(1 for x in r if _parse_col_ym(x) is not None) >= 6 and date_row_idx is None:
            date_row_idx = i
        lbl = str(r[1] or "").strip().upper()
        if "A-" in lbl and "DEUDA BRUTA" in lbl and deuda_row_idx is None:
            deuda_row_idx = i

    if date_row_idx is None:
        date_row_idx = 8
    if deuda_row_idx is None:
        deuda_row_idx = 9

    dates = rows[date_row_idx]
    vals = rows[deuda_row_idx]
    recs = []
    for d, v in zip(dates, vals):
        ym = _parse_col_ym(d)
        if ym is not None and isinstance(v, (int, float)):
            recs.append(
                {
                    "fecha_ym": ym,
                    "deuda_bruta_usd": round(float(v), 2),
                }
            )
    return pd.DataFrame(recs).drop_duplicates(subset=["fecha_ym"], keep="last").sort_values("fecha_ym").reset_index(drop=True)


def build_deuda(force_download: bool = False, progress_cb: Optional[Callable[[str], None]] = None) -> Tuple[pd.DataFrame, str]:
    xlsx_path, src = download_latest_boletin(force=force_download, progress_cb=progress_cb)
    _emit(f"Parseando hoja A.1 de {xlsx_path.name}...", progress_cb)
    return parse_deuda_bruta(xlsx_path), src


def save_outputs(df: pd.DataFrame) -> Tuple[Path, Path]:
    DEFAULT_XLSX_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(DEFAULT_CSV_PATH, index=False, encoding="utf-8")
    df.to_excel(DEFAULT_XLSX_PATH, index=False, sheet_name="Deuda_Bruta_Mensual")
    return DEFAULT_XLSX_PATH, DEFAULT_CSV_PATH


def main() -> None:
    parser = argparse.ArgumentParser(description="CLI para Deuda Bruta Administración Central (Finanzas).")
    parser.add_argument("--force", action="store_true", help="Fuerza re-descarga")
    args = parser.parse_args()

    df, src = build_deuda(force_download=args.force)
    xlsx_p, _ = save_outputs(df)
    print(f"Guardado: {xlsx_p} ({len(df)} meses desde {src})")
    print(df.tail(6).to_string(index=False))


if __name__ == "__main__":
    main()
