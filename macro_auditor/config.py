"""
Configuración central, reglas de tratamiento por tipo de variable y diccionario
de ayudas didácticas "(?)" para PAMPA Macro Auditor.
"""
from __future__ import annotations

from typing import Dict, List, Tuple

# ---------------------------------------------------------------------------
# Reglas de tratamiento por tipo de variable
# "log"   -> cantidades, índices positivos y niveles de precios/monetarios
# "level" -> tasas, porcentajes, brechas y variables que admiten negativos
# ---------------------------------------------------------------------------
KNOWN_LOG_VARS = {
    "base_monetaria",
    "m2_privado",
    "tc_oficial",
    "tc_ccl",
    "emae_desestac",
    "ipi_manufacturero",
    "salarios_nominal",
    "reservas_usd",
    "tot",
    "pib_corriente",
    "pib_total",
    "pib_agro_min",
    "pib_no_transable",
    "pib_industria",
    "tcr",
    "deuda_bruta_usd",
    "ipc_nivel",
    "ipc_general",
    "pbi",
    "emae",
}

KNOWN_LEVEL_VARS = {
    "ipc_m",
    "ipc_nucleo_m",
    "ipc_regulados_m",
    "ipc_bienes_m",
    "ipc_servicios_m",
    "ipc_total",
    "ipc_nucleo",
    "ipc_regulados",
    "ipc_bienes",
    "ipc_servicios",
    "tasa_badlar",
    "tasa_bcra",
    "brecha_ccl",
    "rem_ipc_exp",
    "reservas_netas_usd",
    "reservas_netas_var",
    "rin_stock_bn",
    "embi",
    "fisc_primario",
    "dep_tc",
    "salario_real",
    "deuda_pib",
    "m2_real_var",
}

# Parámetros canónicos por frecuencia
FREQ_PARAMS: Dict[str, Dict[str, object]] = {
    "M": {
        "label": "Mensual",
        "periods_per_year": 12,
        "hp_lambda": 129600.0,
        "hamilton_h": 24,
        "hamilton_p": 12,
        "lb_lags": (6, 12, 24),
        "acf_lags": 24,
        "max_ar_lags": 12,
    },
    "Q": {
        "label": "Trimestral",
        "periods_per_year": 4,
        "hp_lambda": 1600.0,
        "hamilton_h": 8,
        "hamilton_p": 4,
        "lb_lags": (4, 8, 12),
        "acf_lags": 16,
        "max_ar_lags": 6,
    },
}

ARCH_LM_LAGS: Tuple[int, int, int] = (1, 5, 10)

# Columnas obligatorias de las 3 tablas de entrega
TABLE1_COLUMNS: List[str] = [
    "Serie",
    "Transformación",
    "Especificación",
    "ADF_stat",
    "ADF_pval",
    "KPSS_stat",
    "KPSS_pval",
    "DFGLS_stat",
    "DFGLS_crit_5pct",
    "ZA_stat",
    "ZA_pval",
    "ZA_fecha_quiebre",
    "Veredicto_sugerido",
]

TABLE2_COLUMNS: List[str] = [
    "Modelo",
    "Rezagos_AIC",
    "Rezagos_BIC",
    "LB_pval_corto",
    "LB_pval_medio",
    "LB_pval_largo",
    "JB_pval",
    "Skewness",
    "Kurtosis",
    "ARCH_LM_pval_1",
    "ARCH_LM_pval_5",
    "ARCH_LM_pval_10",
    "GARCH_alpha",
    "GARCH_beta",
    "GARCH_suma",
    "GARCH_asimetria",
    "PostGARCH_LB_pval",
    "PostGARCH_ARCH_pval",
]

TABLE3_COLUMNS: List[str] = [
    "Par",
    "R2",
    "DW",
    "Alerta_R2_mayor_DW",
    "Engle_Granger_pval",
]

# ---------------------------------------------------------------------------
# Diccionario de ayudas didácticas "(?)" en español argentino
# ---------------------------------------------------------------------------
HELP_TEXTS: Dict[str, str] = {
    "log_vs_level": (
        "**Regla de oro:** aplicá **logaritmo natural (`ln`)** a cantidades, índices positivos y niveles de precios "
        "(PBI, EMAE, IPI, IPC nivel, TCN, TCR) porque estabiliza la varianza y convierte la primera diferencia en una "
        "tasa porcentual aproximada (`Δ ln(x) ≈ %Δx`). Dejá en **niveles (sin log)** las tasas, porcentajes y "
        "variables que pueden ser negativas (inflación mensual %, EMBI, tasa de interés, resultado fiscal, RIN netas)."
    ),
    "seasonal_adj": (
        "**Desestacionalización (STL):** remueve patrones repetitivos del calendario (ej. aguinaldo, cosecha, "
        "feriados de verano) para evitar que la estacionalidad contamine los tests de raíz unitaria o la brecha cíclica. "
        "Si la serie ya viene desestacionalizada (como `emae_desestac`), dejala apagada."
    ),
    "adf": (
        "**ADF (Augmented Dickey-Fuller):** hipótesis nula **H0: la serie tiene raíz unitaria (NO es estacionaria, I(1))**. "
        "Si `p-value < 0.05` rechazás H0 → evidencia de estacionariedad `I(0)`. Conviene mirar **constante (`c`)** "
        "para tasas/brechas y **constante + tendencia (`ct`)** para series con crecimiento tendencial (PBI, salarios)."
    ),
    "kpss": (
        "**KPSS:** tiene la hipótesis nula **inversa** al ADF → **H0: la serie ES estacionaria (`I(0)`)**. "
        "Si `p-value < 0.05` rechazás estacionariedad (evidencia de `I(1)`). Combinarlo con ADF evita falsos "
        "positivos: lo ideal es **ADF rechaza + KPSS no rechaza = I(0)**; **ADF no rechaza + KPSS rechaza = I(1)**."
    ),
    "dfgls": (
        "**DF-GLS (Elliott-Rothenberg-Stock):** versión más potente del ADF (quita primero la media/tendencia por GLS). "
        "Es especialmente útil en muestras cortas argentinas donde el ADF estándar tiene bajo poder. Si `DFGLS_stat` es "
        "**más negativo** que el valor crítico al 5% (`DFGLS_crit_5pct`), rechazás raíz unitaria (`I(0)`)."
    ),
    "zivot_andrews": (
        "**Zivot-Andrews:** testea raíz unitaria permitiendo **un quiebre estructural endógeno** (ej. devaluación 2018, "
        "pandemia 2020, cambio de régimen dic-2023). Muchas series parecen `I(1)` en ADF solo por un salto brusco; "
        "si ZA rechaza (`p < 0.05`), la serie puede ser estacionaria alrededor de una tendencia con quiebre en la fecha reportada."
    ),
    "hp_vs_hamilton": (
        "**Filtro HP vs. Filtro de Hamilton:** ambos separan **tendencia** y **brecha cíclica**, pero con supuestos distintos. "
        "**HP** (`λ=1600` trimestral, `λ=129600` mensual) es suave y estándar en DSGE, pero sufre sesgo de punta al final de la muestra. "
        "**Hamilton** (`h=8, p=4` trimestral; `h=24, p=12` mensual) proyecta `y_{t+h}` sobre `p` rezagos y toma el residuo como ciclo: "
        "evita ciclos espurios de HP, aunque pierde observaciones iniciales."
    ),
    "spurious_ols": (
        "**Regla práctica de Granger-Newbold (`R² > DW`):** si regresás dos series `I(1)` en niveles y obtenés un `R²` "
        "alto con un estadístico Durbin-Watson muy bajo (`R² > DW`), hay fuerte alerta de **regresión espuria** "
        "(correlación falsa por compartir tendencia). Solo es válida en niveles si las series están **cointegradas**."
    ),
    "engle_granger": (
        "**Cointegración de Engle-Granger:** evalúa si los residuos de la regresión en niveles entre dos series `I(1)` "
        "son estacionarios (`I(0)`). Si `p-value < 0.05`, las dos series comparten una relación de equilibrio de largo "
        "plazo (pueden divergir en el corto plazo, pero vuelven a juntarse)."
    ),
    "lag_selection": (
        "**AIC, BIC y HQIC:** criterios de información para elegir cuántos rezagos incluir en un ARIMA o VAR "
        "(más bajo = mejor equilibrio entre ajuste y parsimonia). **BIC** penaliza más los parámetros extra (elige "
        "modelos más chicos); **AIC** prioriza precisión de pronóstico; **HQIC** queda en un punto intermedio."
    ),
    "ljung_box": (
        "**Ljung-Box (Autocorrelación de residuos):** **H0: los residuos son ruido blanco (sin autocorrelación)**. "
        "Querés que `p-value > 0.05` en rezagos cortos, medios y largos. Si `p < 0.05`, todavía queda dinámica "
        "predecible en los residuos y al modelo le faltan rezagos o una componente estacional/estructural."
    ),
    "jarque_bera": (
        "**Jarque-Bera (Normalidad):** evalúa si asimetría (`Skewness ≈ 0`) y curtosis (`Kurtosis ≈ 3`, exceso ≈ 0) "
        "son compatibles con una distribución Normal. En macro argentina (saltos cambiarios, crisis) es habitual ver "
        "colas pesadas (`Kurtosis > 3`) y `JB p < 0.05`: no invalida OLS/VAR, pero alerta sobre eventos extremos."
    ),
    "arch_lm": (
        "**ARCH-LM (Engle):** **H0: homocedasticidad condicional (sin agrupamiento de volatilidad)**. "
        "Si `p-value < 0.05`, los shocks grandes vienen seguidos de shocks grandes (volatility clustering) y conviene "
        "activar el **Bloque 4 (GARCH / GJR-GARCH / EGARCH)** para modelar la varianza cambiante en el tiempo."
    ),
    "garch": (
        "**GARCH(1,1) y variantes asimétricas (GJR-GARCH / EGARCH):** `alpha` mide la reacción inmediata de la volatilidad "
        "a un shock; `beta` mide su persistencia; `alpha + beta` cerca de `1` implica shocks de volatilidad muy "
        "persistentes. El término de **asimetría** (`gamma`) captura si las malas noticias (shocks negativos o "
        "devaluatorios) disparan más volatilidad que las buenas noticias (*efecto apalancamiento*)."
    ),
}
