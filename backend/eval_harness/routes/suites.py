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
