"""Extractor automático de PIB trimestral INDEC (`sh_oferta_demanda_MM_YY.xls`).

Mapea a las 5 columnas de `data/Base_de_datos.csv` (con fecha de cierre de trimestre YYYY-03/06/09/12):
- `pib_corriente`    <- `cuadro 8`, fila `B1b` (MM ARS a precios corrientes)
- `pib_total`        <- `cuadro 5`, fila `B1b` (var. % interanual)
- `pib_industria`    <- `cuadro 4`, fila `D` (MM ARS a precios de 2004)
- `pib_agro_min`             <- var. % i.a. de `A + B + C` (Agro + Pesca + Minería) en `cuadro 4`
- `pib_no_transable`         <- identidad exacta DSGE `TANK_3S`: `(pib_total - 0.22 * pib_agro_min) / 0.78`
- `pib_no_transable_ep_real` <- var. % i.a. real de sectores `E..P` en `cuadro 4` (conservado aparte, NO va a Base_de_datos.csv)
"""

from __future__ import annotations

import argparse
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import pandas as pd
import requests
import urllib3
import xlrd

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
CACHE_DIR = BASE_DIR / "cache"
DEFAULT_XLSX_PATH = DATA_DIR / "indec_pib_trimestral.xlsx"
DEFAULT_CSV_PATH = DATA_DIR / "indec_pib_trimestral.csv"

URL_TEMPLATE = "https://www.indec.gob.ar/ftp/cuadros/economia/sh_oferta_demanda_{mm:02d}_{yy:02d}.xls"
HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
}

_QTR_TO_MONTH = {1: "03", 2: "06", 3: "09", 4: "12"}


def _emit(msg: str, progress_cb: Optional[Callable[[str], None]] = None) -> None:
    print(f"[PIB] {msg}", flush=True)
    if progress_cb is not None:
        progress_cb(msg)


def _discover_and_download_latest(
    cache_dir: Path = CACHE_DIR,
    force: bool = False,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> Tuple[Path, str]:
    """Busca y descarga el `sh_oferta_demanda_MM_YY.xls` más reciente publicado por INDEC."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    today = datetime.today()
    # INDEC publica en meses 03, 06, 09, 12 (probar últimos 6 trimestres hacia atrás)
    candidates = []
    yr, mo = today.year, today.month
    for _ in range(18):
        if mo in (3, 6, 9, 12):
            candidates.append((mo, yr % 100))
        mo -= 1
        if mo == 0:
            mo = 12
            yr -= 1

    # Si hay caché reciente (<24h) y no forzamos, reutilizar
    if not force:
        cached = sorted(cache_dir.glob("sh_oferta_demanda_*.xls"), reverse=True)
        for p in cached:
            if p.stat().st_size > 100_000 and (time.time() - p.stat().st_mtime) / 3600.0 < 24.0:
                _emit(f"Usando caché local: {p.name}", progress_cb)
                return p, p.name

    for mm, yy in candidates:
        url = URL_TEMPLATE.format(mm=mm, yy=yy)
        dest = cache_dir / f"sh_oferta_demanda_{mm:02d}_{yy:02d}.xls"
        try:
            _emit(f"Probando {dest.name}...", progress_cb)
            r = requests.get(url, headers=HTTP_HEADERS, verify=False, timeout=20)
            if r.status_code == 200 and len(r.content) > 100_000:
                dest.write_bytes(r.content)
                _emit(f"Descargado OK: {dest.name} ({len(r.content) // 1024} KB)", progress_cb)
                return dest, url
        except Exception as exc:
            _emit(f"Fallo {dest.name}: {exc}", progress_cb)

    cached = sorted(cache_dir.glob("sh_oferta_demanda_*.xls"), reverse=True)
    if cached:
        _emit(f"Usando caché previo: {cached[0].name}", progress_cb)
        return cached[0], cached[0].name
    raise RuntimeError("No se pudo descargar ningún `sh_oferta_demanda_MM_YY.xls` desde INDEC.")


def _parse_quarter_cols(sh: xlrd.sheet.Sheet) -> List[Tuple[int, str, str]]:
    """Devuelve lista `(col_idx, fecha_yq, fecha_ym)` para las columnas trimestrales."""
    out = []
    cur_year: Optional[int] = None
    for c in range(2, sh.ncols):
        yr_raw = str(sh.cell_value(3, c)).strip()
        m_yr = re.match(r"^(\d{4})", yr_raw)
        if m_yr:
            cur_year = int(m_yr.group(1))
        q_raw = str(sh.cell_value(4, c)).strip().lower()
        m_q = re.match(r"^([1-4])\s*[º°o]?\s*trim", q_raw)
        if cur_year and m_q:
            q = int(m_q.group(1))
            out.append((c, f"{cur_year}Q{q}", f"{cur_year}-{_QTR_TO_MONTH[q]}"))
    return out


def _get_val(sh: xlrd.sheet.Sheet, row: int, col: int) -> Optional[float]:
    v = sh.cell_value(row, col)
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return float(str(v).strip().replace(",", "."))
    except Exception:
        return None


def _find_code_row(sh: xlrd.sheet.Sheet, code: str) -> Optional[int]:
    target = code.strip().lower()
    for r in range(6, sh.nrows):
        if str(sh.cell_value(r, 0)).strip().lower() == target:
            return r
    return None


def parse_indec_pib(xls_path: Path) -> pd.DataFrame:
    wb = xlrd.open_workbook(str(xls_path))
    sh4 = wb.sheet_by_name("cuadro 4")
    sh5 = wb.sheet_by_name("cuadro 5")
    sh8 = wb.sheet_by_name("cuadro 8")

    # Cuadro 4: precios constantes 2004 (niveles)
    q4 = _parse_quarter_cols(sh4)
    r_ind = _find_code_row(sh4, "D")
    agro_rows = [r for r in (_find_code_row(sh4, c) for c in ["A", "B", "C"]) if r is not None]
    nt_rows = [r for r in (_find_code_row(sh4, c) for c in ["E", "F", "G", "H", "I", "J", "K", "L", "M", "N", "O", "P"]) if r is not None]

    # Cuadro 5: var % i.a.
    q5 = _parse_quarter_cols(sh5)
    r_pib5 = _find_code_row(sh5, "B1b")

    # Cuadro 8: precios corrientes
    q8 = _parse_quarter_cols(sh8)
    r_pib8 = _find_code_row(sh8, "B1b")

    recs: Dict[str, dict] = {}
    for col, yq, ym in q4:
        agro_sum = sum(_get_val(sh4, r, col) or 0.0 for r in agro_rows)
        nt_sum = sum(_get_val(sh4, r, col) or 0.0 for r in nt_rows)
        ind_val = _get_val(sh4, r_ind, col) if r_ind is not None else None
        recs[ym] = {
            "fecha_ym": ym,
            "trimestre": yq,
            "pib_industria": round(ind_val, 3) if ind_val is not None else None,
            "_agro_lvl": agro_sum,
            "_nt_lvl": nt_sum,
        }

    for col, yq, ym in q5:
        v = _get_val(sh5, r_pib5, col) if r_pib5 is not None else None
        recs.setdefault(ym, {"fecha_ym": ym, "trimestre": yq})
        recs[ym]["pib_total"] = round(v, 6) if v is not None else None

    for col, yq, ym in q8:
        v = _get_val(sh8, r_pib8, col) if r_pib8 is not None else None
        recs.setdefault(ym, {"fecha_ym": ym, "trimestre": yq})
        recs[ym]["pib_corriente"] = round(v, 2) if v is not None else None

    df = pd.DataFrame(list(recs.values())).sort_values("fecha_ym").reset_index(drop=True)
    # Calcular var % i.a. (4 trimestres) para agro_min (A+B+C) y real E..P (conservado como referencia)
    df["pib_agro_min"] = (df["_agro_lvl"].pct_change(4) * 100.0).round(6)
    df["pib_no_transable_ep_real"] = (df["_nt_lvl"].pct_change(4) * 100.0).round(6)
    # Identidad contable exacta requerida por TANK_3S / monthly_bridge.py:
    # 0.22 * pib_agro_min + 0.78 * pib_no_transable = pib_total
    df["pib_no_transable"] = ((df["pib_total"] - 0.22 * df["pib_agro_min"]) / 0.78).round(6)
    df = df.drop(columns=["_agro_lvl", "_nt_lvl"])

    cols = [
        "fecha_ym",
        "trimestre",
        "pib_corriente",
        "pib_total",
        "pib_agro_min",
        "pib_no_transable",
        "pib_no_transable_ep_real",
        "pib_industria",
    ]
    return df[[c for c in cols if c in df.columns]]


def build_pib(force_download: bool = False, progress_cb: Optional[Callable[[str], None]] = None) -> Tuple[pd.DataFrame, str]:
    xls_path, src = _discover_and_download_latest(force=force_download, progress_cb=progress_cb)
    _emit(f"Parseando cuadros 4, 5 y 8 de {xls_path.name}...", progress_cb)
    df = parse_indec_pib(xls_path)
    return df, src


def save_outputs(df: pd.DataFrame) -> Tuple[Path, Path]:
    DEFAULT_XLSX_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(DEFAULT_CSV_PATH, index=False, encoding="utf-8")
    df.to_excel(DEFAULT_XLSX_PATH, index=False, sheet_name="PIB_Trimestral")
    return DEFAULT_XLSX_PATH, DEFAULT_CSV_PATH


def main() -> None:
    parser = argparse.ArgumentParser(description="CLI para PIB Trimestral INDEC.")
    parser.add_argument("--force", action="store_true", help="Fuerza re-descarga")
    args = parser.parse_args()

    df, src = build_pib(force_download=args.force)
    xlsx_p, csv_p = save_outputs(df)
    print(f"Guardado: {xlsx_p} ({len(df)} trimestres desde {src})")
    print(df.tail(6).to_string(index=False))


if __name__ == "__main__":
    main()
