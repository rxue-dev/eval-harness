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
