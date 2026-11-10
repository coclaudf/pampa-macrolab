"""Núcleo cuantitativo desacoplado de PAMPA-MacroLab v3.0."""

from .catalog import (
    ParamSpec,
    PARAMETER_CATALOG,
    PARAM_SPEC_MAP,
    DEFAULT_PARAMS,
    STEADY_STATE_DEFAULTS,
    REGIME_PRESETS,
    COMMON_CORE_OBS,
    KEY_OUTPUT_SPECS,
    KEY_OUTPUT_CODES,
    SANDBOX_SCHOOL_BLOCKS,
    resolve_structural_params,
)
from .base_model import BaseDSGEModel
from .solver import solve_klein_qz, compute_irf, compute_composite_irf
from .kalman import run_kalman_filter
from .scenarios import (
    MacroScenario,
    SCENARIOS_2026Q4_2028Q4,
    CANONICAL_SHOCK_CHANNELS,
    build_model_shock_matrix,
    map_semantic_shocks_to_model,
)
from .forecasting import forecast_fanchart, run_comparative_forecasts
from .bayesian import (
    evaluate_single_log_prior,
    compute_prior_curve_grid,
    evaluate_log_posterior_kernel,
    run_bayesian_map_and_mcmc,
)
from .tournament import run_school_tournament
from .diagnostics import (
    check_stability,
    run_stress_tests,
    run_suite_diagnostics,
    diagnose_stress_failure,
    diagnose_blanchard_kahn_stability,
    diagnose_theil_oos,
)
from .backtest import (
    BacktestEngine,
    PseudoOOSResult,
    compute_theil_decomposition,
    classify_backtest_semaphore,
    diagnose_theil_error,
    compute_kalman_anchor_path,
)
from .experiment_tracker import (
    create_change_log_entry,
    get_differing_params_df,
    build_experiment_export_payload,
    parse_and_validate_experiment_payload,
    generate_scenario_executive_report,
)

__all__ = [
    "ParamSpec",
    "PARAMETER_CATALOG",
    "PARAM_SPEC_MAP",
    "DEFAULT_PARAMS",
    "STEADY_STATE_DEFAULTS",
    "REGIME_PRESETS",
    "COMMON_CORE_OBS",
    "KEY_OUTPUT_SPECS",
    "KEY_OUTPUT_CODES",
    "SANDBOX_SCHOOL_BLOCKS",
    "resolve_structural_params",
    "BaseDSGEModel",
    "solve_klein_qz",
    "compute_irf",
    "compute_composite_irf",
    "run_kalman_filter",
    "MacroScenario",
    "SCENARIOS_2026Q4_2028Q4",
    "CANONICAL_SHOCK_CHANNELS",
    "build_model_shock_matrix",
    "map_semantic_shocks_to_model",
    "forecast_fanchart",
    "run_comparative_forecasts",
    "evaluate_single_log_prior",
    "compute_prior_curve_grid",
    "evaluate_log_posterior_kernel",
    "run_bayesian_map_and_mcmc",
    "run_school_tournament",
    "check_stability",
    "run_stress_tests",
    "run_suite_diagnostics",
    "diagnose_stress_failure",
    "diagnose_blanchard_kahn_stability",
    "diagnose_theil_oos",
    "BacktestEngine",
    "PseudoOOSResult",
    "compute_theil_decomposition",
    "classify_backtest_semaphore",
    "diagnose_theil_error",
    "compute_kalman_anchor_path",
    "create_change_log_entry",
    "get_differing_params_df",
    "build_experiment_export_payload",
    "parse_and_validate_experiment_payload",
    "generate_scenario_executive_report",
]
