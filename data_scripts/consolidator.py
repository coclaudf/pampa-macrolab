"""Motor de inspección, ejecución individual y consolidación de `Base_de_datos.csv`.

Diseño de seguridad:
- **Nunca** sobreescribe `data/Base_de_datos.csv` automáticamente.
- Siempre genera la salida en `data_scripts/output/Base_de_datos_actualizada.csv` (y `.xlsx`)
  para que el usuario revise el diff y decida copiar/pegar en la carpeta del modelo DSGE.
- Respeta estrictamente la diferencia entre series **mensuales** y **trimestrales**
  (`pib_corriente`, `pib_total`, `pib_agro_min`, `pib_no_transable`, `pib_industria`),
  conservando `NaN` en los meses no-cierre de trimestre (`01, 02, 04, 05, 07, 08, 10, 11`).
"""

from __future__ import annotations

import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import pandas as pd

DATA_SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = DATA_SCRIPTS_DIR.parent
DEFAULT_BASE_CSV = REPO_ROOT / "data" / "Base_de_datos.csv"
WORK_BASE_CSV = DATA_SCRIPTS_DIR / "Base_de_datos_trabajo.csv"
OUTPUT_DIR = DATA_SCRIPTS_DIR / "output"
OUTPUT_CSV = OUTPUT_DIR / "Base_de_datos_actualizada.csv"
OUTPUT_XLSX = OUTPUT_DIR / "Base_de_datos_actualizada.xlsx"

# Esquema canónico exacto de `data/Base_de_datos.csv`
BASE_COLUMNS = [
    "fecha",
    "ipc_m",
    "ipc_nucleo_m",
    "ipc_regulados_m",
    "ipc_bienes_m",
    "ipc_servicios_m",
    "base_monetaria",
    "m2_privado",
    "tasa_badlar",
    "tc_oficial",
    "tc_ccl",
    "brecha_ccl",
    "emae_desestac",
    "ipi_manufacturero",
    "salarios_nominal",
    "rem_ipc_exp",
    "reservas_usd",
    "reservas_netas_usd",
    "tot",
    "pib_corriente",
    "pib_total",
    "pib_agro_min",
    "pib_no_transable",
    "pib_industria",
    "embi",
    "fisc_primario",
    "tcr",
    "deuda_bruta_usd",
    # --- Nuevas columnas M6 (TANK_BM_LAB) al final para retrocompatibilidad ---
    "credito_privado_ars",
    "credito_privado_usd",
    "depositos_privados_usd",
    "empleo_asalariado_privado",
    "tasa_desempleo",
    "empleo_monotributo",
]

QUARTERLY_COLS = {
    "pib_corriente",
    "pib_total",
    "pib_agro_min",
    "pib_no_transable",
    "pib_industria",
    "tasa_desempleo",
}
QUARTER_END_MONTHS = ("-03", "-06", "-09", "-12")

# Series que suelen sufrir revisiones retroactivas oficiales (ej. reestimación X-13, provisorios, cierres)
REVISABLE_COLS = {
    "pib_corriente",
    "pib_total",
    "pib_agro_min",
    "pib_no_transable",
    "pib_industria",
    "emae_desestac",
    "ipi_manufacturero",
    "deuda_bruta_usd",
    "tot",
    "fisc_primario",
    "empleo_asalariado_privado",
    "empleo_monotributo",
}

MODULES_REGISTRY: List[dict] = [
    {
        "key": "rin_bcra",
        "label": "RIN BCRA",
        "folder": "rin_bcra",
        "csv_path": DATA_SCRIPTS_DIR / "rin_bcra" / "data" / "rin_bcra_mensual_2004_2026.csv",
        "cli_args": ["-m", "data_scripts.rin_bcra.build_rin", "--desde", "2026-10", "--merge"],
        "app_cmd": "streamlit run data_scripts/rin_bcra/app_rin.py",
        "freq": "Mensual",
        "mapping": {"RIN_Neta_Tesoro": "reservas_netas_usd"},
        "note": "Incluye fecha_corte_balance fin de mes. `reservas_usd` (prom.) viene de bcra_monetarias.",
    },
    {
        "key": "bcra_monetarias",
        "label": "BCRA Monetarias + panhis M2",
        "folder": "bcra_monetarias",
        "csv_path": DATA_SCRIPTS_DIR / "bcra_monetarias" / "data" / "bcra_monetarias_mensual.csv",
        "cli_args": ["-m", "data_scripts.bcra_monetarias.build_bcra", "--desde", "2026-08", "--merge"],
        "app_cmd": "streamlit run data_scripts/bcra_monetarias/app_bcra.py",
        "freq": "Mensual",
        "mapping": {
            "reservas_usd": "reservas_usd",
            "base_monetaria": "base_monetaria",
            "m2_privado": "m2_privado",
            "tasa_badlar": "tasa_badlar",
            "tc_oficial": "tc_oficial",
        },
        "note": "Promedios mensuales exactos + fórmula exacta panhis.xls (M2[K]+M1[K]+M1[I]).",
    },
    {
        "key": "ccl_brecha",
        "label": "Dólar CCL y Brecha",
        "folder": "ccl_brecha",
        "csv_path": DATA_SCRIPTS_DIR / "ccl_brecha" / "data" / "ccl_brecha_mensual.csv",
        "cli_args": ["-m", "data_scripts.ccl_brecha.build_ccl", "--desde", "2026-09-01", "--merge"],
        "app_cmd": "streamlit run data_scripts/ccl_brecha/app_ccl.py",
        "freq": "Mensual",
        "mapping": {"tc_ccl": "tc_ccl", "brecha_ccl": "brecha_ccl"},
        "note": "Ámbito Financiero (prom. mensual) y brecha decimal `(tc_ccl/tc_oficial)-1`.",
    },
    {
        "key": "datos_gob_ar",
        "label": "RIPTE oficial (argentina.gob.ar)",
        "folder": "datos_gob_ar",
        "csv_path": DATA_SCRIPTS_DIR / "datos_gob_ar" / "data" / "datos_gob_ar_mensual.csv",
        "cli_args": ["-m", "data_scripts.datos_gob_ar.build_datos_gob", "--desde", "2025-01", "--merge"],
        "app_cmd": "streamlit run data_scripts/datos_gob_ar/app_datos_gob.py",
        "freq": "Mensual",
        "mapping": {"salarios_nominal_ripte": "salarios_nominal"},
        "note": "Override oficial desde argentina.gob.ar/trabajo/seguridadsocial/ripte.",
    },
    {
        "key": "embi_riesgo_pais",
        "label": "Riesgo País (EMBI+)",
        "folder": "embi_riesgo_pais",
        "csv_path": DATA_SCRIPTS_DIR / "embi_riesgo_pais" / "data" / "embi_argentina_mensual.csv",
        "cli_args": ["-m", "data_scripts.embi_riesgo_pais.build_embi", "--mode", "range", "--desde", "2026-10-01", "--merge"],
        "app_cmd": "streamlit run data_scripts/embi_riesgo_pais/app_embi.py",
        "freq": "Mensual",
        "mapping": {"EMBI_promedio": "embi"},
        "note": "Promedio mensual desde ArgentinaDatos + Ámbito.",
    },
    {
        "key": "bcra_itcrm",
        "label": "ITCRM (tcr BCRA)",
        "folder": "bcra_itcrm_rem",
        "csv_path": DATA_SCRIPTS_DIR / "bcra_itcrm_rem" / "data" / "itcrm_mensual.csv",
        "cli_args": ["-m", "data_scripts.bcra_itcrm_rem.build_itcrm_rem"],
        "app_cmd": "streamlit run data_scripts/bcra_itcrm_rem/app_itcrm_rem.py",
        "freq": "Mensual",
        "mapping": {"tcr_base_datos": "tcr"},
        "note": "Desde itcrm-serie.xlsx con rebase exacto 1.2089054.",
    },
    {
        "key": "bcra_rem",
        "label": "REM IPC mensual (BCRA)",
        "folder": "bcra_itcrm_rem",
        "csv_path": DATA_SCRIPTS_DIR / "bcra_itcrm_rem" / "data" / "rem_ipc_mensual.csv",
        "cli_args": None,  # Se actualiza junto con bcra_itcrm
        "app_cmd": "streamlit run data_scripts/bcra_itcrm_rem/app_itcrm_rem.py",
        "freq": "Mensual",
        "mapping": {"rem_ipc_mediana_m": "rem_ipc_exp"},
        "note": "Mediana % mensual del último informe REM (se actualiza con ITCRM).",
    },
    {
        "key": "resultado_primario_mecon",
        "label": "Resultado Primario (MECON AIF)",
        "folder": "resultado_primario_mecon",
        "csv_path": DATA_SCRIPTS_DIR / "resultado_primario_mecon" / "data" / "resultado_primario_mecon_2004_2026.csv",
        "cli_args": ["-m", "data_scripts.resultado_primario_mecon.build_mecon", "--desde", "2026-09", "--merge"],
        "app_cmd": "streamlit run data_scripts/resultado_primario_mecon/app_mecon.py",
        "freq": "Mensual",
        "mapping": {"Resultado_Primario_MM_ARS": "fisc_primario"},
        "note": "Correr local (mecon.gob.ar suele bloquear IPs de nube).",
    },
    {
        "key": "finanzas_deuda",
        "label": "Deuda Bruta (Finanzas)",
        "folder": "finanzas_deuda",
        "csv_path": DATA_SCRIPTS_DIR / "finanzas_deuda" / "data" / "deuda_bruta_mensual.csv",
        "cli_args": ["-m", "data_scripts.finanzas_deuda.build_deuda"],
        "app_cmd": "streamlit run data_scripts/finanzas_deuda/app_deuda.py",
        "freq": "Mensual",
        "mapping": {"deuda_bruta_usd": "deuda_bruta_usd"},
        "note": "boletin_mensual_DD_MM_YYYY.xlsx hoja A.1 (match 0.0000).",
    },
    {
        "key": "indec_tot",
        "label": "Términos de Intercambio (ToT)",
        "folder": "indec_tot",
        "csv_path": DATA_SCRIPTS_DIR / "indec_tot" / "data" / "tot_mensual.csv",
        "cli_args": ["-m", "data_scripts.indec_tot.build_tot"],
        "app_cmd": "streamlit run data_scripts/indec_tot/app_tot.py",
        "freq": "Mensual",
        "mapping": {"tot": "tot"},
        "note": "Encadenado desde ica_cuadros_DD_MM_YY.xls hoja c5.",
    },
    {
        "key": "indec_pib",
        "label": "PIB Trimestral (INDEC)",
        "folder": "indec_pib",
        "csv_path": DATA_SCRIPTS_DIR / "indec_pib" / "data" / "indec_pib_trimestral.csv",
        "cli_args": ["-m", "data_scripts.indec_pib.build_pib"],
        "app_cmd": "streamlit run data_scripts/indec_pib/app_pib.py",
        "freq": "Trimestral (03/06/09/12)",
        "mapping": {
            "pib_corriente": "pib_corriente",
            "pib_total": "pib_total",
            "pib_agro_min": "pib_agro_min",
            "pib_no_transable": "pib_no_transable",
            "pib_industria": "pib_industria",
        },
        "note": "Solo se escribe en cierres de trimestre; demás meses quedan NaN.",
    },
    {
        "key": "indec_emae_ipi",
        "label": "EMAE e IPI Manuf. (INDEC FTP)",
        "folder": "indec_emae_ipi",
        "csv_path": DATA_SCRIPTS_DIR / "indec_emae_ipi" / "data" / "indec_emae_ipi_mensual.csv",
        "cli_args": ["-m", "data_scripts.indec_emae_ipi.build_emae_ipi"],
        "app_cmd": "streamlit run data_scripts/indec_emae_ipi/app_emae_ipi.py",
        "freq": "Mensual",
        "mapping": {
            "emae_desestac": "emae_desestac",
            "ipi_manufacturero": "ipi_manufacturero",
        },
        "note": "Sin clave API. Series desestacionalizadas base 2004=100 (revisables X-13 hacia atrás).",
    },
    {
        "key": "indec_api",
        "label": "API INDEC — IPC Nacional (5 series)",
        "folder": "indec_api",
        "csv_path": DATA_SCRIPTS_DIR / "indec_api" / "data" / "indec_ipc_series_mensual.csv",
        "cli_args": ["-m", "data_scripts.indec_api.build_ipc_series", "--merge"],
        "requires_env": "INDEC_API_KEY",
        "app_cmd": "streamlit run data_scripts/indec_api/app_indec.py",
        "freq": "Mensual (con clave API)",
        "mapping": {
            "ipc_m": "ipc_m",
            "ipc_nucleo_m": "ipc_nucleo_m",
            "ipc_regulados_m": "ipc_regulados_m",
            "ipc_bienes_m": "ipc_bienes_m",
            "ipc_servicios_m": "ipc_servicios_m",
        },
        "note": "Requiere `INDEC_API_KEY` (el hub la pide en el panel izquierdo o la toma de tu `.env` local; nunca se guarda ni se sube a git).",
    },
    {
        "key": "bcra_credito_depositos",
        "label": "BCRA Crédito ARS/USD y Depósitos USD (M6)",
        "folder": "bcra_credito_depositos",
        "csv_path": DATA_SCRIPTS_DIR / "bcra_credito_depositos" / "data" / "bcra_credito_depositos_mensual.csv",
        "cli_args": ["-m", "data_scripts.bcra_credito_depositos.build_credito", "--desde", "2026-08", "--merge"],
        "app_cmd": "streamlit run data_scripts/bcra_credito_depositos/app_credito.py",
        "freq": "Mensual",
        "mapping": {
            "credito_privado_ars": "credito_privado_ars",
            "credito_privado_usd": "credito_privado_usd",
            "depositos_privados_usd": "depositos_privados_usd",
        },
        "note": "API BCRA v4.0 sin clave: ID 117 (MM ARS), ID 125 (MM USD), ID 108 (MM USD).",
    },
    {
        "key": "sipa_empleo",
        "label": "SIPA Empleo Asalariado y Monotributo (M6)",
        "folder": "sipa_empleo",
        "csv_path": DATA_SCRIPTS_DIR / "sipa_empleo" / "data" / "sipa_empleo_mensual.csv",
        "cli_args": ["-m", "data_scripts.sipa_empleo.build_sipa"],
        "app_cmd": "streamlit run data_scripts/sipa_empleo/app_sipa.py",
        "freq": "Mensual",
        "mapping": {
            "empleo_asalariado_privado": "empleo_asalariado_privado",
            "empleo_monotributo": "empleo_monotributo",
        },
        "note": "Hoja T.2.2 (desest., miles de personas; Monotributo puro sin Social) + backfill 2009–2011.",
    },
    {
        "key": "indec_eph_desempleo",
        "label": "EPH Tasa de Desempleo (M6)",
        "folder": "indec_eph_desempleo",
        "csv_path": DATA_SCRIPTS_DIR / "indec_eph_desempleo" / "data" / "eph_desempleo_trimestral.csv",
        "cli_args": ["-m", "data_scripts.indec_eph_desempleo.build_desempleo"],
        "app_cmd": "streamlit run data_scripts/indec_eph_desempleo/app_desempleo.py",
        "freq": "Trimestral (03/06/09/12)",
        "mapping": {"tasa_desempleo": "tasa_desempleo"},
        "note": "Escala 0–100 (%). Solo se escribe en cierres de trimestre; demás meses y emergencia EPH quedan NaN.",
    },
    {
        "key": "indec_api_eph",
        "label": "API INDEC — EPH Mercado de Trabajo (2016Q2→hoy)",
        "folder": "indec_api",
        "csv_path": DATA_SCRIPTS_DIR / "indec_api" / "data" / "indec_eph_api_trimestral.csv",
        "cli_args": ["-m", "data_scripts.indec_api.build_eph_api", "--merge-into-eph"],
        "requires_env": "INDEC_API_KEY",
        "app_cmd": "streamlit run data_scripts/indec_api/app_indec.py",
        "freq": "Trimestral (con clave API)",
        "mapping": {},  # Se fusiona directo en indec_eph_desempleo/data/eph_desempleo_trimestral.csv
        "note": "Actualiza 2016-06→hoy sobre EPH histórico (2004-03→2016-03) usando la misma `INDEC_API_KEY` del panel izquierdo.",
    },
]


def _read_dotenv_value(var_name: str) -> str:
    """Lee un valor puntual de `.env` local (si existe) sin requerir dependencias extra."""
    for env_path in (REPO_ROOT / ".env", DATA_SCRIPTS_DIR / ".env"):
        if not env_path.exists():
            continue
        try:
            for raw_line in env_path.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                if k.strip() == var_name:
                    return v.strip().strip('"').strip("'")
        except Exception:
            continue
    return ""


def get_required_env_vars() -> Dict[str, Dict[str, object]]:
    """Devuelve las claves de entorno requeridas por los módulos del registro.

    Formato: `{var_name: {"modules": [labels], "has_env": bool, "value": str}}`.
    """
    reqs: Dict[str, Dict[str, object]] = {}
    for m in MODULES_REGISTRY:
        var_name = m.get("requires_env")
        if not var_name:
            continue
        if var_name not in reqs:
            val = os.environ.get(var_name, "").strip() or _read_dotenv_value(var_name)
            reqs[var_name] = {
                "modules": [],
                "has_env": bool(val),
                "value": val,
            }
        reqs[var_name]["modules"].append(m["label"])  # type: ignore[union-attr]
    return reqs


def inspect_modules_status() -> pd.DataFrame:
    rows = []
    for m in MODULES_REGISTRY:
        p: Path = m["csv_path"]
        exists = p.exists()
        n_rows = 0
        min_ym = "—"
        max_ym = "—"
        mtime = "—"
        if exists:
            try:
                df = pd.read_csv(p)
                n_rows = len(df)
                if "fecha_ym" in df.columns and not df.empty:
                    vals = df["fecha_ym"].dropna().astype(str).str.slice(0, 7)
                    if not vals.empty:
                        min_ym = vals.min()
                        max_ym = vals.max()
                mtime = datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
            except Exception:
                mtime = "error lectura"
        req_env = m.get("requires_env")
        rows.append(
            {
                "key": m["key"],
                "modulo": m["label"],
                "frecuencia": m["freq"],
                "clave_api": f"🔑 {req_env}" if req_env else "—",
                "disponible": "✅" if exists else "⚪ Falta CSV",
                "filas": n_rows,
                "desde": min_ym,
                "hasta": max_ym,
                "actualizado": mtime,
                "columnas_base": ", ".join(m["mapping"].values()) if m["mapping"] else "(manual / API key)",
            }
        )
    return pd.DataFrame(rows)


def load_base_csv(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, sep=None, engine="python")
    df["fecha"] = df["fecha"].astype(str).str.slice(0, 7)
    for col in BASE_COLUMNS:
        if col not in df.columns:
            df[col] = pd.NA
    df = df[BASE_COLUMNS].sort_values("fecha").drop_duplicates(subset=["fecha"], keep="last").reset_index(drop=True)
    return df


def load_module_series(include_partial_current_month: bool = False) -> Tuple[Dict[str, Tuple[pd.Series, str]], List[str]]:
    """Lee todos los CSV de módulos mapeados a columnas de `Base_de_datos.csv`.

    Devuelve `({target_col: (Series index=fecha_ym, fuente_label)}, notas)`.
    """
    out: Dict[str, Tuple[pd.Series, str]] = {}
    notes: List[str] = []
    cur_ym = datetime.today().strftime("%Y-%m")

    for m in MODULES_REGISTRY:
        if not m["mapping"]:
            continue
        p: Path = m["csv_path"]
        if not p.exists():
            notes.append(f"Omitido `{m['label']}`: aún no existe `{p.name}`.")
            continue
        try:
            df = pd.read_csv(p)
        except Exception as exc:
            notes.append(f"Error leyendo `{p.name}`: {exc}")
            continue
        if "fecha_ym" not in df.columns:
            notes.append(f"Omitido `{m['label']}`: falta columna `fecha_ym`.")
            continue

        df["fecha_ym"] = df["fecha_ym"].astype(str).str.slice(0, 7)
        if not include_partial_current_month:
            df = df[df["fecha_ym"] < cur_ym]
        # REM tiene proyecciones futuras (2027-01..): acotar al mes actual para no ensuciar historia
        if m["key"] == "bcra_rem":
            max_rem_ym = cur_ym if include_partial_current_month else str(pd.Period(cur_ym, freq="M") - 1)
            df = df[df["fecha_ym"] <= max_rem_ym]

        df = df.drop_duplicates(subset=["fecha_ym"], keep="last").set_index("fecha_ym").sort_index()

        for src_col, tgt_col in m["mapping"].items():
            if src_col not in df.columns:
                continue
            s = pd.to_numeric(df[src_col], errors="coerce").dropna()
            # Regla estricta trimestral: solo YYYY-03, YYYY-06, YYYY-09, YYYY-12
            if tgt_col in QUARTERLY_COLS:
                s = s[s.index.str.endswith(QUARTER_END_MONTHS)]
            if not s.empty:
                out[tgt_col] = (s, m["key"])

    return out, notes


def consolidate_database(
    base_df: pd.DataFrame,
    module_series: Dict[str, Tuple[pd.Series, str]],
    mode: str = "nuevos_y_revisiones",
    selected_cols: Optional[List[str]] = None,
    clip_to_base_start: bool = True,
    revisable_cols: Optional[List[str]] = None,
    revision_window_months: Optional[int] = 24,
) -> Tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Consolida `module_series` sobre `base_df` sin mutar el DataFrame original.

    Parameters
    ----------
    mode : str
        - `"solo_nuevos"`: solo rellena celdas `NaN` o meses nuevos (no toca ningún dato existente).
        - `"nuevos_y_revisiones"`: rellena `NaN`/nuevos y además actualiza **revisiones oficiales**
          en las columnas de `revisable_cols` dentro de la ventana `revision_window_months`
          (`None` = toda la historia).
        - `"reemplazar_todo"`: reemplaza cualquier celda donde el módulo tenga dato válido.
    clip_to_base_start : bool
        Si True (default), evita agregar meses anteriores a la primera fecha de `base_df`
        (ej. `1997-01..2003-12` de ITCRM o EMBI).
    """
    active_cols = [c for c in module_series if selected_cols is None or c in selected_cols]
    rev_set = set(revisable_cols) if revisable_cols is not None else set(REVISABLE_COLS)
    out = base_df.copy().set_index("fecha")
    min_base_ym = str(out.index.min()) if not out.empty else None
    max_base_ym = str(out.index.max()) if not out.empty else None

    rev_cutoff_ym: Optional[str] = None
    if revision_window_months is not None and revision_window_months > 0 and max_base_ym is not None:
        rev_cutoff_ym = str(pd.Period(max_base_ym, freq="M") - revision_window_months + 1)

    # Agregar filas de meses nuevos presentes en los módulos activos
    all_new_yms = set()
    for col in active_cols:
        s, _ = module_series[col]
        if clip_to_base_start and min_base_ym is not None:
            s = s[s.index >= min_base_ym]
        all_new_yms.update(s.index.tolist())

    missing_yms = sorted(ym for ym in all_new_yms if ym not in out.index)
    if missing_yms:
        add_df = pd.DataFrame(index=missing_yms, columns=out.columns)
        out = pd.concat([out, add_df], axis=0).sort_index()

    diffs: List[dict] = []
    n_new = 0
    n_revised = 0
    n_updated = 0
    n_unchanged = 0

    for col in active_cols:
        s, source_name = module_series[col]
        if clip_to_base_start and min_base_ym is not None:
            s = s[s.index >= min_base_ym]
        is_q = col in QUARTERLY_COLS
        is_rev_col = col in rev_set
        for ym, new_val in s.items():
            if is_q and not ym.endswith(QUARTER_END_MONTHS):
                continue
            if pd.isna(new_val):
                continue
            old_val = out.at[ym, col] if ym in out.index else pd.NA
            old_is_na = pd.isna(old_val)

            if old_is_na:
                out.at[ym, col] = float(new_val)
                n_new += 1
                diffs.append(
                    {
                        "fecha": ym,
                        "columna": col,
                        "frecuencia": "Trimestral" if is_q else "Mensual",
                        "valor_anterior": None,
                        "valor_nuevo": round(float(new_val), 6),
                        "diff_pct": None,
                        "tipo": "Nuevo",
                        "fuente": source_name,
                    }
                )
                continue

            old_f = float(old_val)
            new_f = float(new_val)
            denom = max(abs(old_f), 1.0)
            changed = abs(new_f - old_f) / denom > 1e-5
            in_rev_window = rev_cutoff_ym is None or ym >= rev_cutoff_ym

            if mode == "reemplazar_todo" and changed:
                out.at[ym, col] = new_f
                n_updated += 1
                diffs.append(
                    {
                        "fecha": ym,
                        "columna": col,
                        "frecuencia": "Trimestral" if is_q else "Mensual",
                        "valor_anterior": round(old_f, 6),
                        "valor_nuevo": round(new_f, 6),
                        "diff_pct": round((new_f - old_f) / denom * 100.0, 4),
                        "tipo": "Modificado",
                        "fuente": source_name,
                    }
                )
            elif mode == "nuevos_y_revisiones" and is_rev_col and in_rev_window and changed:
                out.at[ym, col] = new_f
                n_revised += 1
                diffs.append(
                    {
                        "fecha": ym,
                        "columna": col,
                        "frecuencia": "Trimestral" if is_q else "Mensual",
                        "valor_anterior": round(old_f, 6),
                        "valor_nuevo": round(new_f, 6),
                        "diff_pct": round((new_f - old_f) / denom * 100.0, 4),
                        "tipo": "Revisión oficial",
                        "fuente": source_name,
                    }
                )
            else:
                n_unchanged += 1

    # Garantía final: ninguna columna trimestral puede tener valor en meses no-trimestre
    for qcol in QUARTERLY_COLS:
        if qcol in out.columns:
            non_q_mask = ~out.index.astype(str).str.endswith(QUARTER_END_MONTHS)
            out.loc[non_q_mask, qcol] = pd.NA

    out = out.reset_index().rename(columns={"index": "fecha"})
    out = out[BASE_COLUMNS].sort_values("fecha").reset_index(drop=True)
    diff_df = pd.DataFrame(diffs)
    if not diff_df.empty:
        diff_df = diff_df.sort_values(["fecha", "columna"], ascending=[False, True]).reset_index(drop=True)

    summary = {
        "filas_base": len(base_df),
        "filas_final": len(out),
        "meses_nuevos": len(missing_yms),
        "celdas_nuevas": n_new,
        "celdas_revisadas": n_revised,
        "celdas_modificadas": n_updated + n_revised,
        "celdas_sin_cambio": n_unchanged,
    }
    return out, diff_df, summary


def audit_base_coverage(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for col in BASE_COLUMNS:
        if col == "fecha":
            continue
        is_q = col in QUARTERLY_COLS
        s = df[["fecha", col]].dropna()
        bad_q = 0
        if is_q and not s.empty:
            bad_q = int((~s["fecha"].astype(str).str.endswith(QUARTER_END_MONTHS)).sum())
        rows.append(
            {
                "columna": col,
                "frecuencia": "Trimestral" if is_q else "Mensual",
                "obs_validas": len(s),
                "primera_fecha": s["fecha"].iloc[0] if not s.empty else "—",
                "ultima_fecha": s["fecha"].iloc[-1] if not s.empty else "—",
                "check_trimestral": "—" if not is_q else ("OK" if bad_q == 0 else f"⚠️ {bad_q} fuera de trimestre"),
            }
        )
    return pd.DataFrame(rows)


def save_consolidated_outputs(
    df: pd.DataFrame,
    csv_path: Path = OUTPUT_CSV,
    xlsx_path: Path = OUTPUT_XLSX,
) -> Tuple[Path, Path]:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    # Guardar con coma decimal estándar '.' y NaN vacío (exactamente igual que data/Base_de_datos.csv)
    df.to_csv(csv_path, index=False, encoding="utf-8", na_rep="")
    with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Base_de_datos")
        audit_base_coverage(df).to_excel(writer, index=False, sheet_name="Auditoria_Cobertura")
    return csv_path, xlsx_path


def run_module_cli(
    module_key: str,
    log_cb: Optional[Callable[[str], None]] = None,
    extra_env: Optional[Dict[str, str]] = None,
) -> int:
    """Ejecuta el CLI de un módulo individual transmitiendo salida en vivo."""
    spec = next((m for m in MODULES_REGISTRY if m["key"] == module_key), None)
    if spec is None or not spec.get("cli_args"):
        if log_cb:
            log_cb(f"[{module_key}] Sin CLI automático (usar su app individual).")
        return 0
    cmd = [sys.executable] + spec["cli_args"]
    if log_cb:
        log_cb(f"Ejecutando: {' '.join(cmd)}")
    child_env = os.environ.copy()
    child_env["PYTHONUTF8"] = "1"
    child_env["PYTHONIOENCODING"] = "utf-8"
    if extra_env:
        for k, v in extra_env.items():
            if v:
                child_env[k] = v
    proc = subprocess.Popen(
        cmd,
        cwd=str(REPO_ROOT),
        env=child_env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )
    assert proc.stdout is not None
    for line in proc.stdout:
        line_s = line.rstrip()
        if line_s:
            print(line_s, flush=True)
            if log_cb:
                log_cb(line_s)
    return proc.wait()
