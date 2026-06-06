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
