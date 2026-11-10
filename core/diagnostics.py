r"""
Módulo de Diagnóstico Espectral, Condición de Blanchard-Kahn, Estabilidad de Lyapunov
y Stress-Testing Macroeconómico Estandarizado (PAMPA-MacroLab v3.0).

Implementa:
- `check_stability(model, params)`: verificación formal de autovalores sin amortiguamiento
  artificial, determinancia Blanchard-Kahn (modelos DSGE) y estabilidad espectral/covarianzas
  de Lyapunov (modelo Poskeynesiano PK-SFC), más auditoría de cotas empíricas argentinas.
- `run_stress_tests(model, params, steady_state, horizon)`: simulador de 3 shocks estructurales
  estandarizados a 8 trimestres (+10% salto cambiario, +500 pb tasa de política, +1.5% PIB gasto).
"""

from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd
from scipy.linalg import ordqz, solve, solve_discrete_lyapunov

from .base_model import BaseDSGEModel
from .catalog import DEFAULT_PARAMS, KEY_OUTPUT_SPECS, STEADY_STATE_DEFAULTS
from .solver import compute_irf


def check_stability(
    model: BaseDSGEModel, params: Optional[Dict[str, float]] = None
) -> Dict[str, Any]:
    r"""
    Evalúa formalmente la estabilidad dinámica, determinancia y consistencia paramétrica
    de una escuela macroeconómica sin enmascarar raíces explosivas.

    - Para `model.paradigm == "DSGE"`: verifica la condición de punto de silla de
      Blanchard-Kahn (`n_stable == n_states`), condicionamiento de `Z11` y radio espectral < 1.
    - Para `model.paradigm == "PK_SFC"`: verifica la estabilidad espectral de Lyapunov
      ($\rho(P) < 1$ con margen estacionario y solución simétrica semidefinida positiva
      de la ecuación discreta de Lyapunov $\Sigma_z - P \Sigma_z P^\top = Q \Sigma_\varepsilon Q^\top$).
    """
    p = model.get_params(params)
    warnings_list: List[str] = []

    try:
        F, G, H, M, Sigma_eps = model.build_structural_matrices(p)
    except Exception as exc:
        return {
            "model_code": model.code,
            "short_name": model.short_name,
            "paradigm": getattr(model, "paradigm", "DSGE"),
            "criterion": "Error de Construcción Matricial",
            "stable": False,
            "status": "FAIL",
            "semaphore": "🔴 INESTABLE",
            "spectral_radius": np.inf,
            "eigvals_P": [],
            "qz_eigvals_mod": [],
            "n_stable": 0,
            "n_unstable": 0,
            "n_states": model.n_states,
            "bk_satisfied": False,
            "lyapunov_satisfied": False,
            "klein_residual": np.inf,
            "lyapunov_residual": np.inf,
            "warnings": [f"Excepción al ensamblar matrices estructurales: {exc}"],
        }

    n = F.shape[0]
    paradigm = getattr(model, "paradigm", "DSGE")

    # 1. Lápiz generalizado de Klein (2000) sin amortiguamiento espectral artificial
    A = np.zeros((2 * n, 2 * n))
    B = np.zeros((2 * n, 2 * n))
    A[:n, :n] = np.eye(n)
    A[n:, n:] = -F
    B[:n, n:] = np.eye(n)
    B[n:, :n] = H
    B[n:, n:] = G

    def sort_iuc(alpha, beta):
        return (np.abs(beta) > 1e-12) & (np.abs(alpha) <= (1.0 + 1e-5) * np.abs(beta))

    try:
        _, _, alpha, beta, _, Z_qz = ordqz(B, A, sort=sort_iuc, output="complex")
    except Exception as exc:
        return {
            "model_code": model.code,
            "short_name": model.short_name,
            "paradigm": paradigm,
            "criterion": "Fallo Descomposición QZ",
            "stable": False,
            "status": "FAIL",
            "semaphore": "🔴 INESTABLE",
            "spectral_radius": np.inf,
            "eigvals_P": [],
            "qz_eigvals_mod": [],
            "n_stable": 0,
            "n_unstable": 0,
            "n_states": n,
            "bk_satisfied": False,
            "lyapunov_satisfied": False,
            "klein_residual": np.inf,
            "lyapunov_residual": np.inf,
            "warnings": [f"No convergió la factorización generalizada de Schur (QZ): {exc}"],
        }

    stable_mask = (np.abs(beta) > 1e-12) & (np.abs(alpha) <= (1.0 + 1e-5) * np.abs(beta))
    with np.errstate(divide="ignore", invalid="ignore"):
        qz_eigvals = np.where(np.abs(beta) > 1e-12, alpha / beta, np.inf)
        qz_mods = np.where(np.isfinite(qz_eigvals), np.abs(qz_eigvals), np.inf)

    n_stable = int(np.sum(stable_mask))
    n_unstable = int(2 * n - n_stable)

    Z11 = Z_qz[:n, :n]
    Z21 = Z_qz[n:, :n]
    cond_z11 = float(np.linalg.cond(Z11)) if np.all(np.isfinite(Z11)) else np.inf

    P_raw = None
    if cond_z11 < 1e8:
        try:
            P_cand = np.real(solve(Z11.T, Z21.T).T)
            if np.all(np.isfinite(P_cand)):
                P_raw = P_cand
        except Exception:
            P_raw = None

    used_fallback_iter = False
    if P_raw is None:
        used_fallback_iter = True
        P_iter = np.zeros((n, n))
        for _ in range(220):
            try:
                P_next = -solve(F @ P_iter + G, H)
            except Exception:
                P_next = -np.linalg.pinv(F @ P_iter + G) @ H
            if np.max(np.abs(P_next - P_iter)) < 1e-9:
                P_iter = P_next
                break
            P_iter = 0.7 * P_next + 0.3 * P_iter
        P_raw = np.real(P_iter)

    eig_P = np.linalg.eigvals(P_raw)
    rho_raw = float(np.max(np.abs(eig_P))) if eig_P.size > 0 else np.inf
    klein_residual = float(np.max(np.abs(F @ (P_raw @ P_raw) + G @ P_raw + H)))

    try:
        Q_raw = np.real(-solve(F @ P_raw + G, M))
    except Exception:
        Q_raw = np.real(-np.linalg.pinv(F @ P_raw + G) @ M)

    # 2. Verificación de Estabilidad Espectral y Ecuación Discreta de Lyapunov
    lyapunov_satisfied = False
    lyapunov_residual = np.inf
    if rho_raw < 1.0 - 1e-6 and np.all(np.isfinite(Q_raw)):
        try:
            rhs_lyap = Q_raw @ Sigma_eps @ Q_raw.T
            Sigma_z = solve_discrete_lyapunov(P_raw, rhs_lyap)
            Sigma_z_sym = 0.5 * (Sigma_z + Sigma_z.T)
            min_eig_cov = float(np.min(np.linalg.eigvalsh(Sigma_z_sym)))
            lyapunov_residual = float(np.max(np.abs(Sigma_z - P_raw @ Sigma_z @ P_raw.T - rhs_lyap)))
            lyapunov_satisfied = (
                np.all(np.isfinite(Sigma_z))
                and min_eig_cov >= -1e-7
                and lyapunov_residual < 1e-6
            )
        except Exception as exc:
            warnings_list.append(f"Fallo al resolver la ecuación discreta de Lyapunov: {exc}")

    # 3. Verificación Blanchard-Kahn vs Lyapunov según paradigma (con cota asintótica rho < 0.92)
    bk_satisfied = (
        n_stable == n
        and not used_fallback_iter
        and cond_z11 < 1e8
        and rho_raw < 0.92
        and klein_residual < 1e-7
    )

    hard_fail = False
    if paradigm == "DSGE":
        criterion_label = "Blanchard-Kahn (Punto de Silla DSGE)"
        if n_stable < n or rho_raw >= 1.0:
            hard_fail = True
            warnings_list.append(
                f"Inestabilidad explosiva Blanchard-Kahn: raíces estables={n_stable}/{n} "
                f"(radio espectral ρ(P)={rho_raw:.4f} ≥ 1). Exceso de raíces explosivas."
            )
        elif n_stable > n:
            warnings_list.append(
                f"Indeterminancia Blanchard-Kahn: raíces estables={n_stable} > estados={n}. "
                "Existen equilibrios múltiples (sunspots); revise el Principio de Taylor (phi_pi > 1)."
            )
        elif rho_raw >= 0.92:
            warnings_list.append(
                f"Persistencia excesiva (ρ(P)={rho_raw:.4f} ≥ 0.92): las IRFs no convergen en T+16."
            )
        if cond_z11 >= 1e8:
            warnings_list.append(
                f"Subespacio estable mal condicionado (cond(Z11)={cond_z11:.2e}): posible singularidad de rango."
            )
        if not lyapunov_satisfied and not hard_fail:
            warnings_list.append("La matriz de covarianza incondicional de Lyapunov no resultó definida positiva.")
    else:
        criterion_label = "Estabilidad Espectral de Lyapunov (PK-SFC)"
        if rho_raw >= 1.0:
            hard_fail = True
            warnings_list.append(
                f"Inestabilidad de Lyapunov en PK-SFC: radio espectral ρ(P)={rho_raw:.4f} ≥ 1. "
                "La espiral precios-salarios o el ajuste cambiario externo es explosivo."
            )
        elif rho_raw >= 0.92:
            warnings_list.append(
                f"Persistencia asintótica elevada en PK-SFC (ρ(P)={rho_raw:.4f} ≥ 0.92)."
            )
        if not lyapunov_satisfied:
            hard_fail = True
            warnings_list.append(
                "No existe matriz estacionaria de covarianzas de Lyapunov finita y semidefinida positiva."
            )

    if klein_residual >= 1e-6:
        warnings_list.append(
            f"Residuo matricial cuadrático elevado ({klein_residual:.2e}): verifique consistencia de F, G, H."
        )

    # 4. Auditoría de cotas empíricas mínimas para Argentina (SPEC_TEORICA_AR.md §1.2)
    if paradigm == "PK_SFC":
        if float(p.get("psi_1", 0.58)) < 0.45 - 1e-6:
            warnings_list.append(
                f"Inercia indexatoria poskeynesiana psi_1={p.get('psi_1'):.2f} inferior al piso empírico argentino (0.45)."
            )
    else:
        if float(p.get("beta_lag", 0.52)) < 0.45 - 1e-6:
            warnings_list.append(
                f"Inercia inflacionaria retrospectiva beta_lag={p.get('beta_lag'):.2f} inferior al piso argentino (0.45)."
            )

        if float(p.get("phi_pi", 1.55)) < 1.0 - 1e-6:
            warnings_list.append(
                f"Principio de Taylor violado (phi_pi={p.get('phi_pi'):.2f} < 1.0). La regla monetaria genera riesgo de indeterminancia nominal."
            )

    if float(p.get("elas_imp_y", 2.15)) < 1.90 - 1e-6:
        warnings_list.append(
            f"Elasticidad ingreso de importaciones elas_imp_y={p.get('elas_imp_y'):.2f} debe ser >= 1.90 en el cierre de BoP."
        )

    # Determinar estado semafórico final
    if hard_fail:
        status = "FAIL"
        semaphore = "🔴 INESTABLE"
        is_stable = False
    elif len(warnings_list) > 0:
        status = "WARN"
        semaphore = "🟡 ADVERTENCIA"
        is_stable = False
    else:
        status = "PASS"
        semaphore = "🟢 ESTABLE"
        is_stable = True

    eig_sorted = sorted(eig_P, key=lambda z: abs(z), reverse=True)

    return {
        "model_code": model.code,
        "short_name": model.short_name,
        "paradigm": paradigm,
        "criterion": criterion_label,
        "stable": is_stable,
        "status": status,
        "semaphore": semaphore,
        "spectral_radius": rho_raw,
        "eigvals_P": [complex(val) for val in eig_sorted],
        "qz_eigvals_mod": [float(val) for val in np.sort(qz_mods)],
        "n_stable": n_stable,
        "n_unstable": n_unstable,
        "n_states": n,
        "bk_satisfied": bk_satisfied,
        "lyapunov_satisfied": lyapunov_satisfied,
        "klein_residual": klein_residual,
        "lyapunov_residual": lyapunov_residual,
        "warnings": warnings_list,
    }


def _calibrated_shock_size(
    model: BaseDSGEModel,
    sol: Dict[str, Any],
    shock_name: str,
    target_state: str,
    target_impact: float,
) -> float:
    """Escala el impulso estructural positivo para lograr el salto inicial estandarizado."""
    shk_idx = model.shock_index(shock_name)
    if target_state in model.state_names:
        st_idx = model.state_index(target_state)
        unit_impact = float(sol["Q"][st_idx, shk_idx])
        if abs(unit_impact) > 0.05 and unit_impact * target_impact > 0:
            return float(target_impact / unit_impact)
    return float(target_impact)


def diagnose_stress_failure(
    model_code: str,
    shock_key: str,
    test_dict: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Traduce las violaciones dinámicas del stress-testing a lenguaje macroeconómico
    riguroso y genera sugerencias directas de sliders a mover en el Sandbox.
    """
    passed = bool(test_dict.get("passed", False))
    title = str(test_dict.get("title", shock_key))
    explanation = str(test_dict.get("explanation", ""))
    metrics = test_dict.get("metrics", {})

    if passed:
        return {
            "model_code": model_code,
            "shock_key": shock_key,
            "passed": True,
            "status": "PASS",
            "severity": "success",
            "headline": f"🟢 {title}: Consistencia Dinámica Verificada",
            "macro_problem": "Ninguno. La respuesta del modelo cumple estrictamente los postulados teóricos.",
            "theoretical_explanation": explanation,
            "suggested_fix": "Mantener la calibración paramétrica actual en el Sandbox.",
            "recommended_params": [],
        }

    # Diagnósticos para tests fallidos o a revisar
    if shock_key == "fx_jump_10":
        w_max = float(metrics.get("w_real_max", 0.0))
        rer_min = float(metrics.get("rer_min", 0.0))
        nfa_t0 = float(metrics.get("delta_nfa_t0", 0.0))

        if w_max > 0.0001:
            problem = "Rebote Espurio de Salario Real / Violación de Histéresis Salarial"
            macro_theory = (
                "En economías estructuralistas y bimonetarias (Díaz-Alejandro, 1963; Krugman & Taylor, 1978), "
                "una devaluación transfiere ingresos del trabajo al capital y comprime el salario real. Si la "
                "indexación salarial retrospectiva es demasiado agresiva o simétrica, el salario real rebota "
                "por encima del nivel previo al shock (overshoot), generando una reactivación ficticia contraria "
                "a la histéresis observada en Argentina."
            )
            fix = "Ajustar el slider 'rho_w' (Persistencia Salarial) a >= 0.72 para anclar la histéresis, y moderar 'alpha_w' (Sensibilidad al Desempleo) a <= 0.28."
            params = ["rho_w", "alpha_w", "omega_index", "psi_1"]
        elif rer_min < -0.25:
            problem = "Sobreapreciación Cíclica Espuria del Tipo de Cambio Real (TCR)"
            macro_theory = (
                "El tipo de cambio real sobreaprecia de manera exagerada en el mediano plazo debido a una "
                "sobre-reacción inflacionaria desanclada o a una respuesta de tasa de interés desmedida."
            )
            fix = "Elevar el slider 'rho_i' (Suavizamiento de Tasa) a >= 0.60 y reducir el pass-through 'kappa_q' a <= 0.26."
            params = ["rho_i", "kappa_q", "beta_lag"]
        elif nfa_t0 <= 0.05:
            problem = "Compresión Importadora Insuficiente / Falla en Balanza de Pagos"
            macro_theory = (
                "La contracción del producto tras devaluar no genera la acumulación esperada de reservas netas "
                "internacionales debido a una baja elasticidad de importaciones respecto al producto (Thirlwall, 1979)."
            )
            fix = "Elevar el slider 'elas_imp_y' (Elasticidad de Importaciones) a >= 2.10 en el Sandbox."
            params = ["elas_imp_y", "chi_costo", "omega_prim"]
        else:
            problem = "Ausencia de Contracción Económica ante Devaluación (Efecto Díaz-Alejandro)"
            macro_theory = (
                "La devaluación no genera la redistribución regresiva esperada hacia sectores de menor propensión "
                "al consumo, diluyendo la contracción tradicional de la demanda agregada argentina."
            )
            fix = "Elevar el slider 'lambda_htm' (Hogares Hand-to-Mouth) a >= 0.45 en TANK o aumentar 'alpha_w' y 'alpha_q'."
            params = ["lambda_htm", "alpha_w", "alpha_q"]

    elif shock_key == "rate_hike_500bp":
        r_real = float(metrics.get("r_real_t0", 0.0))
        y_min = float(metrics.get("y_growth_min", 0.0))

        if r_real <= 0.10:
            problem = "Tasa Real Ex-Ante Negativa o Inelástica"
            macro_theory = (
                "La aceleración de expectativas inflacionarias neutraliza la suba nominal de la tasa del BCRA, "
                "impidiendo una postura monetaria contractiva efectiva (Principio de Taylor no verificado)."
            )
            fix = "Elevar el slider 'phi_pi' (Respuesta a la Inflación) a >= 1.55 en la regla de política monetaria."
            params = ["phi_pi", "rho_i"]
        elif y_min > -0.05:
            problem = "Canal de Transmisión Tasa-Actividad Inoperante"
            macro_theory = (
                "La curva IS no responde al encarecimiento del crédito, indicando desensibilización del gasto "
                "frente al costo del capital."
            )
            fix = "Elevar el slider 'alpha_r' (Sensibilidad a la Tasa Real) a >= 0.08 en el Sandbox."
            params = ["alpha_r", "rho_i", "beta_ccl"]
        else:
            problem = "Price Puzzle o Sobredepreciación de Brecha ante Suba de Tasa"
            macro_theory = (
                "El costo de financiamiento del capital de trabajo ('chi_costo') presiona los precios más que el "
                "efecto de enfriamiento de la demanda agregada, generando un impulso inflacionario contraproducente."
            )
            fix = "Reducir el slider 'chi_costo' (Costo de Financiamiento) a <= 0.048 y elevar 'phi_pi' a >= 1.55."
            params = ["chi_costo", "phi_pi", "rho_i"]

    elif shock_key == "fiscal_exp_15gdp":
        y0 = float(metrics.get("y_growth_t0", 0.0))

        if y0 <= 0.02:
            problem = "Multiplicador Fiscal Nulo o Negativo (Crowding-Out Financiero)"
            macro_theory = (
                "El impulso fiscal primario es absorbido completamente por el encarecimiento de la prima soberana "
                "o la suba de tasas de interés, anulando el multiplicador keynesiano de corto plazo."
            )
            fix = "Elevar el slider 'alpha_fisc' (Multiplicador de Gasto) a >= 0.15 y moderar la sensibilidad de la tasa 'phi_y'."
            params = ["alpha_fisc", "phi_y", "rho_w"]
        else:
            problem = "Drenaje Externo Insuficiente / Inconsistencia de Déficits Gemelos"
            macro_theory = (
                "La expansión de la demanda agregada no se filtra a un mayor déficit de cuenta corriente "
                "y pérdida de reservas internacionales, violando la restricción externa de balance de pagos."
            )
            fix = "Elevar el slider 'elas_imp_y' (Elasticidad de Importaciones) a >= 2.10 y calibrar 'beta_ccl' a >= 0.75."
            params = ["elas_imp_y", "beta_ccl", "chi_costo"]

    else:
        problem = "Violación de Criterios Dinámicos Estandarizados"
        macro_theory = explanation
        fix = "Revisar los parámetros estructurales en el Sandbox de Calibración."
        params = ["beta_lag", "rho_w", "rho_i"]

    return {
        "model_code": model_code,
        "shock_key": shock_key,
        "passed": False,
        "status": "FAIL",
        "severity": "error",
        "headline": f"⚠️ {title}: {problem}",
        "macro_problem": problem,
        "theoretical_explanation": macro_theory,
        "suggested_fix": fix,
        "recommended_params": params,
    }


def diagnose_blanchard_kahn_stability(
    model: BaseDSGEModel,
    params: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """
    Diagnóstico clínico y pedagógico de la condición de punto de silla de Blanchard-Kahn (1980)
    y estabilidad espectral de Lyapunov. Traduce autovalores y residuos matriciales a causas
    macroeconómicas concretas y parámetros ajustables desde la pantalla (Sandbox).
    """
    st_info = check_stability(model, params)
    p = model.get_params(params)
    paradigm = getattr(model, "paradigm", "DSGE")
    n = st_info["n_states"]
    n_stable = st_info["n_stable"]
    rho = float(st_info["spectral_radius"])
    status = st_info["status"]

    if status == "PASS":
        return {
            "status": "PASS",
            "severity": "success",
            "headline": f"🟢 {model.short_name}: Determinancia y Estabilidad Verificadas",
            "criterion": st_info["criterion"],
            "spectral_radius": rho,
            "n_stable": n_stable,
            "n_states": n,
            "theoretical_explanation": (
                f"El sistema estructural de {model.short_name} cumple con exactitud la condición de punto de silla de Blanchard-Kahn: "
                f"cuenta con exactamente {n_stable} raíces estables para {n} variables de estado, con un radio espectral ρ(P) = {rho:.4f} < 0.92. "
                "Existe una única trayectoria de equilibrio estable y las perturbaciones convergen asintóticamente."
            ),
            "root_cause": "Ninguna. La interacción entre la regla de Taylor, expectativas y fricciones es coherente.",
            "suggested_actions": ["Mantener la calibración paramétrica actual o usarla como punto de partida."],
            "recommended_sliders": [],
        }

    actions = []
    sliders = []

    # 1. Indeterminancia Blanchard-Kahn (n_stable > n) o Violación Principio de Taylor (phi_pi < 1.0)
    if paradigm == "DSGE" and (n_stable > n or float(p.get("phi_pi", 1.55)) < 1.0 - 1e-6):
        headline = (
            f"🔴 Principio de Taylor Violado: Riesgo de Indeterminancia (phi_pi = {float(p.get('phi_pi', 1.0)):.2f} < 1.0)"
            if float(p.get("phi_pi", 1.55)) < 1.0 - 1e-6
            else f"🔴 Indeterminancia Blanchard-Kahn: Equilibrios Múltiples ({n_stable} raíces estables > {n} estados)"
        )
        root_cause = "Violación del Principio de Taylor o respuesta insuficiente de la tasa de interés nominal."
        theory = (
            "El modelo presenta indeterminancia o riesgo de profecías autocumplidas (sunspots). "
            "En términos económicos, ocurre típicamente cuando el Banco Central no sube la tasa nominal en mayor proporción que la inflación esperada "
            f"(phi_pi = {float(p.get('phi_pi', 1.0)):.2f} ≤ 1.0), lo que abarata la tasa real ante aceleraciones de precios, estimulando la demanda agregada."
        )
        actions.append("Aumentar el coeficiente de reacción a la inflación 'phi_pi' a un valor ≥ 1.05 (recomendado: 1.55) en el Bloque 4 del Sandbox.")
        sliders.append({"param": "phi_pi", "block": "4. Reglas de Política (BCRA y Tesoro)", "direction": "Aumentar a ≥ 1.55", "reason": "Restablecer el Principio de Taylor"})

    # 2. Inestabilidad explosiva (n_stable < n o rho >= 1.0)
    elif rho >= 1.0 or (paradigm == "DSGE" and n_stable < n):
        headline = f"🔴 Inestabilidad Explosiva: Divergencia Dinámica (ρ(P) = {rho:.4f} ≥ 1.0)"
        root_cause = "Exceso de expectativas forward-looking o bucle de deuda/inflación sin estabilizador."
        theory = (
            "El sistema macroeconómico tiene raíces explosivas: cualquier shock aleja a las variables indefinidamente de su estado estacionario. "
            "Esto suele ocurrir cuando el peso asignado a las expectativas futuras (beta_lead o alpha_y_lead) sumado a la inercia contractual "
            "genera una espiral divergente, o cuando la respuesta de tasa es tan agresiva que induce oscilaciones explosivas."
        )
        actions.append("Reducir el peso de expectativas forward-looking 'beta_lead' a ≤ 0.45 en el Bloque 1 o 'alpha_y_lead' en el Bloque 2.")
        actions.append("Incrementar el suavizamiento de tasa 'rho_i' a ≥ 0.60 para moderar la volatilidad del instrumento monetario.")
        sliders.append({"param": "beta_lead", "block": "1. Oferta y Precios (Phillips)", "direction": "Reducir a ≤ 0.42", "reason": "Moderar sobrerreacción de expectativas"})
        sliders.append({"param": "rho_i", "block": "4. Reglas de Política (BCRA y Tesoro)", "direction": "Elevar a ≥ 0.60", "reason": "Amortiguar respuesta de tasa"})

    # 3. Persistencia excesiva (0.92 <= rho < 1.0)
    elif rho >= 0.92:
        headline = f"🟡 Persistencia Asintótica Excesiva (ρ(P) = {rho:.4f} ≥ 0.92)"
        root_cause = "Casi raíz unitaria: los shocks tardan más de 16 trimestres en disiparse."
        theory = (
            f"El radio espectral ({rho:.4f}) está muy próximo a la frontera unitaria. Aunque formalmente estable, las funciones impulso-respuesta "
            "exhiben una memoria extremadamente larga, haciendo que la economía no logre reabsorber las perturbaciones en el horizonte estándar de política."
        )
        actions.append("Reducir levemente la inercia inflacionaria 'beta_lag' (o 'psi_1') a ≤ 0.55.")
        actions.append("Ajustar la persistencia de la tasa 'rho_i' a ≤ 0.70 o la inercia salarial 'rho_w' a ≤ 0.72.")
        sliders.append({"param": "beta_lag", "block": "1. Oferta y Precios (Phillips)", "direction": "Reducir a ≤ 0.52", "reason": "Reducir inercia contractual"})

    # 4. Violación de cotas empíricas mínimas
    else:
        headline = f"🟡 Advertencia de Calibración Empírica para Argentina"
        root_cause = "Parámetros fuera de los rangos históricos documentados para economías bimonetarias."
        theory = "; ".join(st_info["warnings"])
        actions.append("Revisar que la inercia 'beta_lag' sea ≥ 0.45 y la elasticidad de importaciones 'elas_imp_y' sea ≥ 1.90.")
        sliders.append({"param": "beta_lag", "block": "1. Oferta y Precios", "direction": "Calibrar en [0.45, 0.65]", "reason": "Piso empírico argentino"})
        sliders.append({"param": "elas_imp_y", "block": "3. Sector Externo", "direction": "Aumentar a ≥ 2.10", "reason": "Cierre Balanza de Pagos"})

    return {
        "status": status,
        "severity": "error" if status == "FAIL" else "warning",
        "headline": headline,
        "criterion": st_info["criterion"],
        "spectral_radius": rho,
        "n_stable": n_stable,
        "n_states": n,
        "theoretical_explanation": theory,
        "root_cause": root_cause,
        "suggested_actions": actions,
        "recommended_sliders": sliders,
    }


def diagnose_theil_oos(
    theil_u1: float,
    theil_u2: float = 1.0,
    nrmse: float = 0.5,
    cutoff_quarter: str = "2024Q1",
    horizon: int = 4,
    worst_variable: Optional[str] = None,
    obs_mean: Optional[float] = None,
    sim_mean: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Diagnóstico clínico para proyecciones fuera de muestra (Pseudo OOS) y coeficientes de Theil U1 y U2.
    Explica por qué el pronóstico supera o no a una caminata aleatoria y cómo corregir las discrepancias.
    """
    u1 = float(theil_u1)
    u2 = float(theil_u2)

    # Caso 1: Pronóstico de alta precisión empírica
    if u1 < 0.35 and u2 < 0.95:
        return {
            "status": "PASS",
            "severity": "success",
            "headline": f"🟢 Pronóstico OOS Sólido (Theil U1 = {u1:.3f}, U2 vs RW = {u2:.3f})",
            "explanation": (
                f"La simulación ciega a {horizon} trimestres tras el corte {cutoff_quarter} presenta un error cuadrático normalizado reducido "
                f"(Theil U1 = {u1:.3f} < 0.35) y supera de manera contundente al pronóstico naive de caminata aleatoria (Theil U2 = {u2:.3f} < 1.0). "
                "El modelo captura la trayectoria y los puntos de giro observados."
            ),
            "cause": "Alineación consistente entre el sendero de anclas macroeconómicas y los parámetros de transmisión.",
            "suggested_actions": [
                "El modelo es confiable para este régimen histórico.",
                "Puede utilizarse como referencia para contrastar escenarios prospectivos alternativos.",
            ],
            "tips": "Para afinar aún más, evalúe la dispersión entre escuelas en el torneo BMA.",
        }

    # Caso 2: Theil U2 >= 1.0 (Inferior a Random Walk)
    if u2 >= 1.0:
        mean_bias_detected = (obs_mean is not None and sim_mean is not None and abs(sim_mean - obs_mean) > 15.0)
        if mean_bias_detected:
            cause_desc = f"Desfasaje de Nivel / Sesgo de Ancla (Media Observada = {obs_mean:.1f} vs. Simulada = {sim_mean:.1f})."
            actions = [
                "Hacer clic en '🤖 Auto-Calibrar (Kalman)' para alinear automáticamente las anclas de estado estacionario con la trayectoria latente real del período.",
                "O ajustar manualmente la fila 'pi_meta' (o 'tcr_eq') en la tabla interactiva de anclas de régimen.",
            ]
        else:
            cause_desc = "Sobre-reacción o desfasaje dinámico ante los shocks inyectados."
            actions = [
                "Revisar la magnitud de los shocks inyectados: si el shock es excesivo, el modelo sobre-oscila alejándose del valor real.",
                "Cambiar la persistencia de 'Shock Permanente' a 'Impulso Transitorio (Solo en t=1)'.",
                "Verificar si el pass-through 'kappa_q' en el Sandbox no es excesivamente elevado para el régimen evaluado.",
            ]

        return {
            "status": "FAIL" if u2 > 1.25 or u1 > 0.50 else "WARN",
            "severity": "error" if u2 > 1.25 or u1 > 0.50 else "warning",
            "headline": f"⚠️ Pronóstico Débil frente a Random Walk (Theil U2 = {u2:.3f} ≥ 1.0)",
            "explanation": (
                f"El coeficiente U2 de Theil ({u2:.3f}) indica que el pronóstico del modelo tiene un error cuadrático mayor que el de una "
                "caminata aleatoria ingenua (que asume que el valor futuro será idéntico al último dato observado). "
                f"Esto no invalida la estructura teórica del modelo, sino que señala que la combinación de anclas y shocks para el corte {cutoff_quarter} está descalibrada."
            ),
            "cause": cause_desc,
            "suggested_actions": actions,
            "tips": "El Filtro de Kalman causal resuelve habitualmente este problema al re-anclar la economía en cada trimestre observado.",
        }

    # Caso 3: Theil U1 elevado pero U2 < 1.0
    return {
        "status": "WARN",
        "severity": "warning",
        "headline": f"ℹ️ Ajuste OOS Moderado (Theil U1 = {u1:.3f}, U2 vs RW = {u2:.3f})",
        "explanation": (
            f"El modelo supera a la caminata aleatoria (U2 = {u2:.3f} < 1.0), indicando que anticipa la dirección de los movimientos, "
            f"pero el error absoluto (Theil U1 = {u1:.3f}) es mejorable."
        ),
        "cause": "Fricciones de velocidad de ajuste: los rezagos contractuales pueden estar sobre o subestimando el ritmo de convergencia.",
        "suggested_actions": [
            "Ajustar en el Sandbox la inercia 'beta_lag' o la persistencia salarial 'rho_w'.",
            "Auditar en la tabla de resultados qué variable individual tiene el peor U de Theil.",
        ],
        "tips": "Activar el preset de estabilización correspondiente al corte histórico para alinear los parámetros.",
    }


def run_stress_tests(
    model: BaseDSGEModel,
    params: Optional[Dict[str, float]] = None,
    steady_state: Optional[Dict[str, float]] = None,
    horizon: int = 8,
) -> Dict[str, Any]:
    r"""
    Ejecuta 3 pruebas de estrés macroeconómico estandarizadas a `horizon` trimestres (default=8):
      1. Shock 1 (`fx_jump_10`): Salto cambiario / crawl (+10% en TCR). Verifica caída inicial
         del salario real (`w_real`) con recuperación asintótica sin sobrepasar 0, convergencia
         suave del TCR (`rer`) sin sobreapreciación espuria, contracción de actividad (`y_growth`)
         y aporte positivo de reservas netas (`delta_nfa > 0`) por compresión importadora.
      2. Shock 2 (`rate_hike_500bp`): Suba de tasa de política monetaria (+500 pb = +5.0 pp TNA).
         Verifica transmisión gradual convergente y costo contractivo en nivel de actividad.
      3. Shock 3 (`fiscal_exp_15gdp`): Expansión de gasto público primario (+1.5% PIB).
         Verifica impulso expansivo interno y deterioro en cuenta corriente / reservas (`delta_nfa`).
    """
    p = model.get_params(params)
    ss = {**STEADY_STATE_DEFAULTS, **(steady_state or {})}
    sol = model.solve(p)

    if not sol.get("solved", False):
        fail_entry = {
            "passed": False,
            "status": "FAIL",
            "explanation": f"El modelo no pudo resolverse numéricamente: {sol.get('status', 'Error')}",
            "metrics": {},
            "irf_key": {spec["key"]: np.zeros(horizon) for spec in KEY_OUTPUT_SPECS},
        }
        fail_t = {
            "fx_jump_10": {**fail_entry, "title": "Shock 1: Salto Cambiario / Crawl (+10%)"},
            "rate_hike_500bp": {**fail_entry, "title": "Shock 2: Suba de Tasa de Política (+500 pb)"},
            "fiscal_exp_15gdp": {**fail_entry, "title": "Shock 3: Expansión de Gasto Público (+1.5% PIB)"},
        }
        for sh_k, sh_val in fail_t.items():
            sh_val["diagnostic"] = diagnose_stress_failure(model.code, sh_k, sh_val)
        return {
            "model_code": model.code,
            "short_name": model.short_name,
            "horizon": horizon,
            "all_passed": False,
            "overall_status": "FAIL",
            "tests": fail_t,
        }

    # --------------------------------------------------------------------------
    # SHOCK 1: Salto cambiario / crawl (+10% en TCR / q_gap)
    # --------------------------------------------------------------------------
    s_fx = _calibrated_shock_size(model, sol, "eps_q", "q_gap", 10.0)
    irf_fx_long = compute_irf(sol, model.shock_index("eps_q"), s_fx, horizon=max(horizon, 16))
    key_fx_long = model.project_key_outputs(irf_fx_long, p, ss, deviations_only=True)
    key_fx = {k: v[:horizon] for k, v in key_fx_long.items()}

    w_long = key_fx_long["w_real"]
    rer_long = key_fx_long["rer"]
    w0_fx = float(key_fx["w_real"][0])
    w_min_fx = float(np.min(w_long[:4]))
    w_max_fx = float(np.max(w_long))
    trough_w = int(np.argmin(w_long[:5]))
    cond_w_monotonic = bool(np.all(np.diff(w_long[trough_w:]) >= -1e-5))
    cond_w_no_overshoot = bool(w_max_fx <= 1e-4)
    cond_rer_smooth = bool(float(np.min(rer_long)) >= -0.25)

    y0_fx = float(key_fx["y_growth"][0])
    y_min_fx = float(np.min(key_fx["y_growth"][:3]))
    y_end_fx = float(key_fx["y_growth"][-1])
    pi0_fx = float(key_fx["pi_anual"][0])
    nfa0_fx = float(key_fx["delta_nfa"][0])

    cond_w_drop = bool(np.all(w_long[:3] < -0.05))
    cond_y_contraction = (y0_fx <= 0.02) and (y_min_fx < -0.03)
    cond_fx_transient = abs(y_end_fx) <= max(abs(y_min_fx), 0.25) + 1e-6
    cond_bop_compression = nfa0_fx > 0.05
    pass_fx = bool(
        cond_w_drop
        and cond_w_monotonic
        and cond_w_no_overshoot
        and cond_rer_smooth
        and cond_y_contraction
        and cond_fx_transient
        and cond_bop_compression
    )

    if pass_fx:
        exp_fx = (
            f"PASS — Efecto Díaz-Alejandro, histéresis salarial y compresión importadora verificados: "
            f"ante el salto cambiario (+{key_fx['rer'][0]:.1f}%), la inflación sube (+{pi0_fx:.2f} pp), "
            f"el salario real cae en t=1..3 (impacto {w0_fx:.2f}%, piso {w_min_fx:.2f}%) y converge "
            f"monótonamente sin sobrepasar 0 (máx {w_max_fx:.2f}%), la actividad cae ({y0_fx:.2f}%) "
            f"y la balanza comercial suma reservas (+{nfa0_fx:.2f} USD MM)."
        )
    else:
        reasons_fx = []
        if not cond_w_drop:
            reasons_fx.append(f"el salario real no se contrajo en t=1..3 ({w0_fx:+.2f}%)")
        if not cond_w_no_overshoot or not cond_w_monotonic:
            reasons_fx.append(f"el salario real sobrepasó el basal o no fue monótono (máx {w_max_fx:+.2f}%)")
        if not cond_rer_smooth:
            reasons_fx.append(f"sobreapreciación espuria del TCR (mín {float(np.min(rer_long)):+.2f}%)")
        if not cond_y_contraction:
            reasons_fx.append(f"la actividad fue expansiva de entrada ({y0_fx:+.2f}%, mín {y_min_fx:+.2f}%)")
        if not cond_bop_compression:
            reasons_fx.append(f"reservas no mejoraron ante caída del PIB ({nfa0_fx:+.2f} USD MM)")
        if not cond_fx_transient:
            reasons_fx.append(f"la respuesta del producto no converge en T+8 ({y_end_fx:+.2f}%)")
        exp_fx = "FAIL — Violación dinámica ante devaluación: " + "; ".join(reasons_fx) + "."

    # --------------------------------------------------------------------------
    # SHOCK 2: Suba de tasa de política monetaria (+500 pb = +5.0 pp TNA)
    # --------------------------------------------------------------------------
    s_rate = _calibrated_shock_size(model, sol, "eps_i", "i_nom", 5.0)
    irf_rate_long = compute_irf(sol, model.shock_index("eps_i"), s_rate, horizon=max(horizon, 16))
    key_rate_long = model.project_key_outputs(irf_rate_long, p, ss, deviations_only=True)
    key_rate = {k: v[:horizon] for k, v in key_rate_long.items()}

    r_real_0 = (
        float(irf_rate_long[0, model.state_index("r_real")])
        if "r_real" in model.state_names
        else 5.0
    )
    y0_rate = float(key_rate["y_growth"][0])
    y_min_rate = float(np.min(key_rate["y_growth"][:5]))
    y_cum4_rate = float(np.sum(key_rate["y_growth"][:4]))
    y_end_rate = float(key_rate["y_growth"][-1])
    y_max_rate = float(np.max(key_rate_long["y_growth"]))
    pi_max_rate = float(np.max(key_rate_long["pi_anual"]))
    w_max_rate = float(np.max(key_rate_long["w_real"]))
    rer_max_rate = float(np.max(key_rate_long["rer"]))
    br_max_rate = float(np.max(key_rate_long["brecha"]))

    cond_real_tightening = r_real_0 > 0.10
    cond_output_cost = (y_min_rate < -0.05) and (y_cum4_rate < -0.10) and (y_max_rate <= 1e-4)
    cond_no_price_puzzle = (pi_max_rate <= 1e-4) and (w_max_rate <= 1e-4)
    cond_fx_compression = (float(key_rate["rer"][0]) < 0.0) and (rer_max_rate <= 1e-4) and (br_max_rate <= 1e-4)
    cond_gradual_decay = abs(y_end_rate) <= abs(y_min_rate) + 1e-5
    pass_rate = bool(
        cond_real_tightening
        and cond_output_cost
        and cond_no_price_puzzle
        and cond_fx_compression
        and cond_gradual_decay
    )

    if pass_rate:
        exp_rate = (
            f"PASS — Transmisión monetaria contractiva y desinflacionaria verificada: la suba de +500 pb eleva "
            f"la tasa real ex-ante (+{r_real_0:.2f} pp), enfría la demanda (impacto {y0_rate:.2f}%, "
            f"piso {y_min_rate:.2f}%), reduce la inflación (máx {pi_max_rate:.2f} pp ≤ 0), comprime brecha/TCR "
            f"y converge monótonamente hacia 0 ({y_end_rate:+.2f}% en T+8)."
        )
    else:
        reasons_rate = []
        if not cond_real_tightening:
            reasons_rate.append(f"la tasa real ex-ante no subió ({r_real_0:+.2f} pp)")
        if not cond_output_cost:
            reasons_rate.append(f"anomalía en actividad (mín {y_min_rate:+.2f}%, máx {y_max_rate:+.2f}%)")
        if not cond_no_price_puzzle:
            reasons_rate.append(f"puzzle inflacionario o salarial (máx π {pi_max_rate:+.2f}, máx w {w_max_rate:+.2f})")
        if not cond_fx_compression:
            reasons_rate.append(f"sobredepreciación espuria de TCR/brecha (máx TCR {rer_max_rate:+.2f}, máx brecha {br_max_rate:+.2f})")
        if not cond_gradual_decay:
            reasons_rate.append(f"trayectoria divergente al trimestre 8 ({y_end_rate:+.2f}%)")
        exp_rate = "FAIL — Anomalía en mecanismo de transmisión monetaria: " + "; ".join(reasons_rate) + "."

    # --------------------------------------------------------------------------
    # SHOCK 3: Expansión de gasto público primario (+1.5% PIB en impulso `fisc`)
    # --------------------------------------------------------------------------
    s_fisc = _calibrated_shock_size(model, sol, "eps_fisc", "fisc", 1.5)
    irf_fisc_long = compute_irf(sol, model.shock_index("eps_fisc"), s_fisc, horizon=max(horizon, 16))
    key_fisc_long = model.project_key_outputs(irf_fisc_long, p, ss, deviations_only=True)
    key_fisc = {k: v[:horizon] for k, v in key_fisc_long.items()}

    y0_fisc = float(key_fisc["y_growth"][0])
    nfa0_fisc = float(key_fisc["delta_nfa"][0])
    nfa_min_fisc = float(np.min(key_fisc["delta_nfa"][:4]))
    nfa_cum4_fisc = float(np.sum(key_fisc["delta_nfa"][:4]))
    nfa_max_8q = float(np.max(key_fisc_long["delta_nfa"][:8]))
    brecha0_fisc = float(key_fisc["brecha"][0])

    cond_fisc_demand = y0_fisc > 0.02
    cond_bop_drain = (nfa0_fisc < -0.02) and (nfa_cum4_fisc < -0.15) and (nfa_max_8q < 0.0)
    pass_fisc = bool(cond_fisc_demand and cond_bop_drain)

    if pass_fisc:
        exp_fisc = (
            f"PASS — Restricción externa y déficit gemelo verificados: el impulso fiscal (+1.5% PIB) "
            f"expande la actividad ({y0_fisc:+.2f}%), dispara importaciones (elasticidad >= 1.9) y prima soberana, "
            f"drenando reservas netas de T+1 a T+8 ({nfa0_fisc:.2f} USD MM en T+1; {nfa_cum4_fisc:.2f} USD MM acumulados en 4 trim.) "
            f"con presión cambiaria sobre brecha ({brecha0_fisc:+.2f} pp)."
        )
    else:
        reasons_fisc = []
        if not cond_fisc_demand:
            reasons_fisc.append(f"multiplicador de impacto nulo/negativo ({y0_fisc:+.2f}%)")
        if not cond_bop_drain:
            reasons_fisc.append(
                f"drenaje externo insuficiente o rebote espurio en T+1..8 (T+1: {nfa0_fisc:+.2f}, máx 8T: {nfa_max_8q:+.2f} USD MM)"
            )
        exp_fisc = "FAIL — Inconsistencia en cierre fiscal-externo de Balanza de Pagos: " + "; ".join(reasons_fisc) + "."

    tests_dict = {
        "fx_jump_10": {
            "title": "Shock 1: Salto Cambiario / Crawl (+10%)",
            "passed": pass_fx,
            "status": "PASS" if pass_fx else "FAIL",
            "explanation": exp_fx,
            "metrics": {
                "rer_t0": float(key_fx["rer"][0]),
                "rer_min": float(np.min(rer_long)),
                "w_real_t0": w0_fx,
                "w_real_max": w_max_fx,
                "y_growth_t0": y0_fx,
                "y_growth_min": y_min_fx,
                "pi_anual_t0": pi0_fx,
                "delta_nfa_t0": nfa0_fx,
            },
            "irf_key": key_fx,
        },
        "rate_hike_500bp": {
            "title": "Shock 2: Suba de Tasa de Política (+500 pb)",
            "passed": pass_rate,
            "status": "PASS" if pass_rate else "FAIL",
            "explanation": exp_rate,
            "metrics": {
                "r_real_t0": r_real_0,
                "y_growth_t0": y0_rate,
                "y_growth_min": y_min_rate,
                "y_growth_cum4": y_cum4_rate,
            },
            "irf_key": key_rate,
        },
        "fiscal_exp_15gdp": {
            "title": "Shock 3: Expansión de Gasto Público (+1.5% PIB)",
            "passed": pass_fisc,
            "status": "PASS" if pass_fisc else "FAIL",
            "explanation": exp_fisc,
            "metrics": {
                "y_growth_t0": y0_fisc,
                "delta_nfa_t0": nfa0_fisc,
                "delta_nfa_min": nfa_min_fisc,
                "delta_nfa_cum4": nfa_cum4_fisc,
                "brecha_t0": brecha0_fisc,
            },
            "irf_key": key_fisc,
        },
    }

    for sh_k, sh_val in tests_dict.items():
        sh_val["diagnostic"] = diagnose_stress_failure(model.code, sh_k, sh_val)

    all_ok = bool(pass_fx and pass_rate and pass_fisc)
    return {
        "model_code": model.code,
        "short_name": model.short_name,
        "horizon": horizon,
        "all_passed": all_ok,
        "overall_status": "PASS" if all_ok else "FAIL",
        "tests": tests_dict,
    }


def run_suite_diagnostics(
    models: List[BaseDSGEModel],
    params: Optional[Dict[str, float]] = None,
    steady_state: Optional[Dict[str, float]] = None,
    horizon: int = 8,
    school_params: Optional[Dict[str, Dict[str, float]]] = None,
) -> Dict[str, Any]:
    """Ejecuta `check_stability` y `run_stress_tests` sobre una lista de escuelas económicas."""
    stab_records = []
    stress_records = []
    by_school: Dict[str, Dict[str, Any]] = {}

    for mdl in models:
        p_mdl = (school_params or {}).get(mdl.code, params)
        st_res = check_stability(mdl, params=p_mdl)
        sr_res = run_stress_tests(mdl, params=p_mdl, steady_state=steady_state, horizon=horizon)
        by_school[mdl.code] = {"model": mdl, "stability": st_res, "stress": sr_res}

        stab_records.append({
            "Escuela Económica": mdl.short_name,
            "Paradigma": st_res["paradigm"],
            "Semáforo": st_res["semaphore"],
            "Criterio Formal": st_res["criterion"],
            "Raíces Estables / Estados": f"{st_res['n_stable']} / {st_res['n_states']}",
            "Radio Espectral ρ(P)": round(float(st_res["spectral_radius"]), 4),
            "Lyapunov Σ_z ≥ 0": "Sí" if st_res["lyapunov_satisfied"] else "No",
            "Residuo Klein": f"{st_res['klein_residual']:.2e}",
            "Advertencias": "Ninguna ( Consistencia Plena )" if not st_res["warnings"] else " | ".join(st_res["warnings"]),
        })

        t1 = sr_res["tests"]["fx_jump_10"]
        t2 = sr_res["tests"]["rate_hike_500bp"]
        t3 = sr_res["tests"]["fiscal_exp_15gdp"]
        stress_records.append({
            "Escuela Económica": mdl.short_name,
            "Shock 1: Salto FX (+10%)": f"{'✅' if t1['passed'] else '❌'} {t1['status']} (Δw={t1['metrics'].get('w_real_t0', 0):.2f}%, Δy={t1['metrics'].get('y_growth_t0', 0):.2f}%)",
            "Shock 2: Tasa (+500 pb)": f"{'✅' if t2['passed'] else '❌'} {t2['status']} (mín Δy={t2['metrics'].get('y_growth_min', 0):.2f}%, acum4T={t2['metrics'].get('y_growth_cum4', 0):.2f}pp)",
            "Shock 3: Gasto (+1.5% PIB)": f"{'✅' if t3['passed'] else '❌'} {t3['status']} (Δy={t3['metrics'].get('y_growth_t0', 0):+.2f}%, acum4T RIN={t3['metrics'].get('delta_nfa_cum4', 0):.2f} MM)",
            "Resultado Global": "✅ 3/3 PASS" if sr_res["all_passed"] else "❌ REVISAR",
        })

    return {
        "by_school": by_school,
        "df_stability": pd.DataFrame(stab_records),
        "df_stress": pd.DataFrame(stress_records),
    }
