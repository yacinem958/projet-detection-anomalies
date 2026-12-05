"""
Calibration des seuils par "budget d'alarmes".

Problème : comparer des méthodes à leurs seuils par défaut n'est pas très
juste. Une méthode réglée large aura un bon rappel et une mauvaise
précision, et inversement. Et choisir le seuil qui maximise le F1 sur les
labels, c'est tricher (on optimise sur le jeu de test).

Solution retenue : fixer le même budget d'alarmes pour tout le monde, par
exemple 1 alarme par jour et par série en moyenne. C'est un critère
réaliste (une équipe d'astreinte sait combien d'alertes elle peut traiter)
et il ne dépend PAS des labels : on compte juste les alarmes produites.
À budget égal, la meilleure méthode est celle dont les alarmes tombent le
plus souvent sur de vraies anomalies.
"""

from __future__ import annotations

import numpy as np

from .data import Series
from .features import STEPS_PER_HOUR

MERGE_GAP = STEPS_PER_HOUR // 2     # même regroupement que evaluation.to_alarms


def count_alarms(series: dict[str, Series], scores: dict[str, np.ndarray], threshold: float) -> int:
    """Nombre total d'alarmes. Version vectorisée de len(to_alarms(...)) :
    une nouvelle alarme commence à chaque détection éloignée de plus de
    MERGE_GAP points de la précédente (beaucoup plus rapide qu'une boucle,
    ce qui compte car on l'appelle des centaines de fois)."""
    total = 0
    for name, s in series.items():
        idx = np.flatnonzero(scores[name][s.probation_end:] > threshold)
        if len(idx):
            total += 1 + int((np.diff(idx) > MERGE_GAP).sum())
    return total


def eval_days(series: dict[str, Series]) -> float:
    return sum((len(s.df) - s.probation_end) * 5 / 1440 for s in series.values())


def calibrate_threshold(
    series: dict[str, Series],
    scores: dict[str, np.ndarray],
    alarms_per_day: float = 1.0,
    n_candidates: int = 300,
) -> float:
    """Renvoie le seuil dont le nombre total d'alarmes est le plus proche du
    budget visé, sans le dépasser si possible."""
    target = alarms_per_day * eval_days(series)
    pooled = np.concatenate([scores[n][s.probation_end:] for n, s in series.items()])
    pooled = pooled[np.isfinite(pooled)]
    # candidats = quantiles hauts des scores (les alarmes sont rares)
    qs = 1 - np.logspace(np.log10(0.5), -5, n_candidates)
    candidates = np.unique(np.quantile(pooled, qs))

    best_th, best_gap = candidates[-1], np.inf
    for th in candidates:
        n = count_alarms(series, scores, th)
        gap = abs(n - target) + (0.5 if n > target else 0)   # léger avantage à "sous le budget"
        if gap < best_gap:
            best_th, best_gap = th, gap
    return float(best_th)
