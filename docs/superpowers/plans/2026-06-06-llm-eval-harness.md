# LLM Evaluation Harness Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a CLI + web dashboard that evaluates LLM outputs across models, prompts, and metrics — answering "Did my new model version produce better outputs?"

**Architecture:** FastAPI backend serves both the REST API and connects to PostgreSQL. A React+TS frontend talks to the API. A Python CLI (Typer) also talks to the API. Docker Compose orchestrates all three services + Postgres. Mock mode enables demo without real API keys.

**Tech Stack:** Python 3.11, FastAPI, SQLAlchemy 2.0, Typer, PostgreSQL 16, React 18, TypeScript, Tailwind CSS, Recharts, Docker Compose

---

## Existing Code Inventory

Already scaffolded:
- `docker-compose.yml` — Postgres + backend + frontend services
- `backend/pyproject.toml` — dependencies, CLI entry point `eval-harness`
- `backend/Dockerfile` — Python 3.11 slim
- `backend/eval_harness/config.py` — Settings via pydantic-settings
- `backend/eval_harness/database.py` — SQLAlchemy engine, SessionLocal, Base, get_db, session_scope
- `backend/eval_harness/models.py` — All 6 ORM models (EvalSuite, TestPrompt, Model, EvalRun, RunResult, MetricScore)
- `backend/eval_harness/schemas.py` — All Pydantic response/request schemas
- `backend/eval_harness/seed.py` — Full seed with 2 suites, 20 prompts, 2 models, 16 runs
- `backend/eval_harness/metrics/__init__.py` — Re-exports from registry + builtin (files don't exist yet)
- `.gitignore`

Still needed:
- `backend/eval_harness/metrics/registry.py` — MetricResult, MetricSpec, register, score, available_metrics
- `backend/eval_harness/metrics/builtin.py` — 5 metrics registered
- `backend/eval_harness/llm_client.py` — mock + real LLM clients
- `backend/eval_harness/runner.py` — async run execution logic
- `backend/eval_harness/main.py` — FastAPI app + startup hook
- `backend/eval_harness/routes/` — API route modules
- `backend/eval_harness/cli.py` — Typer CLI
- `backend/tests/` — metric tests
- `frontend/` — entire React app
- `README.md`

---

## File Structure

```
eval-harness/
├── docker-compose.yml                (exists)
├── .gitignore                        (exists)
├── README.md                         (new)
├── backend/
│   ├── Dockerfile                    (exists)
│   ├── pyproject.toml                (exists)
│   ├── eval_harness/
│   │   ├── __init__.py               (exists)
│   │   ├── config.py                 (exists)
│   │   ├── database.py               (exists)
│   │   ├── models.py                 (exists)
│   │   ├── schemas.py                (exists)
│   │   ├── seed.py                   (exists)
│   │   ├── main.py                   (new — FastAPI app, startup, CORS)
│   │   ├── llm_client.py            (new — mock + anthropic + openai)
│   │   ├── runner.py                 (new — async run execution)
│   │   ├── cli.py                    (new — Typer CLI)
│   │   ├── metrics/
│   │   │   ├── __init__.py           (exists)
│   │   │   ├── registry.py           (new — MetricResult, register, score)
│   │   │   └── builtin.py           (new — 5 metrics)
│   │   └── routes/
│   │       ├── __init__.py           (new — empty)
│   │       ├── suites.py            (new — suite + prompt endpoints)
│   │       ├── models.py            (new — model endpoints)
│   │       ├── runs.py              (new — run endpoints)
│   │       └── comparisons.py      (new — comparison + regression endpoints)
│   └── tests/
│       ├── __init__.py               (new)
│       ├── test_metrics.py          (new — unit tests for all 5 metrics)
│       └── conftest.py              (new — fixtures)
├── frontend/
│   ├── Dockerfile                    (new)
│   ├── package.json                  (new)
│   ├── tsconfig.json                (new)
│   ├── tailwind.config.js           (new)
│   ├── postcss.config.js            (new)
│   ├── vite.config.ts               (new)
│   ├── index.html                    (new)
│   └── src/
│       ├── main.tsx                  (new — React entry)
│       ├── App.tsx                   (new — router + layout)
│       ├── api.ts                    (new — typed fetch helpers)
│       ├── types.ts                  (new — TS interfaces matching schemas)
│       ├── components/
│       │   ├── Navbar.tsx            (new)
│       │   ├── StatusBadge.tsx      (new)
│       │   └── LoadingSpinner.tsx   (new)
│       └── pages/
│           ├── Dashboard.tsx        (new)
│           ├── Suites.tsx           (new)
│           ├── SuiteDetail.tsx      (new)
│           ├── RunDetail.tsx        (new)
│           ├── Compare.tsx          (new)
│           └── Trends.tsx           (new)
└── docs/
    └── superpowers/plans/           (this file)
```

---

## Task 1: Metric Registry

**Files:**
- Create: `backend/eval_harness/metrics/registry.py`
- Test: `backend/tests/__init__.py`, `backend/tests/conftest.py`, `backend/tests/test_metrics.py`

- [ ] **Step 1: Create the registry module**

```python
# backend/eval_harness/metrics/registry.py
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Protocol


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
```

- [ ] **Step 2: Create test scaffolding**

```python
# backend/tests/__init__.py
# (empty)
```

```python
# backend/tests/conftest.py
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
```

- [ ] **Step 3: Write failing tests for the registry**

```python
# backend/tests/test_metrics.py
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
    # cleanup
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
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /Users/rxue/file/eval-harness/backend && pip install -e ".[dev]" && pytest tests/test_metrics.py -v`
Expected: 3 PASSED

- [ ] **Step 5: Commit**

```bash
git add backend/eval_harness/metrics/registry.py backend/tests/
git commit -m "feat: add metric registry with register/score pattern and tests"
```

---

## Task 2: Built-in Metrics

**Files:**
- Create: `backend/eval_harness/metrics/builtin.py`
- Modify: `backend/tests/test_metrics.py`

- [ ] **Step 1: Write tests for the 5 built-in metrics**

Append to `backend/tests/test_metrics.py`:

```python
import eval_harness.metrics.builtin  # noqa: F401 — registers metrics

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
        assert abs(result.score - 1 / 3) < 0.01  # intersection={"the"}, union={"the","cat","dog"}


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
        # llm_judge in mock mode uses a hash-based deterministic score
        result = score("llm_judge", model_output="some output", prompt_text="some prompt")
        assert 0.0 <= result.score <= 1.0
        assert "reason" in result.details
```

- [ ] **Step 2: Run tests — they should fail (builtin.py doesn't exist)**

Run: `cd /Users/rxue/file/eval-harness/backend && pytest tests/test_metrics.py -v`
Expected: ImportError or FAILED

- [ ] **Step 3: Implement builtin.py**

```python
# backend/eval_harness/metrics/builtin.py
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
    rubric_score = (h % 5) + 1  # 1-5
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
```

- [ ] **Step 4: Run tests to verify all pass**

Run: `cd /Users/rxue/file/eval-harness/backend && pytest tests/test_metrics.py -v`
Expected: All PASSED (11 tests)

- [ ] **Step 5: Commit**

```bash
git add backend/eval_harness/metrics/builtin.py backend/tests/test_metrics.py
git commit -m "feat: implement 5 built-in metrics (exact_match, token_overlap, length_ratio, latency_score, llm_judge)"
```

---

## Task 3: LLM Client Abstraction

**Files:**
- Create: `backend/eval_harness/llm_client.py`

- [ ] **Step 1: Implement the LLM client**

```python
# backend/eval_harness/llm_client.py
from __future__ import annotations

import hashlib
import time

from dataclasses import dataclass

from .config import settings


@dataclass
class LLMResponse:
    text: str
    latency_ms: int
    tokens_used: int


def generate(prompt_text: str, model_name: str) -> LLMResponse:
    provider = settings.llm_provider
    if provider == "mock":
        return _mock_generate(prompt_text, model_name)
    elif provider == "anthropic":
        return _anthropic_generate(prompt_text, model_name)
    elif provider == "openai":
        return _openai_generate(prompt_text, model_name)
    else:
        raise ValueError(f"Unknown LLM provider: {provider}")


def _mock_generate(prompt_text: str, model_name: str) -> LLMResponse:
    h = hashlib.sha256(f"{model_name}|{prompt_text}".encode()).hexdigest()
    seed = int(h, 16) % (2**32)
    import random
    rng = random.Random(seed)
    latency = rng.randint(300, 4000)
    tokens = rng.randint(50, 300)
    words = prompt_text.split()[:20]
    rng.shuffle(words)
    text = f"[Mock {model_name}] " + " ".join(words[:rng.randint(5, 15)])
    time.sleep(latency / 10000)  # tiny delay to simulate work
    return LLMResponse(text=text, latency_ms=latency, tokens_used=tokens)


def _anthropic_generate(prompt_text: str, model_name: str) -> LLMResponse:
    import anthropic

    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    start = time.perf_counter()
    response = client.messages.create(
        model=model_name,
        max_tokens=1024,
        messages=[{"role": "user", "content": prompt_text}],
    )
    latency_ms = int((time.perf_counter() - start) * 1000)
    text = response.content[0].text
    tokens = response.usage.input_tokens + response.usage.output_tokens
    return LLMResponse(text=text, latency_ms=latency_ms, tokens_used=tokens)


def _openai_generate(prompt_text: str, model_name: str) -> LLMResponse:
    from openai import OpenAI

    client = OpenAI(api_key=settings.openai_api_key)
    start = time.perf_counter()
    response = client.chat.completions.create(
        model=model_name,
        messages=[{"role": "user", "content": prompt_text}],
        max_tokens=1024,
    )
    latency_ms = int((time.perf_counter() - start) * 1000)
    text = response.choices[0].message.content or ""
    tokens = (response.usage.prompt_tokens + response.usage.completion_tokens) if response.usage else 0
    return LLMResponse(text=text, latency_ms=latency_ms, tokens_used=tokens)
```

- [ ] **Step 2: Commit**

```bash
git add backend/eval_harness/llm_client.py
git commit -m "feat: add LLM client abstraction with mock, anthropic, and openai providers"
```

---

## Task 4: Run Execution Engine

**Files:**
- Create: `backend/eval_harness/runner.py`

- [ ] **Step 1: Implement the async runner**

```python
# backend/eval_harness/runner.py
from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from .database import SessionLocal
from .llm_client import generate
from .metrics import score as compute_score
from .models import EvalRun, MetricScore, RunResult, TestPrompt

logger = logging.getLogger(__name__)


def execute_run(run_id: int) -> None:
    with SessionLocal() as db:
        run = db.get(EvalRun, run_id)
        if not run:
            logger.error(f"Run {run_id} not found")
            return

        run.status = "running"
        db.commit()

        try:
            prompts = db.query(TestPrompt).filter(TestPrompt.suite_id == run.suite_id).all()
            metrics_requested = run.metrics_requested or []

            for prompt in prompts:
                response = generate(prompt.prompt_text, run.model.name)

                result = RunResult(
                    run_id=run.id,
                    prompt_id=prompt.id,
                    model_output=response.text,
                    latency_ms=response.latency_ms,
                    tokens_used=response.tokens_used,
                )
                db.add(result)
                db.flush()

                for metric_name in metrics_requested:
                    metric_result = compute_score(
                        metric_name=metric_name,
                        model_output=response.text,
                        reference_output=prompt.reference_output,
                        latency_ms=response.latency_ms,
                        prompt_text=prompt.prompt_text,
                    )
                    db.add(MetricScore(
                        result_id=result.id,
                        metric_name=metric_name,
                        score=metric_result.score,
                        details=metric_result.details,
                    ))

            run.status = "complete"
            run.completed_at = datetime.now(timezone.utc)
            db.commit()

        except Exception as e:
            logger.exception(f"Run {run_id} failed: {e}")
            run.status = "failed"
            run.completed_at = datetime.now(timezone.utc)
            db.commit()
```

- [ ] **Step 2: Commit**

```bash
git add backend/eval_harness/runner.py
git commit -m "feat: add run execution engine with per-prompt LLM calls and metric scoring"
```

---

## Task 5: FastAPI Routes — Suites & Models

**Files:**
- Create: `backend/eval_harness/routes/__init__.py`
- Create: `backend/eval_harness/routes/suites.py`
- Create: `backend/eval_harness/routes/models.py`

- [ ] **Step 1: Create routes package**

```python
# backend/eval_harness/routes/__init__.py
```

- [ ] **Step 2: Implement suite routes**

```python
# backend/eval_harness/routes/suites.py
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import EvalSuite, TestPrompt
from ..schemas import EvalSuiteCreate, EvalSuiteDetail, EvalSuiteOut, TestPromptCreate, TestPromptOut

router = APIRouter(prefix="/api/suites", tags=["suites"])


@router.get("", response_model=list[EvalSuiteOut])
def list_suites(db: Session = Depends(get_db)):
    return db.query(EvalSuite).order_by(EvalSuite.created_at.desc()).all()


@router.get("/{suite_id}", response_model=EvalSuiteDetail)
def get_suite(suite_id: int, db: Session = Depends(get_db)):
    suite = db.get(EvalSuite, suite_id)
    if not suite:
        raise HTTPException(status_code=404, detail="Suite not found")
    return suite


@router.post("", response_model=EvalSuiteOut, status_code=201)
def create_suite(body: EvalSuiteCreate, db: Session = Depends(get_db)):
    suite = EvalSuite(name=body.name, description=body.description)
    db.add(suite)
    db.commit()
    db.refresh(suite)
    return suite


@router.post("/{suite_id}/prompts", response_model=TestPromptOut, status_code=201)
def add_prompt(suite_id: int, body: TestPromptCreate, db: Session = Depends(get_db)):
    suite = db.get(EvalSuite, suite_id)
    if not suite:
        raise HTTPException(status_code=404, detail="Suite not found")
    prompt = TestPrompt(
        suite_id=suite_id,
        prompt_text=body.prompt_text,
        reference_output=body.reference_output,
        category=body.category,
    )
    db.add(prompt)
    db.commit()
    db.refresh(prompt)
    return prompt
```

- [ ] **Step 3: Implement model routes**

```python
# backend/eval_harness/routes/models.py
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Model
from ..schemas import ModelCreate, ModelOut

router = APIRouter(prefix="/api/models", tags=["models"])


@router.get("", response_model=list[ModelOut])
def list_models(db: Session = Depends(get_db)):
    return db.query(Model).order_by(Model.created_at.desc()).all()


@router.post("", response_model=ModelOut, status_code=201)
def create_model(body: ModelCreate, db: Session = Depends(get_db)):
    model = Model(name=body.name, provider=body.provider, model_version=body.model_version)
    db.add(model)
    db.commit()
    db.refresh(model)
    return model
```

- [ ] **Step 4: Commit**

```bash
git add backend/eval_harness/routes/
git commit -m "feat: add API routes for suites and models (CRUD)"
```

---

## Task 6: FastAPI Routes — Runs

**Files:**
- Create: `backend/eval_harness/routes/runs.py`

- [ ] **Step 1: Implement run routes**

```python
# backend/eval_harness/routes/runs.py
from __future__ import annotations

import threading

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload

from ..database import get_db
from ..models import EvalRun, RunResult, TestPrompt
from ..runner import execute_run
from ..schemas import EvalRunCreate, EvalRunDetail, EvalRunOut, RunStatusOut

router = APIRouter(prefix="/api/runs", tags=["runs"])


@router.get("", response_model=list[EvalRunOut])
def list_runs(
    suite_id: int | None = Query(None),
    model_id: int | None = Query(None),
    db: Session = Depends(get_db),
):
    q = db.query(EvalRun)
    if suite_id:
        q = q.filter(EvalRun.suite_id == suite_id)
    if model_id:
        q = q.filter(EvalRun.model_id == model_id)
    return q.order_by(EvalRun.started_at.desc()).all()


@router.get("/{run_id}", response_model=EvalRunDetail)
def get_run(run_id: int, db: Session = Depends(get_db)):
    run = (
        db.query(EvalRun)
        .options(
            joinedload(EvalRun.results).joinedload(RunResult.scores),
            joinedload(EvalRun.results).joinedload(RunResult.prompt),
            joinedload(EvalRun.suite),
            joinedload(EvalRun.model),
        )
        .filter(EvalRun.id == run_id)
        .first()
    )
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    return run


@router.post("", response_model=EvalRunOut, status_code=201)
def start_run(body: EvalRunCreate, db: Session = Depends(get_db)):
    run = EvalRun(
        suite_id=body.suite_id,
        model_id=body.model_id,
        status="pending",
        notes=body.notes,
        metrics_requested=body.metrics,
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    thread = threading.Thread(target=execute_run, args=(run.id,), daemon=True)
    thread.start()

    return run


@router.get("/{run_id}/status", response_model=RunStatusOut)
def run_status(run_id: int, db: Session = Depends(get_db)):
    run = db.get(EvalRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    total = db.query(TestPrompt).filter(TestPrompt.suite_id == run.suite_id).count()
    completed = db.query(RunResult).filter(RunResult.run_id == run_id).count()
    progress = completed / total if total > 0 else 0.0
    return RunStatusOut(
        id=run.id,
        status=run.status,
        progress=round(progress, 2),
        completed_prompts=completed,
        total_prompts=total,
    )
```

- [ ] **Step 2: Commit**

```bash
git add backend/eval_harness/routes/runs.py
git commit -m "feat: add eval run endpoints with async execution via background thread"
```

---

## Task 7: FastAPI Routes — Comparisons & Regressions

**Files:**
- Create: `backend/eval_harness/routes/comparisons.py`

- [ ] **Step 1: Implement comparison and regression routes**

```python
# backend/eval_harness/routes/comparisons.py
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import EvalRun, EvalSuite, MetricScore, Model, RunResult
from ..schemas import (
    MetricAggregate,
    ModelHistory,
    ModelOnSuiteAggregate,
    ModelTrend,
    Regression,
    RegressionReport,
    SuiteComparison,
    TrendPoint,
)

router = APIRouter(tags=["comparisons"])


@router.get("/api/comparisons/by-suite/{suite_id}", response_model=SuiteComparison)
def compare_by_suite(suite_id: int, db: Session = Depends(get_db)):
    suite = db.get(EvalSuite, suite_id)
    if not suite:
        raise HTTPException(status_code=404, detail="Suite not found")

    models = db.query(Model).all()
    model_aggregates = []

    for model in models:
        latest_run = (
            db.query(EvalRun)
            .filter(EvalRun.suite_id == suite_id, EvalRun.model_id == model.id, EvalRun.status == "complete")
            .order_by(EvalRun.started_at.desc())
            .first()
        )
        if not latest_run:
            continue

        metrics_data = (
            db.query(MetricScore.metric_name, func.avg(MetricScore.score), func.count())
            .join(RunResult, RunResult.id == MetricScore.result_id)
            .filter(RunResult.run_id == latest_run.id)
            .group_by(MetricScore.metric_name)
            .all()
        )

        metric_aggs = [
            MetricAggregate(metric_name=name, avg_score=round(avg, 4), count=cnt)
            for name, avg, cnt in metrics_data
        ]

        model_aggregates.append(ModelOnSuiteAggregate(
            model_id=model.id,
            model_name=model.name,
            run_id=latest_run.id,
            started_at=latest_run.started_at,
            metrics=metric_aggs,
        ))

    return SuiteComparison(suite_id=suite.id, suite_name=suite.name, models=model_aggregates)


@router.get("/api/comparisons/by-model/{model_id}", response_model=ModelHistory)
def compare_by_model(model_id: int, db: Session = Depends(get_db)):
    model = db.get(Model, model_id)
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")

    suites = db.query(EvalSuite).all()
    trends = []

    for suite in suites:
        runs = (
            db.query(EvalRun)
            .filter(EvalRun.suite_id == suite.id, EvalRun.model_id == model_id, EvalRun.status == "complete")
            .order_by(EvalRun.started_at)
            .all()
        )
        if not runs:
            continue

        points = []
        for run in runs:
            metrics_data = (
                db.query(MetricScore.metric_name, func.avg(MetricScore.score))
                .join(RunResult, RunResult.id == MetricScore.result_id)
                .filter(RunResult.run_id == run.id)
                .group_by(MetricScore.metric_name)
                .all()
            )
            for name, avg in metrics_data:
                points.append(TrendPoint(
                    run_id=run.id,
                    started_at=run.started_at,
                    metric_name=name,
                    avg_score=round(avg, 4),
                ))

        trends.append(ModelTrend(
            model_id=model.id,
            model_name=model.name,
            suite_id=suite.id,
            suite_name=suite.name,
            points=points,
        ))

    return ModelHistory(model_id=model.id, model_name=model.name, trends=trends)


@router.post("/api/regressions/detect", response_model=RegressionReport)
def detect_regressions(threshold: float = 0.10, db: Session = Depends(get_db)):
    regressions = []
    models = db.query(Model).all()
    suites = db.query(EvalSuite).all()

    for model in models:
        for suite in suites:
            runs = (
                db.query(EvalRun)
                .filter(EvalRun.suite_id == suite.id, EvalRun.model_id == model.id, EvalRun.status == "complete")
                .order_by(EvalRun.started_at.desc())
                .limit(2)
                .all()
            )
            if len(runs) < 2:
                continue

            current_run, previous_run = runs[0], runs[1]

            for run_obj, label in [(current_run, "current"), (previous_run, "previous")]:
                pass  # just ensuring they exist

            current_scores = (
                db.query(MetricScore.metric_name, func.avg(MetricScore.score))
                .join(RunResult, RunResult.id == MetricScore.result_id)
                .filter(RunResult.run_id == current_run.id)
                .group_by(MetricScore.metric_name)
                .all()
            )
            previous_scores = (
                db.query(MetricScore.metric_name, func.avg(MetricScore.score))
                .join(RunResult, RunResult.id == MetricScore.result_id)
                .filter(RunResult.run_id == previous_run.id)
                .group_by(MetricScore.metric_name)
                .all()
            )

            prev_map = {name: avg for name, avg in previous_scores}
            for metric_name, current_avg in current_scores:
                prev_avg = prev_map.get(metric_name)
                if prev_avg is None:
                    continue
                delta = current_avg - prev_avg
                if delta < -threshold:
                    regressions.append(Regression(
                        model_id=model.id,
                        model_name=model.name,
                        suite_id=suite.id,
                        suite_name=suite.name,
                        metric_name=metric_name,
                        previous_score=round(prev_avg, 4),
                        current_score=round(current_avg, 4),
                        delta=round(delta, 4),
                        previous_run_id=previous_run.id,
                        current_run_id=current_run.id,
                    ))

    return RegressionReport(threshold=threshold, regressions=regressions)
```

- [ ] **Step 2: Commit**

```bash
git add backend/eval_harness/routes/comparisons.py
git commit -m "feat: add comparison-by-suite, comparison-by-model, and regression detection endpoints"
```

---

## Task 8: FastAPI Main App

**Files:**
- Create: `backend/eval_harness/main.py`

- [ ] **Step 1: Implement the main FastAPI app**

```python
# backend/eval_harness/main.py
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .database import Base, engine
from .routes import comparisons, models, runs, suites


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    if settings.auto_seed:
        from .seed import seed_database
        seed_database()
    yield


app = FastAPI(
    title="LLM Eval Harness",
    description="Systematically evaluate LLM outputs across models, prompts, and metrics.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(suites.router)
app.include_router(models.router)
app.include_router(runs.router)
app.include_router(comparisons.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}
```

- [ ] **Step 2: Commit**

```bash
git add backend/eval_harness/main.py
git commit -m "feat: add FastAPI app with lifespan, CORS, and router registration"
```

---

## Task 9: CLI

**Files:**
- Create: `backend/eval_harness/cli.py`

- [ ] **Step 1: Implement the Typer CLI**

```python
# backend/eval_harness/cli.py
from __future__ import annotations

import subprocess
import sys

import httpx
import typer
from rich.console import Console
from rich.table import Table

from .config import settings

app = typer.Typer(name="eval-harness", help="LLM Evaluation Harness CLI")
console = Console()

suites_app = typer.Typer(help="Manage eval suites")
models_app = typer.Typer(help="Manage models")
prompts_app = typer.Typer(help="Manage prompts")

app.add_typer(suites_app, name="suites")
app.add_typer(models_app, name="models")
app.add_typer(prompts_app, name="prompts")


def _api(method: str, path: str, **kwargs) -> dict | list:
    url = f"{settings.api_base}{path}"
    resp = httpx.request(method, url, **kwargs)
    if resp.status_code >= 400:
        console.print(f"[red]Error {resp.status_code}:[/red] {resp.text}")
        raise typer.Exit(1)
    return resp.json()


# ---------- Suites ----------


@suites_app.command("list")
def suites_list():
    """List all eval suites."""
    data = _api("GET", "/api/suites")
    table = Table(title="Eval Suites")
    table.add_column("ID", style="cyan")
    table.add_column("Name", style="bold")
    table.add_column("Description")
    for s in data:
        table.add_row(str(s["id"]), s["name"], s["description"][:60])
    console.print(table)


@suites_app.command("create")
def suites_create(name: str = typer.Option(...), description: str = typer.Option("")):
    """Create a new eval suite."""
    data = _api("POST", "/api/suites", json={"name": name, "description": description})
    console.print(f"[green]Created suite:[/green] {data['name']} (id={data['id']})")


# ---------- Prompts ----------


@prompts_app.command("add")
def prompts_add(
    suite: str = typer.Option(..., help="Suite name or ID"),
    prompt: str = typer.Option(...),
    reference: str | None = typer.Option(None),
    category: str = typer.Option("general"),
):
    """Add a prompt to a suite."""
    suites_data = _api("GET", "/api/suites")
    suite_id = None
    for s in suites_data:
        if s["name"] == suite or str(s["id"]) == suite:
            suite_id = s["id"]
            break
    if not suite_id:
        console.print(f"[red]Suite '{suite}' not found[/red]")
        raise typer.Exit(1)
    data = _api("POST", f"/api/suites/{suite_id}/prompts", json={
        "prompt_text": prompt,
        "reference_output": reference,
        "category": category,
    })
    console.print(f"[green]Added prompt[/green] (id={data['id']}) to suite {suite_id}")


# ---------- Models ----------


@models_app.command("list")
def models_list():
    """List all registered models."""
    data = _api("GET", "/api/models")
    table = Table(title="Models")
    table.add_column("ID", style="cyan")
    table.add_column("Name", style="bold")
    table.add_column("Provider")
    table.add_column("Version")
    for m in data:
        table.add_row(str(m["id"]), m["name"], m["provider"], m["model_version"])
    console.print(table)


@models_app.command("add")
def models_add(
    name: str = typer.Option(...),
    provider: str = typer.Option(...),
    model_version: str = typer.Option(""),
):
    """Register a new model."""
    data = _api("POST", "/api/models", json={"name": name, "provider": provider, "model_version": model_version})
    console.print(f"[green]Registered model:[/green] {data['name']} (id={data['id']})")


# ---------- Run ----------


@app.command("run")
def run_eval(
    suite: str = typer.Option(..., help="Suite name or ID"),
    model: str = typer.Option(..., help="Model name or ID"),
    metrics: str = typer.Option("exact_match,token_overlap,length_ratio,latency_score", help="Comma-separated metrics"),
):
    """Start a new evaluation run."""
    suites_data = _api("GET", "/api/suites")
    suite_id = None
    for s in suites_data:
        if s["name"] == suite or str(s["id"]) == suite:
            suite_id = s["id"]
            break
    if not suite_id:
        console.print(f"[red]Suite '{suite}' not found[/red]")
        raise typer.Exit(1)

    models_data = _api("GET", "/api/models")
    model_id = None
    for m in models_data:
        if m["name"] == model or str(m["id"]) == model:
            model_id = m["id"]
            break
    if not model_id:
        console.print(f"[red]Model '{model}' not found[/red]")
        raise typer.Exit(1)

    metric_list = [m.strip() for m in metrics.split(",")]
    data = _api("POST", "/api/runs", json={"suite_id": suite_id, "model_id": model_id, "metrics": metric_list})
    console.print(f"[green]Started run[/green] id={data['id']} status={data['status']}")
    console.print("Poll status with: eval-harness results --run " + str(data["id"]))


@app.command("results")
def results(run_id: int = typer.Option(..., "--run")):
    """Show results for a completed run."""
    data = _api("GET", f"/api/runs/{run_id}")
    console.print(f"[bold]Run {data['id']}[/bold] — status: {data['status']}")
    if data.get("suite"):
        console.print(f"  Suite: {data['suite']['name']}")
    if data.get("model"):
        console.print(f"  Model: {data['model']['name']}")

    table = Table(title="Results")
    table.add_column("Prompt (excerpt)")
    table.add_column("Output (excerpt)")
    table.add_column("Latency")
    table.add_column("Scores")
    for r in data.get("results", []):
        prompt_text = r.get("prompt", {}).get("prompt_text", "")[:40]
        output_text = r["model_output"][:40]
        scores_str = ", ".join(f"{s['metric_name']}={s['score']:.2f}" for s in r.get("scores", []))
        table.add_row(prompt_text, output_text, f"{r['latency_ms']}ms", scores_str)
    console.print(table)


@app.command("compare")
def compare(suite: str = typer.Option(..., help="Suite name or ID")):
    """Compare all models on a suite."""
    suites_data = _api("GET", "/api/suites")
    suite_id = None
    for s in suites_data:
        if s["name"] == suite or str(s["id"]) == suite:
            suite_id = s["id"]
            break
    if not suite_id:
        console.print(f"[red]Suite '{suite}' not found[/red]")
        raise typer.Exit(1)

    data = _api("GET", f"/api/comparisons/by-suite/{suite_id}")
    console.print(f"[bold]Suite: {data['suite_name']}[/bold]")
    table = Table()
    table.add_column("Model", style="bold")
    table.add_column("Run ID")
    table.add_column("Metrics")
    for m in data.get("models", []):
        metrics_str = ", ".join(f"{a['metric_name']}={a['avg_score']:.3f}" for a in m["metrics"])
        table.add_row(m["model_name"], str(m["run_id"]), metrics_str)
    console.print(table)


@app.command("regressions")
def regressions():
    """Detect regressions in recent runs."""
    data = _api("POST", "/api/regressions/detect")
    if not data["regressions"]:
        console.print("[green]No regressions detected.[/green]")
        return
    table = Table(title=f"Regressions (threshold={data['threshold']})")
    table.add_column("Model")
    table.add_column("Suite")
    table.add_column("Metric")
    table.add_column("Previous")
    table.add_column("Current")
    table.add_column("Delta", style="red")
    for r in data["regressions"]:
        table.add_row(
            r["model_name"], r["suite_name"], r["metric_name"],
            f"{r['previous_score']:.3f}", f"{r['current_score']:.3f}", f"{r['delta']:+.3f}",
        )
    console.print(table)


@app.command("serve")
def serve():
    """Start the FastAPI backend server."""
    console.print("[bold]Starting eval-harness server on http://0.0.0.0:8000[/bold]")
    subprocess.run([sys.executable, "-m", "uvicorn", "eval_harness.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"])
```

- [ ] **Step 2: Commit**

```bash
git add backend/eval_harness/cli.py
git commit -m "feat: add Typer CLI with suites, models, prompts, run, compare, regressions commands"
```

---

## Task 10: Frontend Scaffolding

**Files:**
- Create: `frontend/Dockerfile`
- Create: `frontend/package.json`
- Create: `frontend/tsconfig.json`
- Create: `frontend/tailwind.config.js`
- Create: `frontend/postcss.config.js`
- Create: `frontend/vite.config.ts`
- Create: `frontend/index.html`
- Create: `frontend/src/main.tsx`

- [ ] **Step 1: Create frontend Dockerfile**

```dockerfile
# frontend/Dockerfile
FROM node:20-alpine

WORKDIR /app

COPY package.json package-lock.json* ./
RUN npm install

COPY . .

EXPOSE 3000

CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0", "--port", "3000"]
```

- [ ] **Step 2: Create package.json**

```json
{
  "name": "eval-harness-frontend",
  "private": true,
  "version": "0.1.0",
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "tsc && vite build",
    "preview": "vite preview"
  },
  "dependencies": {
    "react": "^18.3.1",
    "react-dom": "^18.3.1",
    "react-router-dom": "^6.23.1",
    "recharts": "^2.12.7"
  },
  "devDependencies": {
    "@types/react": "^18.3.3",
    "@types/react-dom": "^18.3.0",
    "@vitejs/plugin-react": "^4.3.0",
    "autoprefixer": "^10.4.19",
    "postcss": "^8.4.38",
    "tailwindcss": "^3.4.4",
    "typescript": "^5.4.5",
    "vite": "^5.2.13"
  }
}
```

- [ ] **Step 3: Create tsconfig.json**

```json
{
  "compilerOptions": {
    "target": "ES2020",
    "useDefineForClassFields": true,
    "lib": ["ES2020", "DOM", "DOM.Iterable"],
    "module": "ESNext",
    "skipLibCheck": true,
    "moduleResolution": "bundler",
    "allowImportingTsExtensions": true,
    "resolveJsonModule": true,
    "isolatedModules": true,
    "noEmit": true,
    "jsx": "react-jsx",
    "strict": true,
    "noUnusedLocals": true,
    "noUnusedParameters": true,
    "noFallthroughCasesInSwitch": true
  },
  "include": ["src"]
}
```

- [ ] **Step 4: Create tailwind + postcss configs**

```javascript
// frontend/tailwind.config.js
/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: { extend: {} },
  plugins: [],
}
```

```javascript
// frontend/postcss.config.js
export default {
  plugins: {
    tailwindcss: {},
    autoprefixer: {},
  },
}
```

- [ ] **Step 5: Create vite.config.ts**

```typescript
// frontend/vite.config.ts
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
})
```

- [ ] **Step 6: Create index.html**

```html
<!-- frontend/index.html -->
<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>LLM Eval Harness</title>
  </head>
  <body class="bg-gray-50 text-gray-900 min-h-screen">
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
  </body>
</html>
```

- [ ] **Step 7: Create src/main.tsx**

```tsx
// frontend/src/main.tsx
import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import App from './App'
import './index.css'

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </React.StrictMode>,
)
```

Create `frontend/src/index.css`:

```css
/* frontend/src/index.css */
@tailwind base;
@tailwind components;
@tailwind utilities;
```

- [ ] **Step 8: Commit**

```bash
git add frontend/
git commit -m "feat: scaffold frontend with Vite, React, TypeScript, Tailwind"
```

---

## Task 11: Frontend Types & API Client

**Files:**
- Create: `frontend/src/types.ts`
- Create: `frontend/src/api.ts`

- [ ] **Step 1: Create TypeScript interfaces**

```typescript
// frontend/src/types.ts
export interface EvalSuite {
  id: number
  name: string
  description: string
  created_at: string
}

export interface TestPrompt {
  id: number
  suite_id: number
  prompt_text: string
  reference_output: string | null
  category: string
  created_at: string
}

export interface EvalSuiteDetail extends EvalSuite {
  prompts: TestPrompt[]
}

export interface Model {
  id: number
  name: string
  provider: string
  model_version: string
  created_at: string
}

export interface MetricScore {
  id: number
  metric_name: string
  score: number
  details: Record<string, unknown> | null
}

export interface RunResult {
  id: number
  prompt_id: number
  model_output: string
  latency_ms: number
  tokens_used: number
  scores: MetricScore[]
  prompt: TestPrompt | null
}

export interface EvalRun {
  id: number
  suite_id: number
  model_id: number
  started_at: string
  completed_at: string | null
  status: string
  notes: string
  metrics_requested: string[] | null
}

export interface EvalRunDetail extends EvalRun {
  results: RunResult[]
  suite: EvalSuite | null
  model: Model | null
}

export interface RunStatus {
  id: number
  status: string
  progress: number
  completed_prompts: number
  total_prompts: number
}

export interface MetricAggregate {
  metric_name: string
  avg_score: number
  count: number
}

export interface ModelOnSuiteAggregate {
  model_id: number
  model_name: string
  run_id: number
  started_at: string
  metrics: MetricAggregate[]
}

export interface SuiteComparison {
  suite_id: number
  suite_name: string
  models: ModelOnSuiteAggregate[]
}

export interface TrendPoint {
  run_id: number
  started_at: string
  metric_name: string
  avg_score: number
}

export interface ModelTrend {
  model_id: number
  model_name: string
  suite_id: number
  suite_name: string
  points: TrendPoint[]
}

export interface ModelHistory {
  model_id: number
  model_name: string
  trends: ModelTrend[]
}

export interface Regression {
  model_id: number
  model_name: string
  suite_id: number
  suite_name: string
  metric_name: string
  previous_score: number
  current_score: number
  delta: number
  previous_run_id: number
  current_run_id: number
}

export interface RegressionReport {
  threshold: number
  regressions: Regression[]
}
```

- [ ] **Step 2: Create API client**

```typescript
// frontend/src/api.ts
const BASE = '/api'

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const opts: RequestInit = {
    method,
    headers: { 'Content-Type': 'application/json' },
  }
  if (body) opts.body = JSON.stringify(body)
  const res = await fetch(`${BASE}${path}`, opts)
  if (!res.ok) throw new Error(`${res.status}: ${await res.text()}`)
  return res.json()
}

import type {
  EvalSuite,
  EvalSuiteDetail,
  Model,
  EvalRun,
  EvalRunDetail,
  RunStatus,
  SuiteComparison,
  ModelHistory,
  RegressionReport,
} from './types'

export const api = {
  suites: {
    list: () => request<EvalSuite[]>('GET', '/suites'),
    get: (id: number) => request<EvalSuiteDetail>('GET', `/suites/${id}`),
    create: (name: string, description: string) =>
      request<EvalSuite>('POST', '/suites', { name, description }),
    addPrompt: (suiteId: number, prompt_text: string, reference_output?: string, category?: string) =>
      request('POST', `/suites/${suiteId}/prompts`, { prompt_text, reference_output, category }),
  },
  models: {
    list: () => request<Model[]>('GET', '/models'),
    create: (name: string, provider: string, model_version?: string) =>
      request<Model>('POST', '/models', { name, provider, model_version }),
  },
  runs: {
    list: (params?: { suite_id?: number; model_id?: number }) => {
      const qs = new URLSearchParams()
      if (params?.suite_id) qs.set('suite_id', String(params.suite_id))
      if (params?.model_id) qs.set('model_id', String(params.model_id))
      const q = qs.toString()
      return request<EvalRun[]>('GET', `/runs${q ? '?' + q : ''}`)
    },
    get: (id: number) => request<EvalRunDetail>('GET', `/runs/${id}`),
    start: (suite_id: number, model_id: number, metrics: string[]) =>
      request<EvalRun>('POST', '/runs', { suite_id, model_id, metrics }),
    status: (id: number) => request<RunStatus>('GET', `/runs/${id}/status`),
  },
  comparisons: {
    bySuite: (suiteId: number) => request<SuiteComparison>('GET', `/comparisons/by-suite/${suiteId}`),
    byModel: (modelId: number) => request<ModelHistory>('GET', `/comparisons/by-model/${modelId}`),
  },
  regressions: {
    detect: () => request<RegressionReport>('POST', '/regressions/detect'),
  },
}
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/types.ts frontend/src/api.ts
git commit -m "feat: add TypeScript types and API client matching backend schemas"
```

---

## Task 12: Frontend App Shell & Components

**Files:**
- Create: `frontend/src/App.tsx`
- Create: `frontend/src/components/Navbar.tsx`
- Create: `frontend/src/components/StatusBadge.tsx`
- Create: `frontend/src/components/LoadingSpinner.tsx`

- [ ] **Step 1: Create shared components**

```tsx
// frontend/src/components/LoadingSpinner.tsx
export default function LoadingSpinner() {
  return (
    <div className="flex items-center justify-center p-8">
      <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-indigo-600" />
    </div>
  )
}
```

```tsx
// frontend/src/components/StatusBadge.tsx
const colors: Record<string, string> = {
  complete: 'bg-green-100 text-green-800',
  running: 'bg-blue-100 text-blue-800',
  pending: 'bg-yellow-100 text-yellow-800',
  failed: 'bg-red-100 text-red-800',
}

export default function StatusBadge({ status }: { status: string }) {
  return (
    <span className={`px-2 py-0.5 rounded text-xs font-medium ${colors[status] || 'bg-gray-100 text-gray-800'}`}>
      {status}
    </span>
  )
}
```

```tsx
// frontend/src/components/Navbar.tsx
import { Link, useLocation } from 'react-router-dom'

const links = [
  { to: '/', label: 'Dashboard' },
  { to: '/suites', label: 'Suites' },
  { to: '/compare', label: 'Compare' },
  { to: '/trends', label: 'Trends' },
]

export default function Navbar() {
  const { pathname } = useLocation()
  return (
    <nav className="bg-white border-b border-gray-200 px-6 py-3 flex items-center gap-8">
      <span className="font-bold text-lg text-indigo-700">Eval Harness</span>
      <div className="flex gap-4">
        {links.map(({ to, label }) => (
          <Link
            key={to}
            to={to}
            className={`text-sm font-medium ${
              pathname === to ? 'text-indigo-600 border-b-2 border-indigo-600' : 'text-gray-600 hover:text-gray-900'
            }`}
          >
            {label}
          </Link>
        ))}
      </div>
    </nav>
  )
}
```

- [ ] **Step 2: Create App.tsx with routes**

```tsx
// frontend/src/App.tsx
import { Routes, Route } from 'react-router-dom'
import Navbar from './components/Navbar'
import Dashboard from './pages/Dashboard'
import Suites from './pages/Suites'
import SuiteDetail from './pages/SuiteDetail'
import RunDetail from './pages/RunDetail'
import Compare from './pages/Compare'
import Trends from './pages/Trends'

export default function App() {
  return (
    <div className="min-h-screen bg-gray-50">
      <Navbar />
      <main className="max-w-7xl mx-auto px-6 py-8">
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/suites" element={<Suites />} />
          <Route path="/suites/:id" element={<SuiteDetail />} />
          <Route path="/runs/:id" element={<RunDetail />} />
          <Route path="/compare" element={<Compare />} />
          <Route path="/trends" element={<Trends />} />
        </Routes>
      </main>
    </div>
  )
}
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/App.tsx frontend/src/components/
git commit -m "feat: add app shell with navbar, routing, and shared components"
```

---

## Task 13: Dashboard Page

**Files:**
- Create: `frontend/src/pages/Dashboard.tsx`

- [ ] **Step 1: Implement Dashboard**

```tsx
// frontend/src/pages/Dashboard.tsx
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import type { EvalRun, EvalSuite, Model, Regression } from '../types'
import StatusBadge from '../components/StatusBadge'
import LoadingSpinner from '../components/LoadingSpinner'

export default function Dashboard() {
  const [suites, setSuites] = useState<EvalSuite[]>([])
  const [models, setModels] = useState<Model[]>([])
  const [runs, setRuns] = useState<EvalRun[]>([])
  const [regressions, setRegressions] = useState<Regression[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.all([
      api.suites.list(),
      api.models.list(),
      api.runs.list(),
      api.regressions.detect(),
    ]).then(([s, m, r, reg]) => {
      setSuites(s)
      setModels(m)
      setRuns(r)
      setRegressions(reg.regressions)
      setLoading(false)
    })
  }, [])

  if (loading) return <LoadingSpinner />

  const recentRuns = runs.slice(0, 10)

  return (
    <div className="space-y-8">
      <h1 className="text-2xl font-bold">Dashboard</h1>

      {/* Summary cards */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <Card label="Total Suites" value={suites.length} />
        <Card label="Total Models" value={models.length} />
        <Card label="Total Runs" value={runs.length} />
        <Card label="Regressions" value={regressions.length} color={regressions.length > 0 ? 'red' : 'green'} />
      </div>

      {/* Recent Runs */}
      <section>
        <h2 className="text-lg font-semibold mb-3">Recent Runs</h2>
        <div className="bg-white rounded-lg shadow overflow-hidden">
          <table className="w-full text-sm">
            <thead className="bg-gray-50 text-left">
              <tr>
                <th className="px-4 py-2">ID</th>
                <th className="px-4 py-2">Suite</th>
                <th className="px-4 py-2">Model</th>
                <th className="px-4 py-2">Status</th>
                <th className="px-4 py-2">Started</th>
              </tr>
            </thead>
            <tbody>
              {recentRuns.map(run => (
                <tr key={run.id} className="border-t hover:bg-gray-50">
                  <td className="px-4 py-2">
                    <Link to={`/runs/${run.id}`} className="text-indigo-600 hover:underline">
                      #{run.id}
                    </Link>
                  </td>
                  <td className="px-4 py-2">{suites.find(s => s.id === run.suite_id)?.name || run.suite_id}</td>
                  <td className="px-4 py-2">{models.find(m => m.id === run.model_id)?.name || run.model_id}</td>
                  <td className="px-4 py-2"><StatusBadge status={run.status} /></td>
                  <td className="px-4 py-2">{new Date(run.started_at).toLocaleDateString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Regressions */}
      {regressions.length > 0 && (
        <section>
          <h2 className="text-lg font-semibold mb-3 text-red-700">Regressions Detected</h2>
          <div className="bg-white rounded-lg shadow overflow-hidden">
            <table className="w-full text-sm">
              <thead className="bg-red-50 text-left">
                <tr>
                  <th className="px-4 py-2">Model</th>
                  <th className="px-4 py-2">Suite</th>
                  <th className="px-4 py-2">Metric</th>
                  <th className="px-4 py-2">Delta</th>
                </tr>
              </thead>
              <tbody>
                {regressions.map((r, i) => (
                  <tr key={i} className="border-t">
                    <td className="px-4 py-2">{r.model_name}</td>
                    <td className="px-4 py-2">{r.suite_name}</td>
                    <td className="px-4 py-2">{r.metric_name}</td>
                    <td className="px-4 py-2 text-red-600 font-medium">{r.delta.toFixed(3)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  )
}

function Card({ label, value, color = 'indigo' }: { label: string; value: number; color?: string }) {
  const colorMap: Record<string, string> = {
    indigo: 'text-indigo-600',
    red: 'text-red-600',
    green: 'text-green-600',
  }
  return (
    <div className="bg-white rounded-lg shadow p-4">
      <div className="text-sm text-gray-500">{label}</div>
      <div className={`text-2xl font-bold ${colorMap[color]}`}>{value}</div>
    </div>
  )
}
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/pages/Dashboard.tsx
git commit -m "feat: add Dashboard page with summary cards, recent runs, and regressions"
```

---

## Task 14: Suites & Suite Detail Pages

**Files:**
- Create: `frontend/src/pages/Suites.tsx`
- Create: `frontend/src/pages/SuiteDetail.tsx`

- [ ] **Step 1: Implement Suites list page**

```tsx
// frontend/src/pages/Suites.tsx
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import type { EvalSuite } from '../types'
import LoadingSpinner from '../components/LoadingSpinner'

export default function Suites() {
  const [suites, setSuites] = useState<EvalSuite[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    api.suites.list().then(data => { setSuites(data); setLoading(false) })
  }, [])

  if (loading) return <LoadingSpinner />

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Eval Suites</h1>
      <div className="grid gap-4">
        {suites.map(suite => (
          <Link
            key={suite.id}
            to={`/suites/${suite.id}`}
            className="bg-white rounded-lg shadow p-4 hover:ring-2 hover:ring-indigo-200 transition"
          >
            <div className="font-semibold text-indigo-700">{suite.name}</div>
            <div className="text-sm text-gray-500 mt-1">{suite.description}</div>
          </Link>
        ))}
      </div>
    </div>
  )
}
```

- [ ] **Step 2: Implement Suite Detail page**

```tsx
// frontend/src/pages/SuiteDetail.tsx
import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts'
import { api } from '../api'
import type { EvalSuiteDetail, SuiteComparison } from '../types'
import LoadingSpinner from '../components/LoadingSpinner'

export default function SuiteDetail() {
  const { id } = useParams<{ id: string }>()
  const [suite, setSuite] = useState<EvalSuiteDetail | null>(null)
  const [comparison, setComparison] = useState<SuiteComparison | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (!id) return
    const suiteId = Number(id)
    Promise.all([
      api.suites.get(suiteId),
      api.comparisons.bySuite(suiteId),
    ]).then(([s, c]) => {
      setSuite(s)
      setComparison(c)
      setLoading(false)
    })
  }, [id])

  if (loading || !suite) return <LoadingSpinner />

  const chartData = comparison?.models.map(m => {
    const row: Record<string, unknown> = { model: m.model_name }
    m.metrics.forEach(metric => { row[metric.metric_name] = metric.avg_score })
    return row
  }) || []

  const metricNames = comparison?.models[0]?.metrics.map(m => m.metric_name) || []
  const colors = ['#6366f1', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6']

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold">{suite.name}</h1>
        <p className="text-gray-500 mt-1">{suite.description}</p>
        <p className="text-sm text-gray-400 mt-1">{suite.prompts.length} prompts</p>
      </div>

      {/* Comparison Chart */}
      {chartData.length > 0 && (
        <section>
          <h2 className="text-lg font-semibold mb-3">Model Comparison (Latest Runs)</h2>
          <div className="bg-white rounded-lg shadow p-4" style={{ height: 300 }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="model" />
                <YAxis domain={[0, 1]} />
                <Tooltip />
                <Legend />
                {metricNames.map((name, i) => (
                  <Bar key={name} dataKey={name} fill={colors[i % colors.length]} />
                ))}
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>
      )}

      {/* Prompts */}
      <section>
        <h2 className="text-lg font-semibold mb-3">Test Prompts</h2>
        <div className="space-y-2">
          {suite.prompts.map(prompt => (
            <details key={prompt.id} className="bg-white rounded-lg shadow p-3">
              <summary className="cursor-pointer font-medium text-sm">
                {prompt.prompt_text.slice(0, 80)}...
              </summary>
              <div className="mt-2 text-sm space-y-1">
                <div><span className="text-gray-500">Full prompt:</span> {prompt.prompt_text}</div>
                {prompt.reference_output && (
                  <div><span className="text-gray-500">Reference:</span> {prompt.reference_output}</div>
                )}
                <div><span className="text-gray-500">Category:</span> {prompt.category}</div>
              </div>
            </details>
          ))}
        </div>
      </section>
    </div>
  )
}
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/pages/Suites.tsx frontend/src/pages/SuiteDetail.tsx
git commit -m "feat: add Suites list and Suite Detail pages with comparison chart"
```

---

## Task 15: Run Detail Page

**Files:**
- Create: `frontend/src/pages/RunDetail.tsx`

- [ ] **Step 1: Implement Run Detail page**

```tsx
// frontend/src/pages/RunDetail.tsx
import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { api } from '../api'
import type { EvalRunDetail } from '../types'
import LoadingSpinner from '../components/LoadingSpinner'
import StatusBadge from '../components/StatusBadge'

export default function RunDetail() {
  const { id } = useParams<{ id: string }>()
  const [run, setRun] = useState<EvalRunDetail | null>(null)
  const [loading, setLoading] = useState(true)
  const [expandedRow, setExpandedRow] = useState<number | null>(null)

  useEffect(() => {
    if (!id) return
    api.runs.get(Number(id)).then(data => { setRun(data); setLoading(false) })
  }, [id])

  if (loading || !run) return <LoadingSpinner />

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-4">
        <h1 className="text-2xl font-bold">Run #{run.id}</h1>
        <StatusBadge status={run.status} />
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
        <div className="bg-white rounded shadow p-3">
          <div className="text-gray-500">Suite</div>
          <div className="font-medium">{run.suite?.name || run.suite_id}</div>
        </div>
        <div className="bg-white rounded shadow p-3">
          <div className="text-gray-500">Model</div>
          <div className="font-medium">{run.model?.name || run.model_id}</div>
        </div>
        <div className="bg-white rounded shadow p-3">
          <div className="text-gray-500">Started</div>
          <div className="font-medium">{new Date(run.started_at).toLocaleString()}</div>
        </div>
        <div className="bg-white rounded shadow p-3">
          <div className="text-gray-500">Completed</div>
          <div className="font-medium">{run.completed_at ? new Date(run.completed_at).toLocaleString() : '—'}</div>
        </div>
      </div>

      <div className="bg-white rounded-lg shadow overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-gray-50 text-left">
            <tr>
              <th className="px-4 py-2">Prompt</th>
              <th className="px-4 py-2">Output</th>
              <th className="px-4 py-2">Latency</th>
              {run.metrics_requested?.map(m => (
                <th key={m} className="px-4 py-2">{m}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {run.results.map(result => (
              <>
                <tr
                  key={result.id}
                  className="border-t hover:bg-gray-50 cursor-pointer"
                  onClick={() => setExpandedRow(expandedRow === result.id ? null : result.id)}
                >
                  <td className="px-4 py-2 max-w-[200px] truncate">
                    {result.prompt?.prompt_text?.slice(0, 50) || '—'}
                  </td>
                  <td className="px-4 py-2 max-w-[200px] truncate">{result.model_output.slice(0, 50)}</td>
                  <td className="px-4 py-2">{result.latency_ms}ms</td>
                  {run.metrics_requested?.map(m => {
                    const s = result.scores.find(sc => sc.metric_name === m)
                    return <td key={m} className="px-4 py-2">{s ? s.score.toFixed(3) : '—'}</td>
                  })}
                </tr>
                {expandedRow === result.id && (
                  <tr key={`${result.id}-detail`} className="bg-gray-50">
                    <td colSpan={3 + (run.metrics_requested?.length || 0)} className="px-4 py-3 text-xs space-y-2">
                      <div><strong>Full prompt:</strong> {result.prompt?.prompt_text}</div>
                      <div><strong>Full output:</strong> {result.model_output}</div>
                      {result.scores.map(s => (
                        <div key={s.id}>
                          <strong>{s.metric_name}:</strong> {s.score.toFixed(4)}
                          {s.details && <span className="text-gray-500 ml-2">{JSON.stringify(s.details)}</span>}
                        </div>
                      ))}
                    </td>
                  </tr>
                )}
              </>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/pages/RunDetail.tsx
git commit -m "feat: add Run Detail page with expandable result rows"
```

---

## Task 16: Compare Page

**Files:**
- Create: `frontend/src/pages/Compare.tsx`

- [ ] **Step 1: Implement Compare page**

```tsx
// frontend/src/pages/Compare.tsx
import { useEffect, useState } from 'react'
import { api } from '../api'
import type { EvalSuite, Model, SuiteComparison } from '../types'
import LoadingSpinner from '../components/LoadingSpinner'

export default function Compare() {
  const [suites, setSuites] = useState<EvalSuite[]>([])
  const [models, setModels] = useState<Model[]>([])
  const [selectedSuite, setSelectedSuite] = useState<number | null>(null)
  const [selectedModels, setSelectedModels] = useState<number[]>([])
  const [comparison, setComparison] = useState<SuiteComparison | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.all([api.suites.list(), api.models.list()]).then(([s, m]) => {
      setSuites(s)
      setModels(m)
      setLoading(false)
      if (s.length > 0) setSelectedSuite(s[0].id)
      setSelectedModels(m.map(mo => mo.id))
    })
  }, [])

  useEffect(() => {
    if (!selectedSuite) return
    api.comparisons.bySuite(selectedSuite).then(setComparison)
  }, [selectedSuite])

  if (loading) return <LoadingSpinner />

  const filteredModels = comparison?.models.filter(m => selectedModels.includes(m.model_id)) || []

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Model Comparison</h1>

      <div className="flex gap-4 items-end flex-wrap">
        <div>
          <label className="text-sm text-gray-500 block mb-1">Suite</label>
          <select
            className="border rounded px-3 py-1.5 text-sm"
            value={selectedSuite || ''}
            onChange={e => setSelectedSuite(Number(e.target.value))}
          >
            {suites.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
          </select>
        </div>
        <div>
          <label className="text-sm text-gray-500 block mb-1">Models</label>
          <div className="flex gap-2">
            {models.map(m => (
              <label key={m.id} className="flex items-center gap-1 text-sm">
                <input
                  type="checkbox"
                  checked={selectedModels.includes(m.id)}
                  onChange={e => {
                    if (e.target.checked) setSelectedModels([...selectedModels, m.id])
                    else setSelectedModels(selectedModels.filter(id => id !== m.id))
                  }}
                />
                {m.name}
              </label>
            ))}
          </div>
        </div>
      </div>

      {filteredModels.length > 0 && (
        <div className="bg-white rounded-lg shadow overflow-hidden">
          <table className="w-full text-sm">
            <thead className="bg-gray-50 text-left">
              <tr>
                <th className="px-4 py-2">Model</th>
                {filteredModels[0]?.metrics.map(m => (
                  <th key={m.metric_name} className="px-4 py-2">{m.metric_name}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {filteredModels.map(m => (
                <tr key={m.model_id} className="border-t">
                  <td className="px-4 py-2 font-medium">{m.model_name}</td>
                  {m.metrics.map(metric => {
                    const best = Math.max(
                      ...filteredModels.map(fm =>
                        fm.metrics.find(mm => mm.metric_name === metric.metric_name)?.avg_score || 0
                      )
                    )
                    const isBest = metric.avg_score === best && filteredModels.length > 1
                    return (
                      <td
                        key={metric.metric_name}
                        className={`px-4 py-2 ${isBest ? 'bg-green-50 font-semibold text-green-700' : ''}`}
                      >
                        {metric.avg_score.toFixed(3)}
                      </td>
                    )
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/pages/Compare.tsx
git commit -m "feat: add Compare page with model/suite selector and winner highlighting"
```

---

## Task 17: Trends Page

**Files:**
- Create: `frontend/src/pages/Trends.tsx`

- [ ] **Step 1: Implement Trends page**

```tsx
// frontend/src/pages/Trends.tsx
import { useEffect, useState } from 'react'
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts'
import { api } from '../api'
import type { EvalSuite, Model, ModelHistory } from '../types'
import LoadingSpinner from '../components/LoadingSpinner'

export default function Trends() {
  const [suites, setSuites] = useState<EvalSuite[]>([])
  const [models, setModels] = useState<Model[]>([])
  const [histories, setHistories] = useState<ModelHistory[]>([])
  const [selectedSuite, setSelectedSuite] = useState<number | null>(null)
  const [selectedMetric, setSelectedMetric] = useState<string>('token_overlap')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.all([api.suites.list(), api.models.list()]).then(([s, m]) => {
      setSuites(s)
      setModels(m)
      if (s.length > 0) setSelectedSuite(s[0].id)
      Promise.all(m.map(model => api.comparisons.byModel(model.id))).then(h => {
        setHistories(h)
        setLoading(false)
      })
    })
  }, [])

  if (loading) return <LoadingSpinner />

  const allMetrics = new Set<string>()
  histories.forEach(h => h.trends.forEach(t => t.points.forEach(p => allMetrics.add(p.metric_name))))
  const metricOptions = Array.from(allMetrics)

  // Build chart data: each row is a run date, columns are model scores
  type ChartRow = Record<string, unknown>
  const chartData: ChartRow[] = []
  const dateMap = new Map<string, ChartRow>()

  histories.forEach(history => {
    const trend = history.trends.find(t => t.suite_id === selectedSuite)
    if (!trend) return
    const relevantPoints = trend.points.filter(p => p.metric_name === selectedMetric)
    relevantPoints.forEach(point => {
      const dateKey = new Date(point.started_at).toLocaleDateString()
      if (!dateMap.has(dateKey)) {
        dateMap.set(dateKey, { date: dateKey })
      }
      const row = dateMap.get(dateKey)!
      row[history.model_name] = point.avg_score
    })
  })
  dateMap.forEach(row => chartData.push(row))
  chartData.sort((a, b) => String(a.date).localeCompare(String(b.date)))

  const colors = ['#6366f1', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6']

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Score Trends</h1>

      <div className="flex gap-4 flex-wrap">
        <div>
          <label className="text-sm text-gray-500 block mb-1">Suite</label>
          <select
            className="border rounded px-3 py-1.5 text-sm"
            value={selectedSuite || ''}
            onChange={e => setSelectedSuite(Number(e.target.value))}
          >
            {suites.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
          </select>
        </div>
        <div>
          <label className="text-sm text-gray-500 block mb-1">Metric</label>
          <select
            className="border rounded px-3 py-1.5 text-sm"
            value={selectedMetric}
            onChange={e => setSelectedMetric(e.target.value)}
          >
            {metricOptions.map(m => <option key={m} value={m}>{m}</option>)}
          </select>
        </div>
      </div>

      <div className="bg-white rounded-lg shadow p-4" style={{ height: 400 }}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={chartData}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="date" />
            <YAxis domain={[0, 1]} />
            <Tooltip />
            <Legend />
            {models.map((model, i) => (
              <Line
                key={model.id}
                type="monotone"
                dataKey={model.name}
                stroke={colors[i % colors.length]}
                strokeWidth={2}
                dot={{ r: 4 }}
              />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  )
}
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/pages/Trends.tsx
git commit -m "feat: add Trends page with per-model line chart over time"
```

---

## Task 18: README

**Files:**
- Create: `README.md`

- [ ] **Step 1: Write README**

```markdown
# LLM Eval Harness

**"Did my new model version produce better outputs than the previous one?"**

A CLI + web dashboard for systematically evaluating LLM outputs across models, prompts, and scoring metrics. Run the same test suite against multiple models, track scores over time, and catch regressions before they ship.

## Architecture

```
┌────────────┐     ┌────────────────┐     ┌──────────────┐
│  React UI  │────▶│  FastAPI API   │────▶│  PostgreSQL  │
│  (port 3000)     │  (port 8000)   │     │              │
└────────────┘     └────────────────┘     └──────────────┘
                          ▲
                   ┌──────┴──────┐
                   │  Typer CLI  │
                   └─────────────┘
```

## Quick Start

```bash
docker compose up
```

- Frontend: http://localhost:3000
- API docs: http://localhost:8000/docs
- Database is seeded automatically with demo data (mock mode, no API keys needed)

## CLI Usage

```bash
pip install -e ./backend

eval-harness suites list
eval-harness models list
eval-harness run --suite summarization --model claude-mock-v1 --metrics exact_match,token_overlap,latency_score
eval-harness results --run 17
eval-harness compare --suite summarization
eval-harness regressions
```

## Adding a New Metric

Metrics use a registry pattern. To add one, create a function in `backend/eval_harness/metrics/builtin.py`:

```python
from .registry import MetricResult, register

@register("my_metric", requires_reference=False, description="My custom metric")
def my_metric(model_output: str, **kwargs) -> MetricResult:
    score = compute_something(model_output)
    return MetricResult(score=score, details={"info": "..."})
```

That's it — the metric is automatically available in the API, CLI, and dashboard.

## Running Tests

```bash
cd backend
pip install -e ".[dev]"
pytest
```

## Configuration

Set these environment variables (or create a `.env` file):

| Variable | Default | Description |
|----------|---------|-------------|
| `LLM_PROVIDER` | `mock` | `mock`, `anthropic`, or `openai` |
| `ANTHROPIC_API_KEY` | — | Required if provider is `anthropic` |
| `OPENAI_API_KEY` | — | Required if provider is `openai` |
| `DATABASE_URL` | (local postgres) | PostgreSQL connection string |

## Tech Stack

- **Backend:** Python 3.11, FastAPI, SQLAlchemy 2.0, Pydantic
- **Frontend:** React 18, TypeScript, Tailwind CSS, Recharts
- **Database:** PostgreSQL 16
- **CLI:** Typer + Rich
- **Containerization:** Docker Compose
```

- [ ] **Step 2: Commit**

```bash
git add README.md
git commit -m "docs: add README with architecture, setup, CLI examples, and metric extension guide"
```

---

## Task 19: End-to-End Verification

- [ ] **Step 1: Run docker compose build**

Run: `docker compose build`
Expected: All three services build successfully

- [ ] **Step 2: Run docker compose up**

Run: `docker compose up -d`
Expected: All services start, backend seeds the database

- [ ] **Step 3: Verify API health**

Run: `curl http://localhost:8000/api/health`
Expected: `{"status":"ok"}`

- [ ] **Step 4: Verify seeded data**

Run: `curl http://localhost:8000/api/suites`
Expected: JSON array with 2 suites

Run: `curl http://localhost:8000/api/models`
Expected: JSON array with 2 models

Run: `curl http://localhost:8000/api/runs`
Expected: JSON array with 16 completed runs

- [ ] **Step 5: Trigger a new run via API**

Run: `curl -X POST http://localhost:8000/api/runs -H 'Content-Type: application/json' -d '{"suite_id":1,"model_id":1,"metrics":["exact_match","token_overlap","latency_score"]}'`
Expected: JSON with `status: "pending"`, note the `id`

- [ ] **Step 6: Poll run status until complete**

Run: `curl http://localhost:8000/api/runs/{id}/status`
Expected: Eventually `status: "complete"`, `progress: 1.0`

- [ ] **Step 7: Verify frontend loads**

Open: http://localhost:3000
Expected: Dashboard renders with summary cards and recent runs table

- [ ] **Step 8: Run tests**

Run: `cd backend && pip install -e ".[dev]" && pytest tests/ -v`
Expected: All metric tests pass

- [ ] **Step 9: Final commit (if any fixes needed)**

```bash
git add -A
git commit -m "fix: end-to-end verification fixes"
```

---

## Summary

| Task | Description | Files |
|------|-------------|-------|
| 1 | Metric registry | `metrics/registry.py`, tests |
| 2 | Built-in metrics | `metrics/builtin.py`, tests |
| 3 | LLM client | `llm_client.py` |
| 4 | Run execution engine | `runner.py` |
| 5 | Suite & model routes | `routes/suites.py`, `routes/models.py` |
| 6 | Run routes | `routes/runs.py` |
| 7 | Comparison & regression routes | `routes/comparisons.py` |
| 8 | FastAPI main app | `main.py` |
| 9 | CLI | `cli.py` |
| 10 | Frontend scaffolding | Dockerfile, configs, entry |
| 11 | Types & API client | `types.ts`, `api.ts` |
| 12 | App shell & components | `App.tsx`, `Navbar`, etc. |
| 13 | Dashboard page | `Dashboard.tsx` |
| 14 | Suites pages | `Suites.tsx`, `SuiteDetail.tsx` |
| 15 | Run Detail page | `RunDetail.tsx` |
| 16 | Compare page | `Compare.tsx` |
| 17 | Trends page | `Trends.tsx` |
| 18 | README | `README.md` |
| 19 | End-to-end verification | Manual checks |
