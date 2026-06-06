from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class MetricResult:
    score: float
    details: dict[str, Any] = field(default_factory=dict)


@dataclass
class MetricSpec:
    name: str
    requires_reference: bool
    fn: Callable[..., MetricResult]
    description: str = ""


METRIC_REGISTRY: dict[str, MetricSpec] = {}


def register(
    name: str,
    requires_reference: bool = False,
    description: str = "",
) -> Callable:
    def decorator(fn: Callable[..., MetricResult]) -> Callable[..., MetricResult]:
        METRIC_REGISTRY[name] = MetricSpec(
            name=name,
            requires_reference=requires_reference,
            fn=fn,
            description=description,
        )
        return fn
    return decorator


def available_metrics() -> list[MetricSpec]:
    return list(METRIC_REGISTRY.values())


def score(
    metric_name: str,
    model_output: str,
    reference_output: str | None = None,
    latency_ms: int = 0,
    prompt_text: str = "",
) -> MetricResult:
    if metric_name not in METRIC_REGISTRY:
        raise ValueError(f"Unknown metric: {metric_name}")
    spec = METRIC_REGISTRY[metric_name]
    if spec.requires_reference and reference_output is None:
        return MetricResult(score=0.0, details={"skipped": "no reference output available"})
    return spec.fn(
        model_output=model_output,
        reference_output=reference_output,
        latency_ms=latency_ms,
        prompt_text=prompt_text,
    )
