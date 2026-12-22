"""Normalización, guardado incremental y CLI para datasets de `api.indec.gob.ar`."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Dict, Optional, Tuple

import pandas as pd

from .config import DATASETS
from .download import fetch_dataset_rows


def add_fecha_ym(df: pd.DataFrame) -> pd.DataFrame:
    """Agrega columna estándar `fecha_ym` (`YYYY-MM`) a partir de `anio`/`mes` o `periodo`."""
    if df.empty:
        return df
    out = df.copy()
    if "anio" in out.columns and "mes" in out.columns:
        anio = pd.to_numeric(out["anio"], errors="coerce")
        mes = pd.to_numeric(out["mes"], errors="coerce")
        mask = anio.notna() & mes.notna()
        out.loc[mask, "fecha_ym"] = (
            anio[mask].astype(int).astype(str).str.zfill(4)
            + "-"
            + mes[mask].astype(int).astype(str).str.zfill(2)
        )
    elif "periodo" in out.columns:
        s = out["periodo"].astype(str).str.strip()
        out["fecha_ym"] = s.str.slice(0, 7)
    return out


def build_year_filters(year_from: Optional[int] = None, year_to: Optional[int] = None) -> Dict[str, str]:
    """Construye filtro PostgREST sobre `anio` cuando el usuario pide un rango incremental."""
    if year_from is not None and year_to is not None:
        if year_from == year_to:
            return {"anio": f"eq.{year_from}"}
        return {"and": f"(anio.gte.{year_from},anio.lte.{year_to})"}
    if year_from is not None:
        return {"anio": f"gte.{year_from}"}
    if year_to is not None:
        return {"anio": f"lte.{year_to}"}
    return {}


def load_existing_table(path: Path) -> pd.DataFrame:
    path = Path(path)
    if not path.exists():
        return pd.DataFrame()
    if path.suffix.lower() in (".xlsx", ".xls"):
        return pd.read_excel(path)
    return pd.read_csv(path)


def save_table(df: pd.DataFrame, xlsx_path: Path, csv_path: Path) -> Tuple[Path, Path]:
    xlsx_path = Path(xlsx_path)
    csv_path = Path(csv_path)
    xlsx_path.parent.mkdir(parents=True, exist_ok=True)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(csv_path, index=False, encoding="utf-8")
    df.to_excel(xlsx_path, index=False)
    return xlsx_path, csv_path


def merge_tables(existing: pd.DataFrame, new_df: pd.DataFrame) -> pd.DataFrame:
    """Fusiona evitando duplicados exactos (útil para actualizaciones incrementales por año/mes)."""
    if existing.empty:
        return new_df.copy()
    if new_df.empty:
        return existing.copy()
    merged = pd.concat([existing, new_df], ignore_index=True)
    key_cols = [c for c in merged.columns if c not in ("valor", "observaciones")]
    if key_cols:
        merged = merged.drop_duplicates(subset=key_cols, keep="last")
    if "fecha_ym" in merged.columns:
        merged = merged.sort_values("fecha_ym")
    return merged.reset_index(drop=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="CLI para descargar datasets de api.indec.gob.ar")
    parser.add_argument("--dataset", required=True, choices=list(DATASETS.keys()))
    parser.add_argument("--anio-desde", type=int, default=None, help="Año inicial (incremental)")
    parser.add_argument("--anio-hasta", type=int, default=None, help="Año final (incremental)")
    parser.add_argument("--max-rows", type=int, default=None, help="Límite opcional de filas")
    parser.add_argument("--header-mode", default="apikey + Bearer (recomendado PostgREST)")
    parser.add_argument("--merge", action="store_true", help="Fusionar con archivo local existente")
    args = parser.parse_args()

    meta = DATASETS[args.dataset]
    filters = build_year_filters(args.anio_desde, args.anio_hasta)
    df = fetch_dataset_rows(
        slug=args.dataset,
        header_mode=args.header_mode,
        filters=filters,
        max_rows=args.max_rows,
    )
    df = add_fecha_ym(df)

    if args.merge:
        existing = load_existing_table(meta["output_xlsx"])
        df = merge_tables(existing, df)

    xlsx_p, csv_p = save_table(df, meta["output_xlsx"], meta["output_csv"])
    print(f"Guardado: {xlsx_p} ({len(df)} filas) y {csv_p}")


if __name__ == "__main__":
    main()
