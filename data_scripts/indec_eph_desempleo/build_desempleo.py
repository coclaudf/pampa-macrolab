"""Constructor trimestral de `tasa_desempleo` (EPH INDEC, escala 0–100, cierre de trimestre).

Uso CLI:
    python -m data_scripts.indec_eph_desempleo.build_desempleo
    python -m data_scripts.indec_eph_desempleo.build_desempleo --force
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import List, Tuple

import pandas as pd

from .config import DATA_DIR, DEFAULT_CSV_PATH, DEFAULT_XLSX_PATH
from .download import fetch_desempleo_raw

# `datos.gob.ar` fecha cada trimestre en su mes inicial (01, 04, 07, 10).
# El contrato de `Base_de_datos.csv` / DSGE imputa cada trimestre al mes de CIERRE (03, 06, 09, 12).
_QUARTER_START_TO_END = {
    "01": "03",
    "04": "06",
    "07": "09",
    "10": "12",
}


def transform_desempleo(raw_rows: List[List]) -> pd.DataFrame:
    records = []
    for row in raw_rows:
        if len(row) < 2:
            continue
        dt_str = str(row[0] or "")[:7]
        if len(dt_str) != 7 or "-" not in dt_str:
            continue
        yyyy, mm = dt_str.split("-", 1)
        end_mm = _QUARTER_START_TO_END.get(mm, mm)
        fecha_ym = f"{yyyy}-{end_mm}"
        val = row[1]
        if val is None or pd.isna(val):
            tasa = pd.NA
        else:
            fval = float(val)
            # datos.gob.ar entrega en decimal (0.079); la spec exige 0–100 (7.9)
            tasa = round(fval * 100.0, 4) if abs(fval) <= 1.0 else round(fval, 4)
        records.append({"fecha_ym": fecha_ym, "tasa_desempleo": tasa})

    df = (
        pd.DataFrame(records)
        .drop_duplicates(subset=["fecha_ym"], keep="last")
        .sort_values("fecha_ym")
        .reset_index(drop=True)
    )
    return df


def build_desempleo(start_date: str = "2004-01-01", force_refresh: bool = False) -> pd.DataFrame:
    raw = fetch_desempleo_raw(start_date=start_date, force_refresh=force_refresh)
    df = transform_desempleo(raw)
    # Conservar filas con NaN explícitos (ej. 2015-12, 2016-03) para auditoría transparente
    return df


def load_existing(csv_path: Path = DEFAULT_CSV_PATH) -> pd.DataFrame:
    if not csv_path.exists():
        return pd.DataFrame()
    df = pd.read_csv(csv_path)
    if "fecha_ym" in df.columns:
        df["fecha_ym"] = df["fecha_ym"].astype(str).str.slice(0, 7)
    return df


def upsert_manual_quarter(df: pd.DataFrame, fecha_ym: str, valor_pct: float) -> pd.DataFrame:
    """Permite cargar un trimestre reciente recién publicado por INDEC antes de que llegue a `datos.gob.ar`."""
    ym = fecha_ym.strip()[:7]
    if not ym.endswith(("-03", "-06", "-09", "-12")):
        raise ValueError("La fecha debe ser un cierre de trimestre: YYYY-03, YYYY-06, YYYY-09 o YYYY-12.")
    out = df.copy()
    if out.empty:
        return pd.DataFrame([{"fecha_ym": ym, "tasa_desempleo": round(float(valor_pct), 4)}])
    if ym in set(out["fecha_ym"].astype(str)):
        out.loc[out["fecha_ym"].astype(str) == ym, "tasa_desempleo"] = round(float(valor_pct), 4)
    else:
        out = pd.concat(
            [out, pd.DataFrame([{"fecha_ym": ym, "tasa_desempleo": round(float(valor_pct), 4)}])],
            ignore_index=True,
        )
    return out.sort_values("fecha_ym").reset_index(drop=True)


def save_outputs(
    df: pd.DataFrame,
    xlsx_path: Path = DEFAULT_XLSX_PATH,
    csv_path: Path = DEFAULT_CSV_PATH,
) -> Tuple[Path, Path]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    df.to_csv(csv_path, index=False, encoding="utf-8", na_rep="")
    with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="eph_desempleo_q")
    return xlsx_path, csv_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Descarga tasa de desocupación abierta EPH (INDEC / datos.gob.ar, escala 0–100).")
    parser.add_argument("--desde", default="2004-01-01", help="Fecha inicial YYYY-MM-DD")
    parser.add_argument("--force", action="store_true", help="Forzar re-descarga ignorando caché")
    args = parser.parse_args()

    df = build_desempleo(start_date=args.desde, force_refresh=args.force)
    if df.empty:
        raise SystemExit(1)
    xlsx_p, csv_p = save_outputs(df)
    n_valid = int(df["tasa_desempleo"].notna().sum())
    n_na = int(df["tasa_desempleo"].isna().sum())
    print(f"[EPH Desempleo] Guardado: {csv_p} ({n_valid} válidos, {n_na} NaN explícitos) y {xlsx_p}", flush=True)
    print(df.tail(8).to_string(index=False), flush=True)


if __name__ == "__main__":
    main()
