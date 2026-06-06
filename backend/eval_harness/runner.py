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
