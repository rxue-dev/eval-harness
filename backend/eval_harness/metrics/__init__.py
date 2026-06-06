"""Metric registry.

Adding a new metric is just registering a function. See `register` below.
"""

from .registry import (
    METRIC_REGISTRY,
    MetricResult,
    MetricSpec,
    available_metrics,
    register,
    score,
)
from . import builtin  # noqa: F401  (registers built-in metrics on import)

__all__ = [
    "METRIC_REGISTRY",
    "MetricResult",
    "MetricSpec",
    "available_metrics",
    "register",
    "score",
]
