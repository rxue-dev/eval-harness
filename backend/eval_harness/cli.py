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
