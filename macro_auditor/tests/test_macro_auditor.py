"""
Suite de tests unitarios end-to-end para macro_auditor sobre los datos reales
del repositorio (data/Base_de_datos.csv y data/dataset_maestro_ar.csv).
"""
from __future__ import annotations

import unittest
from pathlib import Path

import pandas as pd

from macro_auditor.block1_stationarity import run_stationarity_battery
from macro_auditor.block2_cointegration import build_table3, run_cointegration_pair
from macro_auditor.block3_residuals import run_arima_audit, run_var_audit
from macro_auditor.block4_garch import build_table2, run_garch_conditional
from macro_auditor.config import TABLE1_COLUMNS, TABLE2_COLUMNS, TABLE3_COLUMNS
from macro_auditor.data_io import DEFAULT_DATASETS, extract_clean_series, load_macro_dataframe
from macro_auditor.exporters import export_excel_workbook, export_pdf_report, export_png_zip
from macro_auditor.plotting import (
    plot_acf_pacf,
    plot_cointegration_pair,
    plot_residual_normality,
    plot_stacked_series_and_gaps,
    plot_volatility_and_garch,
)
from macro_auditor.preprocessing import prepare_series, recommend_transform


class TestMacroAuditorEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.df_m, cls.meta_m = load_macro_dataframe(DEFAULT_DATASETS["Base Mensual DSGE (data/Base_de_datos.csv)"])
        cls.df_q, cls.meta_q = load_macro_dataframe(DEFAULT_DATASETS["Dataset Maestro Trimestral DSGE (data/dataset_maestro_ar.csv)"])

    def test_01_data_loading_and_frequency_detection(self):
        self.assertEqual(self.meta_m["inferred_freq"], "M")
        self.assertEqual(self.meta_q["inferred_freq"], "Q")
        s_emae, f_emae = extract_clean_series(self.df_m, "emae_desestac", "M")
        self.assertEqual(f_emae, "M")
        self.assertGreater(len(s_emae), 100)
        # pib_total dentro del CSV mensual solo tiene observaciones trimestrales -> debe detectar 'Q'
        s_pib, f_pib = extract_clean_series(self.df_m, "pib_total", "M")
        self.assertEqual(f_pib, "Q")

    def test_02_transform_rules_and_filters(self):
        s_emae, f_emae = extract_clean_series(self.df_m, "emae_desestac", "M")
        mode_emae, _ = recommend_transform("emae_desestac", s_emae)
        self.assertEqual(mode_emae, "log")

        s_fisc, f_fisc = extract_clean_series(self.df_m, "fisc_primario", "M")
        mode_fisc, _ = recommend_transform("fisc_primario", s_fisc)
        self.assertEqual(mode_fisc, "level")

        prep = prepare_series(s_emae, freq=f_emae, transform_mode="auto", seasonal_adjust=True, diff_order=1, compute_filters=True)
        self.assertEqual(prep.transform_mode, "log")
        self.assertTrue(prep.seasonal_adjusted)
        self.assertIsNotNone(prep.hp_cycle)
        self.assertIsNotNone(prep.hamilton_cycle)
        self.assertGreater(len(prep.hamilton_cycle), 50)

    def test_03_block1_stationarity_table1_schema(self):
        s_emae, f_emae = extract_clean_series(self.df_m, "emae_desestac", "M")
        prep = prepare_series(s_emae, freq=f_emae, transform_mode="log", seasonal_adjust=False, diff_order=1)
        t1 = run_stationarity_battery(
            prep,
            include_transformed=True,
            include_differenced=True,
            include_hp_cycle=True,
            include_hamilton_cycle=True,
        )
        self.assertEqual(list(t1.columns), TABLE1_COLUMNS)
        self.assertGreaterEqual(len(t1), 6)
        self.assertTrue(t1["Veredicto_sugerido"].isin(["I(0)", "I(1)", "Ambigua"]).all())
        # Verificar fecha de quiebre ZA válida en al menos una fila
        self.assertTrue((t1["ZA_fecha_quiebre"] != "N/A").any())

    def test_04_block2_cointegration_table3_schema(self):
        s_tc, f1 = extract_clean_series(self.df_m, "tc_oficial", "M")
        s_m2, f2 = extract_clean_series(self.df_m, "m2_privado", "M")
        p_tc = prepare_series(s_tc, freq=f1, transform_mode="log", compute_filters=False)
        p_m2 = prepare_series(s_m2, freq=f2, transform_mode="log", compute_filters=False)
        res = run_cointegration_pair(p_tc.transformed, p_m2.transformed, "ln(tc_oficial)", "ln(m2_privado)")
        t3 = build_table3([res])
        self.assertEqual(list(t3.columns), TABLE3_COLUMNS)
        self.assertEqual(len(t3), 1)
        self.assertIn(bool(t3["Alerta_R2_mayor_DW"].iloc[0]), (True, False))

    def test_05_block3_block4_arima_var_garch_table2_and_exports(self):
        s_ipc, f_ipc = extract_clean_series(self.df_m, "ipc_m", "M")
        s_tcr, f_tcr = extract_clean_series(self.df_m, "tcr", "M")
        p_ipc = prepare_series(s_ipc, freq=f_ipc, transform_mode="level", diff_order=1)
        p_tcr = prepare_series(s_tcr, freq=f_tcr, transform_mode="log", diff_order=1)

        # ARIMA + GARCH condicional (ipc_m en Argentina tiene fuerte ARCH-LM)
        aud_ar = run_arima_audit(p_ipc.transformed, "ipc_m [Nivel]", freq="M", d=0, q=0, criterion="BIC")
        gch_ar = run_garch_conditional(aud_ar, asym_variant="GJR-GARCH", force_run=True)
        self.assertTrue(gch_ar.executed)
        self.assertFalse(pd.isna(gch_ar.garch_alpha))
        self.assertFalse(pd.isna(gch_ar.garch_beta))

        # VAR multivariado
        df_var = pd.concat([p_ipc.transformed.rename("ipc_m"), p_tcr.differenced.rename("d_ln_tcr")], axis=1).dropna()
        aud_var_list = run_var_audit(df_var, freq="M", criterion="BIC")
        self.assertEqual(len(aud_var_list), 2)
        gch_var = [run_garch_conditional(a, asym_variant="EGARCH", force_run=False) for a in aud_var_list]

        t2 = build_table2([(aud_ar, gch_ar)] + list(zip(aud_var_list, gch_var)))
        self.assertEqual(list(t2.columns), TABLE2_COLUMNS)
        self.assertEqual(len(t2), 3)

        # Gráficos PNG obligatorios
        png1 = plot_stacked_series_and_gaps(p_tcr, za_break_date="2018-08-01", theme="dark")
        png2 = plot_acf_pacf(aud_ar.residuals, "ACF/PACF Residuos", freq="M", theme="dark")
        png3 = plot_residual_normality(aud_ar, theme="dark")
        png4 = plot_volatility_and_garch(aud_ar, gch_ar, theme="dark")
        for png in (png1, png2, png3, png4):
            self.assertTrue(png.startswith(b"\x89PNG"))

        # Exportadores Excel, ZIP PNG y PDF
        t1 = run_stationarity_battery(p_tcr, include_transformed=True, include_differenced=True)
        res_c = run_cointegration_pair(p_tcr.transformed, p_ipc.transformed, "ln(tcr)", "ipc_m")
        t3 = build_table3([res_c])
        png5 = plot_cointegration_pair(res_c, theme="light")
        self.assertTrue(png5.startswith(b"\x89PNG"))

        charts = {"1_panel.png": png1, "2_acf.png": png2, "3_norm.png": png3, "4_garch.png": png4, "5_coint.png": png5}
        xl_bytes = export_excel_workbook(t1, t2, t3, prepared_map={"tcr": p_tcr}, meta_info=self.meta_m)
        zip_bytes = export_png_zip(charts)
        pdf_bytes = export_pdf_report(t1, t2, t3, charts_png=charts, meta_info=self.meta_m)

        self.assertGreater(len(xl_bytes), 5000)
        self.assertTrue(zip_bytes.startswith(b"PK"))
        self.assertTrue(pdf_bytes.startswith(b"%PDF"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
