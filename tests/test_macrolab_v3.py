"""
Suite de verificación integral para PAMPA-MacroLab v3.0:
Audita contrato matricial Klein (2000), dimensiones dinámicas N/M/K, dataset maestro 15 variables
anclado en 2026Q3, escenarios prospectivos 2026Q4-2028Q4, Bayes MAP/Laplace y Torneo BMA.
"""

import os
import sys
import unittest
import numpy as np
import pandas as pd

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from core import (
    DEFAULT_PARAMS,
    KEY_OUTPUT_CODES,
    SCENARIOS_2026Q4_2028Q4,
    STEADY_STATE_DEFAULTS,
    check_stability,
    forecast_fanchart,
    run_bayesian_map_and_mcmc,
    run_comparative_forecasts,
    run_kalman_filter,
    run_school_tournament,
    run_stress_tests,
    run_suite_diagnostics,
)
from data import (
    MASTER_COLUMNS,
    load_or_create_master_dataset,
    next_quarters,
    normalize_uploaded_dataset,
)
from models import FIVE_SCHOOLS_LIST, MODEL_REGISTRY_V3


class TestPampaMacroLabV3(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.df_master = load_or_create_master_dataset(os.path.join(ROOT_DIR, "data", "dataset_maestro_ar.csv"))

    def test_01_master_dataset_15_variables_and_2026q3_anchor(self):
        self.assertEqual(list(self.df_master.columns), MASTER_COLUMNS)
        self.assertEqual(len(MASTER_COLUMNS), 15)
        self.assertEqual(str(self.df_master["trimestre"].iloc[0]), "2020Q1")
        self.assertEqual(str(self.df_master["trimestre"].iloc[-1]), "2026Q3")
        self.assertFalse(self.df_master.isna().any().any())

        fut = next_quarters(str(self.df_master["trimestre"].iloc[-1]), 9)
        self.assertEqual(fut[0], "2026Q4")
        self.assertEqual(fut[-1], "2028Q4")
        self.assertEqual(len(fut), 9)

    def test_02_legacy_csv_backward_compatibility(self):
        legacy_path = os.path.join(ROOT_DIR, "workspace_dsge_ar", "datos_historicos_actuales.csv")
        if os.path.exists(legacy_path):
            df_leg = pd.read_csv(legacy_path)
            df_norm = normalize_uploaded_dataset(df_leg)
            self.assertEqual(list(df_norm.columns), MASTER_COLUMNS)
            self.assertEqual(str(df_norm["trimestre"].iloc[-1]), "2026Q3")

    def test_03_klein_qz_and_measurement_contract_all_models(self):
        distinct_n = set()
        distinct_m = set()
        for code, model in MODEL_REGISTRY_V3.items():
            N, M, K = model.n_states, model.n_obs, model.n_shocks
            distinct_n.add(N)
            distinct_m.add(M)

            F, G, H, M_mat, Sigma_eps = model.build_structural_matrices(DEFAULT_PARAMS)
            self.assertEqual(F.shape, (N, N))
            self.assertEqual(G.shape, (N, N))
            self.assertEqual(H.shape, (N, N))
            self.assertEqual(M_mat.shape, (N, K))
            self.assertEqual(Sigma_eps.shape, (K, K))

            Z, D = model.measurement_matrix(DEFAULT_PARAMS, STEADY_STATE_DEFAULTS)
            self.assertEqual(Z.shape, (M, N))
            self.assertEqual(D.shape, (M,))

            sol = model.solve(DEFAULT_PARAMS)
            self.assertTrue(sol["solved"], f"Falló resolución QZ en {code}")
            self.assertEqual(sol["P"].shape, (N, N))
            self.assertEqual(sol["Q"].shape, (N, K))
            self.assertLess(sol["rho"], 0.99)
            self.assertTrue(np.all(np.isfinite(sol["P"])))
            self.assertTrue(np.all(np.isfinite(sol["Q"])))

        # Verificar que efectivamente coexisten múltiples dimensiones distintas (no hardcodeado N=8, M=7)
        self.assertGreaterEqual(len(distinct_n), 3)
        self.assertGreaterEqual(len(distinct_m), 3)

        # Las 5 escuelas principales deben cumplir determinancia exacta Blanchard-Kahn / Lyapunov
        for school in FIVE_SCHOOLS_LIST:
            sol_s = school.solve(DEFAULT_PARAMS)
            self.assertEqual(sol_s["bk_code"], "OK", f"Escuela {school.code} no determinada en base")
            self.assertLess(sol_s["residual"], 1e-12)

    def test_04_dynamic_kalman_and_fanchart_projection(self):
        for school in FIVE_SCHOOLS_LIST:
            sol = school.solve(DEFAULT_PARAMS)
            kf = run_kalman_filter(school, sol, self.df_master, DEFAULT_PARAMS, STEADY_STATE_DEFAULTS)
            self.assertTrue(kf["valid"], f"Kalman inválido en {school.code}")
            self.assertTrue(np.isfinite(kf["log_lik"]))
            self.assertEqual(kf["z_filt"].shape, (len(self.df_master), school.n_states))
            self.assertEqual(kf["shocks_est"].shape, (len(self.df_master), school.n_shocks))

            fc = forecast_fanchart(
                model=school,
                sol=sol,
                z_last=kf["z_filt"][-1, :],
                horizon=9,
                params=DEFAULT_PARAMS,
                steady_state=STEADY_STATE_DEFAULTS,
                last_quarter="2026Q3",
            )
            self.assertEqual(fc["mean_states"].shape, (9, school.n_states))
            self.assertEqual(fc["mean_obs"].shape, (9, school.n_obs))
            self.assertEqual(fc["mean_all_obs"].shape, (9, 14))
            self.assertFalse(fc["df_mean_all"].isna().any().any())

            # Verificar proyección unificada de las 6 variables clave + alias canónicos
            key_proj = school.project_key_outputs(fc["mean_states"], DEFAULT_PARAMS, STEADY_STATE_DEFAULTS)
            for k_code in KEY_OUTPUT_CODES + ["y_gap", "reservas_usd"]:
                self.assertIn(k_code, key_proj)
                self.assertEqual(key_proj[k_code].shape, (9,))
                self.assertTrue(np.all(np.isfinite(key_proj[k_code])))

    def test_05_comparative_scenarios_2026q4_2028q4(self):
        for sc_key, scenario in SCENARIOS_2026Q4_2028Q4.items():
            comp = run_comparative_forecasts(
                models=FIVE_SCHOOLS_LIST,
                df_hist=self.df_master,
                base_params=DEFAULT_PARAMS,
                steady_state=STEADY_STATE_DEFAULTS,
                scenario=scenario,
                horizon=9,
            )
            self.assertEqual(comp["future_quarters"][0], "2026Q4")
            self.assertEqual(comp["future_quarters"][-1], "2028Q4")
            self.assertEqual(len(comp["schools"]), 5)
            self.assertIsNotNone(comp["consensus_mean"])
            self.assertEqual(comp["consensus_mean"].shape, (9, 14))
            self.assertFalse(comp["consensus_mean"].isna().any().any())
            self.assertFalse(comp["consensus_std"].isna().any().any())

    def test_06_tournament_and_bma_combination(self):
        tn = run_school_tournament(
            models=FIVE_SCHOOLS_LIST,
            df_full=self.df_master,
            params=DEFAULT_PARAMS,
            steady_state=STEADY_STATE_DEFAULTS,
            cutoff_quarter="2024Q1",
        )
        self.assertEqual(tn["cutoff_quarter"], "2024Q1")
        self.assertEqual(len(tn["df_schools"]), 5)
        self.assertAlmostEqual(sum(tn["global_weights"].values()), 1.0, places=5)
        self.assertFalse(tn["df_bma_bt"].isna().any().any())

    def test_07_bayesian_map_laplace_on_extended_school(self):
        soe_model = MODEL_REGISTRY_V3["SOE_MULTI"]
        specs = [
            {
                "code": "alpha_r",
                "name": "Sensibilidad Tasa Real",
                "prior_dist": "Gamma",
                "prior_mean": 0.18,
                "prior_std": 0.07,
                "min_val": 0.02,
                "max_val": 0.60,
            },
            {
                "code": "kappa_q",
                "name": "Pass-Through",
                "prior_dist": "Gamma",
                "prior_mean": 0.26,
                "prior_std": 0.09,
                "min_val": 0.02,
                "max_val": 0.75,
            },
        ]
        res = run_bayesian_map_and_mcmc(
            est_specs=specs,
            base_params=DEFAULT_PARAMS,
            model=soe_model,
            df_hist=self.df_master,
            ss=STEADY_STATE_DEFAULTS,
            n_draws=0,
            run_mcmc=False,
        )
        self.assertTrue(np.isfinite(res["laplace_mdd"]))
        self.assertEqual(len(res["summary"]), 2)

    def test_08_stability_and_stress_tests_all_five_schools(self):
        suite = run_suite_diagnostics(
            models=FIVE_SCHOOLS_LIST,
            params=DEFAULT_PARAMS,
            steady_state=STEADY_STATE_DEFAULTS,
            horizon=8,
        )
        self.assertEqual(len(suite["df_stability"]), 5)
        self.assertEqual(len(suite["df_stress"]), 5)

        for school in FIVE_SCHOOLS_LIST:
            st_res = suite["by_school"][school.code]["stability"]
            sr_res = suite["by_school"][school.code]["stress"]

            self.assertTrue(st_res["stable"], f"Inestabilidad en {school.code}: {st_res['warnings']}")
            self.assertEqual(st_res["status"], "PASS")
            self.assertEqual(len(st_res["warnings"]), 0)
            self.assertTrue(st_res["lyapunov_satisfied"])
            self.assertLess(st_res["spectral_radius"], 0.96)

            if school.code == "PK_SFC":
                self.assertEqual(st_res["paradigm"], "PK_SFC")
                self.assertLess(st_res["spectral_radius"], 0.88)
            else:
                self.assertEqual(st_res["paradigm"], "DSGE")
                self.assertTrue(st_res["bk_satisfied"])
                self.assertEqual(st_res["n_stable"], st_res["n_states"])

            self.assertTrue(
                sr_res["all_passed"],
                f"Falló stress-test en {school.code}: "
                + "; ".join(v["explanation"] for v in sr_res["tests"].values()),
            )
            for sh_key in ["fx_jump_10", "rate_hike_500bp", "fiscal_exp_15gdp"]:
                self.assertEqual(sr_res["tests"][sh_key]["status"], "PASS")
                self.assertTrue(sr_res["tests"][sh_key]["passed"])
                for k_code in KEY_OUTPUT_CODES:
                    self.assertEqual(sr_res["tests"][sh_key]["irf_key"][k_code].shape, (8,))

    def test_09_diagnostics_detect_anomalies_and_violations(self):
        qpm = MODEL_REGISTRY_V3["QPM_AR"]
        # Violación deliberada de cota de inercia e indeterminancia monetaria
        bad_params = {**DEFAULT_PARAMS, "beta_lag": 0.20, "elas_imp_y": 1.20}
        st_bad = check_stability(qpm, bad_params)
        self.assertFalse(st_bad["stable"])
        self.assertGreaterEqual(len(st_bad["warnings"]), 2)

        # Violación deliberada de devaluación expansiva (alpha_q > 0 grande) debe fallar Shock 1
        exp_deval_params = {**DEFAULT_PARAMS, "alpha_q": 0.45}
        sr_bad = run_stress_tests(qpm, exp_deval_params, STEADY_STATE_DEFAULTS, horizon=8)
        self.assertEqual(sr_bad["tests"]["fx_jump_10"]["status"], "FAIL")
        self.assertFalse(sr_bad["all_passed"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
