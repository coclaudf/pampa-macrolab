r"""
Escuela 5 (M5): PK-SFC-AR — Poskeynesiano / Estructuralista Latinoamericano de Puja
Distributiva y Restricción Externa Stop-and-Go (Díaz-Alejandro / Frenkel / Kalecki / Godley-Lavoie).

Re-exporta la especificación refactorizada y rigurosa desde `models/m5_pk_sfc_kalecki.py`.
"""

from .m5_pk_sfc_kalecki import (
    M5PKSFCKaleckiModel,
    PKSFCArgentinaModel,
    PK_OBS,
    PK_SHOCK_LABELS,
    PK_SHOCKS,
    PK_STATE_LABELS,
    PK_STATES,
)

__all__ = [
    "PKSFCArgentinaModel",
    "M5PKSFCKaleckiModel",
    "PK_STATES",
    "PK_STATE_LABELS",
    "PK_OBS",
    "PK_SHOCKS",
    "PK_SHOCK_LABELS",
]
