from __future__ import annotations

import hashlib
import random
import time

from dataclasses import dataclass

from .config import settings


@dataclass
class LLMResponse:
    text: str
    latency_ms: int
    tokens_used: int


def generate(prompt_text: str, model_name: str) -> LLMResponse:
    provider = settings.llm_provider
    if provider == "mock":
        return _mock_generate(prompt_text, model_name)
    elif provider == "anthropic":
        return _anthropic_generate(prompt_text, model_name)
    elif provider == "openai":
        return _openai_generate(prompt_text, model_name)
    else:
        raise ValueError(f"Unknown LLM provider: {provider}")


def _mock_generate(prompt_text: str, model_name: str) -> LLMResponse:
    h = hashlib.sha256(f"{model_name}|{prompt_text}".encode()).hexdigest()
    seed = int(h, 16) % (2**32)
    rng = random.Random(seed)
    latency = rng.randint(300, 4000)
    tokens = rng.randint(50, 300)
    words = prompt_text.split()[:20]
    rng.shuffle(words)
    text = f"[Mock {model_name}] " + " ".join(words[:rng.randint(5, 15)])
    time.sleep(latency / 10000)
    return LLMResponse(text=text, latency_ms=latency, tokens_used=tokens)


def _anthropic_generate(prompt_text: str, model_name: str) -> LLMResponse:
    import anthropic

    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    start = time.perf_counter()
    response = client.messages.create(
        model=model_name,
        max_tokens=1024,
        messages=[{"role": "user", "content": prompt_text}],
    )
    latency_ms = int((time.perf_counter() - start) * 1000)
    text = response.content[0].text
    tokens = response.usage.input_tokens + response.usage.output_tokens
    return LLMResponse(text=text, latency_ms=latency_ms, tokens_used=tokens)


def _openai_generate(prompt_text: str, model_name: str) -> LLMResponse:
    from openai import OpenAI

    client = OpenAI(api_key=settings.openai_api_key)
    start = time.perf_counter()
    response = client.chat.completions.create(
        model=model_name,
        messages=[{"role": "user", "content": prompt_text}],
        max_tokens=1024,
    )
    latency_ms = int((time.perf_counter() - start) * 1000)
    text = response.choices[0].message.content or ""
    tokens = (response.usage.prompt_tokens + response.usage.completion_tokens) if response.usage else 0
    return LLMResponse(text=text, latency_ms=latency_ms, tokens_used=tokens)
