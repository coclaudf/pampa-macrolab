"""Lanzador unificado y consolidador seguro de `Base_de_datos.csv` — PAMPA MacroLab.

Ejecución desde la raíz del repo `pampa-macrolab`:
    streamlit run data_scripts/app_hub.py

Principios de diseño:
1. NO modifica ninguno de los 11 scripts individuales.
2. NO encadena acciones:
   - Paso 1 (Pestaña 1): ejecutar los módulos de extracción seleccionados.
   - Paso 2 (Pestaña 2): previsualizar el diff y elegir si SOLO agregar datos nuevos
     o REEMPLAZAR todo lo disponible.
   - Paso 3 (Pestaña 2, botón separado): generar `data_scripts/output/Base_de_datos_actualizada.csv`
     (y `.xlsx`) para que vos lo copies y pegues en la carpeta del modelo DSGE.
3. Respeta estrictamente la diferencia entre series **mensuales** y **trimestrales**
   (`pib_corriente`, `pib_total`, `pib_agro_min`, `pib_no_transable`, `pib_industria`),
   conservando `NaN` en los meses intermedios.
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

_THIS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _THIS_DIR.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from data_scripts.consolidator import (  # noqa: E402
    DEFAULT_BASE_CSV,
    MODULES_REGISTRY,
    OUTPUT_CSV,
    OUTPUT_XLSX,
    REVISABLE_COLS,
    WORK_BASE_CSV,
    audit_base_coverage,
    consolidate_database,
    get_required_env_vars,
    inspect_modules_status,
    load_base_csv,
    load_module_series,
    run_module_cli,
    save_consolidated_outputs,
)

st.set_page_config(
    page_title="Hub de Datos Macro — PAMPA MacroLab",
    page_icon="🧰",
    layout="wide",
)


def _df_to_excel_bytes(df: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Base_de_datos")
        audit_base_coverage(df).to_excel(writer, index=False, sheet_name="Auditoria_Cobertura")
    return buf.getvalue()


if "hub_merged" not in st.session_state:
    st.session_state["hub_merged"] = None
if "hub_diff" not in st.session_state:
    st.session_state["hub_diff"] = None
if "hub_summary" not in st.session_state:
    st.session_state["hub_summary"] = None
if "hub_notes" not in st.session_state:
    st.session_state["hub_notes"] = []
if "hub_last_run_log" not in st.session_state:
    st.session_state["hub_last_run_log"] = []
if "hub_last_run_title" not in st.session_state:
    st.session_state["hub_last_run_title"] = None

# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
req_env_info = get_required_env_vars()
env_keys: dict[str, str] = {}

with st.sidebar:
    st.title("🧰 Hub de Datos")
    st.caption("PAMPA-MacroLab · `data_scripts/app_hub.py`")
    st.markdown(
        "**Flujo seguro en pasos separados:**\n"
        "1. Barrer los módulos que quieras.\n"
        "2. Previsualizar diff contra tu `Base_de_datos.csv`.\n"
        "3. Generar el archivo en `data_scripts/output/` y copiarlo a tu DSGE."
    )
    if req_env_info:
        st.divider()
        st.subheader("🔑 Claves de API detectadas")
        st.caption("Solo viven en memoria durante esta sesión (nunca se guardan en disco ni en git).")
        for var_name, meta in req_env_info.items():
            mods_txt = ", ".join(meta["modules"])  # type: ignore[arg-type]
            default_val = str(meta["value"])
            entered = st.text_input(
                var_name,
                value="",
                type="password",
                placeholder="Cargada desde entorno / .env" if default_val else "Pegá tu clave aquí",
                help=f"Requerida por: {mods_txt}",
                key=f"hub_env_{var_name}",
            )
            env_keys[var_name] = entered.strip() or default_val
            if env_keys[var_name]:
                st.caption(f"✅ `{var_name}` lista para usar.")
            else:
                st.caption(f"⚪ `{var_name}` sin cargar (el módulo se omitirá si no la ingresás).")
    st.divider()
    st.info("`data/Base_de_datos.csv` **nunca** se sobreescribe automáticamente desde este hub.")

# ---------------------------------------------------------------------------
# Main Header & Tabs
# ---------------------------------------------------------------------------
st.title("Hub Unificado de Actualización Macroeconómica")
st.markdown(
    "Orquesta los módulos de `data_scripts/` sin modificarlos y genera una copia actualizada de "
    "**`Base_de_datos.csv`** respetando series **mensuales** y **trimestrales (`NaN` intermedios)**."
)

tab_run, tab_merge, tab_audit = st.tabs(
    [
        "🚀 1. Barrido de Módulos",
        "🧩 2. Consolidar Base_de_datos",
        "✅ 3. Auditoría de Cobertura",
    ]
)

# ---------------------------------------------------------------------------
# TAB 1: Barrido de Módulos (acción independiente)
# ---------------------------------------------------------------------------
with tab_run:
    st.subheader("Estado actual de los archivos generados por cada módulo")
    status_df = inspect_modules_status()
    st.dataframe(status_df.drop(columns=["key"]), hide_index=True, width="stretch")

    st.divider()
    st.subheader("Ejecutar actualización de módulos (opcional, paso separado)")
    runnable = [m for m in MODULES_REGISTRY if m.get("cli_args")]
    default_sel = [
        m["key"]
        for m in runnable
        if m["key"] not in ("resultado_primario_mecon",)
        and (not m.get("requires_env") or bool(env_keys.get(m["requires_env"])))
    ]
    chosen_keys = st.multiselect(
        "Módulos a ejecutar por CLI",
        options=[m["key"] for m in runnable],
        default=default_sel,
        format_func=lambda k: (
            f"{m['label']} (🔑 {m['requires_env']})"
            if (m := next(x for x in runnable if x["key"] == k)).get("requires_env")
            else m["label"]
        ),
        help=(
            "MECON se deja desmarcado por defecto porque puede demorar. "
            "Los módulos con clave API (ej. INDEC IPC) se marcan automáticamente cuando cargás su clave en el panel izquierdo."
        ),
    )

    if st.button("▶️ Ejecutar módulos seleccionados (no toca Base_de_datos.csv)", type="primary"):
        if not chosen_keys:
            st.warning("Seleccioná al menos un módulo.")
        else:
            run_logs: list[str] = []
            with st.status(f"Ejecutando {len(chosen_keys)} módulo(s)...", expanded=True) as status:
                ok_cnt = 0
                for key in chosen_keys:
                    spec = next(m for m in runnable if m["key"] == key)
                    label = spec["label"]
                    req_env = spec.get("requires_env")
                    hdr = f"=== {label} ==="
                    status.write(f"**{hdr}**")
                    run_logs.append(hdr)
                    if req_env and not env_keys.get(req_env):
                        msg = f"⏭️ Omitido: falta `{req_env}` en el panel izquierdo."
                        status.write(msg)
                        run_logs.append(msg)
                        continue
                    extra_env = {req_env: env_keys[req_env]} if req_env else None

                    def _cb(line: str, _logs: list[str] = run_logs) -> None:
                        _logs.append(line)
                        status.write(f"`{line}`")

                    rc = run_module_cli(key, log_cb=_cb, extra_env=extra_env)
                    if rc == 0:
                        ok_cnt += 1
                    else:
                        err_msg = f"⚠️ `{key}` terminó con código {rc}"
                        status.write(err_msg)
                        run_logs.append(err_msg)
                summary_title = f"Último barrido: {ok_cnt}/{len(chosen_keys)} OK."
                st.session_state["hub_last_run_log"] = run_logs
                st.session_state["hub_last_run_title"] = summary_title
                status.update(
                    label=summary_title,
                    state="complete" if ok_cnt == len(chosen_keys) else "error",
                )
            st.rerun()

    if st.session_state.get("hub_last_run_log"):
        has_err = any("⚠️" in l or "Error" in l or "Traceback" in l or "HTTP " in l for l in st.session_state["hub_last_run_log"])
        with st.expander(f"📋 Log del último barrido — {st.session_state.get('hub_last_run_title') or ''}", expanded=has_err):
            st.code("\n".join(st.session_state["hub_last_run_log"]), language="text")

    with st.expander("Comandos para abrir cada app individual (Streamlit)"):
        cmds = "\n".join(f"# {m['label']}\n{m['app_cmd']}" for m in MODULES_REGISTRY if m["key"] != "bcra_rem")
        st.code(cmds, language="powershell")

# ---------------------------------------------------------------------------
# TAB 2: Consolidar Base_de_datos (acción independiente)
# ---------------------------------------------------------------------------
with tab_merge:
    st.subheader("Paso 2A — Elegir la base de datos de referencia")
    source_opts = []
    if WORK_BASE_CSV.exists():
        source_opts.append("Copia de trabajo (data_scripts/Base_de_datos_trabajo.csv)")
    if DEFAULT_BASE_CSV.exists():
        source_opts.append("Base actual del repo — solo lectura (data/Base_de_datos.csv)")
    source_opts.append("Subir mi propio Base_de_datos.csv")

    base_choice = st.radio("Origen de la base a actualizar", options=source_opts, horizontal=True)
    base_df = pd.DataFrame()
    if base_choice.startswith("Subir"):
        up = st.file_uploader("Subir Base_de_datos.csv", type=["csv"])
        if up is not None:
            base_df = load_base_csv(up)
    elif "Copia de trabajo" in base_choice:
        base_df = load_base_csv(WORK_BASE_CSV)
    else:
        base_df = load_base_csv(DEFAULT_BASE_CSV)

    if not base_df.empty:
        st.caption(
            f"Base cargada: **{len(base_df)} meses** (`{base_df['fecha'].iloc[0]}` → `{base_df['fecha'].iloc[-1]}`) "
            f"· **{len(base_df.columns) - 1} series**."
        )

    st.divider()
    st.subheader("Paso 2B — Configurar reglas de actualización")
    c_mode, c_opt = st.columns([2, 2])
    with c_mode:
        merge_mode_label = st.radio(
            "¿Qué hacer con los datos existentes?",
            options=[
                "Solo nuevos + actualizar revisiones oficiales (recomendado)",
                "Solo agregar datos nuevos / completar huecos (conservador)",
                "Reemplazar todos los valores disponibles desde los módulos",
            ],
        )
        if merge_mode_label.startswith("Solo nuevos +"):
            merge_mode = "nuevos_y_revisiones"
        elif merge_mode_label.startswith("Solo agregar"):
            merge_mode = "solo_nuevos"
        else:
            merge_mode = "reemplazar_todo"
    with c_opt:
        include_partial = st.checkbox(
            "Incluir mes en curso (parcial)",
            value=False,
            help="Si está desmarcado, ignora el mes calendario actual para no mezclar datos incompletos en la base DSGE.",
        )
        clip_start = st.checkbox(
            "Respetar fecha de inicio de la base (no agregar pre-2004)",
            value=True,
            help="Evita agregar meses anteriores a la primera fecha de tu Base_de_datos.csv (ej. 1997-2003 de ITCRM/EMBI).",
        )

    available_series, load_notes = load_module_series(include_partial_current_month=include_partial)
    selected_cols = st.multiselect(
        "Series a incluir en la consolidación",
        options=sorted(available_series.keys()),
        default=sorted(available_series.keys()),
    )

    rev_cols_sel = sorted(c for c in REVISABLE_COLS if c in available_series)
    rev_window_months = 24
    if merge_mode == "nuevos_y_revisiones":
        rc1, rc2 = st.columns([2, 1])
        with rc1:
            rev_cols_sel = st.multiselect(
                "Series habilitadas para revisión retroactiva",
                options=sorted(available_series.keys()),
                default=sorted(c for c in REVISABLE_COLS if c in available_series),
                help="Las series que el organismo reprocesa hacia atrás (PIB, EMAE, IPI, Deuda, ToT, Fiscal).",
            )
        with rc2:
            win_lbl = st.selectbox(
                "Ventana de revisión hacia atrás",
                options=["Últimos 12 meses", "Últimos 24 meses", "Últimos 36 meses", "Toda la historia"],
                index=1,
            )
            rev_window_months = {
                "Últimos 12 meses": 12,
                "Últimos 24 meses": 24,
                "Últimos 36 meses": 36,
                "Toda la historia": None,
            }[win_lbl]

    if load_notes:
        with st.expander(f"Avisos de fuentes disponibles ({len(load_notes)})"):
            for n in load_notes:
                st.info(n)

    if st.button("🔍 Previsualizar cambios (no guarda ningún archivo)", type="primary"):
        if base_df.empty:
            st.error("Primero cargá o seleccioná una base de referencia.")
        else:
            merged_df, diff_df, summary = consolidate_database(
                base_df=base_df,
                module_series=available_series,
                mode=merge_mode,
                selected_cols=selected_cols,
                clip_to_base_start=clip_start,
                revisable_cols=rev_cols_sel,
                revision_window_months=rev_window_months,
            )
            st.session_state["hub_merged"] = merged_df
            st.session_state["hub_diff"] = diff_df
            st.session_state["hub_summary"] = summary
            st.session_state["hub_notes"] = load_notes

    summary = st.session_state["hub_summary"]
    merged_df = st.session_state["hub_merged"]
    diff_df = st.session_state["hub_diff"]

    if summary is not None and merged_df is not None:
        st.divider()
        st.subheader("Vista previa del impacto")
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Meses nuevos agregados", summary["meses_nuevos"])
        m2.metric("Celdas nuevas (eran NaN)", summary["celdas_nuevas"])
        m3.metric("Celdas modificadas", summary["celdas_modificadas"])
        m4.metric("Celdas sin cambio", summary["celdas_sin_cambio"])

        if diff_df is not None and not diff_df.empty:
            st.markdown("**Detalle de celdas agregadas / modificadas:**")
            st.dataframe(diff_df, hide_index=True, width="stretch")
        else:
            st.success("La base ya está al día respecto a los módulos seleccionados.")

        with st.expander("Ver últimos 12 meses de la base resultante"):
            st.dataframe(merged_df.tail(12).iloc[::-1], hide_index=True, width="stretch")

        st.divider()
        st.subheader("Paso 2C — Generar archivo listo para copiar y pegar")
        b1, b2, b3 = st.columns(3)
        if b1.button("💾 Guardar en data_scripts/output/", type="primary", width="stretch"):
            csv_p, xlsx_p = save_consolidated_outputs(merged_df)
            st.success(
                f"Listo para copiar y pegar:\n- `{csv_p}`\n- `{xlsx_p}`\n"
                "(Tu `data/Base_de_datos.csv` original **no** fue modificado.)"
            )
        b2.download_button(
            "📥 Descargar Base_de_datos.csv",
            data=merged_df.to_csv(index=False, na_rep="").encode("utf-8"),
            file_name="Base_de_datos.csv",
            mime="text/csv",
            width="stretch",
        )
        b3.download_button(
            "📊 Descargar Base_de_datos.xlsx",
            data=_df_to_excel_bytes(merged_df),
            file_name="Base_de_datos.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch",
        )

# ---------------------------------------------------------------------------
# TAB 3: Auditoría de Cobertura (mensual vs trimestral)
# ---------------------------------------------------------------------------
with tab_audit:
    st.subheader("Auditoría de cobertura y chequeo mensual vs. trimestral")
    target_df = st.session_state["hub_merged"]
    if target_df is None or target_df.empty:
        target_df = load_base_csv(DEFAULT_BASE_CSV) if DEFAULT_BASE_CSV.exists() else pd.DataFrame()
        st.caption("Mostrando auditoría de `data/Base_de_datos.csv` (si previsualizás en Paso 2, se actualiza acá).")
    else:
        st.caption("Mostrando auditoría de la **vista previa consolidada** (Paso 2).")

    if not target_df.empty:
        cov_df = audit_base_coverage(target_df)
        st.dataframe(cov_df, hide_index=True, width="stretch")
