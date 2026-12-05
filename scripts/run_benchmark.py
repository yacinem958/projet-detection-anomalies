"""
Benchmark complet : toutes les méthodes sur les 17 séries AWS CloudWatch.

Produit dans results/ :
    benchmark_defaults.csv     résultats aux seuils par défaut
    benchmark_budget.csv       résultats à budget d'alarmes égal (comparaison principale)
    per_series_budget.csv      détail par série
    budget_sweep.csv           précision/rappel pour différents budgets
    false_positives.csv        chaque fausse alarme + sa catégorie
    thresholds.json            seuils calibrés (réutilisés par l'app Streamlit)
    scores.npz                 scores bruts de chaque méthode (pour les notebooks)
    figures/*.png

Usage :
    python scripts/run_benchmark.py            (≈ 1 à 2 min)
"""

from __future__ import annotations

import json
import sys
import textwrap
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from anomaly.calibration import calibrate_threshold, eval_days  # noqa: E402
from anomaly.data import load_all  # noqa: E402
from anomaly.detectors import MedianEnsemble, base_detectors  # noqa: E402
from anomaly.evaluation import aggregate, classify_false_positives, evaluate  # noqa: E402
from anomaly.plots import (  # noqa: E402
    METHOD_COLORS,
    plot_overview,
    plot_series,
    plot_tradeoff,
    setup_style,
)

RESULTS = ROOT / "results"
FIG = RESULTS / "figures"
BUDGET = 1.0                                     # alarmes / jour / série
BUDGETS = [0.1, 0.2, 0.3, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 5.0]
EXAMPLE = "rds_cpu_utilization_e47b3b"           # série utilisée pour la figure d'exemple


def evaluate_all(series, scores, threshold):
    return [evaluate(s, scores[n] > threshold) for n, s in series.items()]


def random_baseline(series, alarms_per_day, n_runs=50, seed=0):
    """Alarmes ponctuelles tirées au hasard, même budget que les méthodes.
    Sert de plancher : une méthode qui fait moins bien que ça ne sert à rien."""
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n_runs):
        res = []
        for s in series.values():
            n_eval = len(s.df) - s.probation_end
            k = max(1, int(round(alarms_per_day * n_eval * 5 / 1440)))
            flags = np.zeros(len(s.df), dtype=bool)
            flags[rng.choice(np.arange(s.probation_end, len(s.df)), k, replace=False)] = True
            res.append(evaluate(s, flags))
        out.append(aggregate(res))
    df = pd.DataFrame(out)
    return {"precision_ev": df.precision_ev.mean(), "recall_ev": df.recall_ev.mean(),
            "f1_ev": df.f1_ev.mean()}


def fmt(agg: dict, method: str, extra: dict | None = None) -> dict:
    row = {"method": method, **agg}
    if extra:
        row.update(extra)
    return row


def main():
    setup_style()
    FIG.mkdir(parents=True, exist_ok=True)
    series = load_all()
    print(f"{len(series)} séries, {eval_days(series):.0f} jours évalués au total")

    # ------------------------------------------------------------------ scores
    detectors = base_detectors()
    scores, timings = {}, {}
    for d in detectors:
        t0 = time.perf_counter()
        scores[d.name] = {n: d.score(s.values, s.probation_end) for n, s in series.items()}
        timings[d.name] = time.perf_counter() - t0
        print(f"  {d.name:20s} {timings[d.name]:5.1f} s")

    # ------------------------------------------------- 1) seuils par défaut
    rows = []
    for d in detectors:
        agg = aggregate(evaluate_all(series, scores[d.name], d.threshold))
        rows.append(fmt(agg, d.name, {"threshold": d.threshold, "time_s": timings[d.name]}))

    # --------------------------------- 2) calibration au même budget d'alarmes
    thresholds = {}
    for d in detectors:
        thresholds[d.name] = calibrate_threshold(series, scores[d.name], BUDGET)
        d.threshold = thresholds[d.name]

    ens = MedianEnsemble()
    by_name = {d.name: d for d in detectors}
    ens.members = [by_name[m.name] for m in ens.members]    # membres calibrés
    t0 = time.perf_counter()
    scores[ens.name] = {
        n: ens.score(s.values, s.probation_end, cache={m.name: scores[m.name][n] for m in ens.members})
        for n, s in series.items()
    }
    timings[ens.name] = sum(timings[m.name] for m in ens.members) + time.perf_counter() - t0
    agg = aggregate(evaluate_all(series, scores[ens.name], ens.threshold))
    rows.append(fmt(agg, ens.name, {"threshold": ens.threshold, "time_s": timings[ens.name]}))
    pd.DataFrame(rows).to_csv(RESULTS / "benchmark_defaults.csv", index=False)

    thresholds[ens.name] = calibrate_threshold(series, scores[ens.name], BUDGET)

    # scores bruts sauvegardés : les notebooks les relisent sans tout recalculer
    np.savez_compressed(RESULTS / "scores.npz", **{
        f"{m}|{n}": arr for m, per in scores.items() for n, arr in per.items()})
    all_methods = [d.name for d in detectors] + [ens.name]

    (RESULTS / "thresholds.json").write_text(json.dumps({
        "budget_alarms_per_day": BUDGET,
        "thresholds": thresholds,
        "ensemble_members": [m.name for m in ens.members],
    }, indent=2, ensure_ascii=False), encoding="utf-8")

    budget_rows, per_series, fps = [], [], []
    for m in all_methods:
        res = evaluate_all(series, scores[m], thresholds[m])
        budget_rows.append(fmt(aggregate(res), m, {"threshold": thresholds[m], "time_s": timings[m]}))
        for r, (n, s) in zip(res, series.items()):
            per_series.append({"method": m, **{k: v for k, v in r.items() if not k.startswith("_")}})
            fp = classify_false_positives(s, r)
            fp["method"] = m
            fps.append(fp)

    rnd = random_baseline(series, BUDGET)
    budget_rows.append({"method": "Hasard", **rnd})
    budget_df = pd.DataFrame(budget_rows)
    budget_df.to_csv(RESULTS / "benchmark_budget.csv", index=False)
    per_series_df = pd.DataFrame(per_series)
    per_series_df.to_csv(RESULTS / "per_series_budget.csv", index=False)
    fp_df = pd.concat(fps, ignore_index=True)
    fp_df.to_csv(RESULTS / "false_positives.csv", index=False)

    # -------------------------------------------- 3) balayage des budgets
    sweep = []
    for b in BUDGETS:
        for m in all_methods:
            th = calibrate_threshold(series, scores[m], b)
            agg = aggregate(evaluate_all(series, scores[m], th))
            sweep.append({"budget": b, "method": m, "threshold": th, **agg})
        sweep.append({"budget": b, "method": "Hasard", **random_baseline(series, b, n_runs=20)})
    sweep_df = pd.DataFrame(sweep)
    sweep_df.to_csv(RESULTS / "budget_sweep.csv", index=False)

    # ----------------------------------------------------------------- figures
    fig = plot_overview(series)
    fig.savefig(FIG / "01_apercu_series.png")
    plt.close(fig)

    meth = sweep_df[sweep_df.method != "Hasard"]
    fig = plot_tradeoff(meth, budget_df[budget_df.method != "Hasard"],
                        sweep_df[sweep_df.method == "Hasard"])
    fig.savefig(FIG / "02_precision_rappel.png")
    plt.close(fig)

    # F1 en fonction du budget
    fig, ax = plt.subplots(figsize=(7, 4))
    for m, g in sweep_df.groupby("method", sort=False):
        if m == "Hasard":
            ax.plot(g.budget, g.f1_ev, color="#9c9c9c", ls="--", lw=1.5, label=m)
        else:
            ax.plot(g.budget, g.f1_ev, color=METHOD_COLORS[m], lw=2, marker="o", ms=4, label=m)
    ax.set_xscale("log")
    ax.set_xticks(BUDGETS)
    ax.set_xticklabels([str(b) for b in BUDGETS])
    ax.axvline(BUDGET, color="#c2c2c2", lw=1)
    ax.set_xlabel("Budget d'alarmes (par jour et par série)")
    ax.set_ylabel("F1 par événement")
    ax.set_title("F1 selon le nombre d'alarmes autorisé", loc="left")
    ax.legend(fontsize=8, ncol=2)
    fig.savefig(FIG / "03_f1_selon_budget.png")
    plt.close(fig)

    # Barres précision / rappel / F1 au budget retenu
    b = budget_df.set_index("method").loc[all_methods + ["Hasard"]]
    fig, ax = plt.subplots(figsize=(9, 4))
    x = np.arange(len(b))
    w = 0.26
    for i, (col, lab, c) in enumerate([("precision_ev", "Précision", "#257de0"),
                                        ("recall_ev", "Rappel", "#f47230"),
                                        ("f1_ev", "F1", "#00b894")]):
        bars = ax.bar(x + (i - 1) * w, b[col], w - 0.02, color=c, label=lab)
        if col == "f1_ev":
            ax.bar_label(bars, fmt="%.2f", fontsize=7, padding=2, color="#191919")
    ax.set_xticks(x)
    ax.set_xticklabels([textwrap.fill(m, 14) for m in b.index], fontsize=8)
    ax.set_ylim(0, 1)
    ax.set_title(f"Comparaison à budget égal ({BUDGET:g} alarme / jour / série)", loc="left")
    ax.legend(fontsize=8, ncol=3, loc="upper left")
    fig.savefig(FIG / "04_comparaison_budget.png")
    plt.close(fig)

    # Catégories de faux positifs
    cats = ["à côté d'une anomalie", "pic isolé", "épisode long", "autre"]
    cat_colors = ["#257de0", "#f47230", "#00b894", "#9c9c9c"]
    ct = (fp_df.groupby(["method", "category"]).size().unstack(fill_value=0)
          .reindex(index=all_methods, columns=cats, fill_value=0))
    fig, ax = plt.subplots(figsize=(8, 4))
    left = np.zeros(len(ct))
    for c, col in zip(cats, cat_colors):
        ax.barh(ct.index, ct[c], left=left, color=col, label=c, edgecolor="white", linewidth=1)
        left += ct[c].to_numpy()
    ax.invert_yaxis()
    ax.set_xlabel("Nombre de fausses alarmes (17 séries)")
    ax.set_title("D'où viennent les fausses alarmes ?", loc="left")
    ax.legend(fontsize=8, ncol=4, loc="upper center", bbox_to_anchor=(0.4, -0.15))
    fig.savefig(FIG / "05_faux_positifs.png")
    plt.close(fig)

    # Heatmap F1 par série
    hm = per_series_df.pivot(index="series", columns="method", values="f1_ev")[all_methods]
    fig, ax = plt.subplots(figsize=(8, 7))
    im = ax.imshow(hm.to_numpy(dtype=float), cmap="Blues", vmin=0, vmax=1, aspect="auto")
    ax.set_xticks(range(len(all_methods)))
    ax.set_xticklabels(all_methods, rotation=30, ha="right", fontsize=8)
    ax.set_yticks(range(len(hm)))
    ax.set_yticklabels(hm.index, fontsize=7)
    ax.grid(False)
    for i in range(hm.shape[0]):
        for j in range(hm.shape[1]):
            v = hm.iat[i, j]
            ax.text(j, i, "—" if pd.isna(v) else f"{v:.2f}", ha="center", va="center",
                    fontsize=7, color="white" if (not pd.isna(v) and v > 0.6) else "#191919")
    fig.colorbar(im, ax=ax, shrink=0.6, label="F1 par événement")
    ax.set_title("F1 par série (— : série sans anomalie labellisée)", loc="left")
    fig.savefig(FIG / "06_f1_par_serie.png")
    plt.close(fig)

    # Exemple détaillé sur une série
    s = series[EXAMPLE]
    fig, axes = plt.subplots(len(all_methods), 1, figsize=(11, 1.9 * len(all_methods)), sharex=True)
    for ax, m in zip(axes, all_methods):
        flags = scores[m][EXAMPLE] > thresholds[m]
        flags[: s.probation_end] = False
        plot_series(s, ax=ax, flags=flags, title=m)
        ax.title.set_color(METHOD_COLORS[m])
    axes[0].legend(fontsize=7, loc="upper left", ncol=3)
    fig.suptitle(f"{EXAMPLE} : détections de chaque méthode (budget {BUDGET:g}/jour)",
                 x=0.01, ha="left", fontweight="bold")
    fig.tight_layout()
    fig.savefig(FIG / "07_exemple_rds_cpu.png")
    plt.close(fig)

    # ----------------------------------------------------------------- résumé
    pd.set_option("display.width", 200)
    cols = ["method", "precision_ev", "recall_ev", "f1_ev", "windows_detected",
            "n_alarms", "fp_per_day", "f1_pt_mean", "median_delay_min", "time_s"]
    print("\nSeuils par défaut :")
    print(pd.DataFrame(rows)[[c for c in cols if c in rows[0]]].round(3).to_string(index=False))
    print(f"\nBudget égal ({BUDGET:g} alarme/jour/série) :")
    print(budget_df.reindex(columns=cols).round(3).to_string(index=False))
    print("\nFaux positifs par catégorie :")
    print(ct.to_string())


if __name__ == "__main__":
    main()
