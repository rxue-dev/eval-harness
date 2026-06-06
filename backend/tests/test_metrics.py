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


import eval_harness.metrics.builtin  # noqa: F401

from eval_harness.metrics import score


class TestExactMatch:
    def test_exact_match_identical(self):
        result = score("exact_match", model_output="hello world", reference_output="hello world")
        assert result.score == 1.0

    def test_exact_match_different(self):
        result = score("exact_match", model_output="hello", reference_output="world")
        assert result.score == 0.0


class TestTokenOverlap:
    def test_identical_strings(self):
        result = score("token_overlap", model_output="the cat sat", reference_output="the cat sat")
        assert result.score == 1.0

    def test_no_overlap(self):
        result = score("token_overlap", model_output="aaa bbb", reference_output="ccc ddd")
        assert result.score == 0.0

    def test_partial_overlap(self):
        result = score("token_overlap", model_output="the cat", reference_output="the dog")
        assert 0.0 < result.score < 1.0
        assert abs(result.score - 1 / 3) < 0.01


class TestLengthRatio:
    def test_same_length(self):
        result = score("length_ratio", model_output="abcd", reference_output="efgh")
        assert result.score == 1.0

    def test_shorter_output(self):
        result = score("length_ratio", model_output="ab", reference_output="abcd")
        assert result.score == 0.5

    def test_longer_output_capped(self):
        result = score("length_ratio", model_output="abcdefgh", reference_output="ab")
        assert result.score == 1.0


class TestLatencyScore:
    def test_fast_response(self):
        result = score("latency_score", model_output="x", latency_ms=1000)
        assert result.score == 1.0

    def test_slow_response(self):
        result = score("latency_score", model_output="x", latency_ms=10000)
        assert result.score == 0.0

    def test_mid_response(self):
        result = score("latency_score", model_output="x", latency_ms=6000)
        assert result.score == 0.5

    def test_very_slow(self):
        result = score("latency_score", model_output="x", latency_ms=15000)
        assert result.score == 0.0


class TestLlmJudge:
    def test_mock_returns_score(self):
        result = score("llm_judge", model_output="some output", prompt_text="some prompt")
        assert 0.0 <= result.score <= 1.0
        assert "reason" in result.details
