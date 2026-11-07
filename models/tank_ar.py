r"""
Escuela 3 (M3): TANK-AR — Two-Agent New Keynesian con Trabajadores Hand-to-Mouth,
Microfundamentos Calvo (1983) - Galí & Gertler (1999), Histéresis Contractual Salarial
y Balanza de Pagos con Curva J (N=11, M=10, K=10).

Re-exporta la especificación refactorizada y rigurosa desde `models/m3_tank.py`.
"""

from .m3_tank import (
    M3TANKModel,
    TANKArgentinaModel,
    TANK_OBS,
    TANK_SHOCK_LABELS,
    TANK_SHOCKS,
    TANK_STATE_LABELS,
    TANK_STATES,
)

__all__ = [
    "TANKArgentinaModel",
    "M3TANKModel",
    "TANK_STATES",
    "TANK_STATE_LABELS",
    "TANK_OBS",
    "TANK_SHOCKS",
    "TANK_SHOCK_LABELS",
]
