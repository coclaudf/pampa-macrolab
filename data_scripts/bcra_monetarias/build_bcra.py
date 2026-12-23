"""Construcción, actualización incremental y exportación de series monetarias/cambiarias BCRA v4.0.

Genera dos hojas principales en Excel:
- `Mensual_Promedio`: promedios mensuales exactos (mismo criterio que `data/Base_de_datos.csv`).
- `Mensual_Cierre`: último dato hábil de cada mes (por si necesitás stocks de fin de mes).
- `Resumen_Ultimo_Anio`: últimos 12 meses en promedio.
"""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import pandas as pd

from .config import (
    BCRA_VARIABLES,
    DEFAULT_CSV_PATH,
    DEFAULT_XLSX_PATH,
)
from .download import fetch_selected_variables


def _agg_monthly(daily_map: Dict[str, pd.DataFrame], var_specs: List[dict], agg: str = "mean") -> pd.DataFrame:
    """Agrega diccionarios diarios `{col: df(fecha, valor)}` a frecuencia mensual."""
    frames: List[pd.DataFrame] = []
    for spec in var_specs:
        col = spec["col"]
        mult = float(spec.get("mult", 1.0))
        df_d = daily_map.get(col, pd.DataFrame())
        if df_d.empty:
            continue
        tmp = df_d.copy()
        tmp["fecha_ym"] = pd.to_datetime(tmp["fecha"]).dt.strftime("%Y-%m")
        tmp = tmp.sort_values("fecha")
        if agg == "last":
            s = tmp.groupby("fecha_ym", as_index=True)["valor"].last() * mult
        else:
            s = tmp.groupby("fecha_ym", as_index=True)["valor"].mean() * mult
        # Redondeo limpio según escala
        s = s.round(2 if mult >= 1000 else 6)
        frames.append(s.rename(col).to_frame())

    if not frames:
        return pd.DataFrame(columns=["fecha_ym"])
    out = pd.concat(frames, axis=1).sort_index().reset_index().rename(columns={"index": "fecha_ym"})
    return out


def build_bcra_monthly(
    ym_from: str = "2004-01",
    ym_to: Optional[str] = None,
    var_ids: Optional[List[int]] = None,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Descarga y arma `(df_promedio, df_cierre)` para `[ym_from, ym_to]`."""
    if ym_to is None:
        ym_to = datetime.today().strftime("%Y-%m")

    specs = [s for s in BCRA_VARIABLES if var_ids is None or s["id"] in var_ids]
    desde_d = pd.Period(ym_from, freq="M").to_timestamp(how="start").strftime("%Y-%m-%d")
    hasta_d = pd.Period(ym_to, freq="M").to_timestamp(how="end").strftime("%Y-%m-%d")

    daily_map = fetch_selected_variables(
        var_specs=specs,
        desde=desde_d,
        hasta=hasta_d,
        progress_cb=progress_cb,
    )

    df_prom = _agg_monthly(daily_map, specs, agg="mean")
    df_cierre = _agg_monthly(daily_map, specs, agg="last")
    if not df_prom.empty:
        df_prom = df_prom[(df_prom["fecha_ym"] >= ym_from) & (df_prom["fecha_ym"] <= ym_to)].reset_index(drop=True)
    if not df_cierre.empty:
        df_cierre = df_cierre[(df_cierre["fecha_ym"] >= ym_from) & (df_cierre["fecha_ym"] <= ym_to)].reset_index(drop=True)

    # Sumar m2_privado exacto desde panhis.xls (M2[K] + M1[K] + M1[I])
    try:
        from .panhis_m2 import fetch_m2_privado

        df_m2 = fetch_m2_privado(ym_from=ym_from, ym_to=ym_to, progress_cb=progress_cb)
        if not df_m2.empty:
            m2_sub = df_m2[["fecha_ym", "m2_privado"]]
            df_prom = df_prom.merge(m2_sub, on="fecha_ym", how="outer").sort_values("fecha_ym").reset_index(drop=True) if not df_prom.empty else m2_sub
            df_cierre = df_cierre.merge(m2_sub, on="fecha_ym", how="outer").sort_values("fecha_ym").reset_index(drop=True) if not df_cierre.empty else m2_sub
    except Exception as exc:
        print(f"[PANHIS] Advertencia: no se pudo incorporar m2_privado ({exc})", flush=True)

    return df_prom, df_cierre


def load_existing(path: Path = DEFAULT_XLSX_PATH, sheet: str = "Mensual_Promedio") -> pd.DataFrame:
    path = Path(path)
    if not path.exists():
        return pd.DataFrame()
    if path.suffix.lower() in (".xlsx", ".xls"):
        xls = pd.ExcelFile(path)
        sh = sheet if sheet in xls.sheet_names else xls.sheet_names[0]
        df = pd.read_excel(path, sheet_name=sh)
    else:
        df = pd.read_csv(path)
    if "fecha_ym" in df.columns:
        df["fecha_ym"] = df["fecha_ym"].astype(str).str.slice(0, 7)
        df = df.sort_values("fecha_ym").drop_duplicates(subset=["fecha_ym"], keep="last").reset_index(drop=True)
    return df


def merge_monthly(existing: pd.DataFrame, new_df: pd.DataFrame) -> pd.DataFrame:
    if existing.empty:
        return new_df.sort_values("fecha_ym").reset_index(drop=True)
    if new_df.empty:
        return existing.sort_values("fecha_ym").reset_index(drop=True)
    ex = existing.set_index("fecha_ym")
    nw = new_df.set_index("fecha_ym")
    # Combina actualizando solo las celdas no nulas de new_df y conservando historia
    combined = nw.combine_first(ex).sort_index().reset_index()
    combined["fecha_ym"] = combined["fecha_ym"].astype(str).str.slice(0, 7)
    # Ordenar columnas de forma consistente
    ordered = ["fecha_ym"] + [s["col"] for s in BCRA_VARIABLES if s["col"] in combined.columns]
    extra = [c for c in combined.columns if c not in ordered]
    return combined[ordered + extra].reset_index(drop=True)


def save_outputs(
    df_prom: pd.DataFrame,
    df_cierre: Optional[pd.DataFrame] = None,
    xlsx_path: Path = DEFAULT_XLSX_PATH,
    csv_path: Path = DEFAULT_CSV_PATH,
) -> Tuple[Path, Path]:
    xlsx_path = Path(xlsx_path)
    csv_path = Path(csv_path)
    xlsx_path.parent.mkdir(parents=True, exist_ok=True)

    df_p = df_prom.sort_values("fecha_ym").drop_duplicates(subset=["fecha_ym"], keep="last").reset_index(drop=True)
    df_p.to_csv(csv_path, index=False, encoding="utf-8")
    with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
        df_p.to_excel(writer, sheet_name="Mensual_Promedio", index=False)
        if df_cierre is not None and not df_cierre.empty:
            df_c = df_cierre.sort_values("fecha_ym").drop_duplicates(subset=["fecha_ym"], keep="last").reset_index(drop=True)
            df_c.to_excel(writer, sheet_name="Mensual_Cierre", index=False)
        df_p.tail(12).to_excel(writer, sheet_name="Ultimos_12_Meses", index=False)
    return xlsx_path, csv_path


def run_sanity_checks(df_prom: pd.DataFrame) -> List[Dict[str, str]]:
    if df_prom.empty:
        return [{"check": "Serie no vacía", "estado": "FAIL", "detalle": "DataFrame vacío."}]
    checks: List[Dict[str, str]] = []
    periods = pd.PeriodIndex(df_prom["fecha_ym"], freq="M").sort_values()
    expected = pd.period_range(periods.min(), periods.max(), freq="M")
    missing = sorted(set(str(p) for p in expected) - set(str(p) for p in periods))
    checks.append(
        {
            "check": "Continuidad mensual",
            "estado": "OK" if not missing else "WARN",
            "detalle": (
                f"{len(df_prom)} meses continuos ({periods.min()} → {periods.max()})."
                if not missing
                else f"Faltan {len(missing)} meses: {', '.join(missing[:8])}"
            ),
        }
    )
    for col in ["reservas_usd", "base_monetaria", "tasa_badlar", "tc_oficial"]:
        if col in df_prom.columns:
            last_valid = df_prom.dropna(subset=[col])
            if not last_valid.empty:
                lr = last_valid.iloc[-1]
                checks.append(
                    {
                        "check": f"Último {col}",
                        "estado": "OK",
                        "detalle": f"{lr['fecha_ym']}: {lr[col]:,.2f}",
                    }
                )
    return checks


def main() -> None:
    parser = argparse.ArgumentParser(description="CLI para series monetarias/cambiarias BCRA v4.0.")
    parser.add_argument("--desde", default="2004-01", help="Mes inicial YYYY-MM")
    parser.add_argument("--hasta", default=None, help="Mes final YYYY-MM (default: hoy)")
    parser.add_argument("--merge", action="store_true", help="Fusiona con el histórico local existente")
    args = parser.parse_args()

    df_prom_new, df_cierre_new = build_bcra_monthly(ym_from=args.desde, ym_to=args.hasta)
    if args.merge:
        df_prom = merge_monthly(load_existing(DEFAULT_XLSX_PATH, "Mensual_Promedio"), df_prom_new)
        df_cierre = merge_monthly(load_existing(DEFAULT_XLSX_PATH, "Mensual_Cierre"), df_cierre_new)
    else:
        df_prom, df_cierre = df_prom_new, df_cierre_new

    xlsx_p, csv_p = save_outputs(df_prom, df_cierre)
    print(f"Guardado: {xlsx_p} ({len(df_prom)} meses) y {csv_p}")
    for chk in run_sanity_checks(df_prom):
        print(f"[{chk['estado']}] {chk['check']}: {chk['detalle']}")


if __name__ == "__main__":
    main()
