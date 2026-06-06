# LLM Eval Harness

**"Did my new model version produce better outputs than the previous one?"**

A CLI + web dashboard for systematically evaluating LLM outputs across models, prompts, and scoring metrics. Run the same test suite against multiple models, track scores over time, and catch regressions before they ship.

## Architecture

```
┌────────────┐     ┌────────────────┐     ┌──────────────┐
│  React UI  │────▶│  FastAPI API   │────▶│  PostgreSQL  │
│  (port 3000)│     │  (port 8000)   │     │              │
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
