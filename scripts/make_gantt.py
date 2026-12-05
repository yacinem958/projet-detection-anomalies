"""Génère le diagramme de Gantt du projet (docs/gantt.png) à partir de docs/planning.csv."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TODAY = pd.Timestamp("2026-12-05")

PHASE_COLORS = {
    "Cadrage": "#257de0",
    "Étude": "#f47230",
    "Données": "#00b894",
    "Expérimentation": "#6a4ce2",
    "Prototype": "#ee7fac",
    "Rédaction": "#f2a600",
}


def main():
    df = pd.read_csv(ROOT / "docs" / "planning.csv", parse_dates=["debut", "fin"])
    df = df.iloc[::-1].reset_index(drop=True)          # première tâche en haut

    fig, ax = plt.subplots(figsize=(12, 0.38 * len(df) + 1.5))
    for i, r in df.iterrows():
        if r["type"] == "jalon":
            ax.scatter(r["debut"], i, marker="D", s=70, color="#dc3c3d", zorder=3)
            ax.text(r["debut"] + pd.Timedelta(days=3), i, r["debut"].strftime("%d/%m"),
                    va="center", fontsize=7, color="#dc3c3d")
        else:
            ax.barh(i, (r["fin"] - r["debut"]).days, left=r["debut"], height=0.6,
                    color=PHASE_COLORS.get(r["phase"], "#9c9c9c"),
                    alpha=1.0 if r["fin"] >= TODAY else 0.55)
    ax.set_yticks(range(len(df)))
    ax.set_yticklabels(df["tache"], fontsize=8)
    ax.axvline(TODAY, color="#191919", lw=1, ls="--")
    ax.text(TODAY, len(df) - 0.3, " aujourd'hui", fontsize=7)
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    mois = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]
    ax.xaxis.set_major_formatter(plt.FuncFormatter(
        lambda v, _: f"{mois[mdates.num2date(v).month - 1]} {mdates.num2date(v):%y}"))
    ax.grid(axis="x", color="#e7e7e7")
    ax.spines[["top", "right"]].set_visible(False)
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in PHASE_COLORS.values()]
    ax.legend(handles, PHASE_COLORS.keys(), ncol=6, fontsize=8, frameon=False,
              loc="upper center", bbox_to_anchor=(0.5, -0.06))
    ax.set_title("Planning du projet — Détection intelligente d'anomalies (2026-2027)",
                 loc="left", fontweight="bold")
    fig.tight_layout()
    fig.savefig(ROOT / "docs" / "gantt.png", dpi=150)
    print("docs/gantt.png écrit")


if __name__ == "__main__":
    main()
