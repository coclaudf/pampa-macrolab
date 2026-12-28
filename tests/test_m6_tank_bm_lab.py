"""Suite de validación estructural, IRFs y backtest OOS para el nuevo modelo M6 (TANK_BM_LAB)."""

import os
import unittest
import numpy as np

from core.catalog import DEFAULT_PARAMS, STEADY_STATE_DEFAULTS
from core.forecasting import run_comparative_forecasts
from core.kalman import run_kalman_filter
from core.scenarios import SCENARIOS_2026Q4_2028Q4
from data.dataset_loader import NUMERIC_OBS_COLUMNS, load_or_create_master_dataset
from data.monthly_bridge import M6_EXTRA_OBS_COLUMNS, build_m6_quarterly_dataset
from models import MODEL_REGISTRY_V3
from models.m3_tank_3sector import TANK3SectorArgentinaModel
from models.m6_tank_bm_lab import TANKBimonetaryLaborModel

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestM6TANKBimonetaryLabor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m3 = TANK3SectorArgentinaModel()
        cls.m6 = TANKBimonetaryLaborModel()
        cls.df_base = load_or_create_master_dataset(os.path.join(ROOT_DIR, "data", "dataset_maestro_ar.csv"))
        cls.df_m6 = build_m6_quarterly_dataset(cls.df_base, os.path.join(ROOT_DIR, "data", "Base_de_datos.csv"))

    def test_01_registry_dimensions_and_bk_stability(self):
        self.assertIn("TANK_BM_LAB", MODEL_REGISTRY_V3)
        self.assertEqual(self.m6.n_states, 29)
        self.assertEqual(self.m6.n_obs, 27)
        self.assertEqual(self.m6.n_shocks, 21)

        for ov in ({}, {"fae_open_regime": 1.0}):
            sol = self.m6.solve({**DEFAULT_PARAMS, **ov})
            self.assertTrue(sol["solved"])
            rho = float(np.max(np.abs(np.linalg.eigvals(sol["P"]))))
            self.assertLess(rho, 0.89, f"Radio espectral alto en M6: {rho:.4f}")

    def test_02_economic_irf_signs_bimonetary_and_dual_labor(self):
        sol = self.m6.solve(DEFAULT_PARAMS)
        P, Q = sol["P"], sol["Q"]

        def irf(shock_name: str, size: float, H: int = 4) -> dict:
            eps = np.zeros(self.m6.n_shocks)
            eps[self.m6.shock_index(shock_name)] = size
            mat = np.zeros((H, self.m6.n_states))
            mat[0] = Q @ eps
            for h in range(1, H):
                mat[h] = P @ mat[h - 1]
            return {name: mat[:, i] for i, name in enumerate(self.m6.state_names)}

        # 1) Remonetización (+5% M2 real): alivia TCR, baja brecha y modera inflación
        r_m = irf("eps_m", 5.0)
        self.assertGreater(r_m["m2_real"][0], 4.0)
        self.assertGreater(r_m["cred_ars"][0], 0.5)
        self.assertLess(r_m["q_gap"][0], 0.0)
        self.assertLess(r_m["brecha"][0], 0.0)
        self.assertLess(r_m["pi"][0], 0.0)

        # 2) Shock EMBI (+200 pb): huida del peso, caída de depósitos USD y crédito ARS/USD
        r_e = irf("eps_embi", 2.0)
        self.assertLess(r_e["m2_real"][0], 0.0)
        self.assertLess(r_e["dep_usd"][0], 0.0)
        self.assertLess(r_e["cred_ars"][0], 0.0)
        self.assertLess(r_e["cred_usd"][0], 0.0)
        self.assertLess(r_e["w_inf"][0], 0.0)

        # 3) Destrucción empleo formal SIPA (-2%): desplazamiento contracíclico a monotributo y suba desempleo
        r_n = irf("eps_n", -2.0)
        self.assertLess(r_n["emp_priv"][0], -1.5)
        self.assertGreater(r_n["emp_mono"][0], 0.3)
        self.assertGreater(r_n["u_rate"][0], 0.2)
        self.assertLess(r_n["w_inf"][0], 0.0)
        self.assertLess(r_n["pi_nt"][1], 0.0)

    def test_03_m6_bridge_kalman_and_forecast_pipeline(self):
        for c in M6_EXTRA_OBS_COLUMNS:
            self.assertIn(c, self.df_m6.columns)
            self.assertGreater(self.df_m6[c].notna().sum(), 20)

        scen = next(iter(SCENARIOS_2026Q4_2028Q4.values()))
        comp = run_comparative_forecasts(
            models=[self.m6, self.m3],
            df_hist=self.df_m6,
            base_params=DEFAULT_PARAMS,
            steady_state=STEADY_STATE_DEFAULTS,
            scenario=scen,
            horizon=9,
        )
        fc = comp["schools"]["TANK_BM_LAB"]["forecast"]
        df_nat = fc["df_mean_nat"]
        df_st = fc["df_states"]
        self.assertEqual(len(df_nat), 9)
        self.assertFalse(df_nat.isna().any().any())
        self.assertIn("w_inf", df_st.columns)
        self.assertTrue(np.all(np.isfinite(df_st["w_inf"].to_numpy())))

    def test_04_oos_rolling_benchmark_m6_vs_tank3s(self):
        eval_cols = ("ipc_total", "tcr", "salario_real", "reservas_netas_var")
        col_map = {c: i for i, c in enumerate(NUMERIC_OBS_COLUMNS)}

        def rmse_h1(model, df_in):
            sol = model.solve(DEFAULT_PARAMS)
            Z_all, D_all, _ = model.extended_observable_matrix(DEFAULT_PARAMS, STEADY_STATE_DEFAULTS)
            errs = {c: [] for c in eval_cols}
            for cut in range(10, len(df_in) - 1):
                kf = run_kalman_filter(model, sol, df_in.iloc[: cut + 1], DEFAULT_PARAMS, STEADY_STATE_DEFAULTS)
                z1 = sol["P"] @ kf["z_filt"][-1]
                y_hat = D_all + Z_all @ z1
                for c in eval_cols:
                    yt = float(df_in[c].iloc[cut + 1])
                    if np.isfinite(yt):
                        errs[c].append(y_hat[col_map[c]] - yt)
            return {c: float(np.sqrt(np.mean(np.square(v)))) for c, v in errs.items()}

        r3 = rmse_h1(self.m3, self.df_base)
        r6 = rmse_h1(self.m6, self.df_m6)
        for c in eval_cols:
            self.assertLess(r6[c], r3[c], f"M6 debería mejorar RMSE h=1Q en {c}: M6={r6[c]:.2f} vs TANK_3S={r3[c]:.2f}")

    def test_05_stress_suite_and_sandbox_blocks(self):
        from core.catalog import PARAM_SPEC_MAP, SANDBOX_SCHOOL_BLOCKS
        from core.diagnostics import run_suite_diagnostics

        self.assertIn("TANK_BM_LAB", SANDBOX_SCHOOL_BLOCKS)
        for blk_keys in SANDBOX_SCHOOL_BLOCKS["TANK_BM_LAB"].values():
            for k in blk_keys:
                self.assertIn(k, PARAM_SPEC_MAP)

        for ov in ({}, {"fae_open_regime": 1.0}):
            p = {**DEFAULT_PARAMS, **ov}
            d = run_suite_diagnostics([self.m6], p, STEADY_STATE_DEFAULTS, horizon=12, school_params={"TANK_BM_LAB": p})
            self.assertTrue(d["by_school"]["TANK_BM_LAB"]["stress"]["all_passed"])


if __name__ == "__main__":
    unittest.main()
