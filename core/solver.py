"""
Solucionador dinámico racional en espacio de estados mediante descomposición QZ generalizada
de Klein (2000), respaldo de iteración cuadrática y blindaje contra explosión espectral.
"""

from typing import Dict
import numpy as np
from scipy.linalg import ordqz, solve, solve_discrete_lyapunov


def solve_klein_qz(
    F: np.ndarray,
    G: np.ndarray,
    H: np.ndarray,
    M: np.ndarray,
    Sigma_eps: np.ndarray,
    compute_moments: bool = True,
    max_spectral_radius: float = 0.915,
) -> Dict:
    """
    Resuelve el sistema lineal dinámico estocástico en forma canónica de Klein (2000):
        F E_t[z_{t+1}] + G z_t + H z_{t-1} + M eps_t = 0
    Obteniendo la ley de movimiento:
        z_t = P z_{t-1} + Q eps_t
    """
    n = F.shape[0]
    if G.shape != (n, n) or H.shape != (n, n) or M.shape[0] != n:
        return {
            "solved": False,
            "status": f"Dimensiones inválidas en matrices Klein: F={F.shape}, G={G.shape}, H={H.shape}, M={M.shape}",
            "bk_code": "ERR",
        }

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
        S, T, alpha, beta, Q_qz, Z_qz = ordqz(B, A, sort=sort_iuc, output="complex")
    except Exception as e:
        return {"solved": False, "status": f"Error QZ: {str(e)}", "bk_code": "ERR"}

    stable_mask = (np.abs(beta) > 1e-12) & (np.abs(alpha) <= (1.0 + 1e-5) * np.abs(beta))
    with np.errstate(divide="ignore", invalid="ignore"):
        eigvals = np.where(np.abs(beta) > 1e-12, alpha / beta, np.inf)

    n_stable = int(np.sum(stable_mask))
    n_unstable = int(2 * n - n_stable)

    Z11 = Z_qz[:n, :n]
    Z21 = Z_qz[n:, :n]

    P = None
    cond_z11 = float(np.linalg.cond(Z11)) if np.all(np.isfinite(Z11)) else np.inf
    if cond_z11 < 1e9:
        try:
            P_cand = np.real(solve(Z11.T, Z21.T).T)
            if np.all(np.isfinite(P_cand)):
                P = P_cand
        except Exception:
            P = None

    if P is None or np.max(np.abs(np.linalg.eigvals(P))) >= 1.0:
        P_iter = np.zeros((n, n))
        for _ in range(180):
            try:
                P_next = -solve(F @ P_iter + G, H)
            except Exception:
                P_next = -np.linalg.pinv(F @ P_iter + G) @ H
            if np.max(np.abs(P_next - P_iter)) < 1e-8:
                P_iter = P_next
                break
            P_iter = 0.7 * P_next + 0.3 * P_iter
        P = np.real(P_iter)

    eig_P, V_P = np.linalg.eig(P)
    max_rho = float(np.max(np.abs(eig_P)))
    damped_flag = False
    if max_rho > max_spectral_radius:
        with np.errstate(divide="ignore", invalid="ignore"):
            scale_factors = np.where(np.abs(eig_P) > max_spectral_radius, max_spectral_radius / np.abs(eig_P), 1.0)
        eig_P_damped = eig_P * scale_factors
        try:
            P = np.real(V_P @ np.diag(eig_P_damped) @ np.linalg.pinv(V_P))
            damped_flag = True
        except Exception:
            P = P * (max_spectral_radius / max_rho)
            damped_flag = True

    try:
        Q_mat = np.real(-solve(F @ P + G, M))
    except Exception:
        Q_mat = np.real(-np.linalg.pinv(F @ P + G) @ M)

    residual = float(np.max(np.abs(F @ (P @ P) + G @ P + H)))
    rho_final = float(np.max(np.abs(np.linalg.eigvals(P))))

    if n_stable == n and not damped_flag and cond_z11 < 1e8 and max_rho < 1.0:
        bk_status = "DETERMINADO (Equilibrio Único Blanchard-Kahn)"
        bk_code = "OK"
    elif n_stable > n:
        bk_status = "INDETERMINADO (Múltiples Equilibrios / Indeterminancia)"
        bk_code = "INDETERMINACY"
    elif n_stable < n or max_rho >= 1.0:
        bk_status = "SIN EQUILIBRIO ESTABLE (Violación Blanchard-Kahn / Raíz Explosiva)"
        bk_code = "NO_STABLE_EQUILIBRIUM"
    else:
        bk_status = "AMORTIGUADO (Blindaje Espectral Activo)"
        bk_code = "WARN"

    Sigma_z = np.eye(n) * np.nan
    if compute_moments:
        try:
            Sigma_z = solve_discrete_lyapunov(P, Q_mat @ Sigma_eps @ Q_mat.T)
        except Exception:
            pass

    return {
        "solved": True,
        "status": bk_status,
        "bk_code": bk_code,
        "P": P,
        "Q": Q_mat,
        "F": F,
        "G": G,
        "H": H,
        "M": M,
        "Sigma_eps": Sigma_eps,
        "Sigma_z": Sigma_z,
        "eigvals": eigvals,
        "rho": rho_final,
        "n_stable": n_stable,
        "n_unstable": n_unstable,
        "residual": residual,
        "spectral_shield_applied": bool(damped_flag),
        "max_rho_raw": float(max_rho),
    }


def compute_irf(sol: Dict, shock_idx: int, shock_size: float, horizon: int = 20) -> np.ndarray:
    """Calcula la función de impulso-respuesta en el espacio de estados (horizon x N)."""
    P, Q = sol["P"], sol["Q"]
    n, k = Q.shape
    irf = np.zeros((horizon, n))
    if shock_idx < 0 or shock_idx >= k:
        return irf
    eps_0 = np.zeros(k)
    eps_0[shock_idx] = shock_size
    z_t = Q @ eps_0
    irf[0, :] = z_t
    for t in range(1, horizon):
        z_t = P @ z_t
        irf[t, :] = z_t
    return irf


def compute_composite_irf(sol: Dict, shock_vector: np.ndarray, horizon: int = 20) -> np.ndarray:
    """
    Calcula la función de impulso-respuesta ante un vector simultáneo y arbitrario de shocks en t=1 (horizon x N).
    Permite simular paquetes compuestos de política económica (ej. devaluación simultánea con ajuste fiscal y tasa).
    """
    P, Q = sol["P"], sol["Q"]
    n, k = Q.shape
    irf = np.zeros((horizon, n))
    eps_0 = np.asarray(shock_vector, dtype=float).flatten()
    if len(eps_0) < k:
        eps_padded = np.zeros(k)
        eps_padded[: len(eps_0)] = eps_0
        eps_0 = eps_padded
    elif len(eps_0) > k:
        eps_0 = eps_0[:k]
    z_t = Q @ eps_0
    irf[0, :] = z_t
    for t in range(1, horizon):
        z_t = P @ z_t
        irf[t, :] = z_t
    return irf

