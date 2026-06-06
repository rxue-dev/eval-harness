from eval_harness.metrics.registry import (
    METRIC_REGISTRY,
    MetricResult,
    available_metrics,
    register,
    score,
)


def test_register_adds_to_registry():
    @register("test_metric", requires_reference=False, description="test")
    def _metric(model_output: str, **kwargs) -> MetricResult:
        return MetricResult(score=0.5)

    assert "test_metric" in METRIC_REGISTRY
    del METRIC_REGISTRY["test_metric"]


def test_score_unknown_metric_raises():
    import pytest
    with pytest.raises(ValueError, match="Unknown metric"):
        score("nonexistent", model_output="hello")


def test_score_skips_when_reference_required_but_missing():
    @register("ref_metric", requires_reference=True)
    def _metric(model_output: str, **kwargs) -> MetricResult:
        return MetricResult(score=1.0)

    result = score("ref_metric", model_output="hello", reference_output=None)
    assert result.score == 0.0
    assert "skipped" in result.details
    del METRIC_REGISTRY["ref_metric"]
