"""Núcleo cuantitativo desacoplado de PAMPA-MacroLab v3.0."""

from .catalog import (
    ParamSpec,
    PARAMETER_CATALOG,
    PARAM_SPEC_MAP,
    DEFAULT_PARAMS,
    STEADY_STATE_DEFAULTS,
    REGIME_PRESETS,
    COMMON_CORE_OBS,
)
from .base_model import BaseDSGEModel
from .solver import solve_klein_qz, compute_irf
from .kalman import run_kalman_filter
from .scenarios import (
    MacroScenario,
    SCENARIOS_2026Q4_2028Q4,
    CANONICAL_SHOCK_CHANNELS,
    build_model_shock_matrix,
)
from .forecasting import forecast_fanchart, run_comparative_forecasts
from .bayesian import (
    evaluate_single_log_prior,
    compute_prior_curve_grid,
    evaluate_log_posterior_kernel,
    run_bayesian_map_and_mcmc,
)
from .tournament import run_school_tournament

__all__ = [
    "ParamSpec",
    "PARAMETER_CATALOG",
    "PARAM_SPEC_MAP",
    "DEFAULT_PARAMS",
    "STEADY_STATE_DEFAULTS",
    "REGIME_PRESETS",
    "COMMON_CORE_OBS",
    "BaseDSGEModel",
    "solve_klein_qz",
    "compute_irf",
    "run_kalman_filter",
    "MacroScenario",
    "SCENARIOS_2026Q4_2028Q4",
    "CANONICAL_SHOCK_CHANNELS",
    "build_model_shock_matrix",
    "forecast_fanchart",
    "run_comparative_forecasts",
    "evaluate_single_log_prior",
    "compute_prior_curve_grid",
    "evaluate_log_posterior_kernel",
    "run_bayesian_map_and_mcmc",
    "run_school_tournament",
]
