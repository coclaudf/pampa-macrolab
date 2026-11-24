"""
Contrato base `BaseDSGEModel` para las escuelas económicas de PAMPA-MacroLab v3.0.
Cumple estrictamente SPEC_TEORICA_AR.md: dimensiones dinámicas N = len(state_names),
M = len(obs_names), K = len(shock_names) y ecuación de medida Y_t = D + Z z_t + v_t.
"""

from typing import Dict, List, Optional, Tuple
import numpy as np
from data.dataset_loader import NUMERIC_OBS_COLUMNS
from .catalog import (
    ALIAS_PARAM_KEYS,
    DEFAULT_PARAMS,
    KEY_OUTPUT_SPECS,
    STEADY_STATE_DEFAULTS,
    resolve_structural_params,
)
from .solver import solve_klein_qz


class BaseDSGEModel:
    """Clase base abstracta para modelos macroeconómicos lineales en espacio de estados."""

    code: str = "BASE"
    school_id: str = "BASE"
    short_name: str = "Base DSGE"
    color: str = "#2563eb"
    paradigm: str = "DSGE"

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
        paradigm: str = "DSGE",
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
        self.paradigm = paradigm
        self.params: Dict[str, float] = resolve_structural_params(DEFAULT_PARAMS, paradigm=self.paradigm)

    def get_params(self, p: Optional[Dict[str, float]] = None) -> Dict[str, float]:
        """Retorna el vector paramétrico efectivo fusionando `self.params` con overrides opcionales."""
        if p is None:
            base_clean = {k: v for k, v in self.params.items() if k not in ALIAS_PARAM_KEYS}
            return resolve_structural_params(base_clean, paradigm=self.paradigm)
        base_clean = {k: v for k, v in self.params.items() if k not in ALIAS_PARAM_KEYS}
        p_resolved = resolve_structural_params(p, paradigm=self.paradigm) if any(a in p for a in ALIAS_PARAM_KEYS) else p
        if any(a in p for a in ALIAS_PARAM_KEYS):
            # Conservar de `base_clean` las claves no especificadas explícitamente en `p`
            merged = {**base_clean}
            for k_in, v_in in p.items():
                if k_in not in ALIAS_PARAM_KEYS:
                    merged[k_in] = v_in
            if "omega_b" in p and ("psi_1" if self.paradigm == "PK_SFC" else "beta_lag") not in p:
                merged["psi_1" if self.paradigm == "PK_SFC" else "beta_lag"] = p_resolved["psi_1" if self.paradigm == "PK_SFC" else "beta_lag"]
            elif "omega_b" in p:
                merged["psi_1" if self.paradigm == "PK_SFC" else "beta_lag"] = p_resolved["psi_1" if self.paradigm == "PK_SFC" else "beta_lag"]
            if "gamma_e" in p:
                merged["psi_2" if self.paradigm == "PK_SFC" else "kappa_q"] = p_resolved["psi_2" if self.paradigm == "PK_SFC" else "kappa_q"]
            if "gamma_gap" in p:
                merged["kappa_y"] = p_resolved["kappa_y"]
            if "psi_y" in p:
                merged["gamma_w_y"] = p_resolved["gamma_w_y"]
            if "eta_m" in p:
                merged["elas_imp_y"] = p_resolved["elas_imp_y"]
            if "chi_j" in p or "chi_j_bop" in p:
                merged["chi_costo"] = p_resolved["chi_costo"]
            return resolve_structural_params(merged, paradigm=self.paradigm)
        return resolve_structural_params({**base_clean, **p}, paradigm=self.paradigm)

    def set_params(self, new_params: Dict[str, float]) -> None:
        """Actualiza en memoria los parámetros estructurales de la instancia del modelo."""
        self.params = self.get_params(new_params)

    def reset_params(self) -> None:
        """Restablece la calibración empírica de fábrica en la instancia del modelo."""
        self.params = resolve_structural_params(DEFAULT_PARAMS, paradigm=self.paradigm)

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

    def measurement_noise_cov(self, p: Optional[Dict[str, float]] = None) -> np.ndarray:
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
            "pib_industria": 0.90,
            "ipc_bienes": 1.10,
            "ipc_servicios": 1.10,
            "rin_stock_bn": 1.20,
            "deuda_pib": 2.50,
            "m2_real_var": 2.00,
        }
        variances = [noise_std_map.get(obs, 0.50) ** 2 for obs in self.obs_names]
        return np.diag(variances)

    def _default_satellite_row(
        self, obs_col: str, p: Dict[str, float], ss: Dict[str, float]
    ) -> Tuple[np.ndarray, float]:
        """
        Construye una fila puente contable/estructural (z_row, d_const) para series del
        diccionario maestro que no formen parte nativa de `self.obs_names`, imponiendo las
        identidades duras de Balanza de Pagos (elas_imp_y >= 1.9), salario real y brecha.
        """
        n = self.n_states
        row = np.zeros(n)
        s_idx = {name: i for i, name in enumerate(self.state_names)}
        omega = float(p.get("omega_prim", 0.22))
        elas_imp = max(float(p.get("elas_imp_y", 2.15)), 1.90)
        s_m_bop = 0.20 * elas_imp  # compresión/drenaje comercial con elasticidad >= 1.9
        eta_x = float(p.get("eta_x_q", 0.16))
        chi_c = float(np.clip(p.get("chi_costo", 0.048), 0.020, 0.100))
        beta_ccl = float(np.clip(p.get("beta_ccl", 0.75), 0.50, 0.95))
        ccl_scale = beta_ccl / 0.75
        alpha_w_val = float(np.clip(p.get("alpha_w", 0.28), 0.15, 0.50))
        theta_w = float(p.get("theta_w_q", 0.42))
        gamma_w = float(p.get("gamma_w_y", 0.20)) * (alpha_w_val / 0.28)

        if obs_col == "pib_total":
            d = float(ss["pib_pot_growth"])
            if "y_gap" in s_idx:
                row[s_idx["y_gap"]] = float(p.get("phi_y_ia", 1.0))
            elif "y_serv" in s_idx and "y_ind" in s_idx and "y_prim" in s_idx:
                phi_y = float(p.get("phi_y_ia", 1.0))
                omega_i = float(np.clip(p.get("omega_ind", 0.15), 0.08, 0.25))
                omega_s = max(1.0 - omega - omega_i, 0.40)
                w_tot = omega_s + omega_i + omega
                row[s_idx["y_serv"]] = phi_y * (omega_s / w_tot)
                row[s_idx["y_ind"]] = phi_y * (omega_i / w_tot)
                row[s_idx["y_prim"]] = phi_y * (omega / w_tot)
            elif "y_dom" in s_idx and "y_prim" in s_idx:
                phi_y = float(p.get("phi_y_ia", 1.0))
                row[s_idx["y_dom"]] = phi_y * (1.0 - omega)
                row[s_idx["y_prim"]] = phi_y * omega
            if "g_pot" in s_idx and float(p.get("endog_trend_active", 0.0)) > 0.5:
                row[s_idx["g_pot"]] = 1.0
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
                    row[s_idx["y_gap"]] = 0.22
        elif obs_col == "pib_no_transable":
            d = float(ss["pib_dom_pot"])
            if "y_serv" in s_idx and "y_ind" in s_idx:
                omega_i = float(np.clip(p.get("omega_ind", 0.15), 0.08, 0.25))
                omega_s = max(1.0 - omega - omega_i, 0.40)
                w_np = max(omega_s + omega_i, 1e-6)
                row[s_idx["y_serv"]] = omega_s / w_np
                row[s_idx["y_ind"]] = omega_i / w_np
            elif "y_dom" in s_idx:
                row[s_idx["y_dom"]] = 1.0
            elif "y_gap" in s_idx:
                row[s_idx["y_gap"]] = 1.0 / max(1.0 - omega, 0.5)
                if "tot_ext" in s_idx:
                    row[s_idx["tot_ext"]] = -omega * 0.35 / max(1.0 - omega, 0.5)
        elif obs_col == "pib_industria":
            d = float(ss.get("pib_ind_pot", ss.get("pib_dom_pot", 1.8)))
            if "y_ind" in s_idx:
                row[s_idx["y_ind"]] = float(p.get("phi_y_ia", 1.0))
                if "g_pot" in s_idx and float(p.get("endog_trend_active", 0.0)) > 0.5:
                    row[s_idx["g_pot"]] = 1.0
            elif "y_dom" in s_idx:
                row[s_idx["y_dom"]] = 0.85
                if "q_gap" in s_idx:
                    row[s_idx["q_gap"]] = 0.20
            elif "y_gap" in s_idx:
                row[s_idx["y_gap"]] = 0.85
                if "q_gap" in s_idx:
                    row[s_idx["q_gap"]] = 0.20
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
                    row[s_idx["embi"]] = 2.60 * ccl_scale
                if "r_real" in s_idx:
                    row[s_idx["r_real"]] = -0.58 * ccl_scale
                if "q_gap" in s_idx:
                    row[s_idx["q_gap"]] = -0.18 * ccl_scale
                if "fisc" in s_idx:
                    row[s_idx["fisc"]] = 0.85 * ccl_scale
                if "res_var" in s_idx:
                    row[s_idx["res_var"]] = -0.10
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
                    row[s_idx["y_gap"]] = gamma_w
                if "q_gap" in s_idx:
                    row[s_idx["q_gap"]] = -theta_w
                if "pi" in s_idx:
                    row[s_idx["pi"]] = -0.10
                if "brecha" in s_idx:
                    row[s_idx["brecha"]] = -0.06
        elif obs_col == "reservas_netas_var":
            d = float(ss["reservas_var_eq"])
            if "res_var" in s_idx:
                row[s_idx["res_var"]] = 1.0
            else:
                # Identidad contable dura de Balanza de Pagos (elas_imp_y >= 1.9 y Curva J chi_costo)
                if "q_gap" in s_idx:
                    row[s_idx["q_gap"]] = max(eta_x - 0.45 * (chi_c - 0.048), 0.10)
                if "tot_ext" in s_idx:
                    row[s_idx["tot_ext"]] = 0.18
                if "y_gap" in s_idx:
                    row[s_idx["y_gap"]] = -s_m_bop
                if "embi" in s_idx:
                    row[s_idx["embi"]] = -0.16
                if "fisc" in s_idx:
                    row[s_idx["fisc"]] = -0.24
                if "w_real" in s_idx:
                    row[s_idx["w_real"]] = -0.06
                if "brecha" in s_idx:
                    row[s_idx["brecha"]] = -0.04
        elif obs_col == "ipc_bienes":
            d = float(ss.get("pi_bienes_eq", ss["pi_meta"]))
            if "pi_t" in s_idx:
                row[s_idx["pi_t"]] = 1.0
            else:
                if "pi" in s_idx:
                    row[s_idx["pi"]] = 0.85
                if "q_gap" in s_idx:
                    row[s_idx["q_gap"]] = 0.35
                if "brecha" in s_idx:
                    row[s_idx["brecha"]] = 0.08
        elif obs_col == "ipc_servicios":
            d = float(ss.get("pi_servicios_eq", ss["pi_meta"]))
            if "pi_nt" in s_idx:
                row[s_idx["pi_nt"]] = 1.0
            else:
                if "pi" in s_idx:
                    row[s_idx["pi"]] = 0.95
                if "w_real" in s_idx:
                    row[s_idx["w_real"]] = 0.15
                if "y_gap" in s_idx:
                    row[s_idx["y_gap"]] = 0.12
        elif obs_col == "rin_stock_bn":
            d = float(ss.get("rin_stock_eq", 8.0))
            if "rin_stock" in s_idx:
                row[s_idx["rin_stock"]] = 1.0
            elif "res_var" in s_idx:
                row[s_idx["res_var"]] = 1.2
        elif obs_col == "deuda_pib":
            d = float(ss.get("deuda_pib_eq", 70.0))
            if "d_pib" in s_idx:
                row[s_idx["d_pib"]] = 1.0
            else:
                if "fisc" in s_idx:
                    row[s_idx["fisc"]] = 1.5
                if "q_gap" in s_idx:
                    row[s_idx["q_gap"]] = 0.45
                if "embi" in s_idx:
                    row[s_idx["embi"]] = 1.2
        elif obs_col == "m2_real_var":
            d = float(ss["pib_pot_growth"])
            if "y_gap" in s_idx:
                row[s_idx["y_gap"]] = 0.90
            elif "y_serv" in s_idx and "y_ind" in s_idx:
                row[s_idx["y_serv"]] = 0.65
                row[s_idx["y_ind"]] = 0.25
            elif "y_dom" in s_idx:
                row[s_idx["y_dom"]] = 0.90
            if "r_real" in s_idx:
                row[s_idx["r_real"]] = 0.25
            if "pi" in s_idx:
                row[s_idx["pi"]] = -0.18
        else:
            d = 0.0
        return row, d

    def extended_observable_matrix(
        self, p: Optional[Dict[str, float]] = None, steady_state: Optional[Dict[str, float]] = None
    ) -> Tuple[np.ndarray, np.ndarray, List[bool]]:
        """
        Devuelve (Z_all, D_all, is_native) sobre las 14 series numéricas del dataset maestro
        (`NUMERIC_OBS_COLUMNS`). Usa exactamente las filas de `measurement_matrix` para las
        observables nativas del modelo y ecuaciones puente consistentes para el resto.
        """
        eff_p = self.get_params(p)
        ss = steady_state if steady_state is not None else STEADY_STATE_DEFAULTS
        Z_nat, D_nat = self.measurement_matrix(eff_p, ss)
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
                z_row, d_val = self._default_satellite_row(col, eff_p, ss)
                Z_all[i, :] = z_row
                D_all[i] = d_val
                is_native.append(False)

        return Z_all, D_all, is_native

    def key_output_matrix(
        self, p: Optional[Dict[str, float]] = None, steady_state: Optional[Dict[str, float]] = None
    ) -> Tuple[np.ndarray, np.ndarray]:
        """
        Devuelve (Z_key, D_key) con Z_key in R^{6 x N} y D_key in R^6 para las 6 variables
        macroeconómicas clave unificadas:
            [y_growth, pi_anual, rer, w_real, brecha, delta_nfa]
        """
        eff_p = self.get_params(p)
        ss = steady_state if steady_state is not None else STEADY_STATE_DEFAULTS
        Z_all, D_all, _ = self.extended_observable_matrix(eff_p, ss)
        obs_idx_map = {col: i for i, col in enumerate(NUMERIC_OBS_COLUMNS)}

        Z_key = np.zeros((len(KEY_OUTPUT_SPECS), self.n_states))
        D_key = np.zeros(len(KEY_OUTPUT_SPECS))
        for k_i, spec in enumerate(KEY_OUTPUT_SPECS):
            col_i = obs_idx_map[spec["obs_col"]]
            Z_key[k_i, :] = Z_all[col_i, :]
            D_key[k_i] = D_all[col_i]
        return Z_key, D_key

    def project_key_outputs(
        self,
        states_2d: np.ndarray,
        p: Optional[Dict[str, float]] = None,
        steady_state: Optional[Dict[str, float]] = None,
        deviations_only: bool = False,
    ) -> Dict[str, np.ndarray]:
        """
        Proyecta una trayectoria de estados (T x N) al diccionario estandarizado de las
        6 variables clave (incluyendo alias `y_gap` y `reservas_usd`).
        """
        Z_key, D_key = self.key_output_matrix(p, steady_state)
        arr = np.atleast_2d(states_2d)
        proj = arr @ Z_key.T
        if not deviations_only:
            proj = proj + D_key[None, :]

        out: Dict[str, np.ndarray] = {}
        for k_i, spec in enumerate(KEY_OUTPUT_SPECS):
            series = proj[:, k_i].copy()
            out[spec["key"]] = series
            if spec["alias"] not in out:
                out[spec["alias"]] = series
        return out

    def solve(self, p: Optional[Dict[str, float]] = None, compute_moments: bool = True) -> Dict:
        eff_p = self.get_params(p)
        F, G, H, M, Sigma_eps = self.build_structural_matrices(eff_p)
        return solve_klein_qz(F, G, H, M, Sigma_eps, compute_moments=compute_moments)


