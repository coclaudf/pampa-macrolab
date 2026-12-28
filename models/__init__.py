"""Registro unificado de las 5 escuelas macroeconómicas y variantes de PAMPA-MacroLab v3.0."""

from typing import Dict, List
from core.base_model import BaseDSGEModel
from .m1_qpm import QPMModel, QPMArgentinaModel, M1QPMModel, CrawlCepoModel, FTPLBimonetarioModel
from .m2_soe_multisector import SOEMultisectorModel, SOEMultiSectorModel, M2SOEMultisectorModel
from .m3_tank import TANKArgentinaModel, M3TANKModel
from .m3_tank_multisector import TANKMultisectorArgentinaModel, M3TANKMultisectorModel
from .m3_tank_3sector import TANK3SectorArgentinaModel, M3TANK3SectorModel
from .m4_hank_lite import HANKLiteBimonetarioModel, M4HANKLiteModel
from .m5_pk_sfc_kalecki import PKSFCArgentinaModel, M5PKSFCKaleckiModel
from .m6_tank_bm_lab import TANKBimonetaryLaborModel, M6TANKBimonetaryLaborModel


def build_five_schools() -> List[BaseDSGEModel]:
    """Devuelve las 5 escuelas canónicas especificadas en SPEC_TEORICA_AR.md."""
    return [
        QPMArgentinaModel(),
        SOEMultisectorModel(),
        TANKArgentinaModel(),
        HANKLiteBimonetarioModel(),
        PKSFCArgentinaModel(),
    ]


def build_all_models_registry() -> Dict[str, BaseDSGEModel]:
    """Devuelve el catálogo completo incluyendo las 3 variantes validadas de la Escuela 1, TANK-2S, TANK-3S y M6 TANK-BM-LAB."""
    models = [
        QPMArgentinaModel(),
        SOEMultisectorModel(),
        TANKArgentinaModel(),
        TANKMultisectorArgentinaModel(),
        TANK3SectorArgentinaModel(),
        TANKBimonetaryLaborModel(),
        HANKLiteBimonetarioModel(),
        PKSFCArgentinaModel(),
        CrawlCepoModel(),
        FTPLBimonetarioModel(),
    ]
    return {m.code: m for m in models}


FIVE_SCHOOLS_LIST: List[BaseDSGEModel] = build_five_schools()
MODEL_REGISTRY_V3: Dict[str, BaseDSGEModel] = build_all_models_registry()

__all__ = [
    "QPMModel",
    "QPMArgentinaModel",
    "M1QPMModel",
    "CrawlCepoModel",
    "FTPLBimonetarioModel",
    "SOEMultisectorModel",
    "SOEMultiSectorModel",
    "M2SOEMultisectorModel",
    "TANKArgentinaModel",
    "M3TANKModel",
    "TANKMultisectorArgentinaModel",
    "M3TANKMultisectorModel",
    "TANK3SectorArgentinaModel",
    "M3TANK3SectorModel",
    "TANKBimonetaryLaborModel",
    "M6TANKBimonetaryLaborModel",
    "HANKLiteBimonetarioModel",
    "M4HANKLiteModel",
    "PKSFCArgentinaModel",
    "M5PKSFCKaleckiModel",
    "FIVE_SCHOOLS_LIST",
    "MODEL_REGISTRY_V3",
    "build_five_schools",
    "build_all_models_registry",
]
