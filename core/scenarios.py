"""
Catálogo de Escenarios Prospectivos 2026Q4 - 2028Q4 para Proyección Macroeconómica
Comparada entre las 5 Escuelas de PAMPA-MacroLab v3.0.
"""

from dataclasses import dataclass, field
from typing import Dict, List
import numpy as np


@dataclass
class MacroScenario:
    key: str
    title: str
    short_title: str
    narrative: str
    badge_color: str
    # Mapeo trimestre relativo h (0=2026Q4, 1=2027Q1, ...) -> {shock_code: magnitud}
    quarterly_shocks: Dict[int, Dict[str, float]] = field(default_factory=dict)
    # Ajustes opcionales de parámetros estructurales bajo cambio de régimen
    param_overrides: Dict[str, float] = field(default_factory=dict)


SCENARIOS_2026Q4_2028Q4: Dict[str, MacroScenario] = {
    "salida_cepo": MacroScenario(
        key="salida_cepo",
        title="Escenario 1: Salida del Cepo y Unificación Cambiaria (2026Q4–2028Q4)",
        short_title="Salida del Cepo",
        narrative=(
            "Eliminación de controles cambiarios en 2026Q4 con realineamiento inicial del TCR oficial (+10%–14%), "
            "colapso de la brecha CCL hacia niveles friccionales, defensa transitoria de tasa real, "
            "compresión escalonada del riesgo soberano EMBI en 2027 y remonetización bimonetaria."
        ),
        badge_color="#2563eb",
        quarterly_shocks={
            0: {"eps_q": 9.5, "eps_b": -2.4, "eps_i": 1.0, "eps_fisc": -0.3, "eps_res": 1.2},
            1: {"eps_q": 2.5, "eps_embi": -1.1, "eps_b": -1.2, "eps_res": 1.4, "eps_m": 1.4},
            2: {"eps_embi": -0.8, "eps_res": 0.9, "eps_m": 0.9, "eps_y": 0.5},
            3: {"eps_embi": -0.5, "eps_res": 0.5, "eps_m": 0.5},
        },
        param_overrides={},
    ),
    "crawl_prolongado": MacroScenario(
        key="crawl_prolongado",
        title="Escenario 2: Crawl Prolongado con Fricción Cambiaria (2026Q4–2028Q4)",
        short_title="Crawl Prolongado",
        narrative=(
            "Continuidad del crawling-peg administrado por debajo de la inercia nominal durante 2026Q4–2027Q4: "
            "apreciación real transitoria que sostiene salarios de corto plazo, pero amplía gradualmente la brecha "
            "financiera CCL, erosiona la acumulación de reservas netas y posterga la compresión del EMBI."
        ),
        badge_color="#d97706",
        quarterly_shocks={
            0: {"eps_q": -2.6, "eps_i": -0.6, "eps_b": 4.2, "eps_res": -1.1, "eps_embi": 0.6},
            1: {"eps_q": -2.0, "eps_i": -0.5, "eps_b": 3.8, "eps_res": -1.2, "eps_embi": 0.7},
            2: {"eps_q": -1.4, "eps_b": 2.8, "eps_res": -1.0, "eps_embi": 0.6},
            3: {"eps_q": -0.8, "eps_b": 1.8, "eps_res": -0.7, "eps_embi": 0.4},
        },
        param_overrides={},
    ),
    "shock_tdi_positivo": MacroScenario(
        key="shock_tdi_positivo",
        title="Escenario 3A: Shock Positivo de Términos de Intercambio y Vaca Muerta (2026Q4–2028Q4)",
        short_title="Shock TdI Positivo",
        narrative=(
            "Auge de precios internacionales de agro/minerales críticos (+6%) combinado con salto exportador "
            "energético-minero: fuerte expansión del PIB primario, superávit externo, acumulación de reservas "
            "netas, baja endógena del EMBI y relajación de la restricción externa."
        ),
        badge_color="#059669",
        quarterly_shocks={
            0: {"eps_tot": 2.8, "eps_agro": 3.0, "eps_res": 1.1},
            1: {"eps_tot": 0.8, "eps_agro": 1.8, "eps_res": 0.7},
            2: {"eps_agro": 1.0},
        },
        param_overrides={},
    ),
    "shock_tdi_adverso": MacroScenario(
        key="shock_tdi_adverso",
        title="Escenario 3B: Shock Adverso de Términos de Intercambio / Sequía (2026Q4–2028Q4)",
        short_title="Shock TdI Adverso",
        narrative=(
            "Caída de precios de exportación y shock climático adverso en 2026Q4–2027Q1: contracción de la oferta "
            "primaria, pérdida de reservas internacionales, suba del EMBI y tensión cambiaria-inflacionaria por "
            "restricción externa (Stop-and-Go)."
        ),
        badge_color="#dc2626",
        quarterly_shocks={
            0: {"eps_tot": -3.0, "eps_agro": -3.4, "eps_res": -1.4, "eps_embi": 0.7, "eps_b": 3.0},
            1: {"eps_tot": -1.0, "eps_agro": -1.8, "eps_res": -0.9, "eps_embi": 0.4, "eps_b": 1.5},
        },
        param_overrides={},
    ),
    "piloto_automatico": MacroScenario(
        key="piloto_automatico",
        title="Escenario Base: Convergencia Incondicional / Piloto Automático (2026Q4–2028Q4)",
        short_title="Base Incondicional",
        narrative=(
            "Trayectoria pura de transición endógena desde el vector de estados filtrado en 2026Q3 sin nuevos "
            "shocks discrecionales futuros (eps_{t+h} = 0), gobernada por la matriz P de cada escuela."
        ),
        badge_color="#475569",
        quarterly_shocks={},
        param_overrides={},
    ),
}

CANONICAL_SHOCK_CHANNELS: List[tuple] = [
    ("eps_e", "Devaluación Nominal Oficial (Δe %)"),
    ("eps_q", "Shock TCR real (pp)"),
    ("eps_b", "Shock Brecha Financiera CCL (pp)"),
    ("eps_tot", "Shock Términos de Intercambio (%)"),
    ("eps_agro", "Shock Oferta Agro/Energía/Minería (%)"),
    ("eps_ind", "Shock Oferta / Competitividad Industrial (%)"),
    ("eps_i", "Shock Tasa Política Monetaria BCRA (pp)"),
    ("eps_fisc", "Shock Impulso Fiscal Primario (% PIB)"),
    ("eps_embi", "Shock Prima Riesgo Soberano EMBI (100 pb)"),
    ("eps_pi", "Shock Costos / Puja Inflacionaria Núcleo (pp)"),
    ("eps_reg", "Shock Tarifas y Precios Regulados (% i.a.)"),
    ("eps_cost", "Shock Energía / Tarifas / Petróleo (pp IPC i.a.)"),
    ("eps_res", "Shock Cuenta Financiera / Reservas (USD MM)"),
    ("eps_y", "Shock Demanda Interna Autónoma (%)"),
    ("eps_w", "Shock Salarial Paritario / Costo Laboral (%)"),
    ("eps_m", "Shock Oferta Monetaria / Leliqs (%)"),
]


def map_semantic_shocks_to_model(shock_dict: Dict[str, float], shock_names: List[str]) -> np.ndarray:
    """
    Mapea un diccionario de shocks semánticos (ej. {'eps_e': 18.0, 'eps_fisc': -2.0})
    al vector de shocks en el espacio específico del modelo (k-vector).
    Aplica equivalencias reducidas cuando el modelo no desagrega un canal específico.
    """
    k = len(shock_names)
    eps = np.zeros(k)
    s_map = {name: j for j, name in enumerate(shock_names)}

    for s_code, val in shock_dict.items():
        val_f = float(val)
        if s_code == "eps_e":
            # Devaluación Nominal Oficial: distribuye el impulso entre TCR, costos de reposición y erosión salarial
            # Aplica regularidad empírica de pass-through cambiario (Calvo & Reinhart 2002; Burstein et al. 2005)
            # Para saltos moderados (<=20%), pass-through moderado (~35%).
            # Para megadevaluaciones (>20%), el pass-through se acelera no-linealmente hasta ~72%,
            # evitando una sobredepreciación real artificial del TCR que distorsione salarios y PIB.
            if "eps_e" in s_map:
                eps[s_map["eps_e"]] += val_f
            else:
                mag = abs(val_f)
                if mag <= 20.0:
                    pt = 0.35
                else:
                    pt = min(0.72, 0.35 + 0.004 * (mag - 20.0))

                q_gain = (1.0 - pt) * val_f
                pi_cost = pt * 0.45 * val_f
                w_erosion = -0.25 * (1.0 - pt) * val_f

                if "eps_q" in s_map:
                    eps[s_map["eps_q"]] += q_gain
                if "eps_pi" in s_map:
                    eps[s_map["eps_pi"]] += pi_cost
                if "eps_w" in s_map:
                    eps[s_map["eps_w"]] += w_erosion
        elif s_code == "eps_cost":
            # Shock de oferta/costos (tarifas, petróleo, energía, precios regulados):
            # Empuja la inflación en Curva de Phillips (+1.0 pp i.a.) y contrae el ingreso disponible/actividad (-0.18 pp PIB),
            # evitando que un shock de costos expanda artificialmente el producto vía caída de tasa real ex-ante.
            if "eps_pi" in s_map:
                eps[s_map["eps_pi"]] += val_f
            if "eps_y" in s_map:
                eps[s_map["eps_y"]] += -0.18 * val_f
        elif s_code in s_map:
            eps[s_map[s_code]] += val_f
        else:
            # Equivalencias reducidas estructurales
            if s_code == "eps_b" and "eps_q" in s_map:
                eps[s_map["eps_q"]] += 0.18 * val_f
            elif s_code == "eps_agro" and "eps_y" in s_map:
                eps[s_map["eps_y"]] += 0.22 * val_f
            elif s_code == "eps_ind" and "eps_y" in s_map:
                eps[s_map["eps_y"]] += 0.15 * val_f
            elif s_code == "eps_reg":
                if "eps_pi" in s_map:
                    eps[s_map["eps_pi"]] += 0.20 * val_f
                if "eps_y" in s_map:
                    eps[s_map["eps_y"]] += -0.04 * val_f
            elif s_code == "eps_res" and "eps_embi" in s_map:
                eps[s_map["eps_embi"]] += -0.25 * val_f
            elif s_code == "eps_fisc" and "eps_g" in s_map:
                eps[s_map["eps_g"]] += val_f
            elif s_code == "eps_g" and "eps_fisc" in s_map:
                eps[s_map["eps_fisc"]] += val_f
            elif s_code == "eps_w" and "eps_pi" in s_map:
                eps[s_map["eps_pi"]] += 0.35 * val_f
            elif s_code == "eps_m" and "eps_i" in s_map:
                eps[s_map["eps_i"]] += -0.50 * val_f

    return eps


def build_model_shock_matrix(
    shock_names: List[str],
    horizon: int,
    scenario: MacroScenario,
    custom_adjustments: Dict[int, Dict[str, float]] | None = None,
) -> np.ndarray:
    """
    Construye la matriz (horizon x K) de shocks estructurales mapeando los canales
    semánticos del escenario a la lista específica `model.shock_names` de cada escuela.
    """
    k = len(shock_names)
    mat = np.zeros((horizon, k))

    for h in range(horizon):
        q_dict = dict(scenario.quarterly_shocks.get(h, {}))
        if custom_adjustments and h in custom_adjustments:
            for s_code, delta_val in custom_adjustments[h].items():
                q_dict[s_code] = q_dict.get(s_code, 0.0) + float(delta_val)

        mat[h, :] = map_semantic_shocks_to_model(q_dict, shock_names)

    return mat

