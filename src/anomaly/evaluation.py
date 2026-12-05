"""
Évaluation des détections.

Deux niveaux de lecture, parce qu'un seul ne suffit pas :

1. Point par point (classique) : chaque pas de 5 min est un exemple, label = 1
   s'il est dans une fenêtre NAB. Problème : une fenêtre NAB dure plusieurs
   heures alors qu'une anomalie réelle ne déclenche souvent qu'une poignée de
   points. Le rappel point par point est donc mécaniquement très bas, même
   pour un détecteur qui fait bien son travail.

2. Par événement (plus proche du métier) :
   - on regroupe les points détectés consécutifs en "alarmes"
     (ce que verrait l'astreinte : une notification, pas 30)
   - une alarme est un vrai positif si elle chevauche une fenêtre d'anomalie
   - rappel = part des fenêtres d'anomalie qui ont reçu au moins une alarme
   - précision = part des alarmes qui tombent dans une fenêtre
   C'est l'esprit du score NAB, en plus simple (pas de pondération temporelle).

On ne compte rien pendant la période probatoire (15 % du début).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .data import Series
from .features import STEPS_PER_HOUR


@dataclass
class Alarm:
    start: int        # indice du premier point de l'alarme
    end: int          # indice du dernier point (inclus)

    @property
    def length(self) -> int:
        return self.end - self.start + 1


def to_alarms(flags: np.ndarray, merge_gap: int = STEPS_PER_HOUR // 2) -> list[Alarm]:
    """Regroupe les points détectés en alarmes. Deux détections séparées par
    moins de `merge_gap` points (30 min par défaut) font partie de la même
    alarme — sinon une anomalie un peu "bruitée" génère 10 alarmes."""
    idx = np.flatnonzero(flags)
    if len(idx) == 0:
        return []
    alarms = []
    start = prev = idx[0]
    for i in idx[1:]:
        if i - prev > merge_gap:
            alarms.append(Alarm(start, prev))
            start = i
        prev = i
    alarms.append(Alarm(start, prev))
    return alarms


def window_indices(series: Series) -> list[tuple[int, int]]:
    idx = series.df.index
    out = []
    for a, b in series.windows:
        pos = np.flatnonzero((idx >= a) & (idx <= b))
        if len(pos):
            out.append((int(pos[0]), int(pos[-1])))
    return out


def _prf(tp: int, fp: int, fn: int) -> tuple[float, float, float]:
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return p, r, f


def evaluate(series: Series, flags: np.ndarray) -> dict:
    """Calcule toutes les métriques pour une série et un vecteur de détections."""
    start = series.probation_end
    flags = np.asarray(flags, dtype=bool).copy()
    flags[:start] = False                     # période probatoire ignorée
    y = series.label.astype(bool)

    # --- point par point (après la période probatoire)
    yp, fp_ = y[start:], flags[start:]
    tp_pt = int((yp & fp_).sum())
    fp_pt = int((~yp & fp_).sum())
    fn_pt = int((yp & ~fp_).sum())
    p_pt, r_pt, f_pt = _prf(tp_pt, fp_pt, fn_pt)

    # --- par événement
    alarms = to_alarms(flags)
    wins = [(a, b) for a, b in window_indices(series) if b >= start]

    def overlaps(al: Alarm, w):
        return al.start <= w[1] and al.end >= w[0]

    tp_alarms = [al for al in alarms if any(overlaps(al, w) for w in wins)]
    fp_alarms = [al for al in alarms if al not in tp_alarms]
    detected = [w for w in wins if any(overlaps(al, w) for al in alarms)]

    n_wins = len(wins)
    p_ev = len(tp_alarms) / len(alarms) if alarms else 0.0
    r_ev = len(detected) / n_wins if n_wins else np.nan
    if n_wins == 0:
        f_ev = np.nan
    else:
        f_ev = 2 * p_ev * r_ev / (p_ev + r_ev) if p_ev + r_ev else 0.0

    # délai : premier point détecté dans la fenêtre - instant labellisé
    delays = []
    idx = series.df.index
    for (a, b) in detected:
        first = a + int(np.flatnonzero(flags[a:b + 1])[0])
        # l'instant "vrai" de l'anomalie = celui des labels qui tombe dans la fenêtre
        pts = [p for p in series.anomaly_points if idx[a] <= p <= idx[b]]
        if pts:
            delays.append((idx[first] - pts[0]).total_seconds() / 60)

    days = (len(series.df) - start) * 5 / (60 * 24)

    return {
        "series": series.name,
        # point par point
        "precision_pt": p_pt, "recall_pt": r_pt, "f1_pt": f_pt,
        # événement
        "n_windows": n_wins,
        "windows_detected": len(detected),
        "n_alarms": len(alarms),
        "tp_alarms": len(tp_alarms),
        "fp_alarms": len(fp_alarms),
        "precision_ev": p_ev, "recall_ev": r_ev, "f1_ev": f_ev,
        "fp_per_day": len(fp_alarms) / days,
        "median_delay_min": float(np.median(delays)) if delays else np.nan,
        # gardé pour l'analyse des faux positifs
        "_fp_alarms": fp_alarms,
        "_windows": wins,
    }


def aggregate(results: list[dict]) -> dict:
    """Agrégation 'micro' sur toutes les séries : on somme les compteurs avant
    de calculer précision / rappel (une série avec 1 seule fenêtre ne pèse pas
    autant qu'une série avec 3)."""
    tp = sum(r["tp_alarms"] for r in results)
    n_al = sum(r["n_alarms"] for r in results)
    det = sum(r["windows_detected"] for r in results)
    n_w = sum(r["n_windows"] for r in results)
    p = tp / n_al if n_al else 0.0
    r = det / n_w if n_w else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    delays = [r["median_delay_min"] for r in results if not np.isnan(r["median_delay_min"])]
    return {
        "precision_ev": p, "recall_ev": r, "f1_ev": f,
        "windows_detected": f"{det}/{n_w}",
        "n_alarms": n_al,
        "fp_alarms": n_al - tp,
        "fp_per_day": float(np.mean([r["fp_per_day"] for r in results])),
        "f1_pt_mean": float(np.mean([r["f1_pt"] for r in results])),
        "median_delay_min": float(np.median(delays)) if delays else np.nan,
    }


def classify_false_positives(series: Series, result: dict, scores_raw: np.ndarray | None = None) -> pd.DataFrame:
    """Range chaque fausse alarme dans une catégorie, pour comprendre d'où
    viennent les erreurs. Les catégories sont volontairement simples :

    - "à côté d'une anomalie" : < 12 h avant/après une fenêtre. Souvent la
      même anomalie vue trop tôt / trop tard, ou l'effet "rebond" après.
    - "pic isolé" : alarme très courte (≤ 10 min) loin de toute anomalie.
    - "épisode long" : > 1 h d'affilée → souvent un changement de régime
      (nouveau niveau de base) que le modèle n'a jamais vu.
    - "autre"
    """
    rows = []
    idx = series.df.index
    margin = 12 * STEPS_PER_HOUR
    for al in result["_fp_alarms"]:
        near = any(al.end >= a - margin and al.start <= b + margin for a, b in result["_windows"])
        if near:
            cat = "à côté d'une anomalie"
        elif al.length <= 2:
            cat = "pic isolé"
        elif al.length > STEPS_PER_HOUR:
            cat = "épisode long"
        else:
            cat = "autre"
        rows.append({
            "series": series.name,
            "start": idx[al.start],
            "duration_min": al.length * 5,
            "category": cat,
        })
    return pd.DataFrame(rows, columns=["series", "start", "duration_min", "category"])
