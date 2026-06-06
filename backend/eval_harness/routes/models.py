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
