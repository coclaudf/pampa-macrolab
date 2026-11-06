"""
Contrato base `BaseDSGEModel` para las escuelas económicas de PAMPA-MacroLab v3.0.
Cumple estrictamente SPEC_TEORICA_AR.md: dimensiones dinámicas N = len(state_names),
M = len(obs_names), K = len(shock_names) y ecuación de medida Y_t = D + Z z_t + v_t.
"""

from typing import Dict, List, Tuple
import numpy as np
from data.dataset_loader import NUMERIC_OBS_COLUMNS
from .solver import solve_klein_qz


class BaseDSGEModel:
    """Clase base abstracta para modelos macroeconómicos lineales en espacio de estados."""

    code: str = "BASE"
    school_id: str = "BASE"
    short_name: str = "Base DSGE"
    color: str = "#2563eb"

    def __init__(
        self,
        code: str,
        school_id: str,
        short_name: str,
        name: str,
        description: str,
        color: str,
        state_names: List[str],
        state_labels: Dict[str, str],
        obs_names: List[str],
        shock_names: List[str],
        shock_labels: Dict[str, str],
    ):
        self.code = code
        self.school_id = school_id
        self.short_name = short_name
        self.name = name
        self.description = description
        self.color = color
        self.state_names = list(state_names)
        self.state_labels = dict(state_labels)
        self.obs_names = list(obs_names)
        self.shock_names = list(shock_names)
        self.shock_labels = dict(shock_labels)

    @property
    def n_states(self) -> int:
        return len(self.state_names)

    @property
    def n_obs(self) -> int:
        return len(self.obs_names)

    @property
    def n_shocks(self) -> int:
        return len(self.shock_names)

    def state_index(self, state_name: str) -> int:
        return self.state_names.index(state_name)

    def shock_index(self, shock_name: str) -> int:
        return self.shock_names.index(shock_name)

    def build_structural_matrices(
        self, p: Dict[str, float]
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Devuelve (F, G, H, M, Sigma_eps) compatibles con Klein (2000)."""
        raise NotImplementedError

    def measurement_matrix(
        self, p: Dict[str, float], steady_state: Dict[str, float]
    ) -> Tuple[np.ndarray, np.ndarray]:
        """
        Devuelve (Z, D) con Z in R^{M x N} y D in R^M tales que:
            Y_t = D + Z z_t + v_t
        donde Y_t corresponde exactamente a `self.obs_names`.
        """
        raise NotImplementedError

    def measurement_noise_cov(self, p: Dict[str, float]) -> np.ndarray:
        """Matriz de covarianza del error de medición R in R^{M x M} para el filtro de Kalman."""
        noise_std_map = {
            "pib_total": 0.55,
            "pib_agro_min": 0.85,
            "pib_no_transable": 0.65,
            "ipc_total": 0.50,
            "ipc_nucleo": 0.50,
            "ipc_regulados": 0.90,
            "tcr": 0.55,
            "brecha_ccl": 1.20,
            "tasa_bcra": 0.40,
            "embi": 22.0,
            "fisc_primario": 0.35,
            "tot": 0.55,
            "salario_real": 0.65,
            "reservas_netas_var": 0.45,
        }
        variances = [noise_std_map.get(obs, 0.50) ** 2 for obs in self.obs_names]
        return np.diag(variances)

    def _default_satellite_row(
        self, obs_col: str, p: Dict[str, float], ss: Dict[str, float]
    ) -> Tuple[np.ndarray, float]:
        """
        Construye una fila satélite lineal (z_row, d_const) para series del diccionario
        maestro que no formen parte nativa de `self.obs_names` en modelos agregados (ej. M1),
        permitiendo comparabilidad completa en los tableros de 14 variables.
        """
        n = self.n_states
        row = np.zeros(n)
        s_idx = {name: i for i, name in enumerate(self.state_names)}
        omega = float(p.get("omega_prim", 0.22))

        if obs_col == "pib_total":
            d = float(ss["pib_pot_growth"])
            if "y_gap" in s_idx:
                row[s_idx["y_gap"]] = 1.0
        elif obs_col == "pib_agro_min":
            d = float(ss["pib_prim_pot"])
            if "y_prim" in s_idx:
                row[s_idx["y_prim"]] = 1.0
            else:
                if "tot_ext" in s_idx:
                    row[s_idx["tot_ext"]] = 0.35
                if "q_gap" in s_idx:
                    row[s_idx["q_gap"]] = 0.12
                if "y_gap" in s_idx:
                    row[s_idx["y_gap"]] = 0.25
        elif obs_col == "pib_no_transable":
            d = float(ss["pib_dom_pot"])
            if "y_dom" in s_idx:
                row[s_idx["y_dom"]] = 1.0
            elif "y_gap" in s_idx:
                row[s_idx["y_gap"]] = 1.0 / max(1.0 - omega, 0.5)
                if "tot_ext" in s_idx:
                    row[s_idx["tot_ext"]] = -omega * 0.35 / max(1.0 - omega, 0.5)
        elif obs_col == "ipc_total":
            d = float(ss["pi_meta"])
            if "pi" in s_idx:
                row[s_idx["pi"]] = 1.0
        elif obs_col == "ipc_nucleo":
            d = float(ss["pi_meta"])
            if "pi_core" in s_idx:
                row[s_idx["pi_core"]] = 1.0
            elif "pi" in s_idx:
                row[s_idx["pi"]] = 0.92
                if "pi_reg" in s_idx:
                    row[s_idx["pi_reg"]] = -0.15
        elif obs_col == "ipc_regulados":
            d = float(ss["pi_reg_eq"])
            if "pi_reg" in s_idx:
                row[s_idx["pi_reg"]] = 1.0
            else:
                if "pi" in s_idx:
                    row[s_idx["pi"]] = 0.85
                if "fisc" in s_idx:
                    row[s_idx["fisc"]] = -0.35
                if "q_gap" in s_idx:
                    row[s_idx["q_gap"]] = 0.20
        elif obs_col == "tcr":
            d = float(ss["tcr_eq"])
            if "q_gap" in s_idx:
                row[s_idx["q_gap"]] = float(ss["tcr_eq"]) / 100.0
        elif obs_col == "brecha_ccl":
            d = float(ss["brecha_eq"])
            if "brecha" in s_idx:
                row[s_idx["brecha"]] = 1.0
            else:
                if "embi" in s_idx:
                    row[s_idx["embi"]] = 4.2
                if "r_real" in s_idx:
                    row[s_idx["r_real"]] = -0.45
                if "q_gap" in s_idx:
                    row[s_idx["q_gap"]] = -0.30
        elif obs_col == "tasa_bcra":
            d = float(ss["r_neutral"] + ss["pi_meta"])
            if "i_nom" in s_idx:
                row[s_idx["i_nom"]] = 1.0
        elif obs_col == "embi":
            d = float(ss["embi_eq"])
            if "embi" in s_idx:
                row[s_idx["embi"]] = 100.0
        elif obs_col == "fisc_primario":
            d = float(ss["superavit_eq"])
            if "fisc" in s_idx:
                row[s_idx["fisc"]] = -1.0
        elif obs_col == "tot":
            d = float(ss["tot_eq"])
            if "tot_ext" in s_idx:
                row[s_idx["tot_ext"]] = float(ss["tot_eq"]) / 100.0
        elif obs_col == "salario_real":
            d = float(ss["salario_real_eq"])
            if "w_real" in s_idx:
                row[s_idx["w_real"]] = 1.0
            else:
                if "y_gap" in s_idx:
                    row[s_idx["y_gap"]] = 0.45
                if "q_gap" in s_idx:
                    row[s_idx["q_gap"]] = -0.28
                if "pi" in s_idx:
                    row[s_idx["pi"]] = -0.06
        elif obs_col == "reservas_netas_var":
            d = float(ss["reservas_var_eq"])
            if "res_var" in s_idx:
                row[s_idx["res_var"]] = 1.0
            else:
                if "q_gap" in s_idx:
                    row[s_idx["q_gap"]] = 0.14
                if "tot_ext" in s_idx:
                    row[s_idx["tot_ext"]] = 0.16
                if "y_gap" in s_idx:
                    row[s_idx["y_gap"]] = -0.22
        else:
            d = 0.0
        return row, d

    def extended_observable_matrix(
        self, p: Dict[str, float], steady_state: Dict[str, float]
    ) -> Tuple[np.ndarray, np.ndarray, List[bool]]:
        """
        Devuelve (Z_all, D_all, is_native) sobre las 14 series numéricas del dataset maestro
        (`NUMERIC_OBS_COLUMNS`). Usa exactamente las filas de `measurement_matrix` para las
        observables nativas del modelo y ecuaciones puente consistentes para el resto.
        """
        Z_nat, D_nat = self.measurement_matrix(p, steady_state)
        nat_map = {obs: idx for idx, obs in enumerate(self.obs_names)}

        n_all = len(NUMERIC_OBS_COLUMNS)
        Z_all = np.zeros((n_all, self.n_states))
        D_all = np.zeros(n_all)
        is_native: List[bool] = []

        for i, col in enumerate(NUMERIC_OBS_COLUMNS):
            if col in nat_map:
                m_idx = nat_map[col]
                Z_all[i, :] = Z_nat[m_idx, :]
                D_all[i] = D_nat[m_idx]
                is_native.append(True)
            else:
                z_row, d_val = self._default_satellite_row(col, p, steady_state)
                Z_all[i, :] = z_row
                D_all[i] = d_val
                is_native.append(False)

        return Z_all, D_all, is_native

    def solve(self, p: Dict[str, float], compute_moments: bool = True) -> Dict:
        F, G, H, M, Sigma_eps = self.build_structural_matrices(p)
        return solve_klein_qz(F, G, H, M, Sigma_eps, compute_moments=compute_moments)
