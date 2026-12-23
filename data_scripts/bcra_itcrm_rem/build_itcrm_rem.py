"""Descarga, parseo y exportación de ITCRM (`tcr`) y REM (`rem_ipc_exp` mensual) del BCRA."""

from __future__ import annotations

import argparse
import re
import time
from pathlib import Path
from typing import Callable, Optional, Tuple
from urllib.parse import urljoin

import openpyxl
import pandas as pd
import requests
import urllib3
from bs4 import BeautifulSoup

from .config import (
    CACHE_DIR,
    DEFAULT_ITCRM_CSV,
    DEFAULT_ITCRM_XLSX,
    DEFAULT_REM_CSV,
    DEFAULT_REM_XLSX,
    DEFAULT_TCR_REBASE_FACTOR,
    HTTP_HEADERS,
    URL_ITCRM,
    URL_REM_HISTORICO,
    URL_REM_PAGE,
)

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


def _emit(msg: str, progress_cb: Optional[Callable[[str], None]] = None) -> None:
    print(f"[ITCRM/REM] {msg}", flush=True)
    if progress_cb is not None:
        progress_cb(msg)


def _download_cached(
    url: str,
    dest: Path,
    force: bool = False,
    max_age_hours: float = 12.0,
    timeout: int = 30,
    retries: int = 2,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and not force and dest.stat().st_size > 10_000:
        if (time.time() - dest.stat().st_mtime) / 3600.0 < max_age_hours:
            _emit(f"Usando caché local: {dest.name}", progress_cb)
            return dest

    last_err: Optional[Exception] = None
    for attempt in range(1, retries + 1):
        try:
            _emit(f"Descargando {dest.name} (intento {attempt}/{retries})...", progress_cb)
            r = requests.get(url, headers=HTTP_HEADERS, verify=False, timeout=timeout)
            r.raise_for_status()
            tmp = dest.with_suffix(dest.suffix + ".tmp")
            tmp.write_bytes(r.content)
            tmp.replace(dest)
            _emit(f"Descargado OK: {dest.name} ({len(r.content) // 1024} KB)", progress_cb)
            return dest
        except Exception as exc:
            last_err = exc
            _emit(f"Fallo intento {attempt}/{retries} en {dest.name}: {exc}", progress_cb)
            if attempt < retries:
                time.sleep(1.0)
    if dest.exists():
        _emit(f"Usando caché previo: {dest.name}", progress_cb)
        return dest
    raise RuntimeError(f"No se pudo descargar {url}: {last_err}")


def discover_latest_rem_tablas_url(timeout: int = 15) -> Optional[str]:
    """Encuentra el enlace `relevamiento-expectativas-mercado-tablas-YYYY-MM.xlsx` más reciente."""
    try:
        r = requests.get(URL_REM_PAGE, headers=HTTP_HEADERS, verify=False, timeout=timeout)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if "relevamiento-expectativas-mercado-tablas-" in href.lower() and href.lower().endswith(".xlsx"):
                return urljoin(r.url, href)
    except Exception:
        return None
    return None


def build_itcrm(
    force_download: bool = False,
    rebase_factor: float = DEFAULT_TCR_REBASE_FACTOR,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> pd.DataFrame:
    """Extrae `ITCRM y bilaterales prom. mens.` de `itcrm-serie.xlsx` y agrega `tcr_base_datos`."""
    xlsx_path = _download_cached(URL_ITCRM, CACHE_DIR / "itcrm-serie.xlsx", force=force_download, progress_cb=progress_cb)
    _emit("Parseando ITCRM y bilaterales prom. mens. (itcrm-serie.xlsx)...", progress_cb)
    wb = openpyxl.load_workbook(xlsx_path, data_only=True, read_only=True)
    ws = wb["ITCRM y bilaterales prom. mens."]
    rows = list(ws.iter_rows(values_only=True))

    data = []
    for r in rows[2:]:
        if r[0] is not None and r[1] is not None and hasattr(r[0], "strftime"):
            itcrm_val = float(r[1])
            data.append(
                {
                    "fecha_ym": r[0].strftime("%Y-%m"),
                    "itcrm_base_2015": round(itcrm_val, 6),
                    "tcr_base_datos": round(itcrm_val * rebase_factor, 6),
                }
            )
    existing_yms = {d["fecha_ym"] for d in data}

    # Si la hoja diaria tiene un mes más reciente (ej. mes parcial en curso), agregar su promedio MTD
    if "ITCRM y bilaterales" in wb.sheetnames:
        ws_d = wb["ITCRM y bilaterales"]
        d_rows = list(ws_d.iter_rows(values_only=True))
        daily_tail = []
        for r in d_rows[-90:]:
            if r[0] is not None and r[1] is not None and hasattr(r[0], "strftime"):
                try:
                    daily_tail.append({"fecha_ym": r[0].strftime("%Y-%m"), "val": float(r[1])})
                except (TypeError, ValueError):
                    pass
        if daily_tail:
            df_t = pd.DataFrame(daily_tail)
            for ym, grp in df_t.groupby("fecha_ym"):
                if ym not in existing_yms:
                    avg_v = float(grp["val"].mean())
                    data.append(
                        {
                            "fecha_ym": ym,
                            "itcrm_base_2015": round(avg_v, 6),
                            "tcr_base_datos": round(avg_v * rebase_factor, 6),
                        }
                    )
    wb.close()

    df = pd.DataFrame(data).drop_duplicates(subset=["fecha_ym"], keep="last").sort_values("fecha_ym").reset_index(drop=True)
    return df


def build_rem_latest_table(
    force_download: bool = False,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> Tuple[pd.DataFrame, str]:
    """Extrae las expectativas mensuales de IPC (`var. % mensual`) del último informe REM publicado."""
    url = discover_latest_rem_tablas_url()
    if not url:
        cached = CACHE_DIR / "rem_tablas_latest.xlsx"
        if cached.exists():
            _emit("No se pudo descubrir enlace nuevo REM; usando caché local.", progress_cb)
            rem_path = cached
            url = "cache_local"
        else:
            raise RuntimeError("No se encontró el enlace al último Excel de tablas REM en bcra.gob.ar.")
    else:
        rem_path = _download_cached(url, CACHE_DIR / "rem_tablas_latest.xlsx", force=force_download, progress_cb=progress_cb)

    wb = openpyxl.load_workbook(rem_path, data_only=True, read_only=True)
    ws = wb["Cuadros de resultados"]
    rows = list(ws.iter_rows(values_only=True))
    wb.close()

    out = []
    for r in rows[5:20]:
        if len(r) < 5 or r[1] is None:
            continue
        dt = r[1]
        ref = str(r[2] or "").lower()
        if hasattr(dt, "strftime") and "mensual" in ref:
            out.append(
                {
                    "fecha_ym": dt.strftime("%Y-%m"),
                    "referencia": str(r[2]),
                    "rem_ipc_mediana_m": round(float(r[3]), 4) if isinstance(r[3], (int, float)) else None,
                    "rem_ipc_promedio_m": round(float(r[4]), 4) if isinstance(r[4], (int, float)) else None,
                    "desvio": round(float(r[5]), 4) if len(r) > 5 and isinstance(r[5], (int, float)) else None,
                    "fuente_rem": url.rsplit("/", 1)[-1],
                }
            )
    return pd.DataFrame(out), url


def save_itcrm(df: pd.DataFrame) -> Tuple[Path, Path]:
    DEFAULT_ITCRM_XLSX.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(DEFAULT_ITCRM_CSV, index=False, encoding="utf-8")
    df.to_excel(DEFAULT_ITCRM_XLSX, index=False, sheet_name="ITCRM_Mensual")
    return DEFAULT_ITCRM_XLSX, DEFAULT_ITCRM_CSV


def save_rem(df: pd.DataFrame) -> Tuple[Path, Path]:
    DEFAULT_REM_XLSX.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(DEFAULT_REM_CSV, index=False, encoding="utf-8")
    df.to_excel(DEFAULT_REM_XLSX, index=False, sheet_name="REM_IPC_Mensual")
    return DEFAULT_REM_XLSX, DEFAULT_REM_CSV


def main() -> None:
    parser = argparse.ArgumentParser(description="CLI para ITCRM y REM IPC mensual del BCRA.")
    parser.add_argument("--force", action="store_true", help="Fuerza re-descarga")
    args = parser.parse_args()

    df_itcrm = build_itcrm(force_download=args.force)
    p1, c1 = save_itcrm(df_itcrm)
    print(f"ITCRM guardado: {p1} ({len(df_itcrm)} meses, último: {df_itcrm.iloc[-1]['fecha_ym']})")

    df_rem, url = build_rem_latest_table(force_download=args.force)
    p2, c2 = save_rem(df_rem)
    print(f"REM guardado: {p2} ({len(df_rem)} horizontes mensuales desde {url.rsplit('/', 1)[-1]})")
    print(df_rem.to_string(index=False))


if __name__ == "__main__":
    main()
