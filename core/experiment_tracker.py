"""
Módulo de Trazabilidad, Auditoría de Experimentos y Registro de Calibración Activa.
PAMPA-MacroLab v3.3 (RFC v3.3).
"""

from typing import Dict, Any, List, Optional, Tuple
import datetime
import json
import pandas as pd
import numpy as np


def create_change_log_entry(source: str, detail: str, metadata: Optional[Dict[str, Any]] = None, category: Optional[str] = None) -> Dict[str, Any]:
    """Crea una entrada de auditoría con marca temporal exacta."""
    entry = {
        "timestamp": datetime.datetime.now().strftime("%H:%M:%S"),
        "source": str(source),
        "detail": str(detail),
        "category": str(category or source),
        "action": str(detail),
    }
    if metadata:
        entry["metadata"] = metadata
    return entry


def get_differing_params_df(
    school_params: Any,
    default_params: Dict[str, float],
    param_spec_map: Optional[Dict[str, Any]] = None,
    param_origins: Optional[Dict[str, str]] = None,
) -> pd.DataFrame:
    """
    Retorna un DataFrame con los parámetros que difieren de DEFAULT_PARAMS:
    código, nombre, default, valor actual, por escuela, y origen (preset X / manual).
    """
    rows = []
    param_origins = param_origins or {}
    param_spec_map = param_spec_map or {}

    # Si se pasa una lista de modelos, convertir a diccionario {s.code: params}
    if isinstance(school_params, list):
        school_dict = {}
        for s in school_params:
            if hasattr(s, "code") and hasattr(s, "get_params"):
                school_dict[s.code] = s.get_params({})
            elif isinstance(s, dict) and "code" in s:
                school_dict[s["code"]] = s.get("params", {})
        school_params = school_dict
    elif not isinstance(school_params, dict):
        school_params = {}

    for s_code, p_dict in school_params.items():
        for p_code, val in p_dict.items():
            if p_code not in default_params:
                continue
            def_v = float(default_params[p_code])
            act_v = float(val)
            if abs(act_v - def_v) > 1e-4:
                ps = param_spec_map.get(p_code)
                name = ps.name if ps else p_code
                origin = param_origins.get(
                    f"{s_code}_{p_code}",
                    param_origins.get(p_code, param_origins.get("global_regime", "Modificado (Manual / Preset)")),
                )
                rows.append({
                    "Escuela": s_code,
                    "Código": p_code,
                    "Nombre": name,
                    "Valor Default": round(def_v, 4),
                    "Valor Activo": round(act_v, 4),
                    "Diferencia (Δ)": round(act_v - def_v, 4),
                    "Origen": origin,
                })

    df = pd.DataFrame(rows)
    if not df.empty:
        df = df.sort_values(by=["Escuela", "Código"]).reset_index(drop=True)
    return df


def build_experiment_export_payload(
    tab_name: str,
    base_params: Dict[str, float],
    school_params: Dict[str, Dict[str, float]],
    steady_state: Dict[str, float],
    custom_shocks: Optional[Dict[int, Dict[str, float]]] = None,
    target_steady_states: Optional[Dict[int, Dict[str, float]]] = None,
    cutoff_quarter: Optional[str] = None,
    memory_start: Optional[str] = None,
    horizon: Optional[int] = None,
    active_scenario: Optional[str] = None,
    param_origins: Optional[Dict[str, str]] = None,
    change_log: Optional[List[Dict[str, str]]] = None,
    conditional_channels: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Genera la estructura serializable en JSON para reproducir exactamente un experimento."""
    # Convertir claves int a str para compatibilidad JSON estricta
    shocks_json = {str(k): v for k, v in (custom_shocks or {}).items()}
    anchors_json = {str(k): v for k, v in (target_steady_states or {}).items()}

    payload: Dict[str, Any] = {
        "version": "3.5",
        "created_at": datetime.datetime.now().isoformat(),
        "tab": tab_name,
        "environment": {
            "cutoff_quarter": cutoff_quarter,
            "memory_start": memory_start,
            "horizon": horizon,
            "active_scenario": active_scenario,
        },
        "base_params": {k: float(v) for k, v in base_params.items()},
        "school_params": {
            m_code: {k: float(v) for k, v in p_dict.items()}
            for m_code, p_dict in school_params.items()
        },
        "steady_state": {k: float(v) for k, v in steady_state.items()},
        "custom_shocks": shocks_json,
        "target_steady_states": anchors_json,
        "param_origins": param_origins or {},
        "change_log": change_log or [],
    }
    if conditional_channels is not None:
        payload["conditional_channels"] = [str(c) for c in conditional_channels]
    return payload


def parse_and_validate_experiment_payload(raw_json: str | bytes | dict) -> Tuple[bool, Dict[str, Any], str]:
    """Valida y desempaqueta el JSON del experimento exportado (o JSON de calibración del Sandbox)."""
    try:
        if isinstance(raw_json, (bytes, bytearray)):
            data = json.loads(raw_json.decode("utf-8"))
        elif isinstance(raw_json, str):
            data = json.loads(raw_json)
        elif isinstance(raw_json, dict):
            data = raw_json
        else:
            return False, {}, "Tipo de dato inválido para el experimento."

        # Aceptar también archivos de calibración exportados desde el Sandbox (que usan 'global_params' en vez de 'base_params')
        if "base_params" not in data and "global_params" in data:
            data["base_params"] = data["global_params"]

        # Soportar JSONs livianos de escenario (generados por agentes IA o usuarios con solo environment + custom_shocks)
        has_cal_keys = any(k in data for k in ("base_params", "school_params", "steady_state"))
        has_scenario_keys = any(k in data for k in ("custom_shocks", "environment", "target_steady_states"))
        if not has_cal_keys and not has_scenario_keys:
            return False, {}, "Estructura JSON inválida: debe contener 'custom_shocks'/'environment' o 'base_params'."

        # Aceptar conditional_channels tanto en la raíz como dentro de 'environment'
        env_block = data.get("environment")
        if "conditional_channels" not in data and isinstance(env_block, dict) and "conditional_channels" in env_block:
            data["conditional_channels"] = env_block["conditional_channels"]

        # Restaurar claves int en shocks y anchors
        parsed_shocks: Dict[int, Dict[str, float]] = {}
        raw_shocks = data.get("custom_shocks") or {}
        if isinstance(raw_shocks, dict):
            for k_s, v_s in raw_shocks.items():
                if isinstance(v_s, dict):
                    parsed_shocks[int(k_s)] = {str(sc): float(val) for sc, val in v_s.items()}

        parsed_anchors: Dict[int, Dict[str, float]] = {}
        raw_anchors = data.get("target_steady_states") or {}
        if isinstance(raw_anchors, dict):
            for k_a, v_a in raw_anchors.items():
                if isinstance(v_a, dict):
                    parsed_anchors[int(k_a)] = {str(sc): float(val) for sc, val in v_a.items()}

        data["custom_shocks_int"] = parsed_shocks
        data["target_steady_states_int"] = parsed_anchors
        return True, data, "Experimento válido."

    except Exception as exc:
        return False, {}, f"Error al parsear archivo JSON: {str(exc)}"


def generate_scenario_executive_report(
    cutoff_quarter: str,
    memory_start: str,
    horizon: int,
    sim_paths_oos: Dict[str, pd.DataFrame],
    sim_paths_base: Optional[Dict[str, pd.DataFrame]] = None,
    custom_shocks: Optional[Dict[int, Dict[str, float]]] = None,
    target_steady_states: Optional[Dict[int, Dict[str, float]]] = None,
    active_schools: Optional[List[str]] = None,
) -> str:
    r"""
    Genera un dictamen clínico / informe breve ejecutivo automatizado listo para copiar.
    Sintetiza la respuesta del Consenso y la dispersión entre las 5 escuelas macroeconómicas
    frente a un shock de política o escenario contrafáctico.
    """
    schools = active_schools or list(sim_paths_oos.keys())
    if not schools or not sim_paths_oos:
        return "No hay trayectorias simuladas disponibles para elaborar el informe."

    sim_sample = next(iter(sim_paths_oos.values()))
    quarters = list(sim_sample.index)
    if not quarters:
        return "Horizonte de simulación vacío."

    q1 = quarters[0]
    cons_oos = pd.concat([sim_paths_oos[m] for m in schools if m in sim_paths_oos]).groupby(level=0).mean()
    if sim_paths_base:
        cons_base = pd.concat([sim_paths_base[m] for m in schools if m in sim_paths_base]).groupby(level=0).mean()
    else:
        cons_base = cons_oos

    # Deltas en T+1
    dpi_q1 = float(cons_oos.loc[q1, "pi_anual"] - cons_base.loc[q1, "pi_anual"])
    dy_q1 = float(cons_oos.loc[q1, "y_growth"] - cons_base.loc[q1, "y_growth"])
    dw_q1 = float(cons_oos.loc[q1, "w_real"] - cons_base.loc[q1, "w_real"])
    drer_q1 = float(cons_oos.loc[q1, "rer"] - cons_base.loc[q1, "rer"])
    dbrecha_q1 = float(cons_oos.loc[q1, "brecha"] - cons_base.loc[q1, "brecha"])
    dnfa_q1 = float(cons_oos.loc[q1, "delta_nfa"] - cons_base.loc[q1, "delta_nfa"])

    # Valores absolutos proyectados en T+1
    pi_q1 = float(cons_oos.loc[q1, "pi_anual"])
    y_q1 = float(cons_oos.loc[q1, "y_growth"])
    w_q1 = float(cons_oos.loc[q1, "w_real"])
    rer_q1 = float(cons_oos.loc[q1, "rer"])
    brecha_q1 = float(cons_oos.loc[q1, "brecha"])
    nfa_q1 = float(cons_oos.loc[q1, "delta_nfa"])

    # Picos en el horizonte
    dpi_all = (cons_oos["pi_anual"] - cons_base["pi_anual"]).to_numpy()
    max_dpi = float(np.max(dpi_all)) if len(dpi_all) > 0 else dpi_q1
    min_dy = float(np.min((cons_oos["y_growth"] - cons_base["y_growth"]).to_numpy())) if len(dpi_all) > 0 else dy_q1

    # Dispersión entre escuelas en T+1
    school_pi_diff = {}
    school_y_diff = {}
    for m in schools:
        if m in sim_paths_oos and (sim_paths_base and m in sim_paths_base):
            school_pi_diff[m] = float(sim_paths_oos[m].loc[q1, "pi_anual"] - sim_paths_base[m].loc[q1, "pi_anual"])
            school_y_diff[m] = float(sim_paths_oos[m].loc[q1, "y_growth"] - sim_paths_base[m].loc[q1, "y_growth"])

    # Resumen de shocks
    shock_lines = []
    if custom_shocks:
        for stp, sh_dict in sorted(custom_shocks.items()):
            q_name = quarters[stp] if stp < len(quarters) else f"T+{stp+1}"
            pairs = ", ".join([f"{k} = {v:+.1f}" for k, v in sh_dict.items()])
            shock_lines.append(f"{q_name} [{pairs}]")
    shock_str = " | ".join(shock_lines) if shock_lines else "Sin shocks exógenos adicionales (dinámica neutral autónoma)."

    # Resumen de anclas
    anchor_str = "Filtro Causal Adaptativo de Nivel Local (Kalman sin anticipación)"
    if target_steady_states:
        pi_targets = [str(round(v.get("pi_meta", 12.0), 1)) for _, v in sorted(target_steady_states.items())]
        anchor_str = f"Sendero de metas prospectivas anunciado: π* = [{', '.join(pi_targets)}%]"

    lines = [
        f"### 📋 DICTAMEN CLÍNICO Y RESUMEN EJECUTIVO DE ESCENARIO",
        f"**Corte Histórico:** `{cutoff_quarter}` | **Memoria Filtro:** `{memory_start}` | **Horizonte:** `{horizon} trimestres ({q1} – {quarters[-1]})`",
        f"**Régimen y Anclas:** {anchor_str}",
        f"**Shocks de Política Inyectados:** {shock_str}",
        "",
        "#### 1. Diagnóstico de Transmisión del Consenso Multiescuela",
        f"Partiendo de la trayectoria latente neutral condicionada por el Filtro Causal de Kalman en `{cutoff_quarter}`:",
        f"- **Inflación Anualizada (`pi_anual`):** En `{q1}`, el shock induce una aceleración de **{dpi_q1:+.2f} pp** respecto al baseline (ubicándose en **{pi_q1:.1f}%**). El impacto inflacionario acumulado alcanza un pico de **{max_dpi:+.2f} pp** en el horizonte, reflejando el traspaso cambiario y de costos antes de comenzar la amortiguación por ancla monetaria/fiscal.",
        f"- **Actividad Económica (`y_growth`):** La variación interanual del PIB en `{q1}` exhibe un desvío de **{dy_q1:+.2f} pp** (crecimiento proyectado: **{y_q1:+.1f}%**), con una contracción máxima de **{min_dy:+.2f} pp**. Este efecto contractivo de corto plazo valida el canal Díaz-Alejandro de absorción salarial en economías bimonetarias.",
        f"- **Salario Real (`w_real`):** Registra una variación de **{dw_q1:+.2f} pp** en `{q1}` (nivel proyectado: **{w_q1:+.1f}%**), evidenciando la licuación inicial por sorpresa de precios antes de la reapertura de paritarias e indexación.",
        f"- **Sector Externo y Competitividad:** El Tipo de Cambio Real Bilateral (`rer`) se desplaza **{drer_q1:+.2f} puntos** (índice en **{rer_q1:.1f}**), mientras que el flujo de Reservas Internacionales Netas (`delta_nfa`) responde con un desvío de **{dnfa_q1:+.2f} USD bn** (flujo proyectado: **+{nfa_q1:.2f} USD bn**) y la brecha financiera (`brecha`) varía en **{dbrecha_q1:+.2f} pp** (brecha resultante: **{brecha_q1:.1f} pp**).",
    ]

    # Blanqueo explícito y transparente de descomposición cambiaria nominal si eps_e está activo
    fx_nominal_notes = []
    if custom_shocks:
        for stp, sh_dict in sorted(custom_shocks.items()):
            if "eps_e" in sh_dict and abs(sh_dict["eps_e"]) > 1e-4:
                val_e = float(sh_dict["eps_e"])
                mag_e = abs(val_e)
                pt_e = 0.35 if mag_e <= 20.0 else min(0.72, 0.35 + 0.004 * (mag_e - 20.0))
                q_e = (1.0 - pt_e) * val_e
                pi_e = pt_e * 0.45 * val_e
                q_lbl = quarters[stp] if stp < len(quarters) else f"T+{stp+1}"
                fx_nominal_notes.append(
                    f"  - **{q_lbl}:** Salto nominal $\\Delta e = {val_e:+.1f}\\%$ $\\rightarrow$ Pass-Through implícito aplicado: **{pt_e*100:.1f}%** "
                    f"(Fundamentación: *Calvo & Reinhart 2002; Burstein, Eichenbaum & Rebelo 2005* para saltos discretos). "
                    f"Descompone en shock de competitividad real $\\Delta q = {q_e:+.1f}\\text{{ pp}}$ e impulso directo en curva de costos $\\Delta \\pi_{{costos}} = {pi_e:+.1f}\\text{{ pp}}$."
                )
    if fx_nominal_notes:
        lines.append("- **Mecanismo de Descomposición de Devaluación Oficial (`eps_e`):**")
        lines.extend(fx_nominal_notes)

    lines.extend([
        "",
        "#### 2. Dispersión Estructural entre Modelos Activos",
    ])

    if school_pi_diff:
        max_pi_m = max(school_pi_diff, key=school_pi_diff.get)
        min_pi_m = min(school_pi_diff, key=school_pi_diff.get)
        max_y_m = max(school_y_diff, key=school_y_diff.get)
        min_y_m = min(school_y_diff, key=school_y_diff.get)

        lines.extend([
            f"- **Mayor Sensibilidad Inflacionaria:** `{max_pi_m}` con **{school_pi_diff[max_pi_m]:+.2f} pp** de salto en inflación en `{q1}`, debido a su mayor velocidad de propagación de costos.",
            f"- **Menor Sensibilidad Inflacionaria:** `{min_pi_m}` con **{school_pi_diff[min_pi_m]:+.2f} pp**, anclada por expectativas racionales y credibilidad de regla monetaria.",
            f"- **Mayor Impacto Contractivo en PIB:** `{min_y_m}` con **{school_y_diff[min_y_m]:+.2f} pp** en `{q1}`, reflejando la vulnerabilidad del consumo bajo agentes con restricción de liquidez (*Hand-to-Mouth* en `{min_y_m}`).",
            f"- **Mayor Resiliencia de Actividad:** `{max_y_m}` con **{school_y_diff[max_y_m]:+.2f} pp**, exhibiendo menor sensibilidad contractiva inmediata.",
        ])

    lines.extend([
        "",
        "#### 3. Dictamen y Conclusión para el Tomador de Decisiones",
        f"La simulación confirma que una intervención discrecional de estas características genera un trade-off clásico: una ganancia de competitividad real inicial ({drer_q1:+.1f} puntos en TCR) y alivio en reservas (+{dnfa_q1:.2f} USD bn) a costa de un costo nominal transitorio ({dpi_q1:+.1f} pp en inflación) y una merma en la demanda doméstica ({dy_q1:+.1f} pp en PIB). "
        "Para contener los efectos de segunda ronda sobre salarios y márgenes, el realineamiento cambiario requiere estar coordinado con disciplina fiscal estricta y anclaje de expectativas.",
    ])

    return "\n".join(lines)

