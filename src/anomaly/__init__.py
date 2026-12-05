"""Détection d'anomalies sur métriques d'infrastructure (NAB / AWS CloudWatch)."""

from .data import Series, list_series, load_all, load_series
from .detectors import all_detectors
from .evaluation import aggregate, evaluate

__all__ = [
    "Series",
    "list_series",
    "load_series",
    "load_all",
    "all_detectors",
    "evaluate",
    "aggregate",
]
