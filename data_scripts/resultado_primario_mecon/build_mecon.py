"""Construcción, actualización incremental y exportación de la serie Resultado Primario MECON."""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import pandas as pd

from .config import (
    CACHE_DIR,
    DEFAULT_CSV_PATH,
    DEFAULT_XLSX_PATH,
    OUTPUT_COLUMNS,
    RESUMEN_ANUAL_COLUMNS,
)
from .download import discover_year_aif_links, download_excel_with_fallback
from .parse_aif import parse_aif_resultado_primario


def compute_resumen_anual(df: pd.DataFrame) -> pd.DataFrame:
    """Resumen anual: cantidad de meses, suma, promedio, mínimo y máximo."""
    if df.empty:
        return pd.DataFrame(columns=RESUMEN_ANUAL_COLUMNS)
    tmp = df.copy()
    tmp["Año"] = tmp["fecha_ym"].str.slice(0, 4).astype(int)
    grp = tmp.groupby("Año", as_index=False)["Resultado_Primario_MM_ARS"].agg(
        Meses_Informados="count",
        Suma_Anual_MM_ARS="sum",
        Promedio_Mensual_MM_ARS="mean",
        Minimo_Mensual_MM_ARS="min",
        Maximo_Mensual_MM_ARS="max",
    )
    for col in ["Suma_Anual_MM_ARS", "Promedio_Mensual_MM_ARS", "Minimo_Mensual_MM_ARS", "Maximo_Mensual_MM_ARS"]:
        grp[col] = grp[col].round(2)
    return grp[RESUMEN_ANUAL_COLUMNS].reset_index(drop=True)


def load_existing_series(path: Path = DEFAULT_XLSX_PATH) -> pd.DataFrame:
    """Carga histórico existente desde `.xlsx` o `.csv`."""
    path = Path(path)
    if not path.exists():
        return pd.DataFrame(columns=OUTPUT_COLUMNS)
    if path.suffix.lower() in (".xlsx", ".xls"):
        xls = pd.ExcelFile(path)
        sheet = "Serie Mensual" if "Serie Mensual" in xls.sheet_names else xls.sheet_names[0]
        df = pd.read_excel(path, sheet_name=sheet)
    else:
        df = pd.read_csv(path)
    if "fecha_ym" in df.columns:
        df["fecha_ym"] = df["fecha_ym"].astype(str).str.slice(0, 7)
        df = df.sort_values("fecha_ym").drop_duplicates(subset=["fecha_ym"], keep="last").reset_index(drop=True)
    return df


def save_series(
    df: pd.DataFrame,
    xlsx_path: Path = DEFAULT_XLSX_PATH,
    csv_path: Path = DEFAULT_CSV_PATH,
) -> Tuple[Path, Path]:
    """Guarda en CSV y Excel (2 hojas: Serie Mensual y Resumen Anual)."""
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
        df_out.to_excel(writer, sheet_name="Serie Mensual", index=False)
        resumen.to_excel(writer, sheet_name="Resumen Anual", index=False)

    return xlsx_path, csv_path


def merge_into_existing(existing_df: pd.DataFrame, updated_df: pd.DataFrame) -> pd.DataFrame:
    """Fusiona nuevos meses dentro del histórico existente."""
    if existing_df.empty:
        return updated_df.sort_values("fecha_ym").reset_index(drop=True)
    if updated_df.empty:
        return existing_df.sort_values("fecha_ym").reset_index(drop=True)

    updated_yms = set(updated_df["fecha_ym"].astype(str))
    keep = existing_df[~existing_df["fecha_ym"].astype(str).isin(updated_yms)].copy()
    merged = pd.concat([keep, updated_df], ignore_index=True)
    merged["fecha_ym"] = merged["fecha_ym"].astype(str).str.slice(0, 7)
    return merged.sort_values("fecha_ym").drop_duplicates(subset=["fecha_ym"], keep="last").reset_index(drop=True)


def _months_by_year(ym_from: str, ym_to: str) -> Dict[int, List[int]]:
    start = pd.Period(ym_from, freq="M")
    end = pd.Period(ym_to, freq="M")
    if start > end:
        start, end = end, start
    by_yr: Dict[int, List[int]] = {}
    for p in pd.period_range(start, end, freq="M"):
        by_yr.setdefault(p.year, []).append(p.month)
    return by_yr


def build_mecon_series(
    ym_from: str = "2004-01",
    ym_to: Optional[str] = None,
    force_download: bool = False,
    cache_dir: Path = CACHE_DIR,
    progress_cb: Optional[Callable[[float, str], None]] = None,
) -> Tuple[pd.DataFrame, List[str]]:
    """Descarga y parsea la serie mensual de Resultado Primario MECON para `[ym_from, ym_to]`."""
    if ym_to is None:
        ym_to = datetime.today().strftime("%Y-%m")

    by_year = _months_by_year(ym_from, ym_to)
    total_years = max(len(by_year), 1)
    records: List[dict] = []
    notes: List[str] = []

    for idx, (year, months) in enumerate(sorted(by_year.items()), start=1):
        if progress_cb:
            progress_cb((idx - 1) / total_years, f"Consultando MECON {year}...")
        try:
            year_links = discover_year_aif_links(year)
        except Exception as exc:
            notes.append(f"[{year}] Error accediendo a MECON: {exc}")
            continue

        if not year_links:
            notes.append(f"[{year}] No se encontraron enlaces Excel de Cuenta AIF mensual.")
            continue

        for mo in months:
            if mo not in year_links:
                # Es normal si el año está en curso y aún no se publicó el mes
                if year < datetime.today().year or mo < datetime.today().month:
                    notes.append(f"[{year:04d}-{mo:02d}] Enlace no encontrado en la página de {year}.")
                continue
            raw_url = year_links[mo]
            try:
                local_path, final_url = download_excel_with_fallback(
                    raw_url, year, mo, cache_dir=cache_dir, force=force_download
                )
                parsed = parse_aif_resultado_primario(local_path)
                records.append(
                    {
                        "fecha_ym": f"{year:04d}-{mo:02d}",
                        "Año": year,
                        "Mes": mo,
                        **parsed,
                        "URL_Fuente": final_url,
                    }
                )
                if final_url != raw_url:
                    notes.append(
                        f"[{year:04d}-{mo:02d}] Fallback aplicado: {raw_url.rsplit('/', 1)[-1]} -> {final_url.rsplit('/', 1)[-1]}"
                    )
            except Exception as exc:
                notes.append(f"[{year:04d}-{mo:02d}] Error: {exc}")

    if progress_cb:
        progress_cb(1.0, "Finalizado.")

    df = pd.DataFrame(records, columns=OUTPUT_COLUMNS)
    if not df.empty:
        df = df.sort_values("fecha_ym").drop_duplicates(subset=["fecha_ym"], keep="last").reset_index(drop=True)
    return df, notes


def run_sanity_checks(df: pd.DataFrame) -> List[Dict[str, str]]:
    """Valida continuidad mensual y ausencia de nulos."""
    if df.empty:
        return [{"check": "Serie no vacía", "estado": "FAIL", "detalle": "DataFrame vacío."}]

    checks: List[Dict[str, str]] = []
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

    n_null = int(df["Resultado_Primario_MM_ARS"].isna().sum())
    checks.append(
        {
            "check": "Sin valores nulos",
            "estado": "OK" if n_null == 0 else "WARN",
            "detalle": f"Nulos en Resultado_Primario_MM_ARS: {n_null}",
        }
    )

    if "2007-09" in set(df["fecha_ym"]):
        v = float(df.loc[df["fecha_ym"] == "2007-09", "Resultado_Primario_MM_ARS"].iloc[0])
        checks.append(
            {
                "check": "Fallback histórico 2007-09 (set07.xls)",
                "estado": "OK" if abs(v - 3178.1) < 1.0 else "WARN",
                "detalle": f"2007-09 = {v:,.1f} MM ARS (referencia: 3.178,1)",
            }
        )

    return checks


def main() -> None:
    parser = argparse.ArgumentParser(description="Builder CLI para Resultado Primario MECON (Cuenta AIF).")
    parser.add_argument("--desde", default="2004-01", help="Mes inicial YYYY-MM")
    parser.add_argument("--hasta", default=None, help="Mes final YYYY-MM (default: hoy)")
    parser.add_argument("--merge", action="store_true", help="Fusiona con el histórico local existente")
    parser.add_argument("--force", action="store_true", help="Fuerza re-descarga de Excels MECON")
    parser.add_argument("--xlsx", default=str(DEFAULT_XLSX_PATH), help="Ruta Excel de salida")
    parser.add_argument("--csv", default=str(DEFAULT_CSV_PATH), help="Ruta CSV de salida")
    args = parser.parse_args()

    new_df, notes = build_mecon_series(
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
