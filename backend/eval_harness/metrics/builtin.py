from __future__ import annotations

import hashlib

from .registry import MetricResult, register
from ..config import settings


@register("exact_match", requires_reference=True, description="1.0 if output == reference, else 0.0")
def exact_match(model_output: str, reference_output: str | None = None, **kwargs) -> MetricResult:
    matched = model_output.strip() == (reference_output or "").strip()
    return MetricResult(score=1.0 if matched else 0.0)


@register("token_overlap", requires_reference=True, description="Jaccard similarity of word tokens")
def token_overlap(model_output: str, reference_output: str | None = None, **kwargs) -> MetricResult:
    out_tokens = set(model_output.lower().split())
    ref_tokens = set((reference_output or "").lower().split())
    if not out_tokens and not ref_tokens:
        return MetricResult(score=1.0)
    union = out_tokens | ref_tokens
    if not union:
        return MetricResult(score=0.0)
    intersection = out_tokens & ref_tokens
    jaccard = len(intersection) / len(union)
    return MetricResult(score=round(jaccard, 4), details={"intersection_size": len(intersection), "union_size": len(union)})


@register("length_ratio", requires_reference=True, description="Ratio of output length to reference length, capped at 1.0")
def length_ratio(model_output: str, reference_output: str | None = None, **kwargs) -> MetricResult:
    ref_len = len((reference_output or "").strip())
    out_len = len(model_output.strip())
    if ref_len == 0:
        return MetricResult(score=1.0 if out_len == 0 else 0.0)
    ratio = min(out_len / ref_len, 1.0)
    return MetricResult(score=round(ratio, 4), details={"output_len": out_len, "reference_len": ref_len})


@register("latency_score", requires_reference=False, description="1.0 if <2s, scales to 0.0 at 10s")
def latency_score(latency_ms: int = 0, **kwargs) -> MetricResult:
    if latency_ms <= 2000:
        s = 1.0
    elif latency_ms >= 10000:
        s = 0.0
    else:
        s = 1.0 - (latency_ms - 2000) / 8000
    return MetricResult(score=round(s, 4), details={"latency_ms": latency_ms})


@register("llm_judge", requires_reference=False, description="LLM-as-judge scoring on 1-5 rubric, normalized to 0-1")
def llm_judge(
    model_output: str,
    reference_output: str | None = None,
    prompt_text: str = "",
    **kwargs,
) -> MetricResult:
    if settings.llm_provider == "mock":
        return _mock_judge(model_output, prompt_text)
    return _real_judge(model_output, reference_output, prompt_text)


def _mock_judge(model_output: str, prompt_text: str) -> MetricResult:
    h = int(hashlib.sha256(f"{model_output}|{prompt_text}".encode()).hexdigest(), 16)
    rubric_score = (h % 5) + 1
    normalized = (rubric_score - 1) / 4.0
    return MetricResult(
        score=round(normalized, 4),
        details={"rubric_score": rubric_score, "reason": "Mock judge: deterministic score based on content hash."},
    )


def _real_judge(model_output: str, reference_output: str | None, prompt_text: str) -> MetricResult:
    import anthropic

    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

    ref_section = ""
    if reference_output:
        ref_section = f"\n\nReference answer:\n{reference_output}"

    prompt = f"""Rate the following model output on a scale of 1-5 (1=terrible, 5=excellent).
Consider: accuracy, completeness, clarity, and conciseness.

Original prompt:
{prompt_text}
{ref_section}

Model output:
{model_output}

Respond in exactly this format:
Score: <number 1-5>
Reason: <one sentence explanation>"""

    response = client.messages.create(
        model=settings.judge_model,
        max_tokens=150,
        messages=[{"role": "user", "content": prompt}],
    )
    text = response.content[0].text.strip()
    try:
        lines = text.split("\n")
        score_line = next(l for l in lines if l.startswith("Score:"))
        reason_line = next(l for l in lines if l.startswith("Reason:"))
        rubric_score = int(score_line.split(":")[1].strip())
        reason = reason_line.split(":", 1)[1].strip()
    except (StopIteration, ValueError, IndexError):
        rubric_score = 3
        reason = f"Could not parse judge response: {text[:100]}"

    rubric_score = max(1, min(5, rubric_score))
    normalized = (rubric_score - 1) / 4.0
    return MetricResult(
        score=round(normalized, 4),
        details={"rubric_score": rubric_score, "reason": reason},
    )
