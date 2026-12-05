"""
Chargement des séries NAB (catégorie realAWSCloudwatch) et de leurs labels.

Rappel sur le format NAB :
- chaque CSV a deux colonnes : timestamp, value (pas de 5 minutes)
- combined_labels.json  -> instants exacts des anomalies
- combined_windows.json -> fenêtres [début, fin] autour de chaque anomalie.
  NAB considère qu'une détection n'importe où dans la fenêtre est correcte
  (taille d'une fenêtre ≈ 10 % de la longueur de la série / nb d'anomalies).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data" / "raw" / "realAWSCloudwatch"
LABEL_DIR = ROOT / "data" / "labels"
CATEGORY = "realAWSCloudwatch"

# NAB laisse les 15 premiers % de chaque série comme "période probatoire" :
# le détecteur apprend, on ne compte pas les alarmes. On garde la même règle.
PROBATION_RATIO = 0.15


# Petites descriptions maison pour l'app et les figures (déduites des noms
# de fichiers + de la doc NAB, l'origine exacte des machines n'est pas publique)
DESCRIPTIONS = {
    "ec2_cpu_utilization": "CPU d'une instance EC2 (%)",
    "ec2_disk_write_bytes": "Écritures disque EC2 (octets)",
    "ec2_network_in": "Trafic réseau entrant EC2 (octets)",
    "elb_request_count": "Nombre de requêtes sur un load balancer",
    "grok_asg_anomaly": "CPU agrégée d'un groupe autoscaling (%)",
    "iio_us-east-1": "Trafic réseau entrant EC2 (octets)",
    "rds_cpu_utilization": "CPU d'une base RDS (%)",
}


@dataclass
class Series:
    name: str
    df: pd.DataFrame                      # index = timestamp, colonne "value"
    windows: list[tuple[pd.Timestamp, pd.Timestamp]] = field(default_factory=list)
    anomaly_points: list[pd.Timestamp] = field(default_factory=list)

    @property
    def values(self) -> np.ndarray:
        return self.df["value"].to_numpy(dtype=float)

    @property
    def label(self) -> np.ndarray:
        """Vecteur binaire : 1 si le point tombe dans une fenêtre d'anomalie."""
        y = np.zeros(len(self.df), dtype=int)
        idx = self.df.index
        for start, end in self.windows:
            y[(idx >= start) & (idx <= end)] = 1
        return y

    @property
    def probation_end(self) -> int:
        """Indice du premier point évalué (après la période probatoire)."""
        return int(len(self.df) * PROBATION_RATIO)

    @property
    def description(self) -> str:
        for prefix, desc in DESCRIPTIONS.items():
            if self.name.startswith(prefix):
                return desc
        return ""


@lru_cache(maxsize=1)
def _load_labels() -> tuple[dict, dict]:
    windows = json.loads((LABEL_DIR / "combined_windows.json").read_text())
    points = json.loads((LABEL_DIR / "combined_labels.json").read_text())
    return windows, points


def list_series() -> list[str]:
    if not DATA_DIR.exists():
        raise FileNotFoundError(
            f"{DATA_DIR} introuvable. Lancer d'abord : python scripts/download_nab.py"
        )
    return sorted(p.stem for p in DATA_DIR.glob("*.csv"))


def load_series(name: str, regularize: bool = True) -> Series:
    """Charge une série et ses labels.

    regularize=True : on remet la série sur une grille régulière de 5 min.
    Quelques fichiers ont des trous ou des décalages d'horodatage (jusqu'à 13
    pas irréguliers) ; les méthodes à fenêtre glissante supposent un pas fixe.
    Les trous sont comblés par interpolation linéaire (ils sont très courts).
    """
    path = DATA_DIR / f"{name}.csv"
    df = pd.read_csv(path, parse_dates=["timestamp"]).set_index("timestamp")
    df = df[~df.index.duplicated(keep="first")].sort_index()

    if regularize:
        start = df.index[0]
        # on aligne sur la minute de départ de la série (ex. xx:04, xx:09, ...)
        grid = pd.date_range(start, df.index[-1], freq="5min")
        df = (
            df.reindex(df.index.union(grid))
            .interpolate(method="time")
            .reindex(grid)
        )
        df.index.name = "timestamp"

    windows_raw, points_raw = _load_labels()
    key = f"{CATEGORY}/{name}.csv"
    windows = [(pd.Timestamp(a), pd.Timestamp(b)) for a, b in windows_raw.get(key, [])]
    points = [pd.Timestamp(p) for p in points_raw.get(key, [])]
    return Series(name=name, df=df, windows=windows, anomaly_points=points)


def load_all(regularize: bool = True) -> dict[str, Series]:
    return {name: load_series(name, regularize) for name in list_series()}
