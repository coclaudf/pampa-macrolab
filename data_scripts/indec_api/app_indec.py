"""App Streamlit local para consultar y descargar series de `https://api.indec.gob.ar`.

Ejecución desde la raíz del repo `pampa-macrolab`:
    streamlit run data_scripts/indec_api/app_indec.py

Seguridad:
- La clave `INDEC_API_KEY` se ingresa en un campo contraseña (o se lee de tu `.env` local).
- Nunca se guarda en disco desde esta app ni se sube a GitHub.
"""

from __future__ import annotations

import io
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

_THIS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _THIS_DIR.parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from data_scripts.indec_api.build_indec import (  # noqa: E402
    add_fecha_ym,
    build_year_filters,
    load_existing_table,
    merge_tables,
    save_table,
)
from data_scripts.indec_api.config import (  # noqa: E402
    DATASETS,
    DEFAULT_HEADER_MODES,
)
from data_scripts.indec_api.download import (  # noqa: E402
    fetch_catalog,
    fetch_dataset_rows,
    resolve_api_key,
    test_connection,
)

st.set_page_config(
    page_title="API INDEC — PAMPA MacroLab",
    page_icon="📊",
    layout="wide",
)


def _df_to_excel_bytes(df: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="INDEC_Datos")
    return buf.getvalue()


if "indec_df" not in st.session_state:
    st.session_state["indec_df"] = pd.DataFrame()
if "indec_slug" not in st.session_state:
    st.session_state["indec_slug"] = "ipc_nacional"
if "indec_catalog" not in st.session_state:
    st.session_state["indec_catalog"] = None

# ---------------------------------------------------------------------------
# Sidebar: Autenticación y selección de dataset
# ---------------------------------------------------------------------------
with st.sidebar:
    st.title("📊 API INDEC")
    st.caption("`data_scripts/indec_api`")

    env_key = resolve_api_key()
    api_key_in = st.text_input(
        "INDEC_API_KEY",
        value="",
        type="password",
        placeholder="Cargada desde .env" if env_key else "Pegá tu clave aquí",
        help="No se guarda en disco ni en git. Si ya definiste INDEC_API_KEY en tu `.env` local, podés dejar este campo vacío.",
    )
    active_key = api_key_in.strip() or env_key
    if active_key:
        st.success("Clave detectada en sesión/entorno.")
    else:
        st.info("Ingresá tu clave para consultar `/v1/{slug}`.")

    header_mode = st.selectbox("Modo de autenticación HTTP", options=DEFAULT_HEADER_MODES)

    st.divider()
    slug = st.selectbox(
        "Dataset prioritario",
        options=list(DATASETS.keys()),
        format_func=lambda k: DATASETS[k]["label"],
    )
    meta = DATASETS[slug]
    st.caption(f"Inicio oficial: **{meta['start_ym']}**")
    st.caption(f"Mapea a: `{', '.join(meta['maps_to'])}`")
    if meta.get("note"):
        st.warning(meta["note"])

# ---------------------------------------------------------------------------
# Main UI
# ---------------------------------------------------------------------------
st.title("Extractor API-INDEC — PAMPA MacroLab")
st.markdown(
    "Consulta los endpoints PostgREST de **`https://api.indec.gob.ar/v1/{slug}`** en modo "
    "**incremental (por año/rango)** o **completo**, con vista previa y exportación Excel/CSV. "
    "Nota: `indice_salarios` se descarga **aparte** de `salarios_nominal` (**RIPTE**)."
)

tab_dl, tab_view, tab_cat = st.tabs(
    [
        "⚡ Probar y Descargar",
        "📈 Datos Locales y Exportar",
        "📚 Catálogo Público (20 datasets)",
    ]
)

with tab_dl:
    st.subheader(f"Dataset activo: `{slug}`")
    col_t1, col_t2 = st.columns([1, 2])
    with col_t1:
        if st.button("🔌 Probar conexión (5 filas)", width="stretch"):
            try:
                with st.spinner("Probando clave y endpoint..."):
                    sample = test_connection(slug=slug, api_key=active_key, header_mode=header_mode)
                sample = add_fecha_ym(sample)
                st.session_state["indec_df"] = sample
                st.session_state["indec_slug"] = slug
                st.success(f"Conexión OK. Columnas: {', '.join(sample.columns)}")
            except Exception as exc:
                st.error(f"Error: {exc}")

    st.divider()
    st.subheader("Descarga incremental o completa")
    mode = st.radio(
        "Modo",
        ["Solo años recientes (incremental)", "Descarga completa"],
        horizontal=True,
    )
    c1, c2, c3 = st.columns(3)
    cur_yr = datetime.today().year
    if mode == "Solo años recientes (incremental)":
        yr_from = int(c1.number_input("Año desde", min_value=2004, max_value=cur_yr, value=cur_yr))
        yr_to = int(c2.number_input("Año hasta", min_value=2004, max_value=cur_yr, value=cur_yr))
    else:
        yr_from, yr_to = None, None
        c1.caption("Se descargará desde el inicio oficial del dataset.")

    max_rows_raw = int(
        c3.number_input(
            "Límite de filas (0 = sin límite)",
            min_value=0,
            max_value=500000,
            value=5000 if mode.startswith("Solo") else 0,
            step=1000,
        )
    )
    extra_filter = st.text_input(
        "Filtros PostgREST opcionales (ej. `region=eq.Nacional&nivel=eq.0`)",
        value="",
        help="Opcional: se envía como query string directo a PostgREST para bajar solo las filas que necesitás.",
    )

    if st.button("🚀 Descargar desde API-INDEC", type="primary"):
        try:
            filters = build_year_filters(yr_from, yr_to)
            if extra_filter.strip():
                for part in extra_filter.strip().split("&"):
                    if "=" in part:
                        k, v = part.split("=", 1)
                        filters[k.strip()] = v.strip()
            with st.spinner(f"Descargando `{slug}`..."):
                df_dl = fetch_dataset_rows(
                    slug=slug,
                    api_key=active_key,
                    header_mode=header_mode,
                    filters=filters,
                    max_rows=(None if max_rows_raw == 0 else max_rows_raw),
                )
                df_dl = add_fecha_ym(df_dl)
            st.session_state["indec_df"] = df_dl
            st.session_state["indec_slug"] = slug
            st.success(f"Descargadas **{len(df_dl):,}** filas.")
        except Exception as exc:
            st.error(f"Error descargando `{slug}`: {exc}")

    df_cur = st.session_state["indec_df"]
    if not df_cur.empty and st.session_state["indec_slug"] == slug:
        st.dataframe(df_cur.head(50), hide_index=True, width="stretch")
        b1, b2, b3 = st.columns(3)
        if b1.button("💾 Fusionar y guardar en `data/`", type="primary", width="stretch"):
            existing = load_existing_table(meta["output_xlsx"])
            merged = merge_tables(existing, df_cur)
            xlsx_p, csv_p = save_table(merged, meta["output_xlsx"], meta["output_csv"])
            st.success(f"Guardado: `{xlsx_p.name}` ({len(merged):,} filas) y `{csv_p.name}`.")
        b2.download_button(
            "📥 Descargar Excel (.xlsx)",
            data=_df_to_excel_bytes(df_cur),
            file_name=f"indec_{slug}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch",
        )
        b3.download_button(
            "📄 Descargar CSV (.csv)",
            data=df_cur.to_csv(index=False).encode("utf-8"),
            file_name=f"indec_{slug}.csv",
            mime="text/csv",
            width="stretch",
        )

with tab_view:
    st.subheader(f"Archivo local guardado para `{slug}`")
    local_df = load_existing_table(meta["output_xlsx"])
    if local_df.empty:
        st.info(f"Todavía no hay datos guardados en `{meta['output_xlsx'].name}`.")
    else:
        st.metric("Filas guardadas", f"{len(local_df):,}")
        if "fecha_ym" in local_df.columns:
            st.caption(f"Rango: **{local_df['fecha_ym'].min()}** → **{local_df['fecha_ym'].max()}**")
        st.dataframe(local_df.tail(100).iloc[::-1], hide_index=True, width="stretch")

with tab_cat:
    st.subheader("Catálogo público de `api.indec.gob.ar` (no requiere clave)")
    if st.button("🔄 Cargar catálogo en vivo"):
        try:
            with st.spinner("Consultando /api/datasets..."):
                st.session_state["indec_catalog"] = fetch_catalog()
        except Exception as exc:
            st.error(f"Error consultando catálogo: {exc}")

    cat = st.session_state["indec_catalog"]
    if cat:
        rows = [
            {
                "slug": it.get("slug"),
                "nombre": it.get("name"),
                "area": it.get("area"),
                "columnas": it.get("columnCount"),
            }
            for it in cat
        ]
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    else:
        st.info("Tocá **Cargar catálogo en vivo** para listar los 20 datasets disponibles.")
