"""Extractor específico de las 5 columnas de inflación mensual (`IPC Nacional`) desde API-INDEC.

Usa `INDEC_API_KEY` desde entorno o `.env` local (nunca hardcodeada ni logueada).
Extrae desde `/v1/ipc_nacional`:
- `ipc_m`           (Nivel general)
- `ipc_nucleo_m`    (Núcleo)
- `ipc_regulados_m` (Regulados)
- `ipc_bienes_m`    (Bienes)
- `ipc_servicios_m` (Servicios)

Guarda en `data/indec_ipc_series_mensual.csv` y `.xlsx` con formato listo para `app_hub.py`.
"""

from __future__ import annotations

import argparse
import re
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd

from .build_indec import add_fecha_ym, build_year_filters, load_existing_table, merge_tables, save_table
from .config import DATA_DIR
from .download import fetch_dataset_rows

IPC_SERIES_XLSX = DATA_DIR / "indec_ipc_series_mensual.xlsx"
IPC_SERIES_CSV = DATA_DIR / "indec_ipc_series_mensual.csv"


def _norm(val: object) -> str:
    s = unicodedata.normalize("NFKD", str(val or "")).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", s.lower()).strip()


def _is_monthly_pct_var(row: pd.Series) -> bool:
    """Detecta estrictamente variación porcentual INTERMENSUAL (excluye i.a., acumulada, índice, incidencia, ponderadores)."""
    txt = _norm(
        " ".join(
            str(row.get(c, ""))
            for c in ("tipo_de_indicador", "tipo_de_indicador_descripcion", "indicador")
        )
    )
    if any(
        bad in txt
        for bad in (
            "interanual",
            "acumulad",
            "indice",
            "incidencia",
            "ponderador",
            "participacion",
            "i.a",
            "i a",
            "v_ia",
            "var_ia",
            "var ia",
        )
    ):
        return False
    return any(
        good in txt
        for good in (
            "intermensual",
            "variacion mensual",
            "var_mensual",
            "var mensual",
            "mensual",
            "var_m",
            "v_m",
            "m/m",
        )
    )


def _match_target_col(row: pd.Series) -> Optional[str]:
    desc = _norm(row.get("descripcion", ""))
    clasif = _norm(row.get("clasificador", ""))
    codigo = _norm(row.get("codigo", ""))

    # Evitar divisiones/subclases detalladas si no son el agregado principal
    if desc in ("nivel general", "ipc nivel general") or codigo in ("0", "ng"):
        return "ipc_m"
    if desc == "nucleo" or desc.startswith("ipc nucleo") or "nucleo" in desc and ("categ" in clasif or len(desc) <= 15):
        return "ipc_nucleo_m"
    if desc == "regulados" or desc.startswith("ipc regulados") or "regulados" in desc and ("categ" in clasif or len(desc) <= 18):
        return "ipc_regulados_m"
    if desc == "bienes" or desc.startswith("ipc bienes") or ("bienes" == desc):
        return "ipc_bienes_m"
    if desc == "servicios" or desc.startswith("ipc servicios") or ("servicios" == desc):
        return "ipc_servicios_m"
    return None


def extract_ipc_5cols(raw_df: pd.DataFrame) -> Tuple[pd.DataFrame, List[str]]:
    """Convierte filas crudas de `/v1/ipc_nacional` en tabla ancha con las 5 columnas de inflación."""
    notes: List[str] = []
    if raw_df.empty:
        return pd.DataFrame(), ["La API devolvió 0 filas para ipc_nacional."]

    df = add_fecha_ym(raw_df)

    # Filtrar región Nacional si existe la columna
    if "region" in df.columns:
        nac_mask = df["region"].astype(str).apply(lambda x: "nacional" in _norm(x) or _norm(x) == "total pais")
        if nac_mask.any():
            df = df[nac_mask].copy()
        else:
            uniq_reg = sorted(df["region"].dropna().astype(str).unique().tolist())[:10]
            notes.append(f"No se encontró región 'Nacional'. Valores vistos: {uniq_reg}")

    # Filtrar variación % mensual
    var_mask = df.apply(_is_monthly_pct_var, axis=1)
    if var_mask.any():
        df_v = df[var_mask].copy()
        if {"tipo_de_indicador", "tipo_de_indicador_descripcion"}.issubset(df_v.columns):
            kept_ti = df_v[["tipo_de_indicador", "tipo_de_indicador_descripcion"]].drop_duplicates().to_dict(orient="records")
            notes.append(f"Indicador(es) mensual(es) seleccionado(s): {kept_ti}")
    else:
        uniq_ti = (
            df[["tipo_de_indicador", "tipo_de_indicador_descripcion"]]
            .drop_duplicates()
            .head(15)
            .to_dict(orient="records")
            if {"tipo_de_indicador", "tipo_de_indicador_descripcion"}.issubset(df.columns)
            else []
        )
        notes.append(f"No se detectó indicador de variación mensual. Muestra: {uniq_ti}")
        return pd.DataFrame(), notes

    df_v["target_col"] = df_v.apply(_match_target_col, axis=1)
    df_m = df_v[df_v["target_col"].notna()].copy()
    if df_m.empty:
        uniq_desc = sorted(df_v["descripcion"].dropna().astype(str).unique().tolist())[:20] if "descripcion" in df_v.columns else []
        notes.append(f"No se mapearon las 5 categorías IPC. Descripciones vistas: {uniq_desc}")
        return pd.DataFrame(), notes

    df_m["valor"] = pd.to_numeric(df_m["valor"], errors="coerce")
    df_m = df_m.dropna(subset=["fecha_ym", "valor"])

    dup_cnt = int(df_m.duplicated(subset=["fecha_ym", "target_col"]).sum())
    if dup_cnt > 0:
        sample_dups = df_m[df_m.duplicated(subset=["fecha_ym", "target_col"], keep=False)][
            [c for c in ("fecha_ym", "target_col", "tipo_de_indicador", "clasificador", "descripcion", "valor") if c in df_m.columns]
        ].head(8).to_dict(orient="records")
        notes.append(f"ALERTA: {dup_cnt} filas duplicadas por (fecha_ym, categoría). Muestra: {sample_dups}")

    # Pivotar a ancho
    piv = (
        df_m.sort_values("fecha_ym")
        .pivot_table(index="fecha_ym", columns="target_col", values="valor", aggfunc="last")
        .reset_index()
    )
    piv.columns.name = None
    ordered = ["fecha_ym", "ipc_m", "ipc_nucleo_m", "ipc_regulados_m", "ipc_bienes_m", "ipc_servicios_m"]
    for c in ordered:
        if c not in piv.columns:
            piv[c] = pd.NA
            notes.append(f"No se encontró la categoría `{c}` en la respuesta.")
    piv = piv[ordered].sort_values("fecha_ym").reset_index(drop=True)
    return piv, notes


def main() -> None:
    parser = argparse.ArgumentParser(description="Extrae las 5 series mensuales de IPC Nacional desde API-INDEC.")
    cur_yr = datetime.today().year
    parser.add_argument("--anio-desde", type=int, default=cur_yr, help="Año inicial a consultar")
    parser.add_argument("--anio-hasta", type=int, default=cur_yr, help="Año final a consultar")
    parser.add_argument("--header-mode", default="apikey + Bearer (recomendado PostgREST)")
    parser.add_argument("--merge", action="store_true", help="Fusiona con el archivo local existente")
    args = parser.parse_args()

    print(f"[INDEC IPC] Consultando ipc_nacional ({args.anio_desde}->{args.anio_hasta})...", flush=True)
    filters = build_year_filters(args.anio_desde, args.anio_hasta)
    filters["region"] = "eq.Nacional"
    try:
        raw_df = fetch_dataset_rows(slug="ipc_nacional", header_mode=args.header_mode, filters=filters)
    except Exception:
        # Fallback sin filtro de región en servidor por si difiere el casing (ej. 'nacional' vs 'Nacional')
        print("[INDEC IPC] Reintentando sin filtro region en servidor...", flush=True)
        filters.pop("region", None)
        raw_df = fetch_dataset_rows(slug="ipc_nacional", header_mode=args.header_mode, filters=filters)

    print(f"[INDEC IPC] Filas recibidas: {len(raw_df)}", flush=True)
    wide_df, notes = extract_ipc_5cols(raw_df)
    for n in notes:
        print(f"[INDEC IPC] NOTA: {n}", flush=True)

    if wide_df.empty:
        raise SystemExit(1)

    if args.merge:
        existing = load_existing_table(IPC_SERIES_XLSX)
        if not existing.empty:
            ex = existing.set_index("fecha_ym")
            nw = wide_df.set_index("fecha_ym")
            wide_df = nw.combine_first(ex).sort_index().reset_index()

    xlsx_p, csv_p = save_table(wide_df, IPC_SERIES_XLSX, IPC_SERIES_CSV)
    print(f"[INDEC IPC] Guardado: {xlsx_p} ({len(wide_df)} meses) y {csv_p}", flush=True)
    print(wide_df.tail(5).to_string(index=False), flush=True)


if __name__ == "__main__":
    main()
