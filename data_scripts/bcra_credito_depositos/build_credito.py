"""Constructor mensual (promedio) de crédito privado ARS/USD y depósitos privados USD.

Uso CLI:
    python -m data_scripts.bcra_credito_depositos.build_credito --desde 2004-01
    python -m data_scripts.bcra_credito_depositos.build_credito --desde 2026-08 --merge
"""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd

from .config import CREDITO_VARIABLES, DATA_DIR, DEFAULT_CSV_PATH, DEFAULT_XLSX_PATH
from .download import fetch_variable_daily


def _ym_to_start_date(ym: str) -> str:
    return f"{ym[:7]}-01"


def _ym_to_end_date(ym: str) -> str:
    p = pd.Period(ym[:7], freq="M")
    return p.end_time.strftime("%Y-%m-%d")


def fetch_monthly_series(
    desde_ym: str = "2004-01",
    hasta_ym: Optional[str] = None,
    force_refresh: bool = False,
) -> Tuple[pd.DataFrame, List[str]]:
    """Descarga y promedia mensualmente las 3 series bancarias de M6."""
    hasta_ym = hasta_ym or datetime.today().strftime("%Y-%m")
    desde_d = _ym_to_start_date(desde_ym)
    hasta_d = _ym_to_end_date(hasta_ym)
    notes: List[str] = []
    series_list: List[pd.Series] = []

    for spec in CREDITO_VARIABLES:
        vid = int(spec["id"])
        col = str(spec["col"])
        mult = float(spec["mult"])
        print(f"[BCRA Cred/Dep] Descargando {col} (ID={vid}, {desde_d}→{hasta_d})...", flush=True)
        rows = fetch_variable_daily(vid, desde_d, hasta_d, force_refresh=force_refresh)
        if not rows:
            notes.append(f"Sin datos para `{col}` (ID={vid}).")
            continue
        df = pd.DataFrame(rows)
        if not {"fecha", "valor"}.issubset(df.columns):
            notes.append(f"Formato inesperado para `{col}` (ID={vid}).")
            continue
        df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce")
        df["valor"] = pd.to_numeric(df["valor"], errors="coerce") * mult
        df = df.dropna(subset=["fecha", "valor"])
        df["fecha_ym"] = df["fecha"].dt.strftime("%Y-%m")
        s = df.groupby("fecha_ym")["valor"].mean().rename(col)
        series_list.append(s)
        print(f"[BCRA Cred/Dep]   {col}: {len(s)} meses ({s.index.min()}→{s.index.max()}, últ={s.iloc[-1]:.2f})", flush=True)

    if not series_list:
        return pd.DataFrame(), notes

    out = pd.concat(series_list, axis=1).sort_index().reset_index().rename(columns={"index": "fecha_ym"})
    # Garantizar orden de columnas
    ordered = ["fecha_ym"] + [str(s["col"]) for s in CREDITO_VARIABLES]
    for c in ordered:
        if c not in out.columns:
            out[c] = pd.NA
    out = out[ordered].sort_values("fecha_ym").reset_index(drop=True)
    return out, notes


def load_existing(csv_path: Path = DEFAULT_CSV_PATH) -> pd.DataFrame:
    if not csv_path.exists():
        return pd.DataFrame()
    df = pd.read_csv(csv_path)
    if "fecha_ym" in df.columns:
        df["fecha_ym"] = df["fecha_ym"].astype(str).str.slice(0, 7)
    return df


def merge_with_existing(existing: pd.DataFrame, new_df: pd.DataFrame) -> pd.DataFrame:
    if existing.empty:
        return new_df.copy()
    if new_df.empty:
        return existing.copy()
    ex = existing.set_index("fecha_ym")
    nw = new_df.set_index("fecha_ym")
    merged = nw.combine_first(ex).sort_index().reset_index()
    return merged


def save_outputs(
    df: pd.DataFrame,
    xlsx_path: Path = DEFAULT_XLSX_PATH,
    csv_path: Path = DEFAULT_CSV_PATH,
) -> Tuple[Path, Path]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    df.to_csv(csv_path, index=False, encoding="utf-8", na_rep="")
    with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="credito_depositos_m")
    return xlsx_path, csv_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Descarga crédito privado ARS/USD y depósitos privados USD (BCRA API v4.0).")
    parser.add_argument("--desde", default="2004-01", help="Mes inicial YYYY-MM")
    parser.add_argument("--hasta", default=None, help="Mes final YYYY-MM (default: hoy)")
    parser.add_argument("--merge", action="store_true", help="Fusiona con el archivo local existente")
    parser.add_argument("--force", action="store_true", help="Ignora caché local")
    args = parser.parse_args()

    new_df, notes = fetch_monthly_series(desde_ym=args.desde, hasta_ym=args.hasta, force_refresh=args.force)
    for n in notes:
        print(f"[BCRA Cred/Dep] NOTA: {n}", flush=True)
    if new_df.empty:
        raise SystemExit(1)

    if args.merge:
        existing = load_existing()
        final_df = merge_with_existing(existing, new_df)
    else:
        final_df = new_df

    xlsx_p, csv_p = save_outputs(final_df)
    print(f"[BCRA Cred/Dep] Guardado: {csv_p} ({len(final_df)} meses) y {xlsx_p}", flush=True)
    print(final_df.tail(5).to_string(index=False), flush=True)


if __name__ == "__main__":
    main()
