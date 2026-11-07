r"""
Re-exportación y compatibilidad regresiva para el Modelo 1: QPM-AR (Línea Base FPAS).
La implementación estructural vive en models/m1_qpm.py.
"""

from .m1_qpm import (
    QPMModel,
    QPMArgentinaModel,
    M1QPMModel,
    CrawlCepoModel,
    FTPLBimonetarioModel,
    QPM_STATES,
    QPM_STATE_LABELS,
    QPM_OBS,
    QPM_SHOCKS,
    QPM_SHOCK_LABELS,
)

__all__ = [
    "QPMModel",
    "QPMArgentinaModel",
    "M1QPMModel",
    "CrawlCepoModel",
    "FTPLBimonetarioModel",
    "QPM_STATES",
    "QPM_STATE_LABELS",
    "QPM_OBS",
    "QPM_SHOCKS",
    "QPM_SHOCK_LABELS",
]
