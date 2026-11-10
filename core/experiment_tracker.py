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
) -> Dict[str, Any]:
    """Genera la estructura serializable en JSON para reproducir exactamente un experimento."""
    # Convertir claves int a str para compatibilidad JSON estricta
    shocks_json = {str(k): v for k, v in (custom_shocks or {}).items()}
    anchors_json = {str(k): v for k, v in (target_steady_states or {}).items()}

    return {
        "version": "3.3",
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


def parse_and_validate_experiment_payload(raw_json: str | bytes | dict) -> Tuple[bool, Dict[str, Any], str]:
    """Valida y desempaqueta el JSON del experimento exportado."""
    try:
        if isinstance(raw_json, (bytes, bytearray)):
            data = json.loads(raw_json.decode("utf-8"))
        elif isinstance(raw_json, str):
            data = json.loads(raw_json)
        elif isinstance(raw_json, dict):
            data = raw_json
        else:
            return False, {}, "Tipo de dato inválido para el experimento."

        required = ["base_params", "school_params", "steady_state"]
        for req in required:
            if req not in data:
                return False, {}, f"Estructura JSON inválida: falta '{req}'."

        # Restaurar claves int en shocks y anchors
        parsed_shocks: Dict[int, Dict[str, float]] = {}
        for k_s, v_s in data.get("custom_shocks", {}).items():
            parsed_shocks[int(k_s)] = {str(sc): float(val) for sc, val in v_s.items()}

        parsed_anchors: Dict[int, Dict[str, float]] = {}
        for k_a, v_a in data.get("target_steady_states", {}).items():
            parsed_anchors[int(k_a)] = {str(sc): float(val) for sc, val in v_a.items()}

        data["custom_shocks_int"] = parsed_shocks
        data["target_steady_states_int"] = parsed_anchors
        return True, data, "Experimento válido."

    except Exception as exc:
        return False, {}, f"Error al parsear archivo JSON: {str(exc)}"
