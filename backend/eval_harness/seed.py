"""Seed the DB with eval suites, mock models, and historical run data.

Idempotent: skips work if suites already exist. Run on backend startup
when AUTO_SEED=true or via `python -m eval_harness.seed`.
"""

from __future__ import annotations

import hashlib
import random
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from .database import Base, SessionLocal, engine
from .models import EvalRun, EvalSuite, MetricScore, Model, RunResult, TestPrompt

SUMMARIZATION_PROMPTS = [
    (
        "Summarize: The mitochondrion is the powerhouse of the cell, generating ATP through "
        "oxidative phosphorylation. It contains its own DNA and is thought to have evolved "
        "from an ancient endosymbiotic bacterium.",
        "Mitochondria produce ATP via oxidative phosphorylation and have their own DNA, "
        "having evolved from an endosymbiotic bacterium.",
    ),
    (
        "Summarize: Photosynthesis converts sunlight, water, and carbon dioxide into glucose "
        "and oxygen. It happens in chloroplasts and is the foundation of nearly all food chains.",
        "Plants use sunlight, water, and CO2 to make glucose and oxygen via photosynthesis "
        "in chloroplasts; it underpins most food chains.",
    ),
    (
        "Summarize: The Roman Empire reached its greatest territorial extent under Trajan in 117 AD, "
        "spanning from Britain to Mesopotamia.",
        "Under Trajan in 117 AD the Roman Empire spanned from Britain to Mesopotamia.",
    ),
    (
        "Summarize: A black hole is a region of spacetime where gravity is so strong that nothing — "
        "not even light — can escape once past the event horizon.",
        "A black hole is a region where gravity prevents anything, including light, from escaping past the event horizon.",
    ),
    (
        "Summarize: The Great Barrier Reef is the world's largest coral reef system, off the coast of "
        "Australia. It's threatened by warming oceans, runoff, and bleaching events.",
        "Australia's Great Barrier Reef is the world's largest coral reef and is threatened by warming, runoff, and bleaching.",
    ),
    (
        "Summarize: World War II ended in 1945 with the unconditional surrender of Germany in May "
        "and Japan in September following the atomic bombings of Hiroshima and Nagasaki.",
        "WWII ended in 1945 with Germany surrendering in May and Japan in September after Hiroshima and Nagasaki.",
    ),
    (
        "Summarize: Machine learning is a subset of AI where systems learn from data rather than "
        "being explicitly programmed. It includes supervised, unsupervised, and reinforcement learning.",
        "ML is AI in which systems learn from data; it includes supervised, unsupervised, and reinforcement learning.",
    ),
    (
        "Summarize: The Amazon rainforest produces a substantial fraction of Earth's oxygen and "
        "houses millions of species. Deforestation threatens this ecosystem.",
        "The Amazon produces much of Earth's oxygen and hosts millions of species, but is threatened by deforestation.",
    ),
    (
        "Summarize: TCP guarantees ordered, reliable delivery of bytes between two hosts via a "
        "three-way handshake, ack-based retransmission, and congestion control.",
        "TCP delivers ordered, reliable bytes between hosts using a handshake, acks/retransmits, and congestion control.",
    ),
    (
        "Summarize: Quantum entanglement links two particles such that measuring one instantly "
        "determines the state of the other, regardless of distance.",
        "Entangled particles share a state so that measuring one instantly fixes the other, regardless of distance.",
    ),
]

REASONING_PROMPTS = [
    "If a train leaves Chicago at 3pm traveling 60mph and another leaves New York at 4pm traveling 80mph, when do they meet given the cities are 800 miles apart?",
    "A bat and a ball cost $1.10 in total. The bat costs $1.00 more than the ball. How much does the ball cost?",
    "Five people are in a room. Each shakes hands with every other person exactly once. How many handshakes occur?",
    "If today is Wednesday, what day of the week will it be 100 days from now?",
    "You have 12 balls; 11 weigh the same and 1 is heavier. With a balance scale and 3 weighings, how do you find the heavy ball?",
    "A farmer has chickens and cows. There are 30 heads and 74 legs. How many of each animal are there?",
    "If you flip a fair coin 5 times, what's the probability of getting at least one tails?",
    "A snail climbs 3 feet up a 30-foot well during the day, but slides 2 feet down each night. How many days until it escapes?",
    "Three switches outside a closed room control three bulbs inside. You can flip switches as you like, but can only enter the room once. How do you determine which switch controls which bulb?",
    "Two trains 100 miles apart approach each other at 50 mph each. A bird flies between them at 75 mph until they meet. How far does the bird travel?",
]


def _det_random(seed_str: str) -> random.Random:
    h = int(hashlib.sha256(seed_str.encode()).hexdigest(), 16) % (2**32)
    return random.Random(h)


def _synthesize_score(model_name: str, metric: str, run_idx: int, prompt_idx: int) -> float:
    """Generate a plausible historical score that trends slightly upward over runs."""
    rng = _det_random(f"{model_name}|{metric}|{run_idx}|{prompt_idx}")
    base = {
        "claude-mock-v1": 0.62,
        "claude-mock-v2": 0.74,
    }.get(model_name, 0.65)
    metric_offset = {
        "exact_match": -0.25,
        "token_overlap": 0.05,
        "length_ratio": 0.10,
        "latency_score": 0.15,
        "llm_judge": 0.0,
    }.get(metric, 0.0)
    trend = run_idx * 0.02
    noise = rng.uniform(-0.08, 0.08)
    score = base + metric_offset + trend + noise
    return max(0.0, min(1.0, round(score, 3)))


def _synth_output(model_name: str, prompt_text: str, reference: str | None) -> str:
    """Deterministic synthetic output keyed on model + prompt."""
    rng = _det_random(f"{model_name}|{prompt_text}")
    if reference and rng.random() < 0.4:
        # Sometimes return the reference verbatim (helps exact_match show signal)
        return reference
    if reference:
        words = reference.split()
        rng.shuffle(words)
        keep = max(3, int(len(words) * rng.uniform(0.5, 1.1)))
        return " ".join(words[:keep])
    return f"[{model_name}] response for: {prompt_text[:80]}..."


def seed_database(reset: bool = False) -> None:
    Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:
        if reset:
            for tbl in [MetricScore, RunResult, EvalRun, TestPrompt, EvalSuite, Model]:
                db.query(tbl).delete()
            db.commit()

        existing = db.scalar(select(EvalSuite).where(EvalSuite.name == "summarization"))
        if existing:
            return

        # ---------- Suites + prompts ----------
        summ = EvalSuite(
            name="summarization",
            description="Concise summarization tasks. Each prompt has a reference output.",
        )
        reas = EvalSuite(
            name="reasoning",
            description="Open-ended reasoning prompts. No reference outputs — judged by LLM rubric.",
        )
        db.add_all([summ, reas])
        db.flush()

        for text, ref in SUMMARIZATION_PROMPTS:
            db.add(TestPrompt(suite_id=summ.id, prompt_text=text, reference_output=ref, category="summarization"))
        for text in REASONING_PROMPTS:
            db.add(TestPrompt(suite_id=reas.id, prompt_text=text, reference_output=None, category="reasoning"))

        # ---------- Models ----------
        m1 = Model(name="claude-mock-v1", provider="mock", model_version="2025-01-15")
        m2 = Model(name="claude-mock-v2", provider="mock", model_version="2025-04-01")
        db.add_all([m1, m2])
        db.flush()

        # ---------- Historical runs ----------
        metrics_with_ref = ["exact_match", "token_overlap", "length_ratio", "latency_score"]
        metrics_no_ref = ["latency_score", "llm_judge"]

        now = datetime.now(timezone.utc)
        for model in [m1, m2]:
            for suite in [summ, reas]:
                metric_set = metrics_with_ref if suite.name == "summarization" else metrics_no_ref
                for run_idx in range(4):
                    started = now - timedelta(days=(4 - run_idx) * 3)
                    completed = started + timedelta(minutes=2)
                    run = EvalRun(
                        suite_id=suite.id,
                        model_id=model.id,
                        started_at=started,
                        completed_at=completed,
                        status="complete",
                        notes=f"Historical seed run #{run_idx + 1}",
                        metrics_requested=metric_set,
                    )
                    db.add(run)
                    db.flush()

                    db.refresh(suite)
                    for p_idx, prompt in enumerate(suite.prompts):
                        rng = _det_random(f"{model.name}|{run_idx}|{prompt.id}")
                        latency = rng.randint(400, 5500)
                        result = RunResult(
                            run_id=run.id,
                            prompt_id=prompt.id,
                            model_output=_synth_output(model.name, prompt.prompt_text, prompt.reference_output),
                            latency_ms=latency,
                            tokens_used=rng.randint(50, 400),
                        )
                        db.add(result)
                        db.flush()
                        for metric_name in metric_set:
                            score = _synthesize_score(model.name, metric_name, run_idx, p_idx)
                            details: dict[str, object] = {}
                            if metric_name == "llm_judge":
                                details = {
                                    "rubric_score": round(1 + score * 4, 1),
                                    "reason": "Synthetic judge rationale for seed data.",
                                }
                            db.add(
                                MetricScore(
                                    result_id=result.id,
                                    metric_name=metric_name,
                                    score=score,
                                    details=details,
                                )
                            )
        db.commit()


if __name__ == "__main__":
    seed_database()
    print("Seed complete.")
