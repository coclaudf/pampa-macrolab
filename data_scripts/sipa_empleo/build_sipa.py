"""Constructor mensual de `empleo_asalariado_privado` y `empleo_monotributo` (SIPA desestacionalizado).

Prioridad:
1. Planilla oficial `trabajoregistrado_YYMM_estadisticas.xlsx`, hoja `T.2.2` (2012-01 → último mes publicado).
2. Backfill `datos.gob.ar` (`152.1_TL_SIN_EST_2009_M_13`) para completar `2009-01` → `2011-12` en `empleo_asalariado_privado`.

Uso CLI:
    python -m data_scripts.sipa_empleo.build_sipa
    python -m data_scripts.sipa_empleo.build_sipa --force
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import List, Tuple

import pandas as pd

from .config import DATA_DIR, DEFAULT_CSV_PATH, DEFAULT_XLSX_PATH
from .download import download_sipa_xlsx, fetch_datos_gob_backfill
from .parse_sipa import parse_sipa_t22


def build_sipa_series(force_refresh: bool = False) -> Tuple[pd.DataFrame, List[str]]:
    notes: List[str] = []
    xlsx_path, dl_msg = download_sipa_xlsx(force_refresh=force_refresh)
    notes.append(dl_msg)
    print(f"[SIPA] {dl_msg}", flush=True)

    df_excel = pd.DataFrame()
    if xlsx_path is not None and xlsx_path.exists():
        df_excel = parse_sipa_t22(xlsx_path, sheet_name="T.2.2")
        print(f"[SIPA] Hoja T.2.2: {len(df_excel)} meses ({df_excel['fecha_ym'].min()}→{df_excel['fecha_ym'].max()})", flush=True)

    # Backfill 2009-2011 desde datos.gob.ar (y respaldo si fallara Excel)
    bf = fetch_datos_gob_backfill(force_refresh=force_refresh)
    bf_frames = []
    for col, rows in bf.items():
        if not rows:
            continue
        tmp = pd.DataFrame(rows, columns=["fecha", col])
        tmp["fecha_ym"] = tmp["fecha"].astype(str).str.slice(0, 7)
        tmp[col] = pd.to_numeric(tmp[col], errors="coerce")
        bf_frames.append(tmp[["fecha_ym", col]].dropna().set_index("fecha_ym"))

    df_bf = pd.concat(bf_frames, axis=1).sort_index() if bf_frames else pd.DataFrame()

    if not df_excel.empty and not df_bf.empty:
        # Priorizar Excel oficial; completar únicamente fechas faltantes (2009-01..2011-12)
        ex = df_excel.set_index("fecha_ym")
        final_df = ex.combine_first(df_bf).sort_index().reset_index().rename(columns={"index": "fecha_ym"})
        notes.append(f"Backfill datos.gob.ar aplicado para fechas previas a {df_excel['fecha_ym'].min()}.")
    elif not df_excel.empty:
        final_df = df_excel
    elif not df_bf.empty:
        final_df = df_bf.reset_index().rename(columns={"index": "fecha_ym"})
        notes.append("Usando únicamente datos.gob.ar (sin Excel oficial disponible).")
    else:
        return pd.DataFrame(), notes

    ordered = ["fecha_ym", "empleo_asalariado_privado", "empleo_monotributo"]
    for c in ordered:
        if c not in final_df.columns:
            final_df[c] = pd.NA
    final_df = final_df[ordered].sort_values("fecha_ym").drop_duplicates(subset=["fecha_ym"], keep="last").reset_index(drop=True)
    return final_df, notes


def load_existing(csv_path: Path = DEFAULT_CSV_PATH) -> pd.DataFrame:
    if not csv_path.exists():
        return pd.DataFrame()
    df = pd.read_csv(csv_path)
    if "fecha_ym" in df.columns:
        df["fecha_ym"] = df["fecha_ym"].astype(str).str.slice(0, 7)
    return df


def save_outputs(
    df: pd.DataFrame,
    xlsx_path: Path = DEFAULT_XLSX_PATH,
    csv_path: Path = DEFAULT_CSV_PATH,
) -> Tuple[Path, Path]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    df.to_csv(csv_path, index=False, encoding="utf-8", na_rep="")
    with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="sipa_empleo_m")
    return xlsx_path, csv_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Descarga empleo asalariado privado y monotributo puro (SIPA, miles de personas).")
    parser.add_argument("--force", action="store_true", help="Forzar re-descarga ignorando caché")
    args = parser.parse_args()

    df, notes = build_sipa_series(force_refresh=args.force)
    for n in notes:
        print(f"[SIPA] NOTA: {n}", flush=True)
    if df.empty:
        raise SystemExit(1)

    xlsx_p, csv_p = save_outputs(df)
    print(f"[SIPA] Guardado: {csv_p} ({len(df)} meses) y {xlsx_p}", flush=True)
    print(df.tail(5).to_string(index=False), flush=True)


if __name__ == "__main__":
    main()
