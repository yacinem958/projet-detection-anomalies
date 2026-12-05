"""
Préparation des données et construction des features.

Tout est *causal* : la feature au temps t n'utilise que les points <= t.
C'est important pour rester réaliste (en supervision on ne connaît pas
le futur) et pour ne pas "tricher" sans s'en rendre compte avec un
rolling centré.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

STEPS_PER_HOUR = 12          # pas de 5 min
STEPS_PER_DAY = 24 * STEPS_PER_HOUR


def needs_log(x: np.ndarray) -> bool:
    """Heuristique : passer en log les métriques positives à queue lourde.

    Typiquement les octets réseau / disque : la plupart du temps quasi nuls
    puis des rafales de 1e8. En échelle linéaire les rafales écrasent tout
    le reste ; en log on raisonne en ordres de grandeur, ce qui a plus de sens
    pour ce type de compteur.
    """
    x = x[np.isfinite(x)]
    if len(x) == 0 or x.min() < 0:
        return False
    med = np.median(x)
    p99 = np.percentile(x, 99)
    return p99 > 50 * max(med, 1e-9)


def preprocess(x: np.ndarray, log: bool | str = "auto") -> np.ndarray:
    x = np.asarray(x, dtype=float)
    if log == "auto":
        log = needs_log(x)
    if log:
        x = np.log1p(np.clip(x, 0, None))
    return x


class RobustScaler1D:
    """Centrage médiane / réduction IQR, avec repli sur l'écart-type si l'IQR
    est nul (cas des séries presque constantes, ex. disk_write_bytes)."""

    def fit(self, X: np.ndarray) -> "RobustScaler1D":
        X = np.atleast_2d(X.T).T
        self.center_ = np.nanmedian(X, axis=0)
        q75, q25 = np.nanpercentile(X, [75, 25], axis=0)
        scale = q75 - q25
        std = np.nanstd(X, axis=0)
        scale = np.where(scale > 1e-12, scale, std)
        self.scale_ = np.where(scale > 1e-12, scale, 1.0)
        return self

    def transform(self, X: np.ndarray) -> np.ndarray:
        return (X - self.center_) / self.scale_

    def fit_transform(self, X: np.ndarray) -> np.ndarray:
        return self.fit(X).transform(X)


def make_features(x: np.ndarray) -> pd.DataFrame:
    """Features utilisées par Isolation Forest et LOF.

    - value     : la valeur brute (après log éventuel)
    - delta     : variation par rapport au point précédent (pics brusques)
    - resid_1h  : écart à la moyenne de l'heure précédente
    - std_1h    : volatilité sur la dernière heure
    - resid_6h  : écart à la médiane des 6 h précédentes (dérives plus lentes)
    """
    s = pd.Series(x)
    past = s.shift(1)
    h, h6 = STEPS_PER_HOUR, 6 * STEPS_PER_HOUR

    feats = pd.DataFrame({
        "value": s,
        "delta": s.diff(),
        "resid_1h": s - past.rolling(h, min_periods=3).mean(),
        "std_1h": s.rolling(h, min_periods=3).std(),
        "resid_6h": s - past.rolling(h6, min_periods=6).median(),
    })
    # les premiers points n'ont pas d'historique : on met 0 (pas d'écart)
    return feats.fillna(0.0)


def sliding_windows(x: np.ndarray, length: int) -> np.ndarray:
    """Fenêtres glissantes causales : la ligne t contient x[t-length+1 .. t].
    Les premières lignes sont complétées en répétant la première valeur."""
    pad = np.concatenate([np.full(length - 1, x[0]), x])
    return np.lib.stride_tricks.sliding_window_view(pad, length).copy()
