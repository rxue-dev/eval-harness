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
