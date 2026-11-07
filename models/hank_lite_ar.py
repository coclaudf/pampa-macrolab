r"""
Escuela 4 (M4): HANK-Lite Bimonetario — Heterogeneidad de Liquidez, Acelerador Financiero,
Salario Real con Histéresis y Portafolio Bimonetario (N=13, M=11, K=11).

Re-exporta la especificación refactorizada y rigurosa desde `models/m4_hank_lite.py`.
"""

from .m4_hank_lite import (
    HANKLiteBimonetarioModel,
    HANK_OBS,
    HANK_SHOCK_LABELS,
    HANK_SHOCKS,
    HANK_STATE_LABELS,
    HANK_STATES,
    M4HANKLiteModel,
)

__all__ = [
    "HANKLiteBimonetarioModel",
    "M4HANKLiteModel",
    "HANK_STATES",
    "HANK_STATE_LABELS",
    "HANK_OBS",
    "HANK_SHOCKS",
    "HANK_SHOCK_LABELS",
]
