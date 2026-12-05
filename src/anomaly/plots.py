"""Figures matplotlib utilisées dans les notebooks et le rapport."""

from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .data import Series

# Une couleur fixe par méthode (même couleur partout : figures, app, rapport)
METHOD_COLORS = {
    "Z-score glissant": "#257de0",
    "IQR glissant": "#f47230",
    "Isolation Forest": "#00b894",
    "LOF": "#f2a600",
    "Autoencodeur": "#ee7fac",
    "Isolation Forest réentraîné": "#6a4ce2",
    "Ensemble (médiane)": "#008a17",
}
WINDOW_COLOR = "#e7e7e7"
ANOMALY_COLOR = "#dc3c3d"
INK = "#191919"
INK_2 = "#666666"


def setup_style() -> None:
    plt.rcParams.update({
        "figure.dpi": 110,
        "savefig.dpi": 150,
        "savefig.bbox": "tight",
        "font.size": 10,
        "axes.edgecolor": "#c2c2c2",
        "axes.labelcolor": INK_2,
        "axes.titlesize": 11,
        "axes.titleweight": "bold",
        "axes.titlecolor": INK,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.color": "#e7e7e7",
        "grid.linewidth": 0.6,
        "xtick.color": INK_2,
        "ytick.color": INK_2,
        "legend.frameon": False,
        "lines.linewidth": 1.2,
    })


def shade_windows(ax, series: Series, label: bool = True) -> None:
    for i, (a, b) in enumerate(series.windows):
        ax.axvspan(a, b, color=WINDOW_COLOR, zorder=0,
                   label="Fenêtre d'anomalie (NAB)" if (label and i == 0) else None)
    for p in series.anomaly_points:
        ax.axvline(p, color=ANOMALY_COLOR, lw=0.8, ls=":", zorder=1)


def shade_probation(ax, series: Series) -> None:
    end = series.df.index[series.probation_end]
    ax.axvspan(series.df.index[0], end, facecolor="#f9f9f9", hatch="///",
               edgecolor="#e0e0e0", lw=0, zorder=0, label="Période probatoire")


def plot_series(series: Series, ax=None, flags: np.ndarray | None = None,
                color: str = INK, title: str | None = None):
    ax = ax or plt.subplots(figsize=(11, 3))[1]
    shade_probation(ax, series)
    shade_windows(ax, series)
    ax.plot(series.df.index, series.values, color=color, lw=0.8)
    if flags is not None:
        idx = np.flatnonzero(flags)
        ax.scatter(series.df.index[idx], series.values[idx], s=14,
                   color=ANOMALY_COLOR, zorder=3, label="Détection")
    ax.set_title(title or f"{series.name} — {series.description}", loc="left")
    return ax


def plot_overview(series: dict[str, Series], ncols: int = 3):
    n = len(series)
    nrows = int(np.ceil(n / ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=(5 * ncols, 1.9 * nrows))
    for ax, s in zip(axes.flat, series.values()):
        shade_windows(ax, s, label=False)
        ax.plot(s.df.index, s.values, color=INK, lw=0.5)
        ax.set_title(s.name, fontsize=8, loc="left")
        ax.tick_params(labelsize=6)
        ax.xaxis.set_major_locator(plt.MaxNLocator(3))
        ax.yaxis.set_major_locator(plt.MaxNLocator(3))
    for ax in list(axes.flat)[n:]:
        ax.axis("off")
    fig.suptitle("Les 17 séries AWS CloudWatch du NAB (gris = fenêtres d'anomalie labellisées)",
                 x=0.01, ha="left", fontsize=11, fontweight="bold")
    fig.tight_layout()
    return fig


def plot_tradeoff(sweeps: pd.DataFrame, budget_points: pd.DataFrame | None = None,
                  random_curve: pd.DataFrame | None = None):
    """Précision / rappel (par événement) quand on fait varier le seuil."""
    fig, ax = plt.subplots(figsize=(7, 5))
    for method, g in sweeps.groupby("method", sort=False):
        g = g.sort_values("budget")
        ax.plot(g["recall_ev"], g["precision_ev"], color=METHOD_COLORS.get(method),
                lw=1.8, marker="o", ms=3, label=method)
    if random_curve is not None:
        ax.plot(random_curve["recall_ev"], random_curve["precision_ev"], color="#9c9c9c",
                ls="--", lw=1.5, label="Hasard (même nb d'alarmes)")
    if budget_points is not None:
        for _, r in budget_points.iterrows():
            ax.scatter(r["recall_ev"], r["precision_ev"], s=60, zorder=4,
                       color=METHOD_COLORS.get(r["method"]), edgecolor="white", linewidth=2)
    ax.set_xlabel("Rappel (part des anomalies détectées)")
    ax.set_ylabel("Précision (part des alarmes justifiées)")
    ax.set_xlim(0, 1.02)
    ax.set_ylim(0, None)
    ax.set_title("Compromis précision / rappel quand on fait varier le budget d'alarmes\n"
                 "(de 0,1 à 5 alarmes/jour/série ; gros points = 1 alarme/jour)", loc="left")
    ax.legend(fontsize=8, loc="upper right")
    return fig
