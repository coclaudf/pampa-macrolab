r"""
Re-exportación y compatibilidad regresiva para el Modelo 2: SOE-MULTI-AR.
La implementación estructural vive en models/m2_soe_multisector.py.
"""

from .m2_soe_multisector import (
    SOEMultisectorModel,
    SOEMultiSectorModel,
    M2SOEMultisectorModel,
    SOE_STATES,
    SOE_STATE_LABELS,
    SOE_OBS,
    SOE_SHOCKS,
    SOE_SHOCK_LABELS,
)

__all__ = [
    "SOEMultisectorModel",
    "SOEMultiSectorModel",
    "M2SOEMultisectorModel",
    "SOE_STATES",
    "SOE_STATE_LABELS",
    "SOE_OBS",
    "SOE_SHOCKS",
    "SOE_SHOCK_LABELS",
]
