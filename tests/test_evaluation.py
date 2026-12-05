"""Tests de base sur l'évaluation : c'est la partie où une erreur fausserait
toutes les conclusions, donc je préfère la vérifier sur des cas simples
dont je connais la réponse à la main.

    python -m pytest tests/
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from anomaly.data import Series  # noqa: E402
from anomaly.evaluation import evaluate, to_alarms  # noqa: E402
from anomaly.features import make_features, sliding_windows  # noqa: E402


def fake_series(n=1000, windows=((500, 520),)):
    idx = pd.date_range("2024-01-01", periods=n, freq="5min")
    df = pd.DataFrame({"value": np.zeros(n)}, index=idx)
    df.index.name = "timestamp"
    wins = [(idx[a], idx[b]) for a, b in windows]
    pts = [idx[(a + b) // 2] for a, b in windows]
    return Series("fake", df, wins, pts)


def test_to_alarms_merges_close_detections():
    flags = np.zeros(100, dtype=bool)
    flags[[10, 12, 14]] = True      # même alarme (écart <= 6)
    flags[50] = True                # alarme séparée
    alarms = to_alarms(flags, merge_gap=6)
    assert [(a.start, a.end) for a in alarms] == [(10, 14), (50, 50)]


def test_perfect_detection():
    s = fake_series()
    flags = np.zeros(1000, dtype=bool)
    flags[510] = True
    r = evaluate(s, flags)
    assert r["precision_ev"] == 1.0
    assert r["recall_ev"] == 1.0
    assert r["fp_alarms"] == 0
    assert r["median_delay_min"] == 0.0     # 510 = milieu de la fenêtre = point labellisé


def test_false_alarm_and_miss():
    s = fake_series(windows=((500, 520), (800, 820)))
    flags = np.zeros(1000, dtype=bool)
    flags[505] = True      # détecte la 1re anomalie
    flags[300] = True      # fausse alarme
    r = evaluate(s, flags)
    assert r["tp_alarms"] == 1 and r["fp_alarms"] == 1
    assert r["precision_ev"] == 0.5
    assert r["recall_ev"] == 0.5


def test_probation_period_is_ignored():
    s = fake_series()
    flags = np.zeros(1000, dtype=bool)
    flags[10] = True       # dans les 15 % du début → ne compte pas
    r = evaluate(s, flags)
    assert r["n_alarms"] == 0


def test_features_are_causal():
    # changer le futur ne doit pas changer les features du passé
    x = np.random.default_rng(0).normal(size=500)
    f1 = make_features(x)
    x2 = x.copy()
    x2[300:] += 100
    f2 = make_features(x2)
    pd.testing.assert_frame_equal(f1.iloc[:300], f2.iloc[:300])


def test_sliding_windows_shape():
    W = sliding_windows(np.arange(10.0), 3)
    assert W.shape == (10, 3)
    assert list(W[5]) == [3.0, 4.0, 5.0]
