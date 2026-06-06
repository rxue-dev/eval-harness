from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- Suites ----------


class TestPromptOut(ORM):
    id: int
    suite_id: int
    prompt_text: str
    reference_output: str | None = None
    category: str
    created_at: datetime


class TestPromptCreate(BaseModel):
    prompt_text: str
    reference_output: str | None = None
    category: str = "general"


class EvalSuiteOut(ORM):
    id: int
    name: str
    description: str
    created_at: datetime


class EvalSuiteDetail(EvalSuiteOut):
    prompts: list[TestPromptOut] = []


class EvalSuiteCreate(BaseModel):
    name: str
    description: str = ""


# ---------- Models ----------


class ModelOut(ORM):
    id: int
    name: str
    provider: str
    model_version: str
    created_at: datetime


class ModelCreate(BaseModel):
    name: str
    provider: str
    model_version: str = ""


# ---------- Runs ----------


class MetricScoreOut(ORM):
    id: int
    metric_name: str
    score: float
    details: dict[str, Any] | None = None


class RunResultOut(ORM):
    id: int
    prompt_id: int
    model_output: str
    latency_ms: int
    tokens_used: int
    scores: list[MetricScoreOut] = []
    prompt: TestPromptOut | None = None


class EvalRunOut(ORM):
    id: int
    suite_id: int
    model_id: int
    started_at: datetime
    completed_at: datetime | None = None
    status: str
    notes: str
    metrics_requested: list[str] | None = None


class EvalRunDetail(EvalRunOut):
    results: list[RunResultOut] = []
    suite: EvalSuiteOut | None = None
    model: ModelOut | None = None


class EvalRunCreate(BaseModel):
    suite_id: int
    model_id: int
    metrics: list[str] = Field(
        default_factory=lambda: ["exact_match", "token_overlap", "length_ratio", "latency_score"]
    )
    notes: str = ""


class RunStatusOut(BaseModel):
    id: int
    status: str
    progress: float  # 0.0 .. 1.0
    completed_prompts: int
    total_prompts: int


# ---------- Comparisons / regressions ----------


class MetricAggregate(BaseModel):
    metric_name: str
    avg_score: float
    count: int


class ModelOnSuiteAggregate(BaseModel):
    model_id: int
    model_name: str
    run_id: int
    started_at: datetime
    metrics: list[MetricAggregate]


class SuiteComparison(BaseModel):
    suite_id: int
    suite_name: str
    models: list[ModelOnSuiteAggregate]


class TrendPoint(BaseModel):
    run_id: int
    started_at: datetime
    metric_name: str
    avg_score: float


class ModelTrend(BaseModel):
    model_id: int
    model_name: str
    suite_id: int
    suite_name: str
    points: list[TrendPoint]


class ModelHistory(BaseModel):
    model_id: int
    model_name: str
    trends: list[ModelTrend]


class Regression(BaseModel):
    model_id: int
    model_name: str
    suite_id: int
    suite_name: str
    metric_name: str
    previous_score: float
    current_score: float
    delta: float
    previous_run_id: int
    current_run_id: int


class RegressionReport(BaseModel):
    threshold: float
    regressions: list[Regression]
