"""Construcción, actualización incremental y agregación mensual/trimestral del EMBI+ Argentina."""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd

from .config import (
    DAILY_COLUMNS,
    DEFAULT_CSV_DIARIO_PATH,
    DEFAULT_CSV_MENSUAL_PATH,
    DEFAULT_XLSX_PATH,
    MONTHLY_COLUMNS,
    QUARTERLY_COLUMNS,
)
from .download import (
    fetch_ambito_range,
    fetch_argentinadatos_full,
    fetch_argentinadatos_last,
)


def compute_monthly(df_daily: pd.DataFrame) -> pd.DataFrame:
    """Agrega la serie diaria a frecuencia mensual (promedio, cierre, min, max, mediana)."""
    if df_daily.empty:
        return pd.DataFrame(columns=MONTHLY_COLUMNS)
    tmp = df_daily.copy()
    tmp["fecha"] = pd.to_datetime(tmp["fecha"])
    tmp["fecha_ym"] = tmp["fecha"].dt.strftime("%Y-%m")
    tmp = tmp.sort_values("fecha")

    grp = tmp.groupby("fecha_ym", as_index=False)["EMBI_pbs"].agg(
        EMBI_promedio="mean",
        EMBI_cierre="last",
        EMBI_min="min",
        EMBI_max="max",
        EMBI_mediana="median",
        dias_con_dato="count",
    )
    for col in ["EMBI_promedio", "EMBI_cierre", "EMBI_min", "EMBI_max", "EMBI_mediana"]:
        grp[col] = grp[col].round(2)
    return grp[MONTHLY_COLUMNS].reset_index(drop=True)


def compute_quarterly(df_daily: pd.DataFrame) -> pd.DataFrame:
    """Agrega la serie diaria a frecuencia trimestral (lista para modelos DSGE)."""
    if df_daily.empty:
        return pd.DataFrame(columns=QUARTERLY_COLUMNS)
    tmp = df_daily.copy()
    tmp["fecha"] = pd.to_datetime(tmp["fecha"])
    tmp["fecha_yq"] = tmp["fecha"].dt.to_period("Q").astype(str)
    tmp = tmp.sort_values("fecha")

    grp = tmp.groupby("fecha_yq", as_index=False)["EMBI_pbs"].agg(
        EMBI_promedio="mean",
        EMBI_cierre="last",
        EMBI_min="min",
        EMBI_max="max",
        dias_con_dato="count",
    )
    for col in ["EMBI_promedio", "EMBI_cierre", "EMBI_min", "EMBI_max"]:
        grp[col] = grp[col].round(2)
    return grp[QUARTERLY_COLUMNS].reset_index(drop=True)


def load_existing_daily(path: Path = DEFAULT_XLSX_PATH) -> pd.DataFrame:
    """Carga la serie diaria existente desde `.xlsx` o `.csv`."""
    path = Path(path)
    if not path.exists():
        return pd.DataFrame(columns=DAILY_COLUMNS)
    if path.suffix.lower() in (".xlsx", ".xls"):
        xls = pd.ExcelFile(path)
        sheet = "EMBI_Diario" if "EMBI_Diario" in xls.sheet_names else xls.sheet_names[0]
        df = pd.read_excel(path, sheet_name=sheet)
    else:
        df = pd.read_csv(path)
    # Normalizar posibles nombres alternativos si se sube un Excel previo
    rename_map = {"Fecha": "fecha", "Valor": "EMBI_pbs", "Puntos": "EMBI_pbs", "Riesgo_Pais": "EMBI_pbs"}
    df = df.rename(columns={k: v for k, v in rename_map.items() if k in df.columns and v not in df.columns})
    if "fuente" not in df.columns:
        df["fuente"] = "historico_local"
    df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce").dt.strftime("%Y-%m-%d")
    df["EMBI_pbs"] = pd.to_numeric(df["EMBI_pbs"], errors="coerce")
    df = df.dropna(subset=["fecha", "EMBI_pbs"])
    return df[DAILY_COLUMNS].sort_values("fecha").drop_duplicates(subset=["fecha"], keep="last").reset_index(drop=True)


def save_embi_outputs(
    df_daily: pd.DataFrame,
    xlsx_path: Path = DEFAULT_XLSX_PATH,
    csv_diario_path: Path = DEFAULT_CSV_DIARIO_PATH,
    csv_mensual_path: Path = DEFAULT_CSV_MENSUAL_PATH,
) -> Tuple[Path, Path, Path]:
    """Guarda Excel (3 hojas: Diario, Mensual, Trimestral) y CSVs diario y mensual."""
    xlsx_path = Path(xlsx_path)
    csv_diario_path = Path(csv_diario_path)
    csv_mensual_path = Path(csv_mensual_path)
    xlsx_path.parent.mkdir(parents=True, exist_ok=True)

    df_d = (
        df_daily[DAILY_COLUMNS]
        .copy()
        .sort_values("fecha")
        .drop_duplicates(subset=["fecha"], keep="last")
        .reset_index(drop=True)
    )
    df_m = compute_monthly(df_d)
    df_q = compute_quarterly(df_d)

    df_d.to_csv(csv_diario_path, index=False, encoding="utf-8")
    df_m.to_csv(csv_mensual_path, index=False, encoding="utf-8")
    with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
        df_d.to_excel(writer, sheet_name="EMBI_Diario", index=False)
        df_m.to_excel(writer, sheet_name="EMBI_Mensual", index=False)
        df_q.to_excel(writer, sheet_name="EMBI_Trimestral", index=False)

    return xlsx_path, csv_diario_path, csv_mensual_path


def merge_daily(existing_df: pd.DataFrame, new_df: pd.DataFrame) -> pd.DataFrame:
    """Fusiona nuevos registros diarios sobre el histórico existente (prioriza el nuevo dato)."""
    if existing_df.empty:
        return new_df[DAILY_COLUMNS].sort_values("fecha").drop_duplicates(subset=["fecha"], keep="last").reset_index(drop=True)
    if new_df.empty:
        return existing_df[DAILY_COLUMNS].sort_values("fecha").drop_duplicates(subset=["fecha"], keep="last").reset_index(drop=True)
    merged = pd.concat([existing_df[DAILY_COLUMNS], new_df[DAILY_COLUMNS]], ignore_index=True)
    return merged.sort_values("fecha").drop_duplicates(subset=["fecha"], keep="last").reset_index(drop=True)


def rebuild_full_series(desde: str = "1999-01-22", hasta: Optional[str] = None) -> Tuple[pd.DataFrame, List[str]]:
    """Reconstruye toda la serie diaria desde cero (ArgentinaDatos con fallback a Ámbito)."""
    notes: List[str] = []
    if hasta is None:
        hasta = datetime.today().strftime("%Y-%m-%d")

    try:
        df = fetch_argentinadatos_full()
    except Exception as exc:
        notes.append(f"ArgentinaDatos falló ({exc}); usando fallback Ámbito Financiero.")
        df = fetch_ambito_range(desde=desde, hasta=hasta)

    if not df.empty:
        df = df[(df["fecha"] >= desde) & (df["fecha"] <= hasta)].reset_index(drop=True)
    return df, notes


def fetch_incremental_update(
    desde: str,
    hasta: Optional[str] = None,
    only_latest: bool = False,
) -> Tuple[pd.DataFrame, List[str]]:
    """Actualiza solo el último dato o un rango puntual sin bajar toda la historia."""
    notes: List[str] = []
    if hasta is None:
        hasta = datetime.today().strftime("%Y-%m-%d")

    if only_latest:
        try:
            df = fetch_argentinadatos_last()
            if not df.empty:
                return df, notes
        except Exception as exc:
            notes.append(f"ArgentinaDatos /ultimo falló ({exc}); intentando Ámbito.")
        df_amb = fetch_ambito_range(
            desde=(pd.Timestamp(hasta) - pd.Timedelta(days=10)).strftime("%Y-%m-%d"),
            hasta=hasta,
        )
        return (df_amb.tail(1).reset_index(drop=True) if not df_amb.empty else df_amb), notes

    # Actualización de rango (Ámbito es ideal porque filtra en servidor)
    try:
        df = fetch_ambito_range(desde=desde, hasta=hasta)
        if not df.empty:
            return df, notes
        notes.append("Ámbito devolvió vacío para el rango; usando fallback ArgentinaDatos.")
    except Exception as exc:
        notes.append(f"Ámbito falló ({exc}); usando fallback ArgentinaDatos.")

    df_full = fetch_argentinadatos_full()
    df_slice = df_full[(df_full["fecha"] >= desde) & (df_full["fecha"] <= hasta)].reset_index(drop=True)
    return df_slice, notes


def run_sanity_checks(df_daily: pd.DataFrame) -> List[Dict[str, str]]:
    """Valida rango, ausencia de nulos y valores fuera de escala."""
    if df_daily.empty:
        return [{"check": "Serie no vacía", "estado": "FAIL", "detalle": "DataFrame vacío."}]
    checks: List[Dict[str, str]] = []
    n_null = int(df_daily["EMBI_pbs"].isna().sum())
    checks.append(
        {
            "check": "Sin valores nulos",
            "estado": "OK" if n_null == 0 else "WARN",
            "detalle": f"{len(df_daily)} observaciones diarias ({df_daily['fecha'].min()} → {df_daily['fecha'].max()}), nulos: {n_null}.",
        }
    )
    vmin, vmax = float(df_daily["EMBI_pbs"].min()), float(df_daily["EMBI_pbs"].max())
    checks.append(
        {
            "check": "Rango económico (pbs)",
            "estado": "OK" if 50 <= vmin and vmax <= 10000 else "WARN",
            "detalle": f"Mínimo: {vmin:,.0f} pbs | Máximo: {vmax:,.0f} pbs.",
        }
    )
    last_row = df_daily.iloc[-1]
    checks.append(
        {
            "check": "Último dato registrado",
            "estado": "OK",
            "detalle": f"{last_row['fecha']}: {last_row['EMBI_pbs']:,.0f} pbs (fuente: {last_row['fuente']}).",
        }
    )
    return checks


def main() -> None:
    parser = argparse.ArgumentParser(description="CLI para serie EMBI+ / Riesgo País Argentina.")
    parser.add_argument("--mode", choices=["full", "range", "latest"], default="range")
    parser.add_argument("--desde", default=None, help="Fecha inicial YYYY-MM-DD")
    parser.add_argument("--hasta", default=None, help="Fecha final YYYY-MM-DD (default: hoy)")
    parser.add_argument("--merge", action="store_true", help="Fusiona con el histórico local existente")
    args = parser.parse_args()

    existing = load_existing_daily(DEFAULT_XLSX_PATH)
    if args.mode == "full":
        new_df, notes = rebuild_full_series(desde=args.desde or "1999-01-22", hasta=args.hasta)
        final_df = new_df
    elif args.mode == "latest":
        new_df, notes = fetch_incremental_update(desde="", hasta=args.hasta, only_latest=True)
        final_df = merge_daily(existing, new_df) if (args.merge or not existing.empty) else new_df
    else:
        desde = args.desde
        if desde is None:
            desde = existing["fecha"].max() if not existing.empty else "2026-01-01"
        new_df, notes = fetch_incremental_update(desde=desde, hasta=args.hasta, only_latest=False)
        final_df = merge_daily(existing, new_df) if args.merge else new_df

    xlsx_p, csv_d, csv_m = save_embi_outputs(final_df)
    print(f"Guardado: {xlsx_p} ({len(final_df)} filas diarias), {csv_d}, {csv_m}")
    for n in notes:
        print("NOTA:", n)
    for chk in run_sanity_checks(final_df):
        print(f"[{chk['estado']}] {chk['check']}: {chk['detalle']}")


if __name__ == "__main__":
    main()
