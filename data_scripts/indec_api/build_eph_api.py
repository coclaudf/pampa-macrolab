"""Extractor API-INDEC (`mercado_trabajo_eph`) para `tasa_desempleo` (desde 2016Q2).

Usa `INDEC_API_KEY` desde entorno, `.env` local o el panel izquierdo de `app_hub.py`
(nunca hardcodeada ni logueada).

Columnas oficiales verificadas en `/api/datasets/mercado_trabajo_eph`:
- `area_geografica_nom`, `area_geografica_cod`
- `periodo` (`AAAANT`), `anio`, `trimestre` (`1..4`)
- `tasa_de_desocupacion` -> `tasa_desempleo` (escala `0–100`, `%`)
- Extras guardados para análisis: `tasa_de_actividad`, `tasa_de_empleo`,
  `tasa_de_empleo_formal`, `tasa_de_empleo_informal`, `tasa_de_subocupacion`.

Cuando se ejecuta con `--merge-into-eph`, fusiona `2016-06`→último trimestre sobre
`data_scripts/indec_eph_desempleo/data/eph_desempleo_trimestral.{csv,xlsx}`,
preservando el histórico `2004-03`→`2016-03` de `datos.gob.ar` (incluyendo los
`NaN` explícitos de emergencia estadística EPH en `2015-12` y `2016-03`).
"""

from __future__ import annotations

import argparse
import re
import unicodedata
from pathlib import Path
from typing import List, Tuple

import pandas as pd

from .build_indec import save_table
from .config import DATA_DIR
from .download import fetch_dataset_rows

EPH_API_XLSX = DATA_DIR / "indec_eph_api_trimestral.xlsx"
EPH_API_CSV = DATA_DIR / "indec_eph_api_trimestral.csv"
EPH_COMBINED_CSV = DATA_DIR.parents[1] / "indec_eph_desempleo" / "data" / "eph_desempleo_trimestral.csv"
EPH_COMBINED_XLSX = DATA_DIR.parents[1] / "indec_eph_desempleo" / "data" / "eph_desempleo_trimestral.xlsx"

_Q_TO_MM = {1: "03", 2: "06", 3: "09", 4: "12"}


def _norm(val: object) -> str:
    s = unicodedata.normalize("NFKD", str(val or "")).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", s.lower()).strip()


def _to_pct_scale(val: object) -> float | None:
    num = pd.to_numeric(val, errors="coerce")
    if pd.isna(num):
        return None
    f = float(num)
    # Por seguridad: si alguna tabla viniera en decimal (0.079), pasar a escala 0–100 (7.9)
    return round(f * 100.0, 4) if 0 < abs(f) < 1.0 else round(f, 4)


def extract_eph_quarterly(raw_df: pd.DataFrame) -> Tuple[pd.DataFrame, List[str]]:
    """Convierte filas crudas de `/v1/mercado_trabajo_eph` en serie trimestral cierre-de-trimestre."""
    notes: List[str] = []
    if raw_df.empty:
        return pd.DataFrame(), ["La API devolvió 0 filas para mercado_trabajo_eph."]

    df = raw_df.copy()
    # Filtrar Total 31 aglomerados urbanos si la columna existe
    if "area_geografica_nom" in df.columns:
        mask_total = df["area_geografica_nom"].apply(
            lambda x: any(k in _norm(x) for k in ("t_31_a", "t31a", "total", "31 aglomerados", "aglomerados urbanos"))
        )
        if mask_total.any():
            df = df[mask_total].copy()
        else:
            uniq_areas = sorted(df["area_geografica_nom"].dropna().astype(str).unique().tolist())[:15]
            notes.append(f"No se encontró área 'Total / 31 aglomerados'. Valores vistos: {uniq_areas}")
            return pd.DataFrame(), notes

    # Construir fecha_ym al mes de cierre de trimestre (03, 06, 09, 12)
    def _row_ym(row: pd.Series) -> str | None:
        yr = pd.to_numeric(row.get("anio"), errors="coerce")
        q = pd.to_numeric(row.get("trimestre"), errors="coerce")
        if pd.notna(yr) and pd.notna(q) and int(q) in _Q_TO_MM:
            return f"{int(yr):04d}-{_Q_TO_MM[int(q)]}"
        per = str(row.get("periodo") or "").strip()
        m = re.match(r"(\d{4})\D*([1-4])", per)
        if m:
            return f"{int(m.group(1)):04d}-{_Q_TO_MM[int(m.group(2))]}"
        return None

    df["fecha_ym"] = df.apply(_row_ym, axis=1)
    df = df.dropna(subset=["fecha_ym"]).copy()
    if df.empty:
        return pd.DataFrame(), ["No se pudo construir `fecha_ym` desde `anio`/`trimestre`/`periodo`."]

    col_map = {
        "tasa_de_desocupacion": "tasa_desempleo",
        "tasa_de_actividad": "tasa_actividad",
        "tasa_de_empleo": "tasa_empleo",
        "tasa_de_empleo_formal": "tasa_empleo_formal",
        "tasa_de_empleo_informal": "tasa_empleo_informal",
        "tasa_de_subocupacion": "tasa_subocupacion",
    }

    out = pd.DataFrame({"fecha_ym": df["fecha_ym"].values})
    for src, tgt in col_map.items():
        if src in df.columns:
            out[tgt] = df[src].apply(_to_pct_scale).values

    if "tasa_desempleo" not in out.columns:
        notes.append(f"Falta columna `tasa_de_desocupacion`. Columnas vistas: {list(df.columns)}")
        return pd.DataFrame(), notes

    out = (
        out.drop_duplicates(subset=["fecha_ym"], keep="last")
        .sort_values("fecha_ym")
        .reset_index(drop=True)
    )
    return out, notes


def merge_into_eph_csv(api_df: pd.DataFrame, csv_path: Path = EPH_COMBINED_CSV, xlsx_path: Path = EPH_COMBINED_XLSX) -> int:
    """Fusiona `tasa_desempleo` desde API-INDEC (>= 2016-06) sobre el histórico EPH (`2004-03`→hoy)."""
    if api_df.empty or "tasa_desempleo" not in api_df.columns:
        return 0

    api_sub = api_df[["fecha_ym", "tasa_desempleo"]].copy()
    api_sub["fecha_ym"] = api_sub["fecha_ym"].astype(str).str.slice(0, 7)
    api_sub = api_sub[api_sub["fecha_ym"] >= "2016-06"].set_index("fecha_ym")

    if csv_path.exists():
        hist = pd.read_csv(csv_path)
        hist["fecha_ym"] = hist["fecha_ym"].astype(str).str.slice(0, 7)
        ex = hist.set_index("fecha_ym")
        # Prioridad a API-INDEC para >= 2016-06; conserva 2004-03..2016-03 (incluyendo NaN en 2015-12 / 2016-03)
        merged = api_sub.combine_first(ex).sort_index().reset_index().rename(columns={"index": "fecha_ym"})
    else:
        merged = api_sub.sort_index().reset_index().rename(columns={"index": "fecha_ym"})

    csv_path.parent.mkdir(parents=True, exist_ok=True)
    merged.to_csv(csv_path, index=False, encoding="utf-8", na_rep="")
    with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
        merged.to_excel(writer, index=False, sheet_name="eph_desempleo_q")
    return len(merged)


def main() -> None:
    parser = argparse.ArgumentParser(description="Descarga `mercado_trabajo_eph` desde API-INDEC.")
    parser.add_argument("--anio-desde", type=int, default=2016, help="Año inicial (la API publica desde 2016Q2)")
    parser.add_argument("--header-mode", default="apikey + Bearer (recomendado PostgREST)")
    parser.add_argument("--merge-into-eph", action="store_true", help="Fusiona sobre indec_eph_desempleo/data/eph_desempleo_trimestral.csv")
    args = parser.parse_args()

    print(f"[INDEC EPH API] Consultando mercado_trabajo_eph (anio >= {args.anio_desde})...", flush=True)
    raw_df = fetch_dataset_rows(
        slug="mercado_trabajo_eph",
        header_mode=args.header_mode,
        filters={"anio": f"gte.{args.anio_desde}"},
    )
    print(f"[INDEC EPH API] Filas recibidas: {len(raw_df)}", flush=True)

    eph_df, notes = extract_eph_quarterly(raw_df)
    for n in notes:
        print(f"[INDEC EPH API] NOTA: {n}", flush=True)
    if eph_df.empty:
        raise SystemExit(1)

    xlsx_p, csv_p = save_table(eph_df, EPH_API_XLSX, EPH_API_CSV)
    print(f"[INDEC EPH API] Guardado: {csv_p} ({len(eph_df)} trimestres) y {xlsx_p}", flush=True)
    print(eph_df.tail(6).to_string(index=False), flush=True)

    if args.merge_into_eph:
        total = merge_into_eph_csv(eph_df)
        print(f"[INDEC EPH API] Fusionado sobre {EPH_COMBINED_CSV} ({total} filas totales).", flush=True)


if __name__ == "__main__":
    main()
