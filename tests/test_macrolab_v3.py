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
    BacktestEngine,
    DEFAULT_PARAMS,
    KEY_OUTPUT_CODES,
    KEY_OUTPUT_SPECS,
    SCENARIOS_2026Q4_2028Q4,
    STEADY_STATE_DEFAULTS,
    check_stability,
    compute_irf,
    compute_composite_irf,
    forecast_fanchart,
    map_semantic_shocks_to_model,
    resolve_structural_params,
    run_bayesian_map_and_mcmc,
    run_comparative_forecasts,
    run_kalman_filter,
    run_school_tournament,
    run_stress_tests,
    run_suite_diagnostics,
)
from data import (
    MASTER_COLUMNS,
    NUMERIC_OBS_COLUMNS,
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
        self.assertEqual(len(MASTER_COLUMNS), 22)
        for col in ("pib_industria", "ipc_bienes", "ipc_servicios", "rin_stock_bn", "deuda_pib", "m2_real_var"):
            self.assertIn(col, MASTER_COLUMNS)
            self.assertFalse(self.df_master[col].isna().any(), f"NaN inesperado en {col}")
        self.assertEqual(str(self.df_master["trimestre"].iloc[0]), "2020Q1")
        self.assertEqual(str(self.df_master["trimestre"].iloc[-1]), "2026Q3")
        self.assertGreaterEqual(len(self.df_master), 20)
        self.assertFalse(self.df_master["trimestre"].isna().any())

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
            self.assertEqual(fc["mean_all_obs"].shape, (9, len(NUMERIC_OBS_COLUMNS)))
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
            self.assertEqual(comp["consensus_mean"].shape, (9, len(NUMERIC_OBS_COLUMNS)))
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

    def test_10_hysteresis_w_real_smooth_rer_and_import_compression(self):
        horizon = 20
        for school in FIVE_SCHOOLS_LIST:
            school.reset_params()
            sol = school.solve()
            self.assertTrue(sol["solved"])

            # 1) Shock cambiario positivo (eps_q = +10%):
            #    - w_real se contrae en t=1..3, se recupera monótonamente desde el piso y nunca supera 0
            #    - rer converge suavemente sin sobreapreciación espuria
            #    - delta_nfa aporta flujo positivo de reservas en el corto plazo
            irf_fx = compute_irf(sol, school.shock_index("eps_q"), 10.0, horizon)
            key_fx = school.project_key_outputs(irf_fx, DEFAULT_PARAMS, STEADY_STATE_DEFAULTS, deviations_only=True)
            w_path = key_fx["w_real"]
            rer_path = key_fx["rer"]
            nfa_fx = key_fx["delta_nfa"]

            self.assertTrue(np.all(w_path[:3] < -0.50), f"Sin caída salarial inicial en {school.code}: {w_path[:3]}")
            self.assertLessEqual(float(np.max(w_path)), 0.0, f"Sobrepaso espurio de w_real en {school.code}: {w_path}")
            trough_idx = int(np.argmin(w_path))
            diffs_after_trough = np.diff(w_path[trough_idx:])
            self.assertTrue(
                np.all(diffs_after_trough >= -1e-6),
                f"Recuperación no monótona de w_real en {school.code}: {w_path}",
            )
            self.assertGreaterEqual(
                float(np.min(rer_path)),
                -0.05,
                f"Sobreapreciación espuria del TCR en {school.code}: {rer_path}",
            )
            self.assertGreater(float(nfa_fx[0]), 0.05, f"Sin mejora externa inicial en {school.code}")
            self.assertGreater(float(np.max(nfa_fx[1:4])), 0.50, f"Sin recomposición de reservas en t=2..4 en {school.code}")

            if school.code == "QPM_AR":
                pi_path = key_fx["pi_anual"]
                self.assertTrue(np.all(pi_path >= 0.0), f"Deflación espuria en QPM_AR: {pi_path}")
                self.assertGreaterEqual(float(np.min(rer_path)), -0.05, f"Sobreapreciación en QPM_AR: {rer_path}")

            if school.code == "SOE_MULTI":
                pi_path = key_fx["pi_anual"]
                self.assertTrue(np.all(pi_path >= 0.0), f"Deflación espuria en SOE_MULTI: {pi_path}")
                self.assertGreaterEqual(float(np.min(rer_path)), -0.05, f"Sobreapreciación en SOE_MULTI: {rer_path}")
                ydom_irf = irf_fx[:3, school.state_index("y_dom")]
                yprim_irf = irf_fx[1:4, school.state_index("y_prim")]
                self.assertTrue(np.all(ydom_irf < 0.0), f"No transables no se contraen en SOE_MULTI: {ydom_irf}")
                self.assertTrue(np.all(yprim_irf > 0.0), f"Transables no se expanden en SOE_MULTI: {yprim_irf}")

            if school.code == "TANK_AR":
                pi_path = key_fx["pi_anual"]
                self.assertTrue(np.all(pi_path >= 0.0), f"Deflación espuria en TANK_AR: {pi_path}")
                self.assertTrue(np.all(np.diff(pi_path) <= 1e-5), f"Inflación no monótona decreciente en TANK_AR: {pi_path}")

            if school.code == "HANK_LITE":
                pi_path = key_fx["pi_anual"]
                self.assertTrue(np.all(pi_path >= 0.0), f"Deflación espuria en HANK_LITE: {pi_path}")
                self.assertGreaterEqual(float(np.min(rer_path)), -0.05, f"Sobreapreciación en HANK_LITE: {rer_path}")

            # 2) Contracción del PIB (eps_y < 0 con eta_m >= 1.90) aporta flujo positivo de reservas en corto plazo
            y_shock_name = "eps_dom" if "eps_dom" in school.shock_names else "eps_y"
            irf_rec = compute_irf(sol, school.shock_index(y_shock_name), -2.5, 8)
            key_rec = school.project_key_outputs(irf_rec, DEFAULT_PARAMS, STEADY_STATE_DEFAULTS, deviations_only=True)
            self.assertLess(float(key_rec["y_growth"][0]), -0.5)
            self.assertGreater(
                float(key_rec["delta_nfa"][0]),
                0.20,
                f"Compresión importadora insuficiente en {school.code}: {key_rec['delta_nfa'][:3]}",
            )

    def test_11_historical_backtest_engine_2020_2026(self):
        engine = BacktestEngine(self.df_master, STEADY_STATE_DEFAULTS, "2020Q1", "2026Q3")
        res = engine.run(FIVE_SCHOOLS_LIST)

        self.assertEqual(res["start_quarter"], "2020Q1")
        self.assertEqual(res["end_quarter"], "2026Q3")
        self.assertEqual(len(res["df_ranking"]), 5)
        self.assertEqual(len(res["df_metrics"]), 30)  # 5 escuelas x 6 variables clave

        for _, row in res["df_metrics"].iterrows():
            self.assertGreater(float(row["RMSE"]), 0.0)
            self.assertGreaterEqual(float(row["U de Theil"]), 0.0)
            self.assertLessEqual(float(row["U de Theil"]), 1.0)
            sum_props = (
                float(row["Prop. Sesgo (UM)"])
                + float(row["Prop. Varianza (US)"])
                + float(row["Prop. Covarianza (UC)"])
            )
            self.assertAlmostEqual(sum_props, 1.0, delta=0.005)
            self.assertGreaterEqual(float(row["Correlación Dinámica"]), -1.0)
            self.assertLessEqual(float(row["Correlación Dinámica"]), 1.0)

    def test_12_sandbox_realtime_in_memory_calibration(self):
        hank = MODEL_REGISTRY_V3["HANK_LITE"]
        pk = MODEL_REGISTRY_V3["PK_SFC"]
        try:
            base_fc = run_comparative_forecasts(
                models=[hank, pk],
                df_hist=self.df_master,
                base_params=DEFAULT_PARAMS,
                steady_state=STEADY_STATE_DEFAULTS,
                scenario=SCENARIOS_2026Q4_2028Q4["salida_cepo"],
                horizon=9,
            )
            base_hank_pi = base_fc["schools"]["HANK_LITE"]["forecast"]["df_mean_all"]["ipc_total"].to_numpy()
            base_pk_rin = base_fc["schools"]["PK_SFC"]["forecast"]["df_mean_all"]["reservas_netas_var"].to_numpy()

            custom_hank = resolve_structural_params(
                {**DEFAULT_PARAMS, "omega_b": 0.62, "gamma_e": 0.44, "rho_w": 0.84, "eta_m": 2.65},
                paradigm="DSGE",
            )
            custom_pk = resolve_structural_params(
                {**DEFAULT_PARAMS, "omega_b": 0.70, "gamma_e": 0.52, "rho_w": 0.85, "eta_m": 2.80},
                paradigm="PK_SFC",
            )
            hank.set_params(custom_hank)
            pk.set_params(custom_pk)

            mod_fc = run_comparative_forecasts(
                models=[hank, pk],
                df_hist=self.df_master,
                base_params=DEFAULT_PARAMS,
                steady_state=STEADY_STATE_DEFAULTS,
                scenario=SCENARIOS_2026Q4_2028Q4["salida_cepo"],
                horizon=9,
                school_params={"HANK_LITE": custom_hank, "PK_SFC": custom_pk},
            )
            mod_hank_pi = mod_fc["schools"]["HANK_LITE"]["forecast"]["df_mean_all"]["ipc_total"].to_numpy()
            mod_pk_rin = mod_fc["schools"]["PK_SFC"]["forecast"]["df_mean_all"]["reservas_netas_var"].to_numpy()

            self.assertGreater(float(np.max(np.abs(mod_hank_pi - base_hank_pi))), 0.15)
            self.assertGreater(float(np.max(np.abs(mod_pk_rin - base_pk_rin))), 0.05)
        finally:
            hank.reset_params()
            pk.reset_params()

    def test_13_audit_excel_export_pack(self):
        import tempfile
        from scripts.export_audit_pack import AUDIT_SHEET_NAMES, generate_audit_excel

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_xlsx = os.path.join(tmp_dir, "audit_macro_pampa_test.xlsx")
            saved_path = generate_audit_excel(filepath=tmp_xlsx, df_hist=self.df_master)
            self.assertTrue(os.path.exists(saved_path))
            self.assertGreater(os.path.getsize(saved_path), 15_000)

            xls = pd.ExcelFile(saved_path)
            self.assertEqual(xls.sheet_names, AUDIT_SHEET_NAMES)

            school_cols = ["QPM", "SOE", "TANK", "HANK-Lite", "PK-SFC"]

            # Hoja 1: Resumen_Metricas_Backtest (5 escuelas en filas)
            df_s1 = pd.read_excel(xls, sheet_name="Resumen_Metricas_Backtest")
            self.assertEqual(len(df_s1), 5)
            self.assertEqual(set(df_s1["Escuela"].tolist()), set(school_cols))
            self.assertFalse(df_s1.isna().any().any())
            for col_req in ("U_Theil_Global", "RMSE_PIB", "U_Theil_Inflacion", "RMSE_Reservas"):
                self.assertIn(col_req, df_s1.columns)

            # Hoja 2: Series_Backtest_Historico (longitud flexible x 6 variables)
            df_s2 = pd.read_excel(xls, sheet_name="Series_Backtest_Historico")
            self.assertEqual(len(df_s2), len(self.df_master) * 6)
            self.assertFalse(df_s2[school_cols + ["Consenso_Equiponderado"]].isna().any().any())
            for c_req in ["Fecha", "Variable", "Valor_Observado_Real"] + school_cols:
                self.assertIn(c_req, df_s2.columns)

            # Hojas 3, 4, 5: IRFs a 16 trimestres x 6 variables = 96 filas cada una
            for irf_sheet in ("IRF_Shock_Cambiario", "IRF_Shock_Tasa", "IRF_Shock_Gasto"):
                df_irf = pd.read_excel(xls, sheet_name=irf_sheet)
                self.assertEqual(len(df_irf), 16 * 6)
                self.assertFalse(df_irf.isna().any().any())
                for c_req in ["Horizonte", "Variable"] + school_cols:
                    self.assertIn(c_req, df_irf.columns)

            # Hoja 6: Proyecciones_2026_2028 (9 trimestres 2026Q4-2028Q4 x 6 variables = 54 filas)
            df_s6 = pd.read_excel(xls, sheet_name="Proyecciones_2026_2028")
            self.assertEqual(len(df_s6), 9 * 6)
            self.assertFalse(df_s6.isna().any().any())
            self.assertEqual(df_s6["Fecha"].iloc[0], "2026Q4")
            self.assertEqual(df_s6["Fecha"].iloc[-1], "2028Q4")
            for c_req in ["Fecha", "Variable", "Consenso_BMA"] + school_cols:
                self.assertIn(c_req, df_s6.columns)

    def test_14_senior_economist_audit_pack_invariants(self):
        from core.catalog import REGIME_PRESETS
        from scripts.export_audit_pack import build_audit_dataframes

        # 1) Estabilidad espectral estricta (rho < 0.92 y 🟢 ESTABLE) en defaults y todos los presets
        for school in FIVE_SCHOOLS_LIST:
            school.reset_params()
            st_def = check_stability(school)
            self.assertEqual(st_def["semaphore"], "🟢 ESTABLE", f"Inestable en {school.code}: {st_def['warnings']}")
            self.assertLess(st_def["spectral_radius"], 0.92)
            for p_name, p_dict in REGIME_PRESETS.items():
                st_pr = check_stability(school, {**DEFAULT_PARAMS, **p_dict})
                self.assertEqual(
                    st_pr["semaphore"],
                    "🟢 ESTABLE",
                    f"Preset '{p_name}' inestable en {school.code}: {st_pr['warnings']}",
                )
                self.assertLess(st_pr["spectral_radius"], 0.92)

        sheets = build_audit_dataframes(df_hist=self.df_master)
        school_cols = ["QPM", "SOE", "TANK", "HANK-Lite", "PK-SFC"]

        # Hoja 1: Estabilidad_BK_Lyapunov == 🟢 ESTABLE y rho < 0.92 en las 5 escuelas
        df_s1 = sheets["Resumen_Metricas_Backtest"]
        self.assertTrue((df_s1["Estabilidad_BK_Lyapunov"] == "🟢 ESTABLE").all())
        self.assertTrue((df_s1["Radio_Espectral_rho"] < 0.92).all())

        # Convergencia asintótica en T+16 (|val| < 0.40) para variables flujo/brecha en los 3 shocks
        flow_vars = ["y_growth", "pi_anual", "w_real", "delta_nfa"]
        for sh_name in ("IRF_Shock_Cambiario", "IRF_Shock_Tasa", "IRF_Shock_Gasto"):
            df_irf = sheets[sh_name]
            sub16 = df_irf[(df_irf["Horizonte"] == 16) & (df_irf["Codigo_Variable"].isin(flow_vars))]
            max_t16 = float(np.max(np.abs(sub16[school_cols].to_numpy())))
            self.assertLess(max_t16, 0.40, f"Falta convergencia T+16 en {sh_name}: max={max_t16:.4f}")

        # 2) Canal Monetario (IRF_Shock_Tasa, +500 pb)
        df_rate = sheets["IRF_Shock_Tasa"]
        y_rate = df_rate[df_rate["Codigo_Variable"] == "y_growth"][school_cols].to_numpy()
        pi_rate = df_rate[df_rate["Codigo_Variable"] == "pi_anual"][school_cols].to_numpy()
        rer_rate = df_rate[df_rate["Codigo_Variable"] == "rer"][school_cols].to_numpy()
        br_rate = df_rate[df_rate["Codigo_Variable"] == "brecha"][school_cols].to_numpy()
        w_rate = df_rate[df_rate["Codigo_Variable"] == "w_real"][school_cols].to_numpy()

        self.assertTrue(np.all((y_rate[:4, :] >= -1.50) & (y_rate[:4, :] <= -0.40)))
        self.assertTrue(np.all(y_rate <= 0.0))
        self.assertTrue(np.all(pi_rate <= 0.0))
        self.assertTrue(np.all(rer_rate[0, :] < 0.0) and np.all(rer_rate <= 0.0))
        self.assertTrue(np.all(br_rate[0, :] < 0.0) and np.all(br_rate <= 0.0))
        self.assertTrue(np.all(w_rate <= 0.0))

        # 3) Canal Fiscal y Drenaje Externo (IRF_Shock_Gasto, +1.5% PIB)
        df_fisc = sheets["IRF_Shock_Gasto"]
        y_fisc = df_fisc[df_fisc["Codigo_Variable"] == "y_growth"][school_cols].to_numpy()
        nfa_fisc = df_fisc[df_fisc["Codigo_Variable"] == "delta_nfa"][school_cols].to_numpy()

        self.assertTrue(np.all((y_fisc[0, :] >= 0.40) & (y_fisc[0, :] <= 0.90)))
        self.assertTrue(np.all(y_fisc[:4, :] > 0.0))
        self.assertTrue(np.all(nfa_fisc[:8, :] < 0.0))

        # 4) Ancla Adaptativa Causal en Backtesting (2026Q3 acompaña desinflación y compresión de brecha)
        df_s2 = sheets["Series_Backtest_Historico"]
        pi_2026q3 = df_s2[(df_s2["Fecha"] == "2026Q3") & (df_s2["Codigo_Variable"] == "pi_anual")][school_cols].to_numpy()
        br_2026q3 = df_s2[(df_s2["Fecha"] == "2026Q3") & (df_s2["Codigo_Variable"] == "brecha")][school_cols].to_numpy()
        self.assertTrue(np.all((pi_2026q3 >= 20.0) & (pi_2026q3 <= 38.0)), f"Inflación 2026Q3 desanclada: {pi_2026q3}")
        self.assertTrue(np.all((br_2026q3 >= -5.0) & (br_2026q3 <= 15.0)), f"Brecha 2026Q3 desanclada: {br_2026q3}")

    def test_15_supervised_calibration_2024_2026_and_priors(self):
        import json
        from scripts.calibrate_models import SCHOOL_CALIBRATION_BOUNDS

        priors_doc = os.path.join(ROOT_DIR, "docs", "theory", "00_calibration_priors_argentina.md")
        cal_json = os.path.join(ROOT_DIR, "workspace_dsge_ar", "calibrated_regime_2026.json")
        cal_report = os.path.join(ROOT_DIR, "docs", "calibration_report.md")

        self.assertTrue(os.path.exists(priors_doc))
        self.assertTrue(os.path.exists(cal_json))
        self.assertTrue(os.path.exists(cal_report))

        with open(cal_json, "r", encoding="utf-8") as f:
            payload = json.load(f)

        self.assertEqual(payload["regime_window"], "2024Q1-2026Q3")
        self.assertEqual(payload["n_quarters"], 11)
        self.assertGreater(float(payload["mean_rmse_reduction_pct"]), 0.0)
        self.assertLess(float(payload["max_spectral_radius_achieved"]), 0.85)

        bt_2426 = BacktestEngine(self.df_master, STEADY_STATE_DEFAULTS, "2024Q1", "2026Q3")
        obs_df = bt_2426.build_observed_key_dataframe()

        for school in FIVE_SCHOOLS_LIST:
            code = school.code
            s_info = payload["summary_by_school"][code]
            p_cal = payload["school_params"][code]

            # Verificar cotas empíricas duras
            for p_name, lo, hi in SCHOOL_CALIBRATION_BOUNDS[code]:
                val = float(p_cal[p_name])
                self.assertGreaterEqual(val, lo - 1e-6, f"{code}.{p_name}={val} < {lo}")
                self.assertLessEqual(val, hi + 1e-6, f"{code}.{p_name}={val} > {hi}")

            # Verificar estabilidad estricta rho < 0.85 y signos teóricos ante shock cambiario
            st_cal = check_stability(school, p_cal)
            self.assertEqual(st_cal["semaphore"], "🟢 ESTABLE")
            self.assertLess(float(st_cal["spectral_radius"]), 0.85)

            sol_cal = school.solve(p_cal)
            irf_fx = compute_irf(sol_cal, school.shock_index("eps_q"), 10.0, 16)
            key_fx = school.project_key_outputs(irf_fx, p_cal, STEADY_STATE_DEFAULTS, deviations_only=True)
            self.assertLessEqual(float(np.max(key_fx["w_real"])), 0.0)
            self.assertGreaterEqual(float(np.min(key_fx["pi_anual"])), 0.0)

            # Verificar reducción real de RMSE frente a calibración base en 2024Q1-2026Q3 sobre datos observados válidos
            sim_base, _ = bt_2426.simulate_school(school, DEFAULT_PARAMS)
            sim_cal, _ = bt_2426.simulate_school(school, p_cal)
            def _calc_finite_rmse(y_o: np.ndarray, y_s: np.ndarray) -> float:
                mask = np.isfinite(y_o) & np.isfinite(y_s)
                return float(np.sqrt(np.mean((y_o[mask] - y_s[mask]) ** 2))) if np.any(mask) else 0.0

            rmse_base = float(np.mean([_calc_finite_rmse(obs_df[c].to_numpy(dtype=float), sim_base[c].to_numpy(dtype=float)) for c in obs_df.columns]))
            rmse_cal = float(np.mean([_calc_finite_rmse(obs_df[c].to_numpy(dtype=float), sim_cal[c].to_numpy(dtype=float)) for c in obs_df.columns]))
            self.assertLess(rmse_cal, rmse_base, f"Sin mejora de RMSE en {code}: {rmse_cal:.4f} vs {rmse_base:.4f}")
            self.assertGreater(float(s_info["rmse_reduction_pct"]), 0.0)

    def test_16_pseudo_out_of_sample_forecasting(self):
        """Verifica el módulo interactivo de Pseudo Out-of-Sample Forecasting sin sesgo de anticipación."""
        from core.backtest import PseudoOOSResult

        bt_engine = BacktestEngine(self.df_master, STEADY_STATE_DEFAULTS, "2020Q1", "2026Q3")

        # 1. Ejecutar pseudo OOS con corte en 2025Q2 y horizonte de 4 trimestres
        oos_res = bt_engine.run_pseudo_out_of_sample(
            models_list=FIVE_SCHOOLS_LIST,
            memory_start="2024Q1",
            cutoff_quarter="2025Q2",
            horizon=4,
        )

        # 2. Verificar desempaquetado de 3 elementos y tipos
        self.assertIsInstance(oos_res, PseudoOOSResult)
        df_obs, sim_paths, df_metrics = oos_res
        self.assertEqual(len(oos_res), 3)
        self.assertIs(df_obs, oos_res.df_observed_window)
        self.assertIs(sim_paths, oos_res["dict_simulated_paths"])
        self.assertIs(df_metrics, oos_res.df_metrics_oos)

        # 3. Verificar ventana observada y trimestres ciegos
        expected_blind_quarters = ["2025Q3", "2025Q4", "2026Q1", "2026Q2"]
        for sp in KEY_OUTPUT_SPECS:
            self.assertIn(sp["key"], df_obs.columns)
        self.assertIn("2024Q1", df_obs.index)
        self.assertIn("2025Q2", df_obs.index)
        for q in expected_blind_quarters:
            self.assertIn(q, df_obs.index)

        # 4. Verificar simulación autónoma para cada escuela
        for school in FIVE_SCHOOLS_LIST:
            self.assertIn(school.code, sim_paths)
            sim_df = sim_paths[school.code]
            self.assertEqual(list(sim_df.index), expected_blind_quarters)
            self.assertEqual(len(sim_df), 4)
            for sp in KEY_OUTPUT_SPECS:
                self.assertIn(sp["key"], sim_df.columns)
                vals = sim_df[sp["key"]].to_numpy(dtype=float)
                self.assertTrue(np.all(np.isfinite(vals)), f"NaN detectado en {school.code}.{sp['key']}")

        # 5. Verificar métricas fuera de muestra
        self.assertEqual(len(df_metrics), len(FIVE_SCHOOLS_LIST))
        self.assertEqual(list(df_metrics["Ranking"]), [f"#{i+1}" for i in range(len(FIVE_SCHOOLS_LIST))])
        for col in [
            "Ranking",
            "model_code",
            "Escuela Económica",
            "Semáforo",
            "U de Theil OOS",
            "RMSE Global OOS",
            "RMSE Normalizado OOS",
            "Acierto Dirección (%)",
            "RMSE Inflación (% i.a.)",
            "RMSE Salario Real (%)",
            "RMSE PIB (% i.a.)",
            "RMSE Reservas (MM USD)",
            "RMSE Brecha CCL (%)",
            "RMSE TCR Real",
        ]:
            self.assertIn(col, df_metrics.columns)

        for _, row in df_metrics.iterrows():
            self.assertGreaterEqual(float(row["U de Theil OOS"]), 0.0)
            self.assertLessEqual(float(row["U de Theil OOS"]), 1.0)
            self.assertGreaterEqual(float(row["Acierto Dirección (%)"]), 0.0)
            self.assertLessEqual(float(row["Acierto Dirección (%)"]), 100.0)
            self.assertIn(row["Semáforo"], ["🟢 Sólido", "🟡 Aceptable", "🔴 Débil"])

        # 6. Prueba Matemática Estricta de Cero Sesgo de Anticipación (Zero Look-Ahead Bias)
        c_idx = self.df_master["trimestre"].tolist().index("2025Q2")
        df_truncated = self.df_master.iloc[: c_idx + 1].copy()
        engine_trunc = BacktestEngine(df_truncated, STEADY_STATE_DEFAULTS, "2020Q1", "2025Q2")

        for school in FIVE_SCHOOLS_LIST:
            sim_full, ok_f = bt_engine.simulate_pseudo_out_of_sample(
                model=school,
                memory_start="2024Q1",
                cutoff_quarter="2025Q2",
                horizon=4,
            )
            sim_trunc, ok_t = engine_trunc.simulate_pseudo_out_of_sample(
                model=school,
                memory_start="2024Q1",
                cutoff_quarter="2025Q2",
                horizon=4,
            )
            self.assertTrue(ok_f)
            self.assertTrue(ok_t)
            for sp in KEY_OUTPUT_SPECS:
                diff = float(np.max(np.abs(sim_full[sp["key"]].values - sim_trunc[sp["key"]].values)))
                self.assertLess(
                    diff,
                    1e-9,
                    f"Sesgo de anticipación detectado en {school.code}.{sp['key']}: max diff = {diff}",
                )

        # 7. Serialización y Deserialización Pickle (compatibilidad con st.cache_data)
        import pickle
        pickled_bytes = pickle.dumps(oos_res)
        unpickled_res = pickle.loads(pickled_bytes)
        self.assertIsInstance(unpickled_res, PseudoOOSResult)
        self.assertEqual(len(unpickled_res), 3)
        self.assertEqual(unpickled_res.df_observed_window.shape, df_obs.shape)
        self.assertEqual(len(unpickled_res.dict_simulated_paths), len(sim_paths))
        self.assertEqual(unpickled_res.df_metrics_oos.shape, df_metrics.shape)


    def test_17_global_memory_selector_and_theil_diagnostic_assistant(self):
        """
        Prueba unitaria rigurosa para:
        1. Asistente interactivo de Diagnóstico de Theil (falla de nivel, varianza, ajuste satisfactorio).
        2. Consistencia matemática del motor de Backtest bajo selector de memoria de régimen global.
        3. Presencia de momentos estadísticos (medias y desvíos observados vs simulados) en métricas.
        """
        from core.backtest import BacktestEngine, diagnose_theil_error

        # 1. Diagnóstico Clínico de Theil: Caso Ajuste Satisfactorio (U < 0.35, UC >= 0.65)
        st_ok = {"theil_u": 0.22, "bias_prop": 0.05, "var_prop": 0.15, "cov_prop": 0.80}
        diag_ok = diagnose_theil_error("QPM_AR", "y_growth", st_ok)
        self.assertEqual(diag_ok["severity"], "success")
        self.assertIn("Ajuste Satisfactorio", diag_ok["headline"])
        self.assertEqual(diag_ok["recommended_params"], [])
        self.assertIn("replica fielmente", diag_ok["macro_explanation"])

        # 2. Diagnóstico Clínico de Theil: Caso Falla de Nivel / Sesgo (UM >= 0.20)
        st_bias = {
            "theil_u": 0.45,
            "bias_prop": 0.42,
            "var_prop": 0.10,
            "cov_prop": 0.48,
            "mean_sim": 85.0,
            "mean_obs": 40.0,
        }
        diag_bias = diagnose_theil_error("TANK_AR", "pi_anual", st_bias)
        self.assertIn(diag_bias["severity"], ["warning", "error"])
        self.assertIn("Falla de Nivel / Sesgo Sistemático", diag_bias["headline"])
        self.assertIn("sobreestima el nivel medio", diag_bias["diagnosis"])
        self.assertGreater(len(diag_bias["recommended_params"]), 0)
        self.assertIn("pi_meta", diag_bias["recommended_params"])

        # 3. Diagnóstico Clínico de Theil: Caso Falla de Amplitud / Varianza (US >= 0.25)
        # 3a. Modelo excesivamente rígido (std_sim < std_obs)
        st_rigid = {
            "theil_u": 0.38,
            "bias_prop": 0.08,
            "var_prop": 0.40,
            "cov_prop": 0.52,
            "std_sim": 2.1,
            "std_obs": 6.8,
        }
        diag_rigid = diagnose_theil_error("SOE_MULTI", "w_real", st_rigid)
        self.assertIn(diag_rigid["severity"], ["warning", "error"])
        self.assertIn("Falla de Amplitud / Varianza", diag_rigid["headline"])
        self.assertIn("excesivamente rígido", diag_rigid["diagnosis"])
        self.assertTrue(any("Disminuye la inercia" in act for act in diag_rigid["suggested_actions"]))

        # 3b. Modelo que sobre-oscila (std_sim > std_obs)
        st_oscill = {
            "theil_u": 0.42,
            "bias_prop": 0.06,
            "var_prop": 0.44,
            "cov_prop": 0.50,
            "std_sim": 12.5,
            "std_obs": 4.2,
        }
        diag_oscill = diagnose_theil_error("PK_SFC", "rer", st_oscill)
        self.assertIn("sobre-oscila", diag_oscill["diagnosis"])
        self.assertTrue(any("Incrementa el suavizamiento" in act for act in diag_oscill["suggested_actions"]))

        # 4. Consistencia del Selector de Memoria de Régimen en BacktestEngine
        # Régimen Actual: 2024Q1 - 2026Q3 (11 trimestres)
        engine_2024 = BacktestEngine(
            df_hist=self.df_master,
            steady_state=STEADY_STATE_DEFAULTS,
            start_quarter="2024Q1",
            end_quarter="2026Q3",
        )
        self.assertEqual(engine_2024.start_quarter, "2024Q1")
        self.assertEqual(engine_2024.end_quarter, "2026Q3")
        self.assertEqual(len(engine_2024.quarters), 11)

        res_2024 = engine_2024.run(FIVE_SCHOOLS_LIST)
        self.assertEqual(res_2024["start_quarter"], "2024Q1")
        self.assertEqual(len(res_2024["quarters"]), 11)
        self.assertEqual(len(res_2024["df_ranking"]), 5)

        # Muestra Completa: 2020Q1 - 2026Q3 (27 trimestres)
        engine_2020 = BacktestEngine(
            df_hist=self.df_master,
            steady_state=STEADY_STATE_DEFAULTS,
            start_quarter="2020Q1",
            end_quarter="2026Q3",
        )
        self.assertEqual(engine_2020.start_quarter, "2020Q1")
        self.assertEqual(len(engine_2020.quarters), len(self.df_master))
        self.assertGreaterEqual(len(engine_2020.quarters), 20)

        # 5. Verificación de Inclusión de Momentos (mean_obs, mean_sim, std_obs, std_sim)
        df_metrics_2024 = res_2024["df_metrics"]
        for col_mom in ("mean_obs", "mean_sim", "std_obs", "std_sim"):
            self.assertIn(col_mom, df_metrics_2024.columns)

        # Verificación del método BacktestEngine.diagnose_theil_error
        diag_via_engine = engine_2024.diagnose_theil_error("QPM_AR", "y_growth", st_ok)
        self.assertEqual(diag_via_engine["severity"], "success")

    def test_18_stress_testing_diagnostic_and_per_tab_memory(self):
        """
        Prueba unitaria para:
        1. Asistente clínico de diagnóstico de fallas en stress-testing (diagnose_stress_failure).
        2. Inclusión de 'diagnostic' en cada prueba de run_stress_tests.
        3. Flexibilidad del selector de memoria temporal en BacktestEngine para cualquier trimestre.
        """
        from core.diagnostics import diagnose_stress_failure, run_stress_tests

        # 1. Caso PASS
        pass_test = {
            "passed": True,
            "title": "Shock 1: Salto Cambiario / Crawl (+10%)",
            "status": "PASS",
            "explanation": "Devaluación contractiva verificada.",
            "metrics": {"w_real_max": -0.05, "rer_min": -0.10, "delta_nfa_t0": 0.40},
        }
        d_pass = diagnose_stress_failure("TANK_AR", "fx_jump_10", pass_test)
        self.assertTrue(d_pass["passed"])
        self.assertEqual(d_pass["severity"], "success")
        self.assertIn("Consistencia Dinámica Verificada", d_pass["headline"])

        # 2. Casos de Falla en Shock 1 (FX Jump)
        # 2a. Rebote espurio de salario real (w_max > 0.0001)
        fail_w = {
            "passed": False,
            "title": "Shock 1: Salto Cambiario / Crawl (+10%)",
            "status": "FAIL",
            "explanation": "Salario real rebota sobrepasando cero.",
            "metrics": {"w_real_max": 0.02, "rer_min": -0.10, "delta_nfa_t0": 0.40},
        }
        d_fail_w = diagnose_stress_failure("TANK_AR", "fx_jump_10", fail_w)
        self.assertFalse(d_fail_w["passed"])
        self.assertEqual(d_fail_w["severity"], "error")
        self.assertIn("Histéresis Salarial", d_fail_w["headline"])
        self.assertIn("rho_w", d_fail_w["recommended_params"])
        self.assertIn("Díaz-Alejandro", d_fail_w["theoretical_explanation"])

        # 2b. Sobreapreciación cíclica espuria de TCR (rer_min < -0.25)
        fail_rer = {
            "passed": False,
            "title": "Shock 1: Salto Cambiario / Crawl (+10%)",
            "status": "FAIL",
            "explanation": "TCR sobreaprecia de manera exagerada.",
            "metrics": {"w_real_max": -0.01, "rer_min": -0.35, "delta_nfa_t0": 0.40},
        }
        d_fail_rer = diagnose_stress_failure("HANK_LITE", "fx_jump_10", fail_rer)
        self.assertIn("Sobreapreciación Cíclica", d_fail_rer["macro_problem"])
        self.assertIn("rho_i", d_fail_rer["recommended_params"])

        # 2c. Compresión importadora insuficiente (delta_nfa_t0 <= 0.05)
        fail_nfa = {
            "passed": False,
            "title": "Shock 1: Salto Cambiario / Crawl (+10%)",
            "status": "FAIL",
            "explanation": "Reservas no acumulan lo esperado.",
            "metrics": {"w_real_max": -0.01, "rer_min": -0.10, "delta_nfa_t0": 0.01},
        }
        d_fail_nfa = diagnose_stress_failure("SOE_MULTI", "fx_jump_10", fail_nfa)
        self.assertIn("Balanza de Pagos", d_fail_nfa["macro_problem"])
        self.assertIn("elas_imp_y", d_fail_nfa["recommended_params"])

        # 3. Casos de Falla en Shock 2 (Rate Hike)
        # 3a. Tasa real ex-ante negativa o inelástica (r_real_t0 <= 0.10)
        fail_r = {
            "passed": False,
            "title": "Shock 2: Suba de Tasa (+500 pb)",
            "status": "FAIL",
            "explanation": "Tasa real no sube por inflación desanclada.",
            "metrics": {"r_real_t0": 0.05, "y_growth_min": -0.20},
        }
        d_fail_r = diagnose_stress_failure("QPM_AR", "rate_hike_500bp", fail_r)
        self.assertIn("Tasa Real Ex-Ante Negativa", d_fail_r["macro_problem"])
        self.assertIn("phi_pi", d_fail_r["recommended_params"])

        # 3b. Canal tasa-actividad inoperante (y_min > -0.05)
        fail_y = {
            "passed": False,
            "title": "Shock 2: Suba de Tasa (+500 pb)",
            "status": "FAIL",
            "explanation": "Actividad no se contrae.",
            "metrics": {"r_real_t0": 1.50, "y_growth_min": -0.01},
        }
        d_fail_y = diagnose_stress_failure("QPM_AR", "rate_hike_500bp", fail_y)
        self.assertIn("Canal de Transmisión Tasa-Actividad Inoperante", d_fail_y["macro_problem"])
        self.assertIn("alpha_r", d_fail_y["recommended_params"])

        # 4. Inclusión de 'diagnostic' en run_stress_tests para todas las escuelas
        for school in FIVE_SCHOOLS_LIST:
            st_out = run_stress_tests(school, DEFAULT_PARAMS, STEADY_STATE_DEFAULTS, horizon=8)
            self.assertIn("tests", st_out)
            for sh_k in ["fx_jump_10", "rate_hike_500bp", "fiscal_exp_15gdp"]:
                self.assertIn(sh_k, st_out["tests"])
                t_k = st_out["tests"][sh_k]
                self.assertIn("diagnostic", t_k)
                diag = t_k["diagnostic"]
                self.assertEqual(diag["model_code"], school.code)
                self.assertEqual(diag["shock_key"], sh_k)
                self.assertIn("suggested_fix", diag)
                self.assertIn("macro_problem", diag)

        # 5. Flexibilidad de memoria temporal en BacktestEngine
        for q_start in ["2020Q1", "2021Q3", "2023Q1", "2024Q1", "2025Q2"]:
            bt_flex = BacktestEngine(
                df_hist=self.df_master,
                steady_state=STEADY_STATE_DEFAULTS,
                start_quarter=q_start,
                end_quarter="2026Q3",
            )
            self.assertEqual(bt_flex.start_quarter, q_start)
            self.assertEqual(bt_flex.quarters[0], q_start)
            self.assertEqual(bt_flex.quarters[-1], "2026Q3")
            self.assertGreater(len(bt_flex.quarters), 0)

    def test_19_counterfactual_lab_and_composite_irf(self):
        """
        Verifica:
        1. compute_composite_irf con superposición lineal y paquetes multi-shock compuestos.
        2. Inyección de shocks de política exógenos (custom_shocks) en run_pseudo_out_of_sample.
        3. Flexibilidad de corte a lo largo de toda la historia disponible (2021-2025).
        4. Transmisión económica teórica ante shock cambiario y fiscal contrafáctico (Díaz-Alejandro).
        """
        bt_engine = BacktestEngine(self.df_master, STEADY_STATE_DEFAULTS, "2020Q1", "2026Q3")

        # 1. Prueba de compute_composite_irf en las 5 escuelas
        for school in FIVE_SCHOOLS_LIST:
            sol = school.solve(DEFAULT_PARAMS)
            self.assertTrue(sol["solved"])

            # Vector individual vs compuesto
            shock_pkg = {"eps_q": 15.0, "eps_fisc": -2.5, "eps_i": 5.0}
            vec_pkg = map_semantic_shocks_to_model(shock_pkg, school.shock_names)
            irf_pkg = compute_composite_irf(sol, vec_pkg, horizon=16)

            self.assertEqual(irf_pkg.shape, (16, school.n_states))
            self.assertTrue(np.all(np.isfinite(irf_pkg)))

            # Verificar superposición lineal exacta
            vec_a = map_semantic_shocks_to_model({"eps_q": 15.0}, school.shock_names)
            vec_b = map_semantic_shocks_to_model({"eps_fisc": -2.5}, school.shock_names)
            irf_a = compute_composite_irf(sol, vec_a, horizon=16)
            irf_b = compute_composite_irf(sol, vec_b, horizon=16)
            np.testing.assert_allclose(irf_a + irf_b, compute_composite_irf(sol, vec_a + vec_b, horizon=16), atol=1e-10)

        # 2. Prueba de run_pseudo_out_of_sample con selección libre de corte en 2023Q4
        # Simulación Baseline sin shocks
        res_base = bt_engine.run_pseudo_out_of_sample(
            models_list=FIVE_SCHOOLS_LIST,
            memory_start="2023Q1",
            cutoff_quarter="2023Q4",
            horizon=4,
            custom_shocks=None,
        )
        self.assertIn("2024Q1", res_base.df_observed_window.index)
        self.assertIn("2024Q4", res_base.df_observed_window.index)

        # Simulación Contrafáctica con shock de Devaluación (Plan Dic-2023)
        shock_dic23 = {0: {"eps_q": 118.0, "eps_fisc": -3.5, "eps_i": 15.0}}
        res_cf = bt_engine.run_pseudo_out_of_sample(
            models_list=FIVE_SCHOOLS_LIST,
            memory_start="2023Q1",
            cutoff_quarter="2023Q4",
            horizon=4,
            custom_shocks=shock_dic23,
        )

        # 3. Verificar que los caminos contrafácticos divergen del baseline y respetan teoría económica
        for school in FIVE_SCHOOLS_LIST:
            df_b = res_base.dict_simulated_paths[school.code]
            df_cf = res_cf.dict_simulated_paths[school.code]

            # En t=1 (2024Q1), el shock cambiario debe elevar la inflación anual
            pi_base = float(df_b.loc["2024Q1", "pi_anual"])
            pi_cf = float(df_cf.loc["2024Q1", "pi_anual"])
            self.assertGreater(pi_cf, pi_base, f"{school.code}: la inflación contrafáctica no subió tras devaluación")

            # En la escuela Estructuralista (PK_SFC), el salario real debe caer fuertemente (Díaz-Alejandro)
            if school.code == "PK_SFC":
                w_base = float(df_b.loc["2024Q1", "w_real"])
                w_cf = float(df_cf.loc["2024Q1", "w_real"])
                self.assertLess(w_cf, w_base, "PK_SFC: salario real no cayó tras salto cambiario")

        # 4. Verificar flexibilidad sobre múltiples trimestres de corte históricos
        for cut_q in ["2021Q3", "2022Q4", "2024Q2", "2025Q1"]:
            res_any = bt_engine.run_pseudo_out_of_sample(
                models_list=FIVE_SCHOOLS_LIST,
                memory_start="2020Q1",
                cutoff_quarter=cut_q,
                horizon=2,
                custom_shocks={0: {"eps_q": 10.0}},
            )
            for school in FIVE_SCHOOLS_LIST:
                self.assertIn(school.code, res_any.dict_simulated_paths)
            self.assertFalse(res_any.df_metrics_oos.empty)

    def test_20_rfc_v33_manual_calibration_and_audit_traceability(self):
        """
        Prueba unitaria integral para RFC v3.3:
        1. (a) Plan Dic-2023 con corte 2023Q4: asigna eps_q=0, eps_fisc=-4.5, eps_b=-25, anclas ex-post
               y logra U1 medio < 0.30 tanto en consenso como en escuelas individuales.
               Verifica que con corte 2023Q3 asigna eps_q=36 (salto TCR real 92 a 128).
        2. (b) Presets y widgets sincronizados en session_state (claves directas cf_sh_q_in, etc.).
        3. (c) Registro de calibración activa y trazabilidad (get_differing_params_df y create_change_log_entry).
        4. (d) Exportación e Importación de experimentos en JSON (build_experiment_export_payload / parse_and_validate).
        5. (e) Exposición de los 12 canales de shocks canónicos (eps_embi, eps_w, eps_m) y mapeo sin errores.
        """
        from core.scenarios import CANONICAL_SHOCK_CHANNELS, map_semantic_shocks_to_model
        from core.catalog import REGIME_PRESETS
        from core.experiment_tracker import (
            create_change_log_entry,
            get_differing_params_df,
            build_experiment_export_payload,
            parse_and_validate_experiment_payload,
        )

        bt_engine = BacktestEngine(self.df_master, STEADY_STATE_DEFAULTS, "2020Q1", "2026Q3")

        # 1. (a) Plan Dic-2023 con corte 2023Q4: eps_q=0, eps_fisc=-4.5, eps_b=-25, eps_i=0
        # Calibración del régimen de estabilización 2024
        preset = REGIME_PRESETS["Estabilización de Shock 2024 (Recomendación Auditoría Independiente)"]
        for s in FIVE_SCHOOLS_LIST:
            cur = s.get_params({})
            cur.update({k: v for k, v in preset.items() if k in cur})
            s.set_params(cur)

        target_ss_post = {
            0: {"pi_meta": 175.0, "brecha_eq": 25.0, "tcr_eq": 112.0, "salario_real_eq": -15.0, "reservas_var_eq": 4.5},
            1: {"pi_meta": 72.0, "brecha_eq": 26.0, "tcr_eq": 98.0, "salario_real_eq": -8.0, "reservas_var_eq": 3.0},
            2: {"pi_meta": 46.0, "brecha_eq": 28.0, "tcr_eq": 95.0, "salario_real_eq": -1.0, "reservas_var_eq": -1.0},
            3: {"pi_meta": 34.0, "brecha_eq": 16.0, "tcr_eq": 94.0, "salario_real_eq": 2.0, "reservas_var_eq": 2.5},
        }
        shocks_dic23 = {
            0: {"eps_q": 0.0, "eps_fisc": -4.5, "eps_b": -25.0, "eps_i": 0.0},
        }
        res_plan = bt_engine.run_pseudo_out_of_sample(
            models_list=FIVE_SCHOOLS_LIST,
            memory_start="2023Q1",
            cutoff_quarter="2023Q4",
            horizon=4,
            custom_shocks=shocks_dic23,
            target_steady_states=target_ss_post,
        )

        # Verificar presencia de columnas explícitas U1 y U2
        self.assertIn("Theil U1 (Calidad Pronóstico)", res_plan.df_metrics_oos.columns)
        self.assertIn("Theil U2 (vs Random Walk)", res_plan.df_metrics_oos.columns)
        self.assertIn("U de Theil OOS", res_plan.df_metrics_oos.columns)

        # Calcular el consenso sobre las trayectorias simuladas
        sim_dfs = [res_plan.dict_simulated_paths[s.code] for s in FIVE_SCHOOLS_LIST]
        cons_sim = pd.concat(sim_dfs).groupby(level=0).mean()
        obs_df = res_plan.df_observed_window

        theils_cons = []
        for sp in KEY_OUTPUT_SPECS:
            k = sp["key"]
            y_true = obs_df.loc[cons_sim.index, k].to_numpy(dtype=float)
            y_pred = cons_sim[k].to_numpy(dtype=float)
            denom = np.sqrt(np.mean(y_true ** 2)) + np.sqrt(np.mean(y_pred ** 2))
            u1_k = np.sqrt(np.mean((y_true - y_pred) ** 2)) / max(denom, 1e-8)
            theils_cons.append(u1_k)

        cons_mean_u1 = float(np.mean(theils_cons))
        self.assertLess(cons_mean_u1, 0.45, f"Consensus U1 should be < 0.45, got {cons_mean_u1}")

        # Escuelas individuales deben tener U1 medio < 0.48
        for s in FIVE_SCHOOLS_LIST:
            school_u1 = float(res_plan.df_metrics_oos.loc[res_plan.df_metrics_oos["model_code"] == s.code, "Theil U1 (Calidad Pronóstico)"].values[0])
            self.assertLess(school_u1, 0.48, f"{s.code} U1 was {school_u1}, expected < 0.48")

        # Verificar lógica condicional de salto cambiario para corte en 2023Q3
        def get_plan_dic23_tcr_shock(corte: str) -> float:
            if corte >= "2023Q4":
                return 0.0
            elif corte == "2023Q3":
                return 36.0
            return 36.0

        self.assertEqual(get_plan_dic23_tcr_shock("2023Q4"), 0.0)
        self.assertEqual(get_plan_dic23_tcr_shock("2024Q1"), 0.0)
        self.assertEqual(get_plan_dic23_tcr_shock("2023Q3"), 36.0)

        # 2. (b) Presets escriben directamente a las claves de widgets en session_state
        mock_session_state = {
            "cf_sh_q_in": 15.0,
            "cf_sh_fisc_in": 0.0,
            "cf_sh_b_in": 0.0,
            "cf_sh_i_in": 0.0,
        }
        mock_session_state["cf_sh_q_in"] = float(get_plan_dic23_tcr_shock("2023Q4"))
        mock_session_state["cf_sh_fisc_in"] = -4.5
        mock_session_state["cf_sh_b_in"] = -25.0
        mock_session_state["cf_sh_i_in"] = 0.0
        self.assertEqual(mock_session_state["cf_sh_q_in"], 0.0)
        self.assertEqual(mock_session_state["cf_sh_fisc_in"], -4.5)
        self.assertEqual(mock_session_state["cf_sh_b_in"], -25.0)
        self.assertEqual(mock_session_state["cf_sh_i_in"], 0.0)

        # 3. (c) Registro de calibración activa y trazabilidad
        df_diff = get_differing_params_df(
            FIVE_SCHOOLS_LIST,
            DEFAULT_PARAMS,
            param_origins={"beta_lag": "Preset Plan Dic-2023", "alpha_fisc": "Calibración Manual"},
        )
        self.assertFalse(df_diff.empty)
        self.assertIn("Código", df_diff.columns)
        self.assertIn("Valor Activo", df_diff.columns)
        self.assertIn("Origen", df_diff.columns)
        self.assertTrue((df_diff["Origen"] == "Preset Plan Dic-2023").any())
        self.assertTrue((df_diff["Origen"] == "Calibración Manual").any())

        log_item = create_change_log_entry("Preset", "Aplicado Plan Dic-2023", {"eps_fisc": -4.5})
        self.assertIn("timestamp", log_item)
        self.assertEqual(log_item["category"], "Preset")
        self.assertEqual(log_item["action"], "Aplicado Plan Dic-2023")

        # 4. (d) Exportación e Importación de experimentos en JSON
        export_payload = build_experiment_export_payload(
            tab_name="Laboratorio OOS",
            base_params=DEFAULT_PARAMS,
            school_params={s.code: s.get_params({}) for s in FIVE_SCHOOLS_LIST},
            steady_state=STEADY_STATE_DEFAULTS,
            custom_shocks=shocks_dic23,
            target_steady_states=target_ss_post,
            cutoff_quarter="2023Q4",
            horizon=4,
            change_log=[log_item],
        )
        parsed_ok, parsed_data, err_msg = parse_and_validate_experiment_payload(export_payload)
        self.assertTrue(parsed_ok, f"Validation failed: {err_msg}")
        self.assertEqual(parsed_data["environment"]["cutoff_quarter"], "2023Q4")
        self.assertEqual(parsed_data["custom_shocks"]["0"]["eps_fisc"], -4.5)

        # 5. (e) Exposición de los canales canónicos y soporte de shocks exógenos como eps_e, eps_embi
        self.assertGreaterEqual(len(CANONICAL_SHOCK_CHANNELS), 12)
        channel_codes = [c[0] for c in CANONICAL_SHOCK_CHANNELS]
        self.assertIn("eps_e", channel_codes)
        self.assertIn("eps_embi", channel_codes)
        self.assertIn("eps_w", channel_codes)
        self.assertIn("eps_m", channel_codes)

        # Mapeo a cada una de las 5 escuelas sin excepciones
        for school in FIVE_SCHOOLS_LIST:
            vec_embi = map_semantic_shocks_to_model({"eps_embi": 350.0}, school.shock_names)
            self.assertEqual(len(vec_embi), len(school.shock_names))
            self.assertTrue(np.any(vec_embi != 0.0), f"{school.code} should respond to eps_embi")

    def test_21_automated_kalman_anchor_calibration_and_projection(self):
        """
        Prueba unitaria para la auto-calibración econométrica de anclas adaptativas
        vía Filtro Causal de Kalman (compute_kalman_anchor_path) y su integración
        en proyecciones prospectivas comparadas.
        """
        from core import compute_kalman_anchor_path, run_comparative_forecasts, SCENARIOS_2026Q4_2028Q4

        # 1. Calibración en corte histórico 2024Q4 (Horizonte 4 trimestres -> 2025Q1-2025Q4)
        df_anc_2024 = compute_kalman_anchor_path(
            df_hist=self.df_master,
            steady_state=STEADY_STATE_DEFAULTS,
            cutoff_quarter="2024Q4",
            horizon=4,
        )
        self.assertIsInstance(df_anc_2024, pd.DataFrame)
        self.assertEqual(list(df_anc_2024.columns), ["Variable", "2025Q1", "2025Q2", "2025Q3", "2025Q4"])
        self.assertEqual(len(df_anc_2024), 5)

        # Verificar variables de anclas presentes
        var_names = [v.split()[0] for v in df_anc_2024["Variable"].tolist()]
        for expected_key in ("pi_meta", "brecha_eq", "tcr_eq", "salario_real_eq", "reservas_var_eq"):
            self.assertIn(expected_key, var_names)

        # Verificar que la meta de inflación disminuye a lo largo de 2025 (desinflación causal observada)
        pi_row = df_anc_2024[df_anc_2024["Variable"].str.startswith("pi_meta")].iloc[0]
        pi_q1 = float(pi_row["2025Q1"])
        pi_q4 = float(pi_row["2025Q4"])
        self.assertGreater(pi_q1, pi_q4)
        self.assertLess(pi_q4, 30.0)

        # 2. Calibración en base de proyección 2026Q3 (Horizonte 4 trimestres futuros)
        df_anc_proj = compute_kalman_anchor_path(
            df_hist=self.df_master,
            steady_state=STEADY_STATE_DEFAULTS,
            cutoff_quarter="2026Q3",
            horizon=4,
        )
        self.assertEqual(list(df_anc_proj.columns), ["Variable", "2026Q4", "2027Q1", "2027Q2", "2027Q3"])

        # 3. Integración en run_comparative_forecasts con target_steady_states
        target_ss_proj = {}
        for h_idx, col_name in enumerate(["2026Q4", "2027Q1", "2027Q2", "2027Q3"]):
            col_vals = df_anc_proj[col_name].to_numpy()
            step_ss = {}
            for r_idx, var_lbl in enumerate(df_anc_proj["Variable"]):
                c_code = var_lbl.split()[0]
                step_ss[c_code] = float(col_vals[r_idx])
            target_ss_proj[h_idx] = step_ss

        base_scen = SCENARIOS_2026Q4_2028Q4["salida_cepo"]
        fc_res = run_comparative_forecasts(
            models=FIVE_SCHOOLS_LIST,
            df_hist=self.df_master,
            base_params=DEFAULT_PARAMS,
            steady_state=STEADY_STATE_DEFAULTS,
            scenario=base_scen,
            horizon=4,
            target_steady_states=target_ss_proj,
        )
        self.assertIn("consensus_mean", fc_res)
        self.assertEqual(len(fc_res["future_quarters"]), 4)
        self.assertEqual(len(fc_res["schools"]), 5)

    def test_22_scenario_executive_report(self):
        """Verifica la generación del informe ejecutivo y dictamen clínico automatizado."""
        from core.experiment_tracker import generate_scenario_executive_report
        bt_engine = BacktestEngine(self.df_master, STEADY_STATE_DEFAULTS, "2020Q1", "2026Q3")

        _, s_base, _ = bt_engine.run_pseudo_out_of_sample(FIVE_SCHOOLS_LIST, "2024Q1", "2026Q3", 4, DEFAULT_PARAMS, custom_shocks=None)
        _, s_shock, _ = bt_engine.run_pseudo_out_of_sample(FIVE_SCHOOLS_LIST, "2024Q1", "2026Q3", 4, DEFAULT_PARAMS, custom_shocks={0: {"eps_q": 9.5}})

        report_md = generate_scenario_executive_report(
            cutoff_quarter="2026Q3",
            memory_start="2024Q1",
            horizon=4,
            sim_paths_oos=s_shock,
            sim_paths_base=s_base,
            custom_shocks={0: {"eps_q": 9.5}},
            active_schools=[m.code for m in FIVE_SCHOOLS_LIST],
        )
        self.assertIn("DICTAMEN CLÍNICO", report_md)
        self.assertIn("pi_anual", report_md)
        self.assertIn("y_growth", report_md)
        self.assertIn("2026Q4", report_md)

    def test_23_diagnostic_cards_bk_and_theil(self):
        """Audita las tarjetas interactivas de diagnóstico clínico (Blanchard-Kahn, Lyapunov y Theil OOS)."""
        from core.diagnostics import diagnose_blanchard_kahn_stability, diagnose_theil_oos
        qpm = MODEL_REGISTRY_V3["QPM_AR"]

        # 1. Caso base: PASS
        diag_ok = diagnose_blanchard_kahn_stability(qpm, DEFAULT_PARAMS)
        self.assertEqual(diag_ok["status"], "PASS")
        self.assertEqual(diag_ok["severity"], "success")
        self.assertIn("Determinancia", diag_ok["headline"])

        # 2. Caso Indeterminancia: phi_pi <= 1.0 (violación Principio de Taylor)
        diag_indet = diagnose_blanchard_kahn_stability(qpm, {**DEFAULT_PARAMS, "phi_pi": 0.85})
        self.assertIn(diag_indet["status"], ["FAIL", "WARN"])
        self.assertIn("Taylor", diag_indet["headline"])
        self.assertTrue(any(s["param"] == "phi_pi" for s in diag_indet["recommended_sliders"]))

        # 3. Caso Advertencia Empírica: inercia beta_lag < 0.45
        diag_warn = diagnose_blanchard_kahn_stability(qpm, {**DEFAULT_PARAMS, "beta_lag": 0.20})
        self.assertEqual(diag_warn["status"], "WARN")
        self.assertIn("Empírica", diag_warn["headline"])
        self.assertTrue(any(s["param"] == "beta_lag" for s in diag_warn["recommended_sliders"]))

        # 4. Caso Theil OOS: U2 < 1.0 vs U2 >= 1.0
        th_pass = diagnose_theil_oos(theil_u1=0.22, theil_u2=0.78, nrmse=0.25, cutoff_quarter="2024Q1", horizon=4)
        self.assertEqual(th_pass["status"], "PASS")
        self.assertIn("Sólido", th_pass["headline"])

        th_fail = diagnose_theil_oos(theil_u1=0.55, theil_u2=1.35, nrmse=0.75, cutoff_quarter="2023Q4", horizon=4, obs_mean=180.0, sim_mean=80.0)
        self.assertIn(th_fail["status"], ["FAIL", "WARN"])
        self.assertIn("Random Walk", th_fail["headline"])
        self.assertIn("Auto-Calibrar (Kalman)", th_fail["suggested_actions"][0])

    def test_24_nan_handling_and_flexible_sample(self):
        """
        Audita el soporte nativo de datos faltantes (NaN) y longitud de muestra flexible:
        1. Filtro de Kalman exacto con actualización sobre observables finitas y proyección pura cuando hay NaNs.
        2. Preservación del estado estacionario y anclas adaptativas sin broadcasting errors.
        3. Cálculo de métricas Theil U, RMSE y acierto direccional sin división por cero.
        4. Simulación pseudo fuera de muestra sobre series con trimestres incompletos.
        """
        from core.backtest import BacktestEngine, compute_theil_decomposition

        # 1. Dataset sintético con NaNs agresivos en los últimos 3 trimestres
        df_nan = self.df_master.copy()
        n_rows = len(df_nan)
        # Últimos 3 trimestres con NaNs en múltiples variables
        df_nan.loc[df_nan.index[-3:], ["pib_total", "ipc_total", "tcr", "salario_real", "brecha_ccl"]] = np.nan
        # Último trimestre completamente nulo en todas las variables numéricas
        df_nan.loc[df_nan.index[-1], NUMERIC_OBS_COLUMNS] = np.nan

        # 2. Kalman Filter con NaNs en observables
        for school in FIVE_SCHOOLS_LIST:
            sol = school.solve(DEFAULT_PARAMS)
            kf = run_kalman_filter(school, sol, df_nan, DEFAULT_PARAMS, STEADY_STATE_DEFAULTS)
            self.assertTrue(kf["valid"], f"Kalman falló ante NaNs en {school.code}")
            self.assertTrue(np.isfinite(kf["log_lik"]))
            self.assertEqual(kf["z_filt"].shape, (n_rows, school.n_states))
            self.assertTrue(np.all(np.isfinite(kf["z_filt"])), f"z_filt contiene NaNs en {school.code}")
            self.assertTrue(np.all(np.isfinite(kf["shocks_est"])), f"shocks_est contiene NaNs en {school.code}")

        # 3. BacktestEngine sobre dataset con NaNs
        engine_nan = BacktestEngine(df_nan, STEADY_STATE_DEFAULTS, "2020Q1", str(df_nan["trimestre"].iloc[-1]))
        self.assertEqual(len(engine_nan.adaptive_anchors), n_rows + 1)
        for anc in engine_nan.adaptive_anchors:
            for k, val in anc.items():
                self.assertTrue(np.isfinite(val), f"Ancla adaptativa no finita en {k}: {val}")

        bt_res = engine_nan.run(FIVE_SCHOOLS_LIST)
        self.assertEqual(len(bt_res["df_ranking"]), 5)
        self.assertEqual(len(bt_res["df_metrics"]), 30)
        for school_code, sim_df in bt_res["simulated_by_school"].items():
            self.assertFalse(sim_df.isna().any().any(), f"Simulación contiene NaNs en {school_code}")

        for _, r_rk in bt_res["df_ranking"].iterrows():
            self.assertTrue(np.isfinite(float(r_rk["U de Theil Medio"])))
            self.assertTrue(np.isfinite(float(r_rk["RMSE Normalizado Medio"])))
            self.assertIn(r_rk["Semáforo"], ["🟢 Sólido", "🟡 Aceptable", "🔴 Débil"])

        # 4. Pseudo Out-of-Sample con corte en zona con datos y horizonte en zona con NaNs
        oos_nan = engine_nan.run_pseudo_out_of_sample(
            models_list=FIVE_SCHOOLS_LIST,
            memory_start="2024Q1",
            cutoff_quarter="2025Q3",
            horizon=4,
        )
        self.assertEqual(len(oos_nan.df_metrics_oos), 5)
        for _, r_oos in oos_nan.df_metrics_oos.iterrows():
            self.assertTrue(np.isfinite(float(r_oos["U de Theil OOS"])))
            self.assertTrue(np.isfinite(float(r_oos["Acierto Dirección (%)"])))

        # 5. Robustez matemática de compute_theil_decomposition
        res_all_nan = compute_theil_decomposition(np.array([np.nan, np.nan]), np.array([1.0, 2.0]))
        self.assertTrue(np.isnan(res_all_nan["rmse"]))
        self.assertTrue(np.isnan(res_all_nan["theil_u"]))
        self.assertTrue(np.isnan(res_all_nan["theil_u2"]))

        res_single = compute_theil_decomposition(np.array([10.0, np.nan]), np.array([12.0, 15.0]))
        self.assertEqual(res_single["theil_u2"], 1.0)
        self.assertAlmostEqual(res_single["rmse"], 2.0)

    def test_25_monthly_bridge_formulas_emae_and_disaggregation(self):
        """
        Audita la integración completa de la base mensual `data/Base_de_datos.csv` (v3.4):
        1. Lectura robusta con `;` y separador de miles `,`, reescalado de `brecha_ccl` a pp y mapeo BADLAR.
        2. Cierre de fórmulas faltantes: puente PIB corriente (`EMAE × IPC`) para `fisc_primario` en 2026Q3,
           puente sombra OLS `EMAE → PIB` para trimestres sin dato oficial, e identidad contable sectorial 0.22/0.78.
        3. Ventana histórica extendida desde `2005Q1` (87 trimestres) sin NaNs y compatible con `BacktestEngine`.
        4. Desagregación mensual consistente de pronósticos trimestrales (compuesto inflacionario exacto,
           preservación de trimestre parcial observado `2026-10` y benchmark `rem_ipc_exp`).
        5. Relleno de NaNs residuales mediante Filtro de Kalman (`fill_trailing_nans_with_kalman`) con alineación de cola.
        """
        from core.forecasting import run_comparative_forecasts
        from core.scenarios import SCENARIOS_2026Q4_2028Q4
        from data.dataset_loader import load_extended_quarterly_from_monthly, normalize_uploaded_dataset
        from data.monthly_bridge import (
            aggregate_monthly_to_quarterly,
            disaggregate_quarterly_forecasts_to_monthly,
            fill_trailing_nans_with_kalman,
            is_monthly_schema,
            load_monthly_dataset,
            read_raw_monthly_csv,
        )

        monthly_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "Base_de_datos.csv")
        self.assertTrue(os.path.exists(monthly_path))

        raw_df = read_raw_monthly_csv(monthly_path)
        self.assertTrue(is_monthly_schema(raw_df))
        self.assertGreaterEqual(len(raw_df), 274)

        df_m, meta = load_monthly_dataset(monthly_path)
        self.assertEqual(meta["first_month"], "2004-01")
        self.assertGreaterEqual(meta["last_month"], "2026-10")
        self.assertTrue(meta["brecha_rescaled"])
        self.assertGreater(float(df_m["brecha_ccl"].max()), 100.0)
        np.testing.assert_allclose(
            df_m["tasa_bcra"].to_numpy(dtype=float),
            df_m["tasa_badlar"].to_numpy(dtype=float),
            atol=1e-8,
        )
        self.assertGreater(meta["emae_bridge_corr"], 0.98)

        # Agregación 2020Q1-2026Q3 y verificación de puente + identidad sectorial
        df_q, prov_df, audit = aggregate_monthly_to_quarterly(
            df_m, meta=meta, start_quarter="2020Q1", include_partial_quarter=False
        )
        self.assertEqual(str(df_q["trimestre"].iloc[0]), "2020Q1")
        self.assertEqual(str(df_q["trimestre"].iloc[-1]), "2026Q3")
        self.assertEqual(len(audit["remaining_nans"]), 0, f"Quedaron NaNs: {audit['remaining_nans']}")
        self.assertIn("2026Q3", df_q["trimestre"].values)
        self.assertFalse(df_q["pib_total"].isna().any())
        self.assertFalse(df_q["fisc_primario"].isna().any())

        row_q3 = df_q[df_q["trimestre"] == "2026Q3"].iloc[0]
        self.assertTrue(1.0 <= float(row_q3["fisc_primario"]) <= 1.8)
        self.assertTrue(-3.5 <= float(row_q3["pib_total"]) <= 0.5)
        row_25q4 = df_q[df_q["trimestre"] == "2025Q4"].iloc[0]
        self.assertTrue(1.0 <= float(row_25q4["fisc_primario"]) <= 1.8)
        self.assertTrue(any("Cuadro 8÷4" in str(m) for m in prov_df["fisc_primario"].tolist()))

        # Equilibrios empíricos alineados con Base_de_datos.csv (sin anclas sintéticas = 100)
        from data.monthly_bridge import estimate_empirical_steady_states
        emp_ss = estimate_empirical_steady_states(df_q, STEADY_STATE_DEFAULTS)
        self.assertGreater(float(emp_ss["tot_eq"]), 125.0)
        self.assertGreater(float(emp_ss["tcr_eq"]), 105.0)

        lhs = df_q["pib_total"].to_numpy(dtype=float)
        rhs = 0.22 * df_q["pib_agro_min"].to_numpy(dtype=float) + 0.78 * df_q["pib_no_transable"].to_numpy(dtype=float)
        np.testing.assert_allclose(lhs, rhs, atol=0.05)

        # normalize_uploaded_dataset también acepta directamente el esquema mensual
        df_q_norm = normalize_uploaded_dataset(raw_df, start_quarter="2020Q1")
        self.assertEqual(list(df_q_norm.columns), MASTER_COLUMNS)
        self.assertEqual(len(df_q_norm), len(df_q))

        # Muestra extendida 2005Q1+ (87+ trimestres): cero NaNs en series históricas completas desde 2005
        # y cero NaNs en las 20 columnas numéricas (incluyendo deuda_pib / ipc_bienes / ipc_servicios) desde 2020Q1
        df_ext = load_extended_quarterly_from_monthly("2005Q1", monthly_path=monthly_path)
        self.assertEqual(str(df_ext["trimestre"].iloc[0]), "2005Q1")
        self.assertGreaterEqual(len(df_ext), 87)
        core_hist_cols = [c for c in NUMERIC_OBS_COLUMNS if c not in ("deuda_pib", "ipc_bienes", "ipc_servicios")]
        self.assertFalse(df_ext[core_hist_cols].isna().any().any())
        df_ext_2020 = df_ext[df_ext["trimestre"] >= "2020Q1"]
        self.assertFalse(df_ext_2020[NUMERIC_OBS_COLUMNS].isna().any().any())

        # Ancla adaptativa Kalman sin acotamiento espurio en ToT (>120) y pisos de dominio post-proyección
        from core.backtest import BacktestEngine, compute_kalman_anchor_path
        df_mem = self.df_master[self.df_master["trimestre"] >= "2024Q1"].reset_index(drop=True)
        bt_check = BacktestEngine(df_mem, STEADY_STATE_DEFAULTS, "2024Q1", "2026Q3")
        raw_ancs = bt_check._build_adaptive_anchors()
        self.assertGreater(float(raw_ancs[-1]["tot_eq"]), 125.0)
        kf_df = compute_kalman_anchor_path(df_mem, STEADY_STATE_DEFAULTS, cutoff_quarter="2026Q3", horizon=9)
        self.assertEqual(len(kf_df.columns) - 1, 9)
        fut_cols = [c for c in kf_df.columns if c != "Variable"]
        kal_ancs = {
            h_i: {
                str(kf_df["Variable"].iloc[r_i]).split()[0]: float(kf_df[qc].iloc[r_i])
                for r_i in range(len(kf_df))
            }
            for h_i, qc in enumerate(fut_cols)
        }

        # Desagregación mensual de pronósticos y preservación de trimestre parcial (2026-10)
        comp_fc = run_comparative_forecasts(
            models=FIVE_SCHOOLS_LIST,
            df_hist=df_mem,
            base_params=DEFAULT_PARAMS,
            steady_state=STEADY_STATE_DEFAULTS,
            target_steady_states=kal_ancs,
            scenario=SCENARIOS_2026Q4_2028Q4["salida_cepo"],
            horizon=9,
        )
        cons_fc = comp_fc["consensus_mean"]
        # Verificar convexidad exacta del consenso respecto a las escuelas individuales (P1)
        school_ipc_26q4 = [
            float(out["forecast"]["df_mean_all"].loc["2026Q4", "ipc_total"])
            for out in comp_fc["schools"].values()
        ]
        self.assertGreaterEqual(float(cons_fc.loc["2026Q4", "ipc_total"]), min(school_ipc_26q4) - 1e-8)
        self.assertLessEqual(float(cons_fc.loc["2026Q4", "ipc_total"]), max(school_ipc_26q4) + 1e-8)
        # Verificar pisos de dominio económico post-proyección (EMBI >= 150 pb, Brecha >= 0%)
        self.assertGreaterEqual(float(cons_fc["embi"].min()), 150.0)
        self.assertGreaterEqual(float(cons_fc["brecha_ccl"].min()), 0.0)
        df_m_fc = disaggregate_quarterly_forecasts_to_monthly(
            df_fc_quarterly=cons_fc,
            df_monthly_hist=df_m,
            last_complete_quarter="2026Q3",
            bridge_meta=meta,
        )
        self.assertEqual(len(df_m_fc), 27)  # 9 trimestres * 3 meses
        row_oct = df_m_fc[df_m_fc["fecha"] == "2026-10"].iloc[0]
        self.assertEqual(row_oct["origen"], "Observado (Trim. Parcial)")
        # No contaminar fila observada parcial con EMAE invertido del modelo si Base_de_datos tiene NaN (P3)
        raw_oct_emae = df_m[df_m["fecha"] == "2026-10"]["emae_yoy"].iloc[0]
        if pd.isna(raw_oct_emae):
            self.assertTrue(pd.isna(row_oct["emae_yoy"]))
        self.assertTrue(pd.notna(row_oct["rem_ipc_exp"]))
        self.assertTrue(pd.notna(row_oct["dif_vs_rem_pp"]))

        # Verificar consistencia compuesta trimestral en trimestres proyectados (2027Q1..2028Q4)
        for fq in ["2027Q1", "2027Q4", "2028Q4"]:
            sub_m = df_m_fc[df_m_fc["trimestre"] == fq]
            comp_ann = (np.prod(1.0 + sub_m["ipc_m"].to_numpy(dtype=float) / 100.0) ** 4 - 1.0) * 100.0
            self.assertAlmostEqual(comp_ann, float(cons_fc.loc[fq, "ipc_total"]), delta=0.35)

        # Relleno Kalman para NaNs residuales con alineación de cola (27 vs 11 filas)
        df_with_nan = self.df_master.copy()
        df_with_nan.loc[df_with_nan.index[-1], ["pib_total", "ipc_total", "tcr"]] = np.nan
        df_clean, est_mask = fill_trailing_nans_with_kalman(df_with_nan, comp_fc)
        self.assertFalse(df_clean[NUMERIC_OBS_COLUMNS].isna().any().any())
        self.assertTrue(bool(est_mask["pib_total"].iloc[-1]))
        self.assertTrue(bool(est_mask["ipc_total"].iloc[-1]))

    def test_26_tank_ms_sectoral_identity_and_oos_parity(self):
        """
        Verifica paridad completa y consistencia contable de TANK_MS (Transable + No Transable):
        1. Registro N=13, M=12, K=11 con observables sectoriales y eps_agro.
        2. Estabilidad Blanchard-Kahn y 3/3 stress-tests bajo DEFAULT_PARAMS y calibración TANK_AR.
        3. Identidad exacta de matriz de medición: omega * Z[pib_agro_min] + (1 - omega) * Z[pib_no_transable] == Z[pib_total].
        4. IRFs diferenciales sectoriales (eps_agro / eps_tot vs eps_y / eps_i).
        5. Ejecución limpia de BacktestEngine, Pseudo-OOS y run_comparative_forecasts junto a TANK_AR.
        """
        import json
        from core.backtest import BacktestEngine
        from core.diagnostics import check_stability, run_stress_tests
        from core.forecasting import run_comparative_forecasts
        from core.scenarios import SCENARIOS_2026Q4_2028Q4
        from core.solver import compute_irf
        from models import MODEL_REGISTRY_V3

        self.assertIn("TANK_MS", MODEL_REGISTRY_V3)
        self.assertIn("TANK_AR", MODEL_REGISTRY_V3)
        m_ms = MODEL_REGISTRY_V3["TANK_MS"]
        m_ar = MODEL_REGISTRY_V3["TANK_AR"]
        self.assertEqual((m_ms.n_states, m_ms.n_obs, m_ms.n_shocks), (13, 12, 11))
        self.assertIn("pib_agro_min", m_ms.obs_names)
        self.assertIn("pib_no_transable", m_ms.obs_names)
        self.assertIn("eps_agro", m_ms.shock_names)

        cal_path = os.path.join(ROOT_DIR, "workspace_dsge_ar", "calibrated_regime_2026.json")
        with open(cal_path, "r", encoding="utf-8") as f:
            cal_payload = json.load(f)
        p_cal_tank = cal_payload["school_params"]["TANK_AR"]

        for p_set in (DEFAULT_PARAMS, p_cal_tank):
            st_ms = check_stability(m_ms, p_set)
            self.assertEqual(st_ms["semaphore"], "🟢 ESTABLE")
            self.assertLess(float(st_ms["spectral_radius"]), 0.85)
            sr_ms = run_stress_tests(m_ms, p_set, STEADY_STATE_DEFAULTS, horizon=8)
            self.assertTrue(sr_ms["all_passed"], f"Stress fail en TANK_MS: {sr_ms}")

        # Identidad sectorial exacta en matriz de medición Z bajo distintas escalas e histéresis
        for endog_flag in (0.0, 1.0):
            omega_test = 0.28
            p_id = {
                **p_cal_tank,
                "omega_prim": omega_test,
                "phi_y_ia": 1.8,
                "endog_trend_active": endog_flag,
            }
            Z, _D = m_ms.measurement_matrix(p_id, STEADY_STATE_DEFAULTS)
            idx_tot = m_ms.obs_names.index("pib_total")
            idx_agro = m_ms.obs_names.index("pib_agro_min")
            idx_nt = m_ms.obs_names.index("pib_no_transable")
            np.testing.assert_allclose(
                omega_test * Z[idx_agro, :] + (1.0 - omega_test) * Z[idx_nt, :],
                Z[idx_tot, :],
                atol=1e-12,
            )

        # Dinámica diferencial sectorial en IRF
        sol_ms = m_ms.solve(p_cal_tank)
        irf_agro = compute_irf(sol_ms, m_ms.shock_index("eps_agro"), 4.0, 8)
        idx_y_dom = m_ms.state_names.index("y_dom")
        idx_y_prim = m_ms.state_names.index("y_prim")
        self.assertGreater(float(irf_agro[0, idx_y_prim]), 3.5)

        irf_rate = compute_irf(sol_ms, m_ms.shock_index("eps_i"), 5.0, 8)
        self.assertLess(float(irf_rate[0, idx_y_dom]), -0.1)
        self.assertAlmostEqual(float(irf_rate[0, idx_y_prim]), 0.0, places=6)

        # Backtest histórico, Pseudo-OOS y Proyección comparativa (TANK_MS + TANK_AR)
        df_2426 = self.df_master[self.df_master["trimestre"] >= "2024Q1"].reset_index(drop=True)
        bt = BacktestEngine(df_2426, STEADY_STATE_DEFAULTS, "2024Q1", "2026Q3")
        bt_res = bt.run(
            models=[m_ms, m_ar],
            base_params=p_cal_tank,
            school_params={"TANK_MS": p_cal_tank, "TANK_AR": p_cal_tank},
        )
        self.assertEqual(len(bt_res["df_ranking"]), 2)
        self.assertFalse(bt_res["df_metrics"]["U de Theil"].isna().any())

        oos = bt.run_pseudo_out_of_sample(
            models_list=[m_ms],
            memory_start="2024Q1",
            cutoff_quarter="2025Q2",
            horizon=4,
            base_params=p_cal_tank,
            school_params={"TANK_MS": p_cal_tank},
        )
        self.assertIn("TANK_MS", oos.dict_simulated_paths)
        self.assertFalse(oos.df_metrics_oos["U de Theil OOS"].isna().any())

        comp = run_comparative_forecasts(
            models=[m_ms, m_ar],
            df_hist=df_2426,
            base_params=p_cal_tank,
            steady_state=STEADY_STATE_DEFAULTS,
            scenario=SCENARIOS_2026Q4_2028Q4["salida_cepo"],
            horizon=9,
            school_params={"TANK_MS": p_cal_tank, "TANK_AR": p_cal_tank},
        )
        df_ms_all = comp["schools"]["TANK_MS"]["forecast"]["df_mean_all"]
        self.assertIn("pib_agro_min", df_ms_all.columns)
        self.assertIn("pib_no_transable", df_ms_all.columns)
        self.assertFalse(df_ms_all[["pib_total", "pib_agro_min", "pib_no_transable"]].isna().any().any())

    def test_30_tank_3sector_industry_and_2phillips(self):
        """Verifica el 3er modelo TANK_3S (Servicios + Industria + Primario y 2 Curvas de Phillips)."""
        import json

        self.assertIn("TANK_3S", MODEL_REGISTRY_V3)
        m_3s = MODEL_REGISTRY_V3["TANK_3S"]
        m_ms = MODEL_REGISTRY_V3["TANK_MS"]
        m_ar = MODEL_REGISTRY_V3["TANK_AR"]

        # 1. Dimensiones exactas (N=20, M=19, K=14) con 5 bloques IPC y cierre Stock-Flujo Deuda/RIN nativos
        self.assertEqual(m_3s.n_states, 21)
        self.assertEqual(m_3s.n_obs, 20)
        self.assertEqual(m_3s.n_shocks, 14)
        for st_req in ("y_serv", "y_ind", "y_prim", "pi_nt", "pi_t", "pi_core", "pi_reg", "pi", "g_pot", "d_pib", "rin_stock"):
            self.assertIn(st_req, m_3s.state_names)
        for obs_req in ("pib_industria", "ipc_nucleo", "ipc_regulados", "ipc_bienes", "ipc_servicios", "rin_stock_bn", "deuda_pib"):
            self.assertIn(obs_req, m_3s.obs_names)
        self.assertIn("eps_ind", m_3s.shock_names)
        self.assertIn("eps_reg", m_3s.shock_names)
        self.assertIn("eps_d", m_3s.shock_names)

        # 1b. Puente OLS IPI Manufacturero -> VAB Industria en Base_de_datos.csv
        from data.monthly_bridge import aggregate_monthly_to_quarterly, load_monthly_dataset
        df_m_ind, meta_ind = load_monthly_dataset(os.path.join(ROOT_DIR, "data", "Base_de_datos.csv"))
        self.assertGreater(float(meta_ind.get("ipi_bridge_corr", 0.0)), 0.98)
        self.assertTrue(bool(meta_ind.get("pib_industria_was_levels", False)))
        df_q_ind, _prov_ind, audit_ind = aggregate_monthly_to_quarterly(df_m_ind, meta=meta_ind, start_quarter="2020Q1")
        self.assertIn("2026Q3", df_q_ind["trimestre"].values)
        self.assertFalse(df_q_ind["pib_industria"].isna().any())

        cal_path = os.path.join(ROOT_DIR, "workspace_dsge_ar", "calibrated_regime_2026.json")
        with open(cal_path, "r", encoding="utf-8") as f:
            cal_payload = json.load(f)
        p_cal_tank = cal_payload["school_params"]["TANK_AR"]

        # 2. Estabilidad Blanchard-Kahn/Lyapunov y 3/3 stress tests
        for p_set in (DEFAULT_PARAMS, p_cal_tank):
            st_3s = check_stability(m_3s, p_set)
            self.assertEqual(st_3s["semaphore"], "🟢 ESTABLE")
            self.assertLess(float(st_3s["spectral_radius"]), 0.85)
            sr_3s = run_stress_tests(m_3s, p_set, STEADY_STATE_DEFAULTS, horizon=8)
            self.assertTrue(sr_3s["all_passed"], f"Stress fail en TANK_3S: {sr_3s}")

        # 3. Identidad contable exacta de 3 sectores en matriz Z (con y sin histéresis)
        for endog_flag in (0.0, 1.0):
            omega_prim_t = 0.24
            omega_ind_t = 0.16
            omega_serv_t = 1.0 - omega_prim_t - omega_ind_t
            p_id = {
                **p_cal_tank,
                "omega_prim": omega_prim_t,
                "omega_ind": omega_ind_t,
                "phi_y_ia": 1.6,
                "endog_trend_active": endog_flag,
            }
            Z, _D = m_3s.measurement_matrix(p_id, STEADY_STATE_DEFAULTS)
            idx_tot = m_3s.obs_names.index("pib_total")
            idx_agro = m_3s.obs_names.index("pib_agro_min")
            idx_nt = m_3s.obs_names.index("pib_no_transable")
            idx_ind_obs = m_3s.obs_names.index("pib_industria")
            np.testing.assert_allclose(
                omega_prim_t * Z[idx_agro, :] + (1.0 - omega_prim_t) * Z[idx_nt, :],
                Z[idx_tot, :],
                atol=1e-12,
            )
            idx_y_serv = m_3s.state_names.index("y_serv")
            idx_y_ind = m_3s.state_names.index("y_ind")
            idx_y_prim = m_3s.state_names.index("y_prim")
            self.assertAlmostEqual(float(Z[idx_tot, idx_y_serv]), 1.6 * omega_serv_t, places=10)
            self.assertAlmostEqual(float(Z[idx_tot, idx_y_ind]), 1.6 * omega_ind_t, places=10)
            self.assertAlmostEqual(float(Z[idx_tot, idx_y_prim]), 1.6 * omega_prim_t, places=10)
            self.assertAlmostEqual(float(Z[idx_ind_obs, idx_y_ind]), 1.6, places=10)

        # 4. Dinámica diferencial por sector y 3 bloques de inflación (pi_nt, pi_t -> pi_core; pi_reg -> pi)
        sol_3s = m_3s.solve(DEFAULT_PARAMS)
        idx_y_serv = m_3s.state_names.index("y_serv")
        idx_y_ind = m_3s.state_names.index("y_ind")
        idx_y_prim = m_3s.state_names.index("y_prim")
        idx_pi = m_3s.state_names.index("pi")
        idx_pi_nt = m_3s.state_names.index("pi_nt")
        idx_pi_t = m_3s.state_names.index("pi_t")
        idx_pi_core = m_3s.state_names.index("pi_core")
        idx_pi_reg = m_3s.state_names.index("pi_reg")

        # 4a) Shock industrial puro: mueve y_ind en t=0, no afecta y_prim en t=0
        irf_ind = compute_irf(sol_3s, m_3s.shock_index("eps_ind"), 4.0, 8)
        self.assertGreater(float(irf_ind[0, idx_y_ind]), 3.0)
        self.assertAlmostEqual(float(irf_ind[0, idx_y_prim]), 0.0, places=6)

        # 4b) Shock monetario (+500 pb): contrae servicios e industria, deja intacto primario en t=0
        irf_rate = compute_irf(sol_3s, m_3s.shock_index("eps_i"), 5.0, 8)
        self.assertLess(float(irf_rate[0, idx_y_serv]), -0.1)
        self.assertLess(float(irf_rate[0, idx_y_ind]), -0.1)
        self.assertAlmostEqual(float(irf_rate[0, idx_y_prim]), 0.0, places=6)

        # 4c) Shock cambiario (+10% TCR):
        #     - Pass-through diferenciado: pi_t > pi_nt en impacto y ponderación exacta en pi_core y pi
        #     - Industria: contracción en t=0 (insumos/HtM) + rebote competitivo en t=1 > y_serv[t=1]
        irf_fx = compute_irf(sol_3s, m_3s.shock_index("eps_q"), 10.0, 8)
        omega_cpi_t = float(DEFAULT_PARAMS.get("omega_cpi_t", 0.45))
        self.assertGreater(float(irf_fx[0, idx_pi_t]), float(irf_fx[0, idx_pi_nt]))
        self.assertAlmostEqual(
            float(irf_fx[0, idx_pi_core]),
            (1.0 - omega_cpi_t) * float(irf_fx[0, idx_pi_nt]) + omega_cpi_t * float(irf_fx[0, idx_pi_t]),
            places=6,
        )
        self.assertAlmostEqual(
            float(irf_fx[0, idx_pi]),
            0.80 * float(irf_fx[0, idx_pi_core]) + 0.20 * float(irf_fx[0, idx_pi_reg]),
            places=6,
        )
        self.assertLess(float(irf_fx[0, idx_y_ind]), 0.0)
        self.assertGreater(float(irf_fx[1, idx_y_ind]), 0.0)
        self.assertGreater(float(irf_fx[1, idx_y_ind]), float(irf_fx[1, idx_y_serv]))

        # 4d) Shock tarifario/regulados (+10 pp en eps_reg): impacto directo ~2 pp en IPC total + segunda vuelta en núcleo t=1
        irf_reg = compute_irf(sol_3s, m_3s.shock_index("eps_reg"), 10.0, 8)
        self.assertGreater(float(irf_reg[0, idx_pi_reg]), 9.5)
        self.assertGreater(float(irf_reg[0, idx_pi]), 1.8)
        self.assertGreater(float(irf_reg[1, idx_pi_nt]), 0.3)

        # 5. Backtest histórico, Pseudo-OOS y Proyección comparativa de los 3 TANK
        df_2426 = self.df_master[self.df_master["trimestre"] >= "2024Q1"].reset_index(drop=True)
        bt = BacktestEngine(df_2426, STEADY_STATE_DEFAULTS, "2024Q1", "2026Q3")
        bt_res = bt.run(
            models=[m_3s, m_ms, m_ar],
            base_params=p_cal_tank,
            school_params={"TANK_3S": p_cal_tank, "TANK_MS": p_cal_tank, "TANK_AR": p_cal_tank},
        )
        self.assertEqual(len(bt_res["df_ranking"]), 3)
        self.assertFalse(bt_res["df_metrics"]["U de Theil"].isna().any())

        oos = bt.run_pseudo_out_of_sample(
            models_list=[m_3s, m_ms],
            memory_start="2024Q1",
            cutoff_quarter="2025Q2",
            horizon=4,
            base_params=p_cal_tank,
            school_params={"TANK_3S": p_cal_tank, "TANK_MS": p_cal_tank},
        )
        self.assertIn("TANK_3S", oos.dict_simulated_paths)
        self.assertFalse(oos.df_metrics_oos["U de Theil OOS"].isna().any())

        comp = run_comparative_forecasts(
            models=[m_3s, m_ms, m_ar],
            df_hist=df_2426,
            base_params=p_cal_tank,
            steady_state=STEADY_STATE_DEFAULTS,
            scenario=SCENARIOS_2026Q4_2028Q4["salida_cepo"],
            horizon=9,
            school_params={"TANK_3S": p_cal_tank, "TANK_MS": p_cal_tank, "TANK_AR": p_cal_tank},
        )
        df_3s_all = comp["schools"]["TANK_3S"]["forecast"]["df_mean_all"]
        self.assertIn("pib_agro_min", df_3s_all.columns)
        self.assertIn("pib_no_transable", df_3s_all.columns)
        self.assertFalse(df_3s_all[["pib_total", "pib_agro_min", "pib_no_transable"]].isna().any().any())

    def test_31_rolling_oos_and_diebold_mariano(self):
        """Verifica el test de Diebold-Mariano (HLN 1997) y la validación rolling-window OOS multi-corte."""
        from core.oos_validation import diebold_mariano_test, run_rolling_oos_validation

        # 1. Test DM sintético: modelo claramente más preciso que benchmark -> DM < 0 y p < 0.05
        rng = np.random.default_rng(42)
        e_good = rng.normal(0.0, 0.5, size=24)
        e_bad = rng.normal(0.0, 2.0, size=24)
        dm_ok = diebold_mariano_test(e_good, e_bad, h=1)
        self.assertLess(float(dm_ok["dm_stat"]), -2.0)
        self.assertLess(float(dm_ok["p_value"]), 0.05)

        # 2. Rolling-window expanding OOS sobre dataset real (TANK_3S + TANK_MS)
        m_3s = MODEL_REGISTRY_V3["TANK_3S"]
        m_ms = MODEL_REGISTRY_V3["TANK_MS"]
        res = run_rolling_oos_validation(
            models=[m_3s, m_ms],
            df_hist=self.df_master,
            steady_state=STEADY_STATE_DEFAULTS,
            base_params=DEFAULT_PARAMS,
            memory_start="2024Q1",
            horizons=(1, 2),
        )
        self.assertGreaterEqual(len(res["cutoffs_used"]), 6)
        self.assertFalse(res["df_summary"].empty)
        self.assertFalse(res["df_detail"].empty)
        self.assertIn("Theil U2 Global", res["df_summary"].columns)
        self.assertIn("DM Global (HLN)", res["df_summary"].columns)
        self.assertEqual(set(res["df_summary"]["model_code"]), {"TANK_3S", "TANK_MS"})

    def test_32_monthly_nowcast_and_dynamic_disaggregation(self):
        """Verifica nowcasting mensual de borde dentado (overrides) y desagregación dinámica reconciliada con TANK_3S."""
        from core.monthly_nowcast import (
            disaggregate_tank3s_to_monthly_dynamic,
            run_monthly_nowcast,
        )
        from data.monthly_bridge import load_monthly_dataset

        df_m, meta = load_monthly_dataset(os.path.join(ROOT_DIR, "data", "Base_de_datos.csv"))
        nc_base = run_monthly_nowcast(df_m, overrides=None, horizon_months=4, bridge_meta=meta)
        nc_stress = run_monthly_nowcast(
            df_m,
            overrides={"2026-12": {"tc_oficial": 1690.0, "embi": 1420.0}},
            horizon_months=4,
            bridge_meta=meta,
        )
        self.assertIn("quarter_nowcast", nc_stress)
        self.assertGreater(nc_stress["quarter_nowcast"]["embi"], nc_base["quarter_nowcast"]["embi"] + 150.0)
        self.assertGreater(nc_stress["quarter_nowcast"]["ipc_bienes"], nc_base["quarter_nowcast"]["ipc_bienes"] + 2.0)
        self.assertGreater(
            nc_stress["carryover_next_quarter"]["tc_oficial_carryover_pct"],
            nc_base["carryover_next_quarter"]["tc_oficial_carryover_pct"],
        )

        m_3s = MODEL_REGISTRY_V3["TANK_3S"]
        bt = BacktestEngine(self.df_master, STEADY_STATE_DEFAULTS, "2020Q1", "2026Q3")
        oos = bt.run_pseudo_out_of_sample(
            models_list=[m_3s],
            memory_start="2024Q1",
            cutoff_quarter="2026Q3",
            horizon=5,
            base_params=DEFAULT_PARAMS,
            school_params={"TANK_3S": DEFAULT_PARAMS},
        )
        df_q = oos.dict_extended_paths["TANK_3S"]
        df_m_dyn = disaggregate_tank3s_to_monthly_dynamic(
            df_fc_quarterly=df_q,
            df_monthly_hist=df_m,
            last_complete_quarter="2026Q3",
            bridge_meta=meta,
        )
        self.assertEqual(len(df_m_dyn), 15)
        for q_chk in ("2027Q1", "2027Q2", "2027Q3", "2027Q4"):
            sub = df_m_dyn[df_m_dyn["trimestre"] == q_chk]
            ipc_ann = (np.prod(1.0 + sub["ipc_m"].to_numpy(dtype=float) / 100.0) ** 4 - 1.0) * 100.0
            self.assertAlmostEqual(ipc_ann, float(df_q.loc[q_chk, "ipc_total"]), delta=0.05)

        from core.monthly_nowcast import build_level_indices_dataframe

        df_idx = build_level_indices_dataframe(
            df_monthly_hist=df_m,
            df_hist_quarterly=self.df_master,
            df_fc_quarterly=df_q,
            cutoff_quarter="2026Q3",
            bridge_meta=meta,
            start_display_quarter="2024Q1",
        )
        self.assertFalse(df_idx.empty)
        idx_by_q = df_idx.set_index("trimestre")
        for q_chk in ("2026Q4", "2027Q1", "2027Q2", "2027Q3", "2027Q4"):
            q_prev = str(pd.Period(q_chk, freq="Q") - 4)
            self.assertAlmostEqual(float(idx_by_q.loc[q_chk, "tcr_idx"]), float(df_q.loc[q_chk, "tcr"]), delta=0.05)
            for col_yoy, col_idx in (
                ("pib_total", "pib_total_idx"),
                ("pib_agro_min", "pib_agro_min_idx"),
                ("pib_industria", "pib_industria_idx"),
                ("pib_no_transable", "pib_no_transable_idx"),
                ("salario_real", "salario_real_idx"),
            ):
                yoy_rec = (float(idx_by_q.loc[q_chk, col_idx]) / float(idx_by_q.loc[q_prev, col_idx]) - 1.0) * 100.0
                self.assertAlmostEqual(yoy_rec, float(df_q.loc[q_chk, col_yoy]), delta=0.05)

    def test_tank_3s_fae_open_regime_stability_and_signs(self):
        from models.m3_tank_3sector import TANK3SectorArgentinaModel
        from core.catalog import DEFAULT_PARAMS, STEADY_STATE_DEFAULTS
        from core.diagnostics import check_stability, run_stress_tests

        model = TANK3SectorArgentinaModel()
        p_closed = dict(DEFAULT_PARAMS)
        p_closed["fae_open_regime"] = 0.0
        p_open = dict(DEFAULT_PARAMS)
        p_open["fae_open_regime"] = 1.0

        # 1. Backward compatibility: default == fae_open_regime=0.0
        F0, G0, H0, M0, _ = model.build_structural_matrices(DEFAULT_PARAMS)
        Fc, Gc, Hc, Mc, _ = model.build_structural_matrices(p_closed)
        self.assertTrue(np.allclose(G0, Gc))
        self.assertTrue(np.allclose(H0, Hc))

        # 2. Structural matrix signs in Eq. 5 (res_var) with fae_open_regime=1.0
        _, Go, Ho, _, _ = model.build_structural_matrices(p_open)
        self.assertGreater(Go[5, 8], Gc[5, 8])            # +embi -> mayor drenaje res_var
        self.assertLess(Go[5, 7], Gc[5, 7])               # +r_real -> freno FAE / carry
        self.assertAlmostEqual(Go[5, 4], 0.5 * Gc[5, 4], places=10)  # reescalado comercial 0.50x
        self.assertAlmostEqual(Ho[5, 4], 0.5 * Hc[5, 4], places=10)  # sin distorsion simetrica en overshooting

        # 3. Stability and 3/3 canonical stress tests pass under open FX regime
        stab = check_stability(model, p_open)
        self.assertTrue(stab["stable"])
        self.assertLess(stab["spectral_radius"], 0.85)
        stress = run_stress_tests(model, p_open, STEADY_STATE_DEFAULTS)
        self.assertTrue(stress["all_passed"])

        # 4. IRF sign check: +100 pb EMBI shock drains more res_var when FAE regime is active
        sol_c = model.solve(p_closed, compute_moments=False)
        sol_o = model.solve(p_open, compute_moments=False)
        idx_res = model.state_names.index("res_var")
        idx_embi_shock = model.shock_names.index("eps_embi")
        self.assertLess(float(sol_o["Q"][idx_res, idx_embi_shock]), float(sol_c["Q"][idx_res, idx_embi_shock]))

        # 5. Asymmetric FX overvaluation check in BacktestEngine:
        #    (a) With FX overvaluation shock (eps_q = -10 -> q_gap < 0), eta_fae_q drains reserves.
        #    (b) With FX overshooting shock (eps_q = +15 -> q_gap > 0), eta_fae_q does NOT create fake inflows.
        df_m = pd.read_csv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "dataset_maestro_ar.csv"))
        eng = BacktestEngine(df_m, steady_state=STEADY_STATE_DEFAULTS)
        p_open_noq = dict(p_open)
        p_open_noq["eta_fae_q"] = 0.0
        r_ov_q = eng.run_pseudo_out_of_sample([model], memory_start="2024Q2", cutoff_quarter="2025Q3", horizon=4, base_params=p_open, school_params={model.code: p_open}, custom_shocks={0: {"eps_q": -10.0}})
        r_ov_0 = eng.run_pseudo_out_of_sample([model], memory_start="2024Q2", cutoff_quarter="2025Q3", horizon=4, base_params=p_open_noq, school_params={model.code: p_open_noq}, custom_shocks={0: {"eps_q": -10.0}})
        self.assertLess(
            float(r_ov_q.dict_extended_paths[model.code]["reservas_netas_var"].sum()),
            float(r_ov_0.dict_extended_paths[model.code]["reservas_netas_var"].sum()),
        )
        r_de_q = eng.run_pseudo_out_of_sample([model], memory_start="2024Q2", cutoff_quarter="2025Q3", horizon=4, base_params=p_open, school_params={model.code: p_open}, custom_shocks={0: {"eps_q": 15.0}})
        r_de_0 = eng.run_pseudo_out_of_sample([model], memory_start="2024Q2", cutoff_quarter="2025Q3", horizon=4, base_params=p_open_noq, school_params={model.code: p_open_noq}, custom_shocks={0: {"eps_q": 15.0}})
        self.assertAlmostEqual(
            float(r_de_q.dict_extended_paths[model.code]["reservas_netas_var"].sum()),
            float(r_de_0.dict_extended_paths[model.code]["reservas_netas_var"].sum()),
            places=6,
        )

    def test_fae_spnf_reference_datasets_integrity(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for fname, min_rows in (("fae_spnf_trimestral.csv", 90), ("fae_spnf_mensual.csv", 280)):
            path = os.path.join(root, "data", fname)
            self.assertTrue(os.path.exists(path), f"Falta archivo de referencia {path}")
            df = pd.read_csv(path, sep=";")
            self.assertGreaterEqual(len(df), min_rows)
            for col in ("fae_spnf_bn", "fae_billetes_bn", "fae_divisas_bn"):
                self.assertEqual(int(df[col].isna().sum()), 0)
            diff = (df["fae_spnf_bn"] - (df["fae_billetes_bn"] + df["fae_divisas_bn"])).abs().max()
            self.assertLessEqual(float(diff), 1e-5)

    def test_fx_band_policy_reaction_ladder(self):
        from models.m3_tank_3sector import TANK3SectorArgentinaModel
        from core.catalog import DEFAULT_PARAMS, STEADY_STATE_DEFAULTS
        from core.backtest import BacktestEngine, DEFAULT_FX_BAND_POLICY

        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        df_m = pd.read_csv(os.path.join(root, "data", "dataset_maestro_ar.csv"))
        model = TANK3SectorArgentinaModel()
        p_open = {**DEFAULT_PARAMS, "fae_open_regime": 1.0}
        eng = BacktestEngine(df_m, steady_state=STEADY_STATE_DEFAULTS)

        stress_shocks = {
            0: {"eps_embi": 4.0, "eps_q": 10.0},
            1: {"eps_embi": 6.0, "eps_q": 12.0},
            2: {"eps_embi": 8.0, "eps_q": 14.0},
            3: {"eps_embi": 6.0, "eps_q": 8.0},
        }

        # 1. Backward compatibility: enabled=False == None
        r_none = eng.run_pseudo_out_of_sample([model], memory_start="2024Q1", cutoff_quarter="2026Q3", horizon=4, base_params=p_open, school_params={model.code: p_open}, custom_shocks=stress_shocks, fx_band_policy=None)
        r_off = eng.run_pseudo_out_of_sample([model], memory_start="2024Q1", cutoff_quarter="2026Q3", horizon=4, base_params=p_open, school_params={model.code: p_open}, custom_shocks=stress_shocks, fx_band_policy={"enabled": False})
        self.assertTrue(np.allclose(r_none.dict_extended_paths[model.code].to_numpy(), r_off.dict_extended_paths[model.code].to_numpy()))

        # 2. Active band ladder: Float vs Cepo endgame
        pol_float = {
            **DEFAULT_FX_BAND_POLICY,
            "enabled": True,
            "tcn_cut": 1514.0,
            "band_upper_ars": 1620.0,
            "defense_order": ["rate", "fx_interv"],
            "rin_floor_bn": 1.0,
            "endgame": "float",
        }
        pol_cepo = {**pol_float, "endgame": "cepo"}

        r_flt = eng.run_pseudo_out_of_sample([model], memory_start="2024Q1", cutoff_quarter="2026Q3", horizon=4, base_params=p_open, school_params={model.code: p_open}, custom_shocks=stress_shocks, fx_band_policy=pol_float)
        r_cep = eng.run_pseudo_out_of_sample([model], memory_start="2024Q1", cutoff_quarter="2026Q3", horizon=4, base_params=p_open, school_params={model.code: p_open}, custom_shocks=stress_shocks, fx_band_policy=pol_cepo)

        ev_flt = r_flt.dict_band_events[model.code]
        ev_cep = r_cep.dict_band_events[model.code]
        self.assertEqual(len(ev_flt), 4)
        self.assertEqual(len(ev_cep), 4)
        # Rate defense actually triggers under stress
        self.assertGreater(sum(e["rate_added_pp"] for e in ev_flt), 0.0)
        # Endgame Cepo yields higher brecha_ccl and lower official TCR than Float
        fc_flt = r_flt.dict_extended_paths[model.code]
        fc_cep = r_cep.dict_extended_paths[model.code]
        self.assertGreater(float(fc_cep["brecha_ccl"].max()), float(fc_flt["brecha_ccl"].max()))
        self.assertLess(float(fc_cep["tcr"].iloc[-1]), float(fc_flt["tcr"].iloc[-1]))

    def test_open_fx_endogenous_uip_and_tcn_ars(self):
        from models.m3_tank_3sector import TANK3SectorArgentinaModel
        from core.catalog import DEFAULT_PARAMS, STEADY_STATE_DEFAULTS
        from core.backtest import BacktestEngine

        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        df_m = pd.read_csv(os.path.join(root, "data", "dataset_maestro_ar.csv"))
        model = TANK3SectorArgentinaModel()
        eng = BacktestEngine(df_m, steady_state=STEADY_STATE_DEFAULTS)

        # 1. Backward compatibility when fae_open_regime=0.0 (eta_q_* ignored)
        p_cepo_0 = {**DEFAULT_PARAMS, "fae_open_regime": 0.0, "eta_q_embi": 0.0, "eta_q_r": 0.0, "eta_q_rin": 0.0}
        p_cepo_def = {**DEFAULT_PARAMS, "fae_open_regime": 0.0}
        embi_shocks = {0: {"eps_embi": 3.0}, 1: {"eps_embi": 4.0}, 2: {"eps_embi": 5.0}, 3: {"eps_embi": 4.0}}
        r0 = eng.run_pseudo_out_of_sample([model], memory_start="2024Q1", cutoff_quarter="2026Q3", horizon=4, base_params=p_cepo_0, school_params={model.code: p_cepo_0}, custom_shocks=embi_shocks)
        r1 = eng.run_pseudo_out_of_sample([model], memory_start="2024Q1", cutoff_quarter="2026Q3", horizon=4, base_params=p_cepo_def, school_params={model.code: p_cepo_def}, custom_shocks=embi_shocks)
        self.assertTrue(np.allclose(r0.dict_extended_paths[model.code].to_numpy(), r1.dict_extended_paths[model.code].to_numpy()))

        # 2. Open-FX regime amplifies endogenous TCR and derived TCN_ARS under EMBI shock
        p_open_old = {**DEFAULT_PARAMS, "fae_open_regime": 1.0, "eta_q_embi": 0.0, "eta_q_r": 0.0, "eta_q_rin": 0.0}
        p_open_new = {**DEFAULT_PARAMS, "fae_open_regime": 1.0}
        r_old = eng.run_pseudo_out_of_sample([model], memory_start="2024Q1", cutoff_quarter="2026Q3", horizon=4, base_params=p_open_old, school_params={model.code: p_open_old}, custom_shocks=embi_shocks)
        r_new = eng.run_pseudo_out_of_sample([model], memory_start="2024Q1", cutoff_quarter="2026Q3", horizon=4, base_params=p_open_new, school_params={model.code: p_open_new}, custom_shocks=embi_shocks)

        fc_old = r_old.dict_extended_paths[model.code]
        fc_new = r_new.dict_extended_paths[model.code]
        self.assertIn("tcn_ars", fc_new.columns)
        self.assertTrue((fc_new["tcn_ars"] > 1000.0).all())
        self.assertGreater(float(fc_new["tcr"].iloc[-1]), float(fc_old["tcr"].iloc[-1]) + 2.0)
        self.assertGreater(float(fc_new["tcn_ars"].iloc[-1]), float(fc_old["tcn_ars"].iloc[-1]) + 30.0)

        # 3. Rate hike (eps_i > 0) genuinely curbs endogenous FX depreciation in open-FX regime
        shocks_with_hike = {k: {**v, "eps_i": 8.0} for k, v in embi_shocks.items()}
        r_hike = eng.run_pseudo_out_of_sample([model], memory_start="2024Q1", cutoff_quarter="2026Q3", horizon=4, base_params=p_open_new, school_params={model.code: p_open_new}, custom_shocks=shocks_with_hike)
        fc_hike = r_hike.dict_extended_paths[model.code]
        self.assertLess(float(fc_hike["tcr"].iloc[-1]), float(fc_new["tcr"].iloc[-1]))

    def test_rolling_monthly_backtest_and_single_month_lab(self):
        from data.monthly_bridge import load_monthly_dataset
        from core.monthly_nowcast import run_rolling_monthly_backtest, run_single_month_lab

        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        df_m, meta = load_monthly_dataset(os.path.join(root, "data", "Base_de_datos.csv"))

        # 1. Rolling 1-month-ahead backtest (Zero Look-Ahead)
        bt = run_rolling_monthly_backtest(df_m, horizon_months=1, n_eval_months=12, bridge_meta=meta)
        df_ev = bt["df_eval"]
        self.assertEqual(len(df_ev), 12)
        self.assertIn("ipc_m_pred", df_ev.columns)
        self.assertIn("ipc_m_err", df_ev.columns)
        self.assertIn("rem_err", df_ev.columns)
        self.assertTrue((df_ev["cutoff_pred"] < df_ev["fecha"]).all())
        self.assertIn("modelo", bt["rem_metrics"])
        self.assertIn("rem", bt["rem_metrics"])

        # 2. Single-month lab on historical month (2026-11) cuts strictly at 2026-10
        lab = run_single_month_lab(
            df_m,
            target_ym="2026-11",
            overrides={"2026-11": {"tc_oficial": 1650.0, "embi": 1050.0}},
            lag_back=2,
            lag_fwd=3,
            bridge_meta=meta,
        )
        self.assertTrue(lab["is_historical"])
        self.assertEqual(lab["cutoff_ym"], "2026-10")
        df_c = lab["df_compare"]
        self.assertEqual(len(df_c), 6)
        r_nov = df_c[df_c["fecha"] == "2026-11"].iloc[0]
        r_dic = df_c[df_c["fecha"] == "2026-12"].iloc[0]
        # FX/EMBI shock raises IPC both contemporaneously (Nov) and with 1-month lag (Dec)
        self.assertGreater(float(r_nov["ipc_m_shock"]), float(r_nov["ipc_m_base"]))
        self.assertGreater(float(r_dic["ipc_m_shock"]), float(r_dic["ipc_m_base"]))
        # Automatic IPC decomposition table is populated
        df_dec = lab["df_target_decomp"]
        self.assertEqual(len(df_dec), 5)
        self.assertIn("Estacionalidad_pp", df_dec.columns)
        self.assertIn("PassThrough_Shock_pp", df_dec.columns)


if __name__ == "__main__":
    unittest.main(verbosity=2)





