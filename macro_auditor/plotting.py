"""
Generación de gráficos en alta resolución (PNG) para diagnóstico econométrico:
  1) Panel apilado: serie original, transformada/diferenciada (con quiebre ZA) y brecha HP vs. Hamilton
  2) Correlogramas ACF y PACF (serie limpia o residuos del modelo)
  3) Histograma de residuos vs. curva Normal + Q-Q Plot
  4) Residuos al cuadrado y/o volatilidad condicional estimada GARCH / asimétrico
  5) Diagnóstico visual de cointegración (OLS en niveles + residuos en el tiempo)
"""
from __future__ import annotations

import io
from typing import Dict, Optional

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.tsa.stattools import acf, pacf

from .block2_cointegration import CointegrationPairResult
from .block3_residuals import ResidualAuditResult
from .block4_garch import GarchFitResult
from .config import FREQ_PARAMS
from .preprocessing import PreparedSeries


THEMES: Dict[str, Dict[str, str]] = {
    "dark": {
        "bg": "#0f172a",
        "panel": "#111c33",
        "fg": "#e2e8f0",
        "muted": "#94a3b8",
        "grid": "#24324d",
        "c1": "#38bdf8",
        "c2": "#f59e0b",
        "c3": "#f43f5e",
        "c4": "#10b981",
        "c5": "#a78bfa",
    },
    "light": {
        "bg": "#ffffff",
        "panel": "#f8fafc",
        "fg": "#0f172a",
        "muted": "#475569",
        "grid": "#e2e8f0",
        "c1": "#0284c7",
        "c2": "#d97706",
        "c3": "#e11d48",
        "c4": "#059669",
        "c5": "#7c3aed",
    },
}


def _style_ax(ax, th: Dict[str, str]) -> None:
    ax.set_facecolor(th["panel"])
    ax.tick_params(colors=th["muted"], labelsize=8.5)
    ax.xaxis.label.set_color(th["muted"])
    ax.yaxis.label.set_color(th["muted"])
    ax.title.set_color(th["fg"])
    ax.grid(True, color=th["grid"], linestyle="--", linewidth=0.6, alpha=0.85)
    for spine in ax.spines.values():
        spine.set_color(th["grid"])


def _fig_to_png_bytes(fig: plt.Figure, bg: str, dpi: int = 180) -> bytes:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=dpi, facecolor=bg, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return buf.getvalue()


def plot_stacked_series_and_gaps(
    prep: PreparedSeries,
    za_break_date: Optional[str] = None,
    theme: str = "dark",
) -> bytes:
    """
    Gráfico 1 (Obligatorio): Panel apilado de 3 subgráficos:
      (a) Serie original
      (b) Serie transformada y diferenciada (doble eje o superpuesta limpia) + fecha quiebre ZA
      (c) Comparación brecha cíclica Filtro HP vs. Filtro de Hamilton
    """
    th = THEMES.get(theme, THEMES["dark"])
    fig, axes = plt.subplots(3, 1, figsize=(10.5, 8.6), sharex=False, facecolor=th["bg"])
    fig.subplots_adjust(hspace=0.42)

    # Panel 1: Serie original
    ax0 = axes[0]
    _style_ax(ax0, th)
    ax0.plot(prep.raw.index, prep.raw.values, color=th["c1"], linewidth=1.8, label=f"Original ({prep.name})")
    if za_break_date and za_break_date not in ("N/A", "Muestra < 12"):
        try:
            bdt = pd.to_datetime(za_break_date)
            ax0.axvline(bdt, color=th["c3"], linestyle="--", linewidth=1.3, label=f"Quiebre ZA ({za_break_date})")
        except Exception:
            pass
    ax0.set_title(f"1. Serie Original — {prep.name} (Frecuencia: {FREQ_PARAMS[prep.freq]['label']})", fontsize=10.5, fontweight="bold", loc="left")
    ax0.legend(loc="upper left", frameon=False, fontsize=8.5, labelcolor=th["fg"])

    # Panel 2: Transformada (izq) y Diferenciada (der)
    ax1 = axes[1]
    _style_ax(ax1, th)
    l1 = ax1.plot(prep.transformed.index, prep.transformed.values, color=th["c4"], linewidth=1.7, label=f"Transformada: {prep.transform_label}")
    ax1.set_ylabel(prep.transform_label, color=th["c4"], fontsize=8.5)
    lines = list(l1)
    if prep.diff_order > 0 and len(prep.differenced) > 0:
        ax1b = ax1.twinx()
        ax1b.tick_params(colors=th["c2"], labelsize=8.5)
        for sp in ax1b.spines.values():
            sp.set_color(th["grid"])
        diff_lbl = f"Δ^{prep.diff_order}" if prep.diff_order > 1 else "Δ"
        l2 = ax1b.plot(prep.differenced.index, prep.differenced.values, color=th["c2"], linewidth=1.1, alpha=0.85, label=f"Diferenciada ({diff_lbl})")
        ax1b.axhline(0.0, color=th["muted"], linestyle=":", linewidth=0.8, alpha=0.7)
        ax1b.set_ylabel(f"{diff_lbl} {prep.transform_label}", color=th["c2"], fontsize=8.5)
        lines += list(l2)
    labels = [ln.get_label() for ln in lines]
    ax1.legend(lines, labels, loc="upper left", frameon=False, fontsize=8.5, labelcolor=th["fg"])
    ax1.set_title("2. Serie Transformada vs. Diferenciada", fontsize=10.5, fontweight="bold", loc="left")

    # Panel 3: Brecha HP vs Hamilton
    ax2 = axes[2]
    _style_ax(ax2, th)
    has_gap = False
    if prep.hp_cycle is not None and len(prep.hp_cycle) > 0:
        lam = int(FREQ_PARAMS[prep.freq]["hp_lambda"])
        ax2.plot(prep.hp_cycle.index, prep.hp_cycle.values, color=th["c1"], linewidth=1.7, label=f"Brecha HP (λ={lam})")
        has_gap = True
    if prep.hamilton_cycle is not None and len(prep.hamilton_cycle) > 0:
        hh = int(FREQ_PARAMS[prep.freq]["hamilton_h"])
        hp = int(FREQ_PARAMS[prep.freq]["hamilton_p"])
        ax2.plot(prep.hamilton_cycle.index, prep.hamilton_cycle.values, color=th["c3"], linewidth=1.6, linestyle="--", label=f"Brecha Hamilton (h={hh}, p={hp})")
        has_gap = True
    ax2.axhline(0.0, color=th["muted"], linestyle=":", linewidth=1.0)
    if has_gap:
        ax2.legend(loc="upper left", frameon=False, fontsize=8.5, labelcolor=th["fg"])
    else:
        ax2.text(0.5, 0.5, "Muestra insuficiente para extraer brechas HP / Hamilton", ha="center", va="center", color=th["muted"], transform=ax2.transAxes)
    ax2.set_title("3. Comparación de Brecha Cíclica: Filtro HP vs. Filtro de Hamilton", fontsize=10.5, fontweight="bold", loc="left")

    return _fig_to_png_bytes(fig, th["bg"])


def plot_acf_pacf(
    series: pd.Series,
    title: str,
    freq: str = "M",
    nlags: Optional[int] = None,
    theme: str = "dark",
) -> bytes:
    """
    Gráfico 2 (Obligatorio): Correlogramas ACF y PACF lado a lado con bandas de confianza al 95%.
    """
    th = THEMES.get(theme, THEMES["dark"])
    s = series.dropna().astype(float)
    n = len(s)
    max_lags = int(nlags) if nlags is not None else int(FREQ_PARAMS.get(freq, FREQ_PARAMS["M"])["acf_lags"])
    max_lags = max(2, min(max_lags, max(2, n // 2 - 2)))

    acf_vals = acf(s, nlags=max_lags, fft=True)
    try:
        pacf_vals = pacf(s, nlags=max_lags, method="ywm")
    except Exception:
        pacf_vals = np.zeros(max_lags + 1)

    lags = np.arange(1, max_lags + 1)
    ci = 1.96 / np.sqrt(max(n, 1))

    fig, axes = plt.subplots(1, 2, figsize=(10.5, 3.8), facecolor=th["bg"])
    fig.subplots_adjust(wspace=0.25)

    for ax, vals, sub_t, col in [
        (axes[0], acf_vals[1:], "Función de Autocorrelación (ACF)", th["c1"]),
        (axes[1], pacf_vals[1:], "Autocorrelación Parcial (PACF)", th["c5"]),
    ]:
        _style_ax(ax, th)
        ax.bar(lags, vals, width=0.55, color=col, alpha=0.88)
        ax.axhline(0.0, color=th["fg"], linewidth=0.8)
        ax.axhline(ci, color=th["c3"], linestyle="--", linewidth=1.0, label="IC 95%")
        ax.axhline(-ci, color=th["c3"], linestyle="--", linewidth=1.0)
        ax.fill_between([0.5, max_lags + 0.5], -ci, ci, color=th["c3"], alpha=0.10)
        ax.set_xlim(0.4, max_lags + 0.6)
        ax.set_ylim(-1.05, 1.05)
        ax.set_xlabel("Rezago", fontsize=8.5)
        ax.set_title(sub_t, fontsize=9.8, fontweight="bold", loc="left")
        ax.legend(loc="upper right", frameon=False, fontsize=8, labelcolor=th["fg"])

    fig.suptitle(title, fontsize=11, fontweight="bold", color=th["fg"], y=1.03)
    return _fig_to_png_bytes(fig, th["bg"])


def plot_residual_normality(
    audit: ResidualAuditResult,
    theme: str = "dark",
) -> bytes:
    """
    Gráfico 3 (Obligatorio): Histograma de residuos vs. curva Normal teórica + Q-Q Plot.
    """
    th = THEMES.get(theme, THEMES["dark"])
    r = audit.residuals.dropna().astype(float)

    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.0), facecolor=th["bg"])
    fig.subplots_adjust(wspace=0.28)

    # Izquierda: Histograma + Normal
    ax0 = axes[0]
    _style_ax(ax0, th)
    mu, sd = float(r.mean()), max(float(r.std()), 1e-9)
    ax0.hist(r.values, bins="auto", density=True, color=th["c1"], alpha=0.65, edgecolor=th["bg"], label="Residuos")
    xs = np.linspace(mu - 4 * sd, mu + 4 * sd, 250)
    ax0.plot(xs, stats.norm.pdf(xs, mu, sd), color=th["c2"], linewidth=2.0, label="Normal teórica")
    ax0.set_title(
        f"Histograma vs. Normal (JB p={audit.jb_pval} | Skew={audit.skewness} | Kurt={audit.kurtosis})",
        fontsize=9.2,
        fontweight="bold",
        loc="left",
    )
    ax0.legend(loc="upper right", frameon=False, fontsize=8, labelcolor=th["fg"])

    # Derecha: Q-Q Plot
    ax1 = axes[1]
    _style_ax(ax1, th)
    (osm, osr), (slope, intercept, _) = stats.probplot(r.values, dist="norm")
    ax1.scatter(osm, osr, s=22, color=th["c4"], alpha=0.82, label="Cuantiles observados")
    ax1.plot(osm, slope * osm + intercept, color=th["c3"], linewidth=1.8, linestyle="--", label="Línea Normal 45°")
    ax1.set_xlabel("Cuantiles teóricos Normal", fontsize=8.5)
    ax1.set_ylabel("Cuantiles muestrales residuos", fontsize=8.5)
    ax1.set_title("Q-Q Plot de Residuos", fontsize=9.5, fontweight="bold", loc="left")
    ax1.legend(loc="upper left", frameon=False, fontsize=8, labelcolor=th["fg"])

    fig.suptitle(f"Normalidad de Residuos — {audit.model_label}", fontsize=11, fontweight="bold", color=th["fg"], y=1.03)
    return _fig_to_png_bytes(fig, th["bg"])


def plot_volatility_and_garch(
    audit: ResidualAuditResult,
    garch: Optional[GarchFitResult] = None,
    theme: str = "dark",
) -> bytes:
    """
    Gráfico 4 (Obligatorio): Residuos al cuadrado en el tiempo y volatilidad condicional
    estimada por GARCH(1,1) y variante asimétrica (GJR-GARCH / EGARCH) si aplica.
    """
    th = THEMES.get(theme, THEMES["dark"])
    r = audit.residuals.dropna().astype(float)
    r_sq = r ** 2

    has_garch = garch is not None and garch.executed and garch.cond_vol_garch is not None
    n_rows = 2 if has_garch else 1
    fig, axes = plt.subplots(n_rows, 1, figsize=(10.5, 6.2 if has_garch else 3.6), facecolor=th["bg"])
    if n_rows == 1:
        axes = [axes]
    fig.subplots_adjust(hspace=0.38)

    # Panel 1: Residuos al cuadrado
    ax0 = axes[0]
    _style_ax(ax0, th)
    ax0.plot(r_sq.index, r_sq.values, color=th["c2"], linewidth=1.4, label="Residuos al cuadrado (e²)")
    ax0.fill_between(r_sq.index, 0, r_sq.values, color=th["c2"], alpha=0.18)
    ax0.set_title(
        f"Residuos² — {audit.model_label} (ARCH-LM p: lag1={audit.arch_lm_pval_1}, lag5={audit.arch_lm_pval_5}, lag10={audit.arch_lm_pval_10})",
        fontsize=9.3,
        fontweight="bold",
        loc="left",
    )
    ax0.legend(loc="upper left", frameon=False, fontsize=8.5, labelcolor=th["fg"])

    # Panel 2: Volatilidad condicional GARCH vs Asimétrico
    if has_garch:
        ax1 = axes[1]
        _style_ax(ax1, th)
        ax1.plot(
            garch.cond_vol_garch.index,
            garch.cond_vol_garch.values,
            color=th["c1"],
            linewidth=1.9,
            label=f"GARCH(1,1) (α={garch.garch_alpha}, β={garch.garch_beta}, α+β={garch.garch_sum})",
        )
        if garch.cond_vol_asym is not None:
            ax1.plot(
                garch.cond_vol_asym.index,
                garch.cond_vol_asym.values,
                color=th["c3"],
                linewidth=1.6,
                linestyle="--",
                label=f"{garch.asym_variant} (γ={garch.asym_param})",
            )
        ax1.set_title(
            f"Volatilidad Condicional Estimada (Post-GARCH LB p={garch.post_lb_pval} | ARCH p={garch.post_arch_pval})",
            fontsize=9.5,
            fontweight="bold",
            loc="left",
        )
        ax1.legend(loc="upper left", frameon=False, fontsize=8.5, labelcolor=th["fg"])

    return _fig_to_png_bytes(fig, th["bg"])


def plot_cointegration_pair(
    res: CointegrationPairResult,
    theme: str = "dark",
) -> bytes:
    """
    Gráfico complementario para el Bloque 2: dispersión OLS en niveles + residuos de cointegración.
    """
    th = THEMES.get(theme, THEMES["dark"])
    dfp = res.aligned_df
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 3.8), facecolor=th["bg"])
    fig.subplots_adjust(wspace=0.28)

    ax0 = axes[0]
    _style_ax(ax0, th)
    ax0.scatter(dfp["x"], dfp["y"], s=24, color=th["c1"], alpha=0.8)
    order = np.argsort(dfp["x"].values)
    ax0.plot(dfp["x"].values[order], dfp["fitted"].values[order], color=th["c3"], linewidth=1.8, label=f"OLS (R²={res.r2}, DW={res.dw})")
    ax0.set_xlabel(res.x_name, fontsize=8.5)
    ax0.set_ylabel(res.y_name, fontsize=8.5)
    ax0.set_title("Regresión OLS en Niveles", fontsize=9.5, fontweight="bold", loc="left")
    ax0.legend(loc="upper left", frameon=False, fontsize=8, labelcolor=th["fg"])

    ax1 = axes[1]
    _style_ax(ax1, th)
    ax1.plot(dfp.index, dfp["resid"], color=th["c4"], linewidth=1.5, label=f"Residuos (EG p={res.eg_pval})")
    ax1.axhline(0.0, color=th["muted"], linestyle=":", linewidth=0.9)
    sd = float(dfp["resid"].std()) if len(dfp) > 2 else 0.0
    if sd > 0:
        ax1.axhline(2 * sd, color=th["c2"], linestyle="--", linewidth=0.9, alpha=0.7)
        ax1.axhline(-2 * sd, color=th["c2"], linestyle="--", linewidth=0.9, alpha=0.7)
    ax1.set_title("Residuos de Largo Plazo (Engle-Granger)", fontsize=9.5, fontweight="bold", loc="left")
    ax1.legend(loc="upper left", frameon=False, fontsize=8, labelcolor=th["fg"])

    alerta_txt = " ⚠️ ALERTA R² > DW" if res.alert_r2_gt_dw else ""
    fig.suptitle(f"Cointegración: {res.pair_label}{alerta_txt}", fontsize=11, fontweight="bold", color=th["fg"], y=1.03)
    return _fig_to_png_bytes(fig, th["bg"])
