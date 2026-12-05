"""
Les méthodes de détection comparées dans le projet.

Interface commune : chaque détecteur a une méthode
    score(x, train_end) -> np.ndarray
qui renvoie un score d'anomalie par point (plus c'est grand, plus c'est
suspect), et un seuil `threshold`. Un point est déclaré anormal si
score > threshold.

`train_end` = fin de la période probatoire (15 % de la série). Les méthodes
qui apprennent quelque chose (scaler, forêt, réseau...) ne voient QUE ces
points. Les méthodes statistiques glissantes n'apprennent rien, elles
regardent juste le passé récent.

Pour les méthodes ML, les scores bruts n'ont pas d'unité commune (profondeur
moyenne d'isolement, ratio de densité, erreur de reconstruction...). On les
ramène donc sur la même échelle avec la période probatoire :
    0 = score médian du train, 1 = quantile 99,5 % du train.
Les seuils par défaut ci-dessous sont des valeurs "raisonnables a priori" ;
pour la comparaison finale on recalibre tout le monde au même budget
d'alarmes (voir calibration.py).
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.exceptions import ConvergenceWarning
from sklearn.neighbors import LocalOutlierFactor
from sklearn.neural_network import MLPRegressor

from .features import (
    STEPS_PER_HOUR,
    RobustScaler1D,
    make_features,
    preprocess,
    sliding_windows,
)

RANDOM_STATE = 42


def _normalize_by_train(scores: np.ndarray, train_end: int, q: float = 99.5) -> np.ndarray:
    train = scores[:train_end]
    med = np.median(train)
    spread = np.percentile(train, q) - med
    if spread <= 1e-12:
        spread = np.std(train) or 1.0
    return (scores - med) / spread


# --------------------------------------------------------------------------
# 1) Approches statistiques
# --------------------------------------------------------------------------

@dataclass
class RollingZScore:
    """z-score glissant : |x_t - moyenne| / écart-type, calculés sur la
    journée précédente. Classique et rapide. Suppose une distribution à peu
    près gaussienne et se fait "contaminer" par les anomalies (une grosse
    valeur gonfle l'écart-type pendant les 24 h qui suivent)."""

    window: int = 24 * STEPS_PER_HOUR      # 1 jour
    threshold: float = 4.0
    # plancher sur l'écart-type, en fraction de l'écart-type du train
    min_scale: float = 0.2
    name: str = "Z-score glissant"
    family: str = "Statistique"

    def score(self, x: np.ndarray, train_end: int) -> np.ndarray:
        x = preprocess(x)
        s = pd.Series(x)
        past = s.shift(1).rolling(self.window, min_periods=STEPS_PER_HOUR)
        mu, sd = past.mean(), past.std()
        # Sans plancher, une série plate (std = 0) donne des z infinis au
        # moindre mouvement. Ça arrive souvent avec CloudWatch : les valeurs
        # sont arrondies, la CPU d'une machine au repos vaut 0.066 pendant
        # des heures...
        floor = self.min_scale * (np.std(x[:train_end]) or 1.0)
        z = (s - mu).abs() / np.maximum(sd, floor)
        return z.fillna(0.0).to_numpy()


@dataclass
class RollingIQR:
    """Règle de Tukey en glissant : distance aux quartiles, en nombre d'IQR.
    Plus robuste que le z-score car médiane et quartiles bougent peu quand
    une anomalie entre dans la fenêtre. threshold = 3 correspond aux
    "outliers extrêmes" de Tukey (1,5 donne beaucoup trop d'alarmes)."""

    window: int = 24 * STEPS_PER_HOUR
    threshold: float = 3.0
    min_scale: float = 0.2
    name: str = "IQR glissant"
    family: str = "Statistique"

    def score(self, x: np.ndarray, train_end: int) -> np.ndarray:
        x = preprocess(x)
        s = pd.Series(x)
        past = s.shift(1).rolling(self.window, min_periods=STEPS_PER_HOUR)
        q1, q3 = past.quantile(0.25), past.quantile(0.75)
        floor = self.min_scale * (np.std(x[:train_end]) or 1.0)
        iqr = np.maximum(q3 - q1, floor)
        above = (s - q3) / iqr
        below = (q1 - s) / iqr
        return np.maximum(above, below).clip(lower=0).fillna(0.0).to_numpy()


# --------------------------------------------------------------------------
# 2) Machine learning non supervisé
# --------------------------------------------------------------------------

@dataclass
class IsolationForestDetector:
    """Isolation Forest (Liu et al., 2008) sur les features de features.py.
    Idée : un point anormal s'isole en peu de coupes aléatoires.
    Attention : le score d'IF est borné (entre 0 et 1), il "sature" vite.
    Le seuil est donc très sensible (1.0 → 1.1 divise les alarmes par 3)."""

    n_estimators: int = 200
    threshold: float = 1.1
    name: str = "Isolation Forest"
    family: str = "ML (arbres)"

    def score(self, x: np.ndarray, train_end: int) -> np.ndarray:
        X = make_features(preprocess(x)).to_numpy()
        X = RobustScaler1D().fit(X[:train_end]).transform(X)
        model = IsolationForest(
            n_estimators=self.n_estimators, random_state=RANDOM_STATE
        ).fit(X[:train_end])
        raw = -model.score_samples(X)          # plus grand = plus anormal
        return _normalize_by_train(raw, train_end)


@dataclass
class RetrainedIsolationForest:
    """Amélioration n°1 : Isolation Forest réentraîné en continu.

    Constat du benchmark : les modèles appris une seule fois sur la période
    probatoire (2 jours) ne connaissent qu'un seul "régime" de la machine.
    Dès que le niveau de base change (déploiement, montée de charge...), tout
    ce qui suit est jugé anormal → longues séries de fausses alarmes.

    Ici on réapprend la forêt toutes les `refit_every` points (1 jour) sur la
    fenêtre glissante des `train_window` derniers points (2 jours). Le modèle
    "oublie" les vieux régimes et s'adapte aux nouveaux, comme le font
    naturellement les méthodes statistiques glissantes. Revers de la médaille :
    une anomalie qui dure plus d'une journée finit par être apprise comme
    normale."""

    n_estimators: int = 50          # moins d'arbres : on en entraîne ~12 par série
    refit_every: int = 24 * STEPS_PER_HOUR
    train_window: int = 48 * STEPS_PER_HOUR
    threshold: float = 1.1
    name: str = "Isolation Forest réentraîné"
    family: str = "ML (arbres)"

    def score(self, x: np.ndarray, train_end: int) -> np.ndarray:
        X_all = make_features(preprocess(x)).to_numpy()
        out = np.zeros(len(x))
        starts = [0] + list(range(train_end, len(x), self.refit_every))
        for i, t in enumerate(starts):
            # données d'apprentissage : uniquement le passé
            fit_end = train_end if t == 0 else t
            fit_start = max(0, fit_end - self.train_window)
            chunk_end = train_end if t == 0 else min(t + self.refit_every, len(x))
            scaler = RobustScaler1D().fit(X_all[fit_start:fit_end])
            Xf = scaler.transform(X_all[fit_start:fit_end])
            model = IsolationForest(
                n_estimators=self.n_estimators, random_state=RANDOM_STATE + i
            ).fit(Xf)
            ref = -model.score_samples(Xf)
            raw = -model.score_samples(scaler.transform(X_all[t:chunk_end]))
            med = np.median(ref)
            spread = (np.percentile(ref, 99.5) - med) or 1.0
            out[t:chunk_end] = (raw - med) / spread
        return out


@dataclass
class LOFDetector:
    """Local Outlier Factor (Breunig et al., 2000) en mode novelty : on
    apprend la densité locale sur la période probatoire puis on compare
    chaque nouveau point à ses k plus proches voisins."""

    n_neighbors: int = 30
    threshold: float = 2.0
    name: str = "LOF"
    family: str = "ML (densité)"

    def score(self, x: np.ndarray, train_end: int) -> np.ndarray:
        X = make_features(preprocess(x)).to_numpy()
        X = RobustScaler1D().fit(X[:train_end]).transform(X)
        model = LocalOutlierFactor(n_neighbors=self.n_neighbors, novelty=True)
        model.fit(X[:train_end])
        raw = -model.score_samples(X)
        return _normalize_by_train(raw, train_end)


@dataclass
class AutoencoderDetector:
    """Petit autoencodeur dense (MLP de scikit-learn, pas besoin de PyTorch).
    Entrée : les 2 dernières heures (24 points). Le réseau apprend à
    reconstruire les fenêtres "normales" de la période probatoire ; une
    fenêtre qu'il reconstruit mal est suspecte."""

    window: int = 2 * STEPS_PER_HOUR
    hidden: tuple[int, ...] = (16, 4, 16)
    threshold: float = 2.0
    name: str = "Autoencodeur"
    family: str = "ML (reconstruction)"

    def score(self, x: np.ndarray, train_end: int) -> np.ndarray:
        x = preprocess(x)
        xs = RobustScaler1D().fit(x[:train_end].reshape(-1, 1)).transform(x.reshape(-1, 1)).ravel()
        W = sliding_windows(xs, self.window)
        model = MLPRegressor(
            hidden_layer_sizes=self.hidden,
            activation="tanh",
            max_iter=800,
            early_stopping=True,
            random_state=RANDOM_STATE,
        )
        with warnings.catch_warnings():
            # avec ~600 fenêtres d'apprentissage l'optimiseur ne "converge" pas
            # toujours au sens strict, mais l'early stopping a déjà fait le job
            warnings.simplefilter("ignore", ConvergenceWarning)
            model.fit(W[:train_end], W[:train_end])
        err = ((model.predict(W) - W) ** 2).mean(axis=1)
        return _normalize_by_train(err, train_end)


# --------------------------------------------------------------------------
# 3) Amélioration n°2 : combiner des méthodes de familles différentes
# --------------------------------------------------------------------------

@dataclass
class MedianEnsemble:
    """Chaque membre donne un ratio score / son propre seuil (> 1 = "je vois
    une anomalie"). Le score de l'ensemble est la MÉDIANE des ratios : avec
    3 membres, médiane > 1 ⇔ au moins 2 méthodes sur 3 sont d'accord.

    L'intuition : les fausses alarmes des différentes familles n'ont pas les
    mêmes causes (le z-score réagit aux pics, l'autoencodeur aux formes
    inhabituelles, IF aux combinaisons de features rares). Exiger un accord
    devrait filtrer une partie du bruit sans perdre les vraies anomalies,
    qui elles sont en général "visibles par tout le monde"."""

    members: list = field(default_factory=lambda: [
        RollingZScore(), RetrainedIsolationForest(), AutoencoderDetector(),
    ])
    threshold: float = 1.0
    name: str = "Ensemble (médiane)"
    family: str = "Combinaison"

    def member_ratios(self, x: np.ndarray, train_end: int, cache: dict | None = None) -> np.ndarray:
        cols = []
        for m in self.members:
            sc = cache[m.name] if cache and m.name in cache else m.score(x, train_end)
            cols.append(sc / m.threshold)
        return np.vstack(cols)

    def score(self, x: np.ndarray, train_end: int, cache: dict | None = None) -> np.ndarray:
        return np.median(self.member_ratios(x, train_end, cache), axis=0)


def base_detectors() -> list:
    return [
        RollingZScore(),
        RollingIQR(),
        IsolationForestDetector(),
        LOFDetector(),
        AutoencoderDetector(),
        RetrainedIsolationForest(),
    ]


def all_detectors() -> dict[str, object]:
    dets = base_detectors()
    dets.append(MedianEnsemble())
    return {d.name: d for d in dets}
