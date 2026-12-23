"""Extracción exacta de `m2_privado` desde `panhis.xls` del BCRA.

Fórmula oficial verificada contra `data/Base_de_datos.csv`:
    `m2_privado = M2[col K] + M1[col K] + M1[col I]`
    - `M1[col I]` (idx 8): Billetes y monedas fuera del sistema financiero
    - `M1[col K]` (idx 10): Depósitos en cuenta corriente del sector privado
    - `M2[col K]` (idx 10): Caja de ahorro del sector privado
"""

from __future__ import annotations

import time
import unicodedata
import re
from pathlib import Path
from typing import Callable, Optional

import pandas as pd
import requests
import urllib3
import xlrd

from .config import CACHE_DIR, HTTP_HEADERS

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

URL_PANHIS = "https://www.bcra.gob.ar/archivos/Pdfs/PublicacionesEstadisticas/panhis.xls"

_MONTH_MAP = {
    "ene": 1, "jan": 1,
    "feb": 2,
    "mar": 3,
    "abr": 4, "apr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "ago": 8, "aug": 8,
    "set": 9, "sep": 9,
    "oct": 10,
    "nov": 11,
    "dic": 12, "dec": 12,
}


def _emit(msg: str, progress_cb: Optional[Callable[[str], None]] = None) -> None:
    print(f"[PANHIS] {msg}", flush=True)
    if progress_cb is not None:
        progress_cb(msg)


def _norm(val: object) -> str:
    s = unicodedata.normalize("NFKD", str(val or "")).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", s.lower()).strip()


def _to_float(val: object) -> Optional[float]:
    if val is None or val == "":
        return None
    if isinstance(val, (int, float)):
        return float(val)
    try:
        return float(str(val).strip())
    except ValueError:
        return None


def download_panhis(
    cache_dir: Path = CACHE_DIR,
    force: bool = False,
    max_age_hours: float = 12.0,
    timeout: int = 25,
    retries: int = 2,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> Path:
    cache_dir.mkdir(parents=True, exist_ok=True)
    dest = cache_dir / "panhis.xls"
    if dest.exists() and not force and dest.stat().st_size > 10_000:
        age_hours = (time.time() - dest.stat().st_mtime) / 3600.0
        if age_hours < max_age_hours:
            _emit(f"Usando caché local: {dest.name}", progress_cb)
            return dest

    last_err: Optional[Exception] = None
    for attempt in range(1, retries + 1):
        try:
            _emit(f"Descargando panhis.xls (intento {attempt}/{retries})...", progress_cb)
            r = requests.get(URL_PANHIS, headers=HTTP_HEADERS, verify=False, timeout=timeout)
            r.raise_for_status()
            tmp = dest.with_suffix(".xls.tmp")
            tmp.write_bytes(r.content)
            tmp.replace(dest)
            _emit(f"Descargado OK: panhis.xls ({len(r.content) // 1024} KB)", progress_cb)
            return dest
        except Exception as exc:
            last_err = exc
            _emit(f"Fallo panhis.xls intento {attempt}/{retries}: {exc}", progress_cb)
            if attempt < retries:
                time.sleep(1.0)

    if dest.exists():
        _emit("Usando caché previo de panhis.xls.", progress_cb)
        return dest
    raise RuntimeError(f"No se pudo descargar panhis.xls: {last_err}")


def _extract_cols_by_ym(sh: xlrd.sheet.Sheet, cols: dict) -> dict:
    """Devuelve `{ym: {nombre: float}}` leyendo filas desde R22."""
    out = {}
    for r in range(22, sh.nrows):
        yr_raw = sh.cell_value(r, 0)
        mo_raw = _norm(sh.cell_value(r, 1))
        if not yr_raw or not mo_raw:
            continue
        try:
            year = int(float(yr_raw))
        except Exception:
            continue
        if year < 1990 or year > 2040:
            continue
        mo = None
        for k, v in _MONTH_MAP.items():
            if mo_raw.startswith(k):
                mo = v
                break
        if mo is None:
            continue
        ym = f"{year:04d}-{mo:02d}"
        vals = {}
        ok = True
        for name, c_idx in cols.items():
            v = _to_float(sh.cell_value(r, c_idx))
            if v is None:
                ok = False
                break
            vals[name] = v
        if ok:
            out[ym] = vals
    return out


def parse_m2_privado_panhis(
    xls_path: Path,
    ym_from: str = "2004-01",
    ym_to: Optional[str] = None,
) -> pd.DataFrame:
    """Calcula `m2_privado = M2[K] + M1[K] + M1[I]` desde `panhis.xls`."""
    wb = xlrd.open_workbook(str(xls_path))
    m1_vals = _extract_cols_by_ym(wb.sheet_by_name("M1"), {"m1_i": 8, "m1_k": 10})
    m2_vals = _extract_cols_by_ym(wb.sheet_by_name("M2"), {"m2_k": 10})

    common_yms = sorted(set(m1_vals.keys()) & set(m2_vals.keys()))
    rows = []
    for ym in common_yms:
        if ym < ym_from:
            continue
        if ym_to and ym > ym_to:
            continue
        m1_i = m1_vals[ym]["m1_i"]
        m1_k = m1_vals[ym]["m1_k"]
        m2_k = m2_vals[ym]["m2_k"]
        rows.append(
            {
                "fecha_ym": ym,
                "m2_privado": round(m2_k + m1_k + m1_i, 2),
                "panhis_m1_i": round(m1_i, 2),
                "panhis_m1_k": round(m1_k, 2),
                "panhis_m2_k": round(m2_k, 2),
            }
        )
    return pd.DataFrame(rows)


def fetch_m2_privado(
    ym_from: str = "2004-01",
    ym_to: Optional[str] = None,
    force_download: bool = False,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> pd.DataFrame:
    xls_path = download_panhis(force=force_download, progress_cb=progress_cb)
    return parse_m2_privado_panhis(xls_path, ym_from=ym_from, ym_to=ym_to)
