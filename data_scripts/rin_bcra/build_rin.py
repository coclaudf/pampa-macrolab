"""Construcción, actualización incremental y exportación de la serie mensual RIN del BCRA.

Soporta:
1. Reconstrucción completa desde cero (ej. 2004-01 hasta el último mes disponible).
2. Actualización selectiva de un mes puntual o un rango (reutilizando la serie histórica).
3. Validación automática (sanity checks históricos + consistencia de TC).
"""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

import numpy as np
import pandas as pd

from .config import (
    API_VARIABLES,
    CACHE_DIR,
    DEFAULT_CSV_PATH,
    DEFAULT_XLSX_PATH,
    OUTPUT_COLUMNS,
    RESUMEN_ANUAL_COLUMNS,
    SWAP_CUTOFF_YM,
)
from .download import download_api_bundle, download_bcra_balances
from .parse_balance import parse_balbcrhis_gov_me, parse_serie_anual_balances


def _month_range_list(ym_from: str, ym_to: str) -> List[str]:
    start = pd.Period(ym_from, freq="M")
    end = pd.Period(ym_to, freq="M")
    if start > end:
        start, end = end, start
    return [str(p) for p in pd.period_range(start, end, freq="M")]


def _end_of_month_api(df_api: pd.DataFrame, target_yms: Optional[Iterable[str]] = None) -> Dict[str, float]:
    """Toma el último dato hábil disponible de cada mes en una serie diaria de la API BCRA."""
    if df_api.empty:
        return {}
    tmp = df_api.copy()
    tmp["fecha_ym"] = pd.to_datetime(tmp["fecha"]).dt.strftime("%Y-%m")
    if target_yms is not None:
        tset = set(target_yms)
        tmp = tmp[tmp["fecha_ym"].isin(tset)]
    if tmp.empty:
        return {}
    tmp = tmp.sort_values("fecha").groupby("fecha_ym", as_index=False)["valor"].last()
    return dict(zip(tmp["fecha_ym"], tmp["valor"]))


def compute_resumen_anual(df: pd.DataFrame) -> pd.DataFrame:
    """Arma el resumen con el último mes disponible de cada año."""
    if df.empty:
        return pd.DataFrame(columns=RESUMEN_ANUAL_COLUMNS)
    tmp = df.copy()
    tmp["Año"] = tmp["fecha_ym"].str.slice(0, 4).astype(int)
    res = (
        tmp.sort_values("fecha_ym")
        .groupby("Año", as_index=False)
        .last()
    )
    cols = [c for c in RESUMEN_ANUAL_COLUMNS if c in res.columns]
    return res[cols].reset_index(drop=True)


def load_existing_series(path: Path = DEFAULT_XLSX_PATH) -> pd.DataFrame:
    """Carga una serie histórica RIN existente desde `.xlsx` o `.csv`."""
    path = Path(path)
    if not path.exists():
        return pd.DataFrame(columns=OUTPUT_COLUMNS)
    if path.suffix.lower() in (".xlsx", ".xls"):
        xls = pd.ExcelFile(path)
        sheet = "RIN_Mensual" if "RIN_Mensual" in xls.sheet_names else xls.sheet_names[0]
        df = pd.read_excel(path, sheet_name=sheet)
    else:
        df = pd.read_csv(path)
    df["fecha_ym"] = df["fecha_ym"].astype(str).str.slice(0, 7)
    df = df.sort_values("fecha_ym").drop_duplicates(subset=["fecha_ym"], keep="last").reset_index(drop=True)
    return df


def save_series(
    df: pd.DataFrame,
    xlsx_path: Path = DEFAULT_XLSX_PATH,
    csv_path: Path = DEFAULT_CSV_PATH,
) -> Tuple[Path, Path]:
    """Guarda la serie consolidada en CSV y Excel (2 hojas: RIN_Mensual y Resumen_Fin_de_Año)."""
    xlsx_path = Path(xlsx_path)
    csv_path = Path(csv_path)
    xlsx_path.parent.mkdir(parents=True, exist_ok=True)
    csv_path.parent.mkdir(parents=True, exist_ok=True)

    df_out = df.copy().sort_values("fecha_ym").drop_duplicates(subset=["fecha_ym"], keep="last").reset_index(drop=True)
    cols = [c for c in OUTPUT_COLUMNS if c in df_out.columns] + [c for c in df_out.columns if c not in OUTPUT_COLUMNS]
    df_out = df_out[cols]

    df_out.to_csv(csv_path, index=False, encoding="utf-8")
    resumen = compute_resumen_anual(df_out)
    with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
        df_out.to_excel(writer, sheet_name="RIN_Mensual", index=False)
        resumen.to_excel(writer, sheet_name="Resumen_Fin_de_Año", index=False)

    return xlsx_path, csv_path


def merge_into_existing(existing_df: pd.DataFrame, updated_df: pd.DataFrame) -> pd.DataFrame:
    """Reemplaza/agrega los meses de `updated_df` dentro de `existing_df`."""
    if existing_df.empty:
        return updated_df.sort_values("fecha_ym").reset_index(drop=True)
    if updated_df.empty:
        return existing_df.sort_values("fecha_ym").reset_index(drop=True)

    updated_yms = set(updated_df["fecha_ym"].astype(str))
    keep = existing_df[~existing_df["fecha_ym"].astype(str).isin(updated_yms)].copy()
    merged = pd.concat([keep, updated_df], ignore_index=True)
    merged["fecha_ym"] = merged["fecha_ym"].astype(str).str.slice(0, 7)
    return merged.sort_values("fecha_ym").drop_duplicates(subset=["fecha_ym"], keep="last").reset_index(drop=True)


def build_rin_series(
    ym_from: str = "2004-01",
    ym_to: Optional[str] = None,
    force_download: bool = False,
    swap_cutoff_ym: str = SWAP_CUTOFF_YM,
    include_latest_partial: bool = False,
    cache_dir: Path = CACHE_DIR,
    progress_cb=None,
) -> Tuple[pd.DataFrame, List[str]]:
    """Descarga, parsea y calcula la serie RIN para el rango `[ym_from, ym_to]`."""
    def _log(msg: str) -> None:
        print(f"[RIN] {msg}", flush=True)
        if progress_cb is not None:
            progress_cb(msg)

    if ym_to is None:
        ym_to = datetime.today().strftime("%Y-%m")

    year_from = int(ym_from.slice(0, 4)) if hasattr(ym_from, "slice") else int(ym_from[:4])
    year_to = int(ym_to[:4])
    target_months = _month_range_list(ym_from, ym_to)

    audit_notes: List[str] = []

    # 1. Descargar balances Excel oficiales
    paths = download_bcra_balances(cache_dir=cache_dir, force=force_download, progress_cb=progress_cb)

    # 2. Parsear balance semanal y balbcrhis
    _log(f"Parseando balance semanal ({ym_from} → {ym_to})...")
    df_bal, parse_notes = parse_serie_anual_balances(
        paths["serie_anual"],
        year_from=year_from,
        year_to=year_to,
        target_months=target_months,
        include_latest_partial=include_latest_partial,
    )
    audit_notes.extend(parse_notes)

    if df_bal.empty:
        return pd.DataFrame(columns=OUTPUT_COLUMNS), audit_notes + [
            f"No se encontraron cortes de balance para {ym_from}..{ym_to}."
        ]

    _log(f"Parseando balbcrhis.xls ({len(df_bal)} mes(es) detectados en balance semanal)...")
    df_gov = parse_balbcrhis_gov_me(
        paths["balbcrhis"],
        year_from=year_from,
        year_to=year_to,
        target_months=target_months,
    )

    # 3. Descargar API BCRA v4.0 solo para el rango necesario (con margen de -10 días)
    desde_api = (pd.Period(ym_from, freq="M").to_timestamp() - pd.Timedelta(days=10)).strftime("%Y-%m-%d")
    hasta_api = (pd.Period(ym_to, freq="M").to_timestamp(how="end") + pd.Timedelta(days=5)).strftime("%Y-%m-%d")
    api_bundle = download_api_bundle(
        desde=desde_api,
        hasta=hasta_api,
        variables=API_VARIABLES,
        cache_dir=cache_dir,
        save_cache=True,
        progress_cb=progress_cb,
    )

    api_maps = {
        col_name: _end_of_month_api(api_bundle[var_id], target_yms=df_bal["fecha_ym"].tolist())
        for var_id, col_name in API_VARIABLES.items()
    }

    gov_map = dict(zip(df_gov["fecha_ym"], df_gov["Dep_Gob_ME_ARS_M"])) if not df_gov.empty else {}

    rows: List[dict] = []
    for _, row in df_bal.iterrows():
        ym = row["fecha_ym"]
        tc_api_84 = api_maps["TC_API_84"].get(ym, np.nan)
        tc_bal = float(row["TC_Balance"]) if row["TC_Balance"] and row["TC_Balance"] > 0 else np.nan
        res_api_75 = api_maps["Reservas_Brutas_API_USD"].get(ym, np.nan)
        bis_repo_76 = api_maps["Prestamos_BIS_REPO_USD"].get(ym, 0.0)
        titulos_api_158 = api_maps["Titulos_ME_API_158_USD"].get(ym, 0.0)

        tc_aplicado = tc_api_84 if pd.notna(tc_api_84) and tc_api_84 > 0 else tc_bal
        if pd.isna(tc_aplicado) or tc_aplicado <= 0:
            audit_notes.append(f"[{ym}] Sin tipo de cambio válido (API 84 ni balance).")
            continue

        tc_implicito = (
            row["Reservas_Brutas_ARS_M"] / res_api_75
            if pd.notna(res_api_75) and res_api_75 > 0
            else tc_bal
        )

        brutas_usd = row["Reservas_Brutas_ARS_M"] / tc_aplicado
        encajes_usd = row["Encajes_ME_ARS_M"] / tc_aplicado
        otros_pasivos_usd = row["Otros_Pasivos_ARS_M"] / tc_aplicado
        swap_usd = otros_pasivos_usd if ym >= swap_cutoff_ym else 0.0
        org_int_usd = (row["Org_Int_ARS_M"] + row["Conv_Mult_ARS_M"]) / tc_aplicado
        otros_dep_sedesa_usd = (row["Medios_Pago_ME_ARS_M"] + row["Otros_Dep_Varios_ARS_M"]) / tc_aplicado

        gov_ars_m = gov_map.get(ym, np.nan)
        if pd.isna(gov_ars_m):
            audit_notes.append(f"[{ym}] balbcrhis.xls sin dato de Depósitos Gobierno ME (se imputa 0.0).")
            gov_usd = 0.0
        else:
            gov_usd = gov_ars_m / tc_aplicado

        titulos_bopreal_usd = row["Titulos_ME_ARS_M"] / tc_aplicado
        bis_val = 0.0 if pd.isna(bis_repo_76) else float(bis_repo_76)
        api_158_val = 0.0 if pd.isna(titulos_api_158) else float(titulos_api_158)

        rin_liq = brutas_usd - encajes_usd - swap_usd - bis_val - otros_dep_sedesa_usd
        rin_neta_tesoro = rin_liq - gov_usd
        rin_neta_sin_bopreal = rin_neta_tesoro - titulos_bopreal_usd

        rows.append(
            {
                "fecha_ym": ym,
                "fecha_corte_balance": row["fecha_corte_balance"],
                "TC_Aplicado": round(float(tc_aplicado), 4),
                "TC_API_84": round(float(tc_api_84), 4) if pd.notna(tc_api_84) else np.nan,
                "TC_Implicito_Balance": round(float(tc_implicito), 4) if pd.notna(tc_implicito) else np.nan,
                "Reservas_Brutas_USD": round(float(brutas_usd), 2),
                "Reservas_Brutas_API_USD": round(float(res_api_75), 2) if pd.notna(res_api_75) else np.nan,
                "Encajes_ME_USD": round(float(encajes_usd), 2),
                "Swap_y_Otras_Oblig_ME_USD": round(float(swap_usd), 2),
                "Otros_Pasivos_Contable_USD": round(float(otros_pasivos_usd), 2),
                "Prestamos_BIS_REPO_USD": round(float(bis_val), 2),
                "Org_Int_y_Conv_ME_USD": round(float(org_int_usd), 2),
                "Otros_Depositos_SEDESA_ME_USD": round(float(otros_dep_sedesa_usd), 2),
                "Depositos_Gobierno_ME_USD": round(float(gov_usd), 2),
                "Titulos_ME_BOPREAL_USD": round(float(titulos_bopreal_usd), 2),
                "Titulos_ME_API_158_USD": round(float(api_158_val), 2),
                "RIN_Liquidez_BCRA": round(float(rin_liq), 2),
                "RIN_Neta_Tesoro": round(float(rin_neta_tesoro), 2),
                "RIN_Neta_Tesoro_sin_BOPREAL": round(float(rin_neta_sin_bopreal), 2),
            }
        )

    out_df = pd.DataFrame(rows, columns=OUTPUT_COLUMNS)
    return out_df, audit_notes


def run_sanity_checks(df: pd.DataFrame) -> List[Dict[str, str]]:
    """Ejecuta controles de consistencia económica y técnica sobre la serie RIN."""
    checks: List[Dict[str, str]] = []
    if df.empty:
        return [{"check": "Serie no vacía", "estado": "FAIL", "detalle": "DataFrame vacío."}]

    # 1. Continuidad mensual
    periods = pd.PeriodIndex(df["fecha_ym"], freq="M").sort_values()
    expected = pd.period_range(periods.min(), periods.max(), freq="M")
    missing = sorted(set(str(p) for p in expected) - set(str(p) for p in periods))
    checks.append(
        {
            "check": "Continuidad mensual",
            "estado": "OK" if not missing else "WARN",
            "detalle": (
                f"{len(df)} meses continuos ({periods.min()} a {periods.max()})."
                if not missing
                else f"Faltan {len(missing)} meses: {', '.join(missing[:8])}"
            ),
        }
    )

    # 2. Pago al FMI (2005-12 -> 2006-01)
    by_ym = df.set_index("fecha_ym")
    if "2005-12" in by_ym.index and "2006-01" in by_ym.index:
        diff_brutas = by_ym.loc["2006-01", "Reservas_Brutas_USD"] - by_ym.loc["2005-12", "Reservas_Brutas_USD"]
        diff_org = by_ym.loc["2006-01", "Org_Int_y_Conv_ME_USD"] - by_ym.loc["2005-12", "Org_Int_y_Conv_ME_USD"]
        ok = diff_brutas < -7000 and diff_org < -7000
        checks.append(
            {
                "check": "Pago al FMI (2006-01)",
                "estado": "OK" if ok else "WARN",
                "detalle": f"ΔBrutas = {diff_brutas:,.1f} MM USD | ΔOrg_Int = {diff_org:,.1f} MM USD",
            }
        )

    # 3. Piso 2023-11
    if "2023-11" in by_ym.index:
        v = by_ym.loc["2023-11", "RIN_Liquidez_BCRA"]
        ok = -12500 <= v <= -9000
        checks.append(
            {
                "check": "Piso RIN 2023-11",
                "estado": "OK" if ok else "WARN",
                "detalle": f"RIN_Liquidez_BCRA = {v:,.2f} MM USD (esperado aprox. -10.000 a -11.500)",
            }
        )

    # 4. Diferencia TC Aplicado vs TC Implícito
    valid_tc = df.dropna(subset=["TC_Aplicado", "TC_Implicito_Balance"]).copy()
    if not valid_tc.empty:
        valid_tc["tc_diff_pct"] = (
            (valid_tc["TC_Implicito_Balance"] - valid_tc["TC_Aplicado"]).abs()
            / valid_tc["TC_Aplicado"]
            * 100.0
        )
        max_diff = valid_tc["tc_diff_pct"].max()
        worst_ym = valid_tc.loc[valid_tc["tc_diff_pct"].idxmax(), "fecha_ym"]
        checks.append(
            {
                "check": "Consistencia TC Implícito vs API 84",
                "estado": "OK" if max_diff < 2.0 else "WARN",
                "detalle": f"Máxima diferencia: {max_diff:.3f}% en {worst_ym}.",
            }
        )

    return checks


def main() -> None:
    parser = argparse.ArgumentParser(description="Builder CLI para serie RIN mensual del BCRA.")
    parser.add_argument("--desde", default="2004-01", help="Mes inicial YYYY-MM")
    parser.add_argument("--hasta", default=None, help="Mes final YYYY-MM (default: hoy)")
    parser.add_argument("--merge", action="store_true", help="Fusiona con el archivo histórico existente")
    parser.add_argument("--force", action="store_true", help="Fuerza re-descarga de los Excel del BCRA")
    parser.add_argument("--xlsx", default=str(DEFAULT_XLSX_PATH), help="Ruta Excel de salida")
    parser.add_argument("--csv", default=str(DEFAULT_CSV_PATH), help="Ruta CSV de salida")
    args = parser.parse_args()

    new_df, notes = build_rin_series(
        ym_from=args.desde,
        ym_to=args.hasta,
        force_download=args.force,
    )
    if args.merge:
        existing = load_existing_series(Path(args.xlsx))
        final_df = merge_into_existing(existing, new_df)
    else:
        final_df = new_df

    xlsx_p, csv_p = save_series(final_df, Path(args.xlsx), Path(args.csv))
    print(f"Guardado: {xlsx_p} ({len(final_df)} filas) y {csv_p}")
    for note in notes:
        print("NOTA:", note)
    for chk in run_sanity_checks(final_df):
        print(f"[{chk['estado']}] {chk['check']}: {chk['detalle']}")


if __name__ == "__main__":
    main()
