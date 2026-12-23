"""Construcción, actualización incremental y cálculo de `brecha_ccl = (tc_ccl / tc_oficial) - 1`."""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
from typing import Callable, List, Optional, Tuple

import pandas as pd

from .config import (
    BCRA_MONETARIAS_CSV,
    DEFAULT_CSV_DIARIO_PATH,
    DEFAULT_CSV_MENSUAL_PATH,
    DEFAULT_XLSX_PATH,
)
from .download import fetch_ambito_ccl, fetch_argentinadatos_ccl


def _load_tc_oficial_monthly() -> pd.DataFrame:
    """Lee `tc_oficial` promedio mensual desde `bcra_monetarias` (si existe)."""
    if BCRA_MONETARIAS_CSV.exists():
        df = pd.read_csv(BCRA_MONETARIAS_CSV)
        if "fecha_ym" in df.columns and "tc_oficial" in df.columns:
            return df[["fecha_ym", "tc_oficial"]].dropna().drop_duplicates(subset=["fecha_ym"], keep="last")
    # Fallback a BCRA API v4.0 no necesario aquí si bcra_monetarias ya está en el repo
    return pd.DataFrame(columns=["fecha_ym", "tc_oficial"])


def compute_monthly_ccl_brecha(df_daily: pd.DataFrame) -> pd.DataFrame:
    """Agrega CCL a frecuencia mensual (promedio + cierre) y cruza con `tc_oficial` para `brecha_ccl`."""
    if df_daily.empty:
        return pd.DataFrame(columns=["fecha_ym", "tc_ccl", "tc_ccl_cierre", "tc_oficial", "brecha_ccl", "dias_con_dato"])
    tmp = df_daily.copy()
    tmp["fecha_ym"] = pd.to_datetime(tmp["fecha"]).dt.strftime("%Y-%m")
    tmp = tmp.sort_values("fecha")
    m = tmp.groupby("fecha_ym", as_index=False)["tc_ccl"].agg(
        tc_ccl="mean",
        tc_ccl_cierre="last",
        dias_con_dato="count",
    )
    m["tc_ccl"] = m["tc_ccl"].round(6)
    m["tc_ccl_cierre"] = m["tc_ccl_cierre"].round(4)

    tc_of = _load_tc_oficial_monthly()
    if not tc_of.empty:
        m = m.merge(tc_of, on="fecha_ym", how="left")
        m["brecha_ccl"] = ((m["tc_ccl"] / m["tc_oficial"]) - 1.0).round(6)
    else:
        m["tc_oficial"] = pd.NA
        m["brecha_ccl"] = pd.NA

    return m[["fecha_ym", "tc_ccl", "tc_ccl_cierre", "tc_oficial", "brecha_ccl", "dias_con_dato"]].reset_index(drop=True)


def load_existing_daily(path: Path = DEFAULT_XLSX_PATH) -> pd.DataFrame:
    path = Path(path)
    if not path.exists():
        return pd.DataFrame(columns=["fecha", "tc_ccl", "fuente"])
    if path.suffix.lower() in (".xlsx", ".xls"):
        xls = pd.ExcelFile(path)
        sh = "CCL_Diario" if "CCL_Diario" in xls.sheet_names else xls.sheet_names[0]
        df = pd.read_excel(path, sheet_name=sh)
    else:
        df = pd.read_csv(path)
    df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce").dt.strftime("%Y-%m-%d")
    df["tc_ccl"] = pd.to_numeric(df["tc_ccl"], errors="coerce")
    if "fuente" not in df.columns:
        df["fuente"] = "local"
    return df[["fecha", "tc_ccl", "fuente"]].dropna(subset=["fecha", "tc_ccl"]).sort_values("fecha").drop_duplicates(subset=["fecha"], keep="last").reset_index(drop=True)


def merge_daily(existing: pd.DataFrame, new_df: pd.DataFrame) -> pd.DataFrame:
    if existing.empty:
        return new_df[["fecha", "tc_ccl", "fuente"]].sort_values("fecha").drop_duplicates(subset=["fecha"], keep="last").reset_index(drop=True)
    if new_df.empty:
        return existing[["fecha", "tc_ccl", "fuente"]].sort_values("fecha").drop_duplicates(subset=["fecha"], keep="last").reset_index(drop=True)
    merged = pd.concat([existing[["fecha", "tc_ccl", "fuente"]], new_df[["fecha", "tc_ccl", "fuente"]]], ignore_index=True)
    return merged.sort_values("fecha").drop_duplicates(subset=["fecha"], keep="last").reset_index(drop=True)


def fetch_ccl(
    desde: str = "2019-01-01",
    hasta: Optional[str] = None,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> Tuple[pd.DataFrame, List[str]]:
    notes: List[str] = []
    if hasta is None:
        hasta = datetime.today().strftime("%Y-%m-%d")
    try:
        df = fetch_ambito_ccl(desde=desde, hasta=hasta, progress_cb=progress_cb)
        if not df.empty:
            return df, notes
        notes.append("Ámbito devolvió vacío; usando fallback ArgentinaDatos.")
    except Exception as exc:
        notes.append(f"Ámbito falló ({exc}); usando fallback ArgentinaDatos.")
    df_fb = fetch_argentinadatos_ccl(desde=desde, hasta=hasta, progress_cb=progress_cb)
    return df_fb, notes


def save_outputs(
    df_daily: pd.DataFrame,
    xlsx_path: Path = DEFAULT_XLSX_PATH,
    csv_diario_path: Path = DEFAULT_CSV_DIARIO_PATH,
    csv_mensual_path: Path = DEFAULT_CSV_MENSUAL_PATH,
) -> Tuple[Path, Path, Path]:
    xlsx_path = Path(xlsx_path)
    xlsx_path.parent.mkdir(parents=True, exist_ok=True)
    df_d = df_daily[["fecha", "tc_ccl", "fuente"]].sort_values("fecha").drop_duplicates(subset=["fecha"], keep="last").reset_index(drop=True)
    df_m = compute_monthly_ccl_brecha(df_d)
    df_d.to_csv(csv_diario_path, index=False, encoding="utf-8")
    df_m.to_csv(csv_mensual_path, index=False, encoding="utf-8")
    with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
        df_d.to_excel(writer, sheet_name="CCL_Diario", index=False)
        df_m.to_excel(writer, sheet_name="CCL_Brecha_Mensual", index=False)
    return xlsx_path, Path(csv_diario_path), Path(csv_mensual_path)


def main() -> None:
    parser = argparse.ArgumentParser(description="CLI para Dólar CCL y Brecha Cambiaria.")
    parser.add_argument("--desde", default="2019-01-01", help="Fecha inicial YYYY-MM-DD")
    parser.add_argument("--hasta", default=None, help="Fecha final YYYY-MM-DD")
    parser.add_argument("--merge", action="store_true", help="Fusiona con histórico local")
    args = parser.parse_args()

    new_df, notes = fetch_ccl(desde=args.desde, hasta=args.hasta)
    final_df = merge_daily(load_existing_daily(), new_df) if args.merge else new_df
    xlsx_p, csv_d, csv_m = save_outputs(final_df)
    print(f"Guardado: {xlsx_p} ({len(final_df)} filas diarias), {csv_m}")
    for n in notes:
        print("NOTA:", n)
    print(compute_monthly_ccl_brecha(final_df).tail(5).to_string(index=False))


if __name__ == "__main__":
    main()
