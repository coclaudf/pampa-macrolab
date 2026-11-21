"""
Generador, validador y cargador del Diccionario de Datos Maestro (15 series trimestrales)
para PAMPA-MacroLab v3.0 (2020Q1 - 2026Q3), compatible con planillas legacy v2.1.
"""

import os
from typing import Dict, List, Optional
import numpy as np
import pandas as pd

MASTER_COLUMNS: List[str] = [
    "trimestre",
    "pib_total",
    "pib_agro_min",
    "pib_no_transable",
    "pib_industria",
    "ipc_total",
    "ipc_nucleo",
    "ipc_regulados",
    "ipc_bienes",
    "ipc_servicios",
    "tcr",
    "dep_tc",
    "brecha_ccl",
    "tasa_bcra",
    "embi",
    "fisc_primario",
    "tot",
    "salario_real",
    "reservas_netas_var",
    "rin_stock_bn",
    "deuda_pib",
    "m2_real_var",
]

NUMERIC_OBS_COLUMNS: List[str] = MASTER_COLUMNS[1:]

OBS_LABELS: Dict[str, str] = {
    "pib_total": "Crecimiento PIB Total Anual (%)",
    "pib_agro_min": "PIB Primario Exportador Agro/Energía/Minería (%)",
    "pib_no_transable": "PIB Mercado Interno / No Transable (%)",
    "pib_industria": "VAB Industria Manufacturera (% i.a.)",
    "ipc_total": "Inflación Trimestral Anualizada IPC Total (%)",
    "ipc_nucleo": "Inflación Núcleo Anualizada (%)",
    "ipc_regulados": "Inflación Tarifas y Regulados Anualizada (%)",
    "ipc_bienes": "Inflación Bienes (Transables) Anualizada (%)",
    "ipc_servicios": "Inflación Servicios (No Transables) Anualizada (%)",
    "tcr": "Índice Tipo de Cambio Real Multilateral (Eq=100)",
    "dep_tc": "Depreciación Nominal Dólar Oficial Anualizada (%)",
    "brecha_ccl": "Brecha Cambiaria Financiera CCL vs Oficial (%)",
    "tasa_bcra": "Tasa de Política Monetaria BCRA (% TNA)",
    "embi": "Prima de Riesgo Soberano EMBI (pb)",
    "fisc_primario": "Resultado Fiscal Primario (% PIB, +=Superávit)",
    "tot": "Índice de Términos de Intercambio (Base=100)",
    "salario_real": "Variación Interanual Salario Real RIPTE/INDEC (%)",
    "reservas_netas_var": "Variación Trimestral Reservas Netas (USD Miles de Millones)",
    "rin_stock_bn": "Stock Reservas Internacionales Netas — RIN (USD Miles de M)",
    "deuda_pib": "Deuda Pública Bruta Administración Central (% PIB)",
    "m2_real_var": "Variación Interanual M2 Privado Real (% i.a.)",
}

OBS_SHORT_LABELS: Dict[str, str] = {
    "pib_total": "PIB Total (%)",
    "pib_agro_min": "PIB Agro/Minería (%)",
    "pib_no_transable": "PIB No Transable (%)",
    "pib_industria": "PIB Industria (%)",
    "ipc_total": "Inflación Total (%)",
    "ipc_nucleo": "Inflación Núcleo (%)",
    "ipc_regulados": "IPC Regulados (%)",
    "ipc_bienes": "IPC Bienes (%)",
    "ipc_servicios": "IPC Servicios (%)",
    "tcr": "TCR Multilateral (Idx)",
    "dep_tc": "Deprec. TC Oficial (%)",
    "brecha_ccl": "Brecha CCL (%)",
    "tasa_bcra": "Tasa BCRA (% TNA)",
    "embi": "Riesgo País EMBI (pb)",
    "fisc_primario": "Resultado Primario (% PIB)",
    "tot": "Términos Intercambio (Idx)",
    "salario_real": "Salario Real (% i.a.)",
    "reservas_netas_var": "Var. Reservas Netas (USD bn)",
    "rin_stock_bn": "Stock RIN (USD bn)",
    "deuda_pib": "Deuda Bruta (% PIB)",
    "m2_real_var": "M2 Privado Real (% i.a.)",
}

OBS_UNITS: Dict[str, str] = {
    "pib_total": "% a/a",
    "pib_agro_min": "% a/a",
    "pib_no_transable": "% a/a",
    "pib_industria": "% a/a",
    "ipc_total": "% anualiz.",
    "ipc_nucleo": "% anualiz.",
    "ipc_regulados": "% anualiz.",
    "ipc_bienes": "% anualiz.",
    "ipc_servicios": "% anualiz.",
    "tcr": "Índice (100=Eq)",
    "dep_tc": "% anualiz.",
    "brecha_ccl": "%",
    "tasa_bcra": "% TNA",
    "embi": "pb",
    "fisc_primario": "% PIB",
    "tot": "Índice (100=Base)",
    "salario_real": "% a/a",
    "reservas_netas_var": "USD miles de M",
    "rin_stock_bn": "USD miles de M",
    "deuda_pib": "% PIB",
    "m2_real_var": "% a/a",
}

LEGACY_COLUMN_MAP: Dict[str, str] = {
    "crecimiento_pib_anual": "pib_total",
    "inflacion_anualizada": "ipc_total",
    "tcr_indice": "tcr",
    "tasa_politica_tna": "tasa_bcra",
    "riesgo_pais_pb": "embi",
    "resultado_primario_pib": "fisc_primario",
    "terminos_intercambio": "tot",
}


def next_quarters(last_quarter: str, horizon: int) -> List[str]:
    """Genera la secuencia cronológica de trimestres futuros a partir de ej. '2026Q3'."""
    s = str(last_quarter).strip().upper()
    try:
        yr, q = int(s[:4]), int(s[-1])
    except Exception:
        yr, q = 2026, 3

    out: List[str] = []
    cy, cq = yr, q
    for _ in range(horizon):
        cq += 1
        if cq > 4:
            cq = 1
            cy += 1
        out.append(f"{cy}Q{cq}")
    return out


def generate_master_dataset_ar(csv_path: Optional[str] = None) -> pd.DataFrame:
    """
    Genera o carga el dataset maestro de 15 series trimestrales calibrado con la historia
    macroeconómica argentina (por defecto 2020Q1 - último trimestre completo en Base_de_datos.csv).
    Mantiene consistencia contable multisectorial (omega_prim = 0.22) y de IPC.
    """
    data_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
    default_csv = csv_path or os.path.join(data_dir, "dataset_maestro_ar.csv")
    monthly_csv = os.path.join(data_dir, "Base_de_datos.csv")
    if os.path.exists(default_csv):
        try:
            df = pd.read_csv(default_csv)
            if list(df.columns) == MASTER_COLUMNS and len(df) >= 20:
                return df
        except Exception:
            pass
    if os.path.exists(monthly_csv):
        try:
            from data.monthly_bridge import aggregate_monthly_to_quarterly, load_monthly_dataset
            df_m, meta = load_monthly_dataset(monthly_csv)
            df_q, _, _ = aggregate_monthly_to_quarterly(df_m, meta=meta, start_quarter="2020Q1")
            if len(df_q) >= 20:
                return df_q
        except Exception:
            pass

    quarters = [
        f"{y}Q{q}"
        for y in range(2020, 2027)
        for q in range(1, 5)
        if not (y == 2026 and q == 4)
    ]
    T = len(quarters)  # 27 trimestres: 2020Q1 .. 2026Q3

    pib_total = np.array([
        # 2020 (COVID)
        -4.5, -15.0, 10.5, 4.8,
        # 2021 (Rebote post-pandemia)
        8.5, 9.2, 6.8, 5.5,
        # 2022 (Expansión y tensión cambiaria en S2)
        4.8, 5.2, 1.8, -1.2,
        # 2023 (Gran sequía + aceleración nominal)
        0.5, -2.8, -1.5, -2.4,
        # 2024 (Ajuste inicial en Q1-Q2 y recuperación en V desde Q3)
        -5.1, -1.8, 3.4, 4.2,
        # 2025 (Consolidación crecimiento y crédito)
        5.0, 4.6, 3.8, 3.5,
        # 2026Q1 - 2026Q3 (Convergencia hacia crecimiento sostenido)
        3.2, 3.0, 2.8,
    ])[:T]

    # Sector primario exportador (Agro + Vaca Muerta + Minería): sequía 2023 y auge energético 2024-2026
    pib_agro_min = np.array([
        1.2, -2.5, 3.8, 2.5,
        4.2, 5.8, 4.5, 3.6,
        3.2, 4.0, 1.5, -3.5,
        -11.5, -20.5, -9.8, 3.5,
        14.2, 11.0, 7.6, 6.4,
        6.2, 5.8, 5.4, 5.1,
        4.9, 4.7, 4.5,
    ])[:T]

    # Consistencia agregada: pib_total = 0.22 * pib_agro_min + 0.78 * pib_no_transable
    pib_no_transable = np.round((pib_total - 0.22 * pib_agro_min) / 0.78, 2)

    ipc_total = np.array([
        42.0, 36.0, 38.0, 45.0,
        48.0, 50.0, 52.0, 51.0,
        60.0, 72.0, 88.0, 95.0,
        108.0, 125.0, 150.0, 210.0,
        180.0, 75.0, 48.0, 36.0,
        28.0, 24.0, 21.0, 19.5,
        18.5, 17.8, 17.2,
    ])[:T]

    # Tarifas y regulados: atraso 2020-2022, sinceramiento 2024Q1-Q3, convergencia 2025-2026
    ipc_regulados = np.array([
        24.0, 18.0, 20.0, 26.0,
        30.0, 34.0, 35.0, 32.0,
        42.0, 55.0, 72.0, 84.0,
        96.0, 115.0, 138.0, 235.0,
        252.0, 128.0, 68.0, 46.0,
        34.0, 28.0, 24.0, 21.5,
        20.0, 19.0, 18.4,
    ])[:T]

    # Consistencia IPC: ipc_total = 0.80 * ipc_nucleo + 0.20 * ipc_regulados
    ipc_nucleo = np.round((ipc_total - 0.20 * ipc_regulados) / 0.80, 2)

    tcr = np.array([
        115.0, 112.0, 110.0, 108.0,
        106.0, 104.0, 101.0, 98.0,
        95.0, 92.0, 89.0, 91.0,
        88.0, 86.0, 92.0, 128.0,
        112.0, 98.0, 95.0, 94.0,
        96.0, 97.5, 98.5, 99.0,
        99.5, 100.2, 100.5,
    ])[:T]

    brecha_ccl = np.array([
        34.0, 72.0, 92.0, 112.0,
        78.0, 74.0, 84.0, 98.0,
        92.0, 96.0, 132.0, 108.0,
        114.0, 122.0, 148.0, 62.0,
        24.0, 28.0, 31.0, 16.0,
        14.0, 12.5, 11.0, 9.8,
        9.0, 8.2, 7.5,
    ])[:T]

    tasa_bcra = np.array([
        38.0, 38.0, 38.0, 38.0,
        38.0, 38.0, 40.0, 42.0,
        47.0, 55.0, 72.0, 75.0,
        78.0, 97.0, 118.0, 110.0,
        80.0, 45.0, 40.0, 35.0,
        31.0, 28.0, 25.0, 23.5,
        22.5, 22.0, 21.5,
    ])[:T]

    embi = np.array([
        2800.0, 2500.0, 1350.0, 1400.0,
        1550.0, 1600.0, 1650.0, 1750.0,
        1800.0, 2100.0, 2400.0, 2200.0,
        2300.0, 2250.0, 2150.0, 1900.0,
        1550.0, 1380.0, 1150.0, 880.0,
        760.0, 710.0, 680.0, 660.0,
        640.0, 625.0, 615.0,
    ])[:T]

    fisc_primario = np.array([
        -3.5, -6.2, -4.8, -4.2,
        -2.5, -2.0, -2.8, -3.1,
        -1.9, -2.2, -2.4, -2.4,
        -2.6, -2.9, -2.8, -3.2,
        1.8, 1.6, 1.5, 1.5,
        1.4, 1.5, 1.3, 1.4,
        1.3, 1.3, 1.4,
    ])[:T]

    tot = np.array([
        96.5, 94.2, 98.5, 103.0,
        108.5, 111.0, 109.5, 108.0,
        112.5, 114.0, 109.0, 106.5,
        104.5, 101.8, 100.5, 99.8,
        99.2, 100.4, 100.8, 101.2,
        101.5, 101.8, 102.0, 102.1,
        102.2, 102.4, 102.5,
    ])[:T]

    salario_real = np.array([
        -1.8, -5.4, -3.2, -2.6,
        -0.8, 1.2, 2.4, 2.1,
        1.4, 0.5, -2.4, -3.1,
        -2.2, -3.8, -5.6, -11.8,
        -16.4, -8.5, -2.1, 2.4,
        4.8, 4.5, 3.6, 3.1,
        2.7, 2.3, 2.0,
    ])[:T]

    reservas_netas_var = np.array([
        -1.1, -1.8, -2.6, -1.9,
        0.9, 2.4, -0.8, -1.7,
        0.4, 1.1, -1.6, 2.2,
        -3.6, -4.9, -2.8, -2.2,
        5.6, 3.4, -1.2, 2.6,
        2.1, 2.8, 0.7, 1.7,
        1.4, 1.9, 1.1,
    ])[:T]

    return pd.DataFrame({
        "trimestre": quarters,
        "pib_total": pib_total,
        "pib_agro_min": pib_agro_min,
        "pib_no_transable": pib_no_transable,
        "pib_industria": np.round(0.85 * pib_no_transable, 2),
        "ipc_total": ipc_total,
        "ipc_nucleo": ipc_nucleo,
        "ipc_regulados": ipc_regulados,
        "ipc_bienes": np.round(1.02 * ipc_nucleo, 2),
        "ipc_servicios": np.round(0.98 * ipc_nucleo, 2),
        "tcr": tcr,
        "dep_tc": np.round(ipc_total, 2),
        "brecha_ccl": brecha_ccl,
        "tasa_bcra": tasa_bcra,
        "embi": embi,
        "fisc_primario": fisc_primario,
        "tot": tot,
        "salario_real": salario_real,
        "reservas_netas_var": reservas_netas_var,
        "rin_stock_bn": np.round(np.cumsum(reservas_netas_var) + 6.0, 2),
        "deuda_pib": np.full(T, 75.0),
        "m2_real_var": np.round(0.6 * pib_total, 2),
    })


def normalize_uploaded_dataset(df_raw: pd.DataFrame, start_quarter: Optional[str] = "2020Q1") -> pd.DataFrame:
    """
    Normaliza cualquier CSV/Excel cargado por el usuario al contrato de columnas
    de `dataset_maestro_ar.csv`. Soporta formato maestro v3.0+, planillas legacy v2.1
    y la base mensual `Base_de_datos.csv` (`fecha`, `ipc_m`, `tasa_badlar`, etc.).
    """
    from data.monthly_bridge import aggregate_monthly_to_quarterly, is_monthly_schema, load_monthly_dataset

    if is_monthly_schema(df_raw):
        df_m, meta = load_monthly_dataset(df_raw)
        df_q, _, _ = aggregate_monthly_to_quarterly(
            df_m,
            meta=meta,
            start_quarter=start_quarter,
            include_partial_quarter=False,
            fill_formulas=True,
            fill_emae_bridge=True,
        )
        return df_q

    df = df_raw.copy()
    df.columns = [str(c).strip() for c in df.columns]

    # Renombrar columnas legacy v2.1 si están presentes
    for old_col, new_col in LEGACY_COLUMN_MAP.items():
        if old_col in df.columns and new_col not in df.columns:
            df[new_col] = df[old_col]

    if "trimestre" not in df.columns:
        raise ValueError(
            "El archivo de datos debe contener la columna 'trimestre' (ej. 2024Q1) "
            "o el esquema mensual ('fecha', 'ipc_m', 'tasa_badlar', 'tcr')."
        )

    df = df.dropna(subset=["trimestre"]).reset_index(drop=True)
    df["trimestre"] = df["trimestre"].astype(str).str.strip()

    # Completar columnas faltantes de manera consistente si provienen de un CSV reducido
    base_ref = generate_master_dataset_ar().set_index("trimestre")

    if "pib_total" not in df.columns:
        df["pib_total"] = 2.4
    if "pib_agro_min" not in df.columns:
        df["pib_agro_min"] = [
            float(base_ref.loc[q, "pib_agro_min"]) if q in base_ref.index else float(y)
            for q, y in zip(df["trimestre"], df["pib_total"])
        ]
    if "pib_no_transable" not in df.columns:
        df["pib_no_transable"] = np.round((df["pib_total"] - 0.22 * df["pib_agro_min"]) / 0.78, 2)
    if "pib_industria" not in df.columns:
        df["pib_industria"] = [
            float(base_ref.loc[q, "pib_industria"]) if q in base_ref.index else float(y_nt)
            for q, y_nt in zip(df["trimestre"], df["pib_no_transable"])
        ]

    if "ipc_total" not in df.columns:
        df["ipc_total"] = 18.0
    if "ipc_regulados" not in df.columns:
        df["ipc_regulados"] = [
            float(base_ref.loc[q, "ipc_regulados"]) if q in base_ref.index else float(pi)
            for q, pi in zip(df["trimestre"], df["ipc_total"])
        ]
    if "ipc_nucleo" not in df.columns:
        df["ipc_nucleo"] = np.round((df["ipc_total"] - 0.20 * df["ipc_regulados"]) / 0.80, 2)
    if "ipc_bienes" not in df.columns:
        df["ipc_bienes"] = [
            float(base_ref.loc[q, "ipc_bienes"]) if q in base_ref.index else float(pi)
            for q, pi in zip(df["trimestre"], df["ipc_nucleo"])
        ]
    if "ipc_servicios" not in df.columns:
        df["ipc_servicios"] = [
            float(base_ref.loc[q, "ipc_servicios"]) if q in base_ref.index else float(pi)
            for q, pi in zip(df["trimestre"], df["ipc_nucleo"])
        ]

    if "dep_tc" not in df.columns:
        df["dep_tc"] = [
            float(base_ref.loc[q, "dep_tc"]) if q in base_ref.index and "dep_tc" in base_ref.columns else float(pi)
            for q, pi in zip(df["trimestre"], df["ipc_total"])
        ]

    defaults_fallback = {
        "tcr": 100.0,
        "brecha_ccl": 10.0,
        "tasa_bcra": 22.0,
        "embi": 650.0,
        "fisc_primario": 1.2,
        "tot": 100.0,
        "salario_real": 1.5,
        "reservas_netas_var": 0.8,
        "rin_stock_bn": 5.0,
        "deuda_pib": 75.0,
        "m2_real_var": 0.0,
    }
    for col, fallback_val in defaults_fallback.items():
        if col not in df.columns:
            df[col] = [
                float(base_ref.loc[q, col]) if q in base_ref.index else fallback_val
                for q in df["trimestre"]
            ]

    for col in NUMERIC_OBS_COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    return df[MASTER_COLUMNS]


def load_extended_quarterly_from_monthly(
    start_quarter: str = "2005Q1",
    monthly_path: Optional[str] = None,
) -> pd.DataFrame:
    """
    Construye el dataset trimestral de 15 columnas desde la base mensual `Base_de_datos.csv`
    a partir de cualquier trimestre inicial (ej. `'2005Q1'`, `'2016Q1'`, `'2020Q1'`).
    """
    from data.monthly_bridge import aggregate_monthly_to_quarterly, load_monthly_dataset

    m_path = monthly_path or os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "data",
        "Base_de_datos.csv",
    )
    df_m, meta = load_monthly_dataset(m_path)
    df_q, _, _ = aggregate_monthly_to_quarterly(
        df_m,
        meta=meta,
        start_quarter=start_quarter,
        include_partial_quarter=False,
        fill_formulas=True,
        fill_emae_bridge=True,
    )
    return df_q


def load_or_create_master_dataset(
    csv_path: str = os.path.join("data", "dataset_maestro_ar.csv"),
    monthly_path: Optional[str] = None,
    start_quarter: str = "2020Q1",
) -> pd.DataFrame:
    """
    Carga `dataset_maestro_ar.csv` o lo sincroniza automáticamente desde `Base_de_datos.csv`
    si la base mensual fue actualizada recientemente o si el CSV maestro aún no existe.
    """
    os.makedirs(os.path.dirname(csv_path) or ".", exist_ok=True)
    m_path = monthly_path or os.path.join(
        os.path.dirname(os.path.abspath(csv_path)),
        "Base_de_datos.csv",
    )

    if os.path.exists(m_path):
        need_sync = not os.path.exists(csv_path)
        if not need_sync:
            try:
                if os.path.getmtime(m_path) > os.path.getmtime(csv_path):
                    need_sync = True
            except OSError:
                pass
        if need_sync:
            try:
                from data.monthly_bridge import sync_master_from_monthly
                df_synced, _ = sync_master_from_monthly(
                    monthly_path=m_path,
                    master_csv_path=csv_path,
                    start_quarter=start_quarter,
                )
                return df_synced
            except Exception:
                pass

    if os.path.exists(csv_path):
        try:
            df = pd.read_csv(csv_path)
            df_norm = normalize_uploaded_dataset(df)
            if list(df.columns) != MASTER_COLUMNS:
                df_norm.to_csv(csv_path, index=False, encoding="utf-8")
            return df_norm
        except Exception:
            pass
    df_master = generate_master_dataset_ar(csv_path)
    df_master.to_csv(csv_path, index=False, encoding="utf-8")
    return df_master
