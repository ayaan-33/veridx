"""One client for every free OpenAI-compatible provider (Groq, Gemini, Cerebras,
OpenRouter, Ollama), with per-provider rate limiting, retries, fallback across
providers, a response cache and token/latency accounting."""
from __future__ import annotations

import os
import copy
import random
import sys
import threading
import time
from dataclasses import asdict, dataclass, field

from .. import config
from .cache import ResponseCache, cache_key
from .mock import MockBackend


class ProviderUnavailable(RuntimeError):
    """No configured provider for a role could serve the request."""


@dataclass
class LLMResponse:
    text: str
    role: str
    provider: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    latency_s: float
    cached: bool = False

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class UsageLog:
    """Thread-safe running totals, reported per case and per run."""
    calls: int = 0
    cached_calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    latency_s: float = 0.0
    by_model: dict = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def add(self, r: LLMResponse) -> None:
        with self._lock:
            self.calls += 1
            self.cached_calls += int(r.cached)
            self.prompt_tokens += r.prompt_tokens
            self.completion_tokens += r.completion_tokens
            self.latency_s += r.latency_s
            key = f"{r.provider}/{r.model}"
            self.by_model[key] = self.by_model.get(key, 0) + 1

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "calls": self.calls,
                "cached_calls": self.cached_calls,
                "prompt_tokens": self.prompt_tokens,
                "completion_tokens": self.completion_tokens,
                "total_tokens": self.prompt_tokens + self.completion_tokens,
                "latency_s": round(self.latency_s, 2),
                "by_model": dict(self.by_model),
            }


class _RateLimiter:
    def __init__(self, rpm: int):
        self.interval = 60.0 / rpm if rpm else 0.0
        self._next = 0.0
        self._lock = threading.Lock()

    def wait(self) -> None:
        if not self.interval:
            return
        with self._lock:
            now = time.monotonic()
            delay = self._next - now
            self._next = max(now, self._next) + self.interval
        if delay > 0:
            time.sleep(delay)


class LLMClient:
    """``client.chat(role, messages)`` -> LLMResponse.

    ``role`` is a key of ``roles`` in configs/models.yaml (proposer,
    verifier_a, judge, ...). ``task`` is a short label used for logging and by
    the offline mock backend.
    """

    def __init__(self, mock: bool | None = None, use_cache: bool = True,
                 models_cfg: dict | None = None, *, repeat: int = 0, seed: int | None = None):
        if repeat < 0:
            raise ValueError("repeat must be nonnegative")
        self.repeat, self.seed = repeat, seed
        self.events: list[dict] = []
        self._event_lock = threading.Lock()
        self.cfg = models_cfg or config.models_config()
        self.mock = config.mock_enabled() if mock is None else mock
        self.cache = (
            ResponseCache(config.RESULTS_DIR / "llm_cache.sqlite")
            if use_cache and not self.mock and os.getenv("VERIDX_DISABLE_CACHE") != "1"
            else None
        )
        self.usage = UsageLog()
        self._limiters = {name: _RateLimiter(p.get("rpm", 0)) for name, p in self.cfg["providers"].items()}
        self._clients: dict[str, object] = {}
        self._exhausted: set[tuple[str, str]] = set()
        self._mock = MockBackend()

    def _record(self, response, role, messages, task, temperature, max_tokens, sample_tag):
        self.usage.add(response)
        with self._event_lock:
            self.events.append({"role": role, "task": task, "messages": copy.deepcopy(messages),
                                "temperature": temperature, "max_tokens": max_tokens,
                                "sample_tag": sample_tag, "repeat": self.repeat,
                                "requested_seed": self.seed,
                                "provider_seed_sent": bool(not self.mock and self.seed is not None and
                                    self.cfg["providers"][response.provider].get("supports_seed", False)),
                                "response": response.to_dict()})

    # ------------------------------------------------------------------ utils
    def targets(self, role: str) -> list[dict]:
        if role not in self.cfg["roles"]:
            raise KeyError(f"unknown role {role!r}; add it to configs/models.yaml")
        return self.cfg["roles"][role]

    def _api_key(self, provider: str) -> str | None:
        env = self.cfg["providers"][provider].get("api_key_env")
        if env is None:
            return "not-needed"  # local Ollama
        return os.getenv(env) or None

    def _openai(self, provider: str):
        if provider not in self._clients:
            from openai import OpenAI  # imported lazily so mock mode needs no network libs
            p = self.cfg["providers"][provider]
            self._clients[provider] = OpenAI(base_url=p["base_url"], api_key=self._api_key(provider),
                                             timeout=p.get("timeout", 90), max_retries=0)
        return self._clients[provider]

    def describe_role(self, role: str) -> str:
        if self.mock:
            return "mock/mock"
        for t in self.targets(role):
            if self._api_key(t["provider"]) and (t["provider"], t["model"]) not in self._exhausted:
                return f"{t['provider']}/{t['model']}"
        return "unavailable"

    # ------------------------------------------------------------------- chat
    def chat(self, role: str, messages: list[dict], *, task: str = "", temperature: float = 0.0,
             max_tokens: int = 1500, sample_tag: str = "") -> LLMResponse:
        # Independent trials never reuse a different trial's cached response.
        if self.repeat or self.seed is not None:
            sample_tag = f"trial={self.repeat};seed={self.seed};{sample_tag}"
        if self.mock:
            t0 = time.perf_counter()
            text = self._mock.complete(task, messages, f"{role}:{sample_tag}" if task == "verify" else sample_tag)
            r = LLMResponse(text, role, "mock", "mock", sum(len(m["content"]) for m in messages) // 4,
                            len(text) // 4, time.perf_counter() - t0)
            self._record(r, role, messages, task, temperature, max_tokens, sample_tag)
            return r

        errors = []
        for t in self.targets(role):
            provider, model = t["provider"], t["model"]
            if not self._api_key(provider):
                errors.append(f"{provider}: no API key")
                continue
            if (provider, model) in self._exhausted:
                errors.append(f"{provider}/{model}: quota exhausted earlier in this run")
                continue
            key = cache_key(provider, model, messages, temperature, max_tokens, sample_tag)
            if self.cache and (hit := self.cache.get(key)):
                r = LLMResponse(**{**hit, "role": role, "cached": True, "latency_s": 0.0})
                self._record(r, role, messages, task, temperature, max_tokens, sample_tag)
                return r
            try:
                r = self._call(provider, model, role, messages, temperature, max_tokens)
            except ProviderUnavailable as e:
                errors.append(f"{provider}/{model}: {e}")
                with self._event_lock:
                    self.events.append({"role": role, "task": task, "provider": provider, "model": model,
                                        "temperature": temperature, "max_tokens": max_tokens,
                                        "messages": copy.deepcopy(messages), "error": str(e),
                                        "repeat": self.repeat, "requested_seed": self.seed})
                if os.getenv("VERIDX_LOG"):
                    print(f"[llm] {task or '-':14s} {role:16s} {provider}/{model} UNAVAILABLE: {str(e)[:1000]}",
                          file=sys.stderr, flush=True)
                continue
            if self.cache:
                self.cache.put(key, r.to_dict())
            self._record(r, role, messages, task, temperature, max_tokens, sample_tag)
            if os.getenv("VERIDX_LOG"):
                print(f"[llm] {task or '-':14s} {role:16s} {provider}/{model} "
                      f"{r.prompt_tokens}+{r.completion_tokens} tok {r.latency_s:.1f}s", file=sys.stderr, flush=True)
            return r
        raise ProviderUnavailable(f"role {role!r}: no provider could answer -> " + "; ".join(errors))

    def _call(self, provider, model, role, messages, temperature, max_tokens) -> LLMResponse:
        import openai

        client = self._openai(provider)
        transient = 0
        for attempt in range(8):
            self._limiters[provider].wait()
            t0 = time.perf_counter()
            try:
                extra = {}
                if "gpt-oss" in model or model.startswith("gemini-3"):
                    # reasoning models spend max_tokens on hidden reasoning first; keep it short
                    # (Gemma rejects this setting, so it is only sent to gpt-oss and Gemini 3.x)
                    extra["reasoning_effort"] = "low"
                if self.seed is not None and self.cfg["providers"][provider].get("supports_seed", False):
                    extra["seed"] = self.seed
                resp = client.chat.completions.create(model=model, messages=messages,
                                                      temperature=temperature, max_tokens=max_tokens, **extra)
            except openai.RateLimitError as e:
                retry_after = _retry_after(e)
                body = str(e).lower()
                daily = any(s in body for s in ("perday", "per day", "exceeded your current quota", "tokens per day"))
                if daily or retry_after is None or retry_after > 90:
                    # daily / long-window free quota: move to the next provider
                    self._exhausted.add((provider, model))
                    raise ProviderUnavailable(f"rate/quota limit: {str(e)[:1000]}") from e
                time.sleep(retry_after + random.random())
                continue
            except openai.BadRequestError as e:
                if "tool_use_failed" in str(e) or "failed_generation" in str(e):
                    # the model emitted a native tool call that the API rejected: a bad
                    # sample, not a broken request -- sample again
                    transient += 1
                    if transient < 4:
                        continue
                raise ProviderUnavailable(
                    f"BadRequestError: {str(e)[:160]}"
                ) from e

            except (openai.NotFoundError, openai.AuthenticationError,
                    openai.PermissionDeniedError) as e:
                self._exhausted.add((provider, model))
                raise ProviderUnavailable(
                    f"{e.__class__.__name__}: {str(e)[:160]}"
                ) from e
            except (openai.APIConnectionError, openai.APITimeoutError, openai.InternalServerError) as e:
                # 5xx / overload spikes on free tiers: short back-off; after 4 failures this
                # call moves to the next fallback. The model is NOT disabled for the rest of
                # the run: under parallel load a 5xx is usually momentary.
                transient += 1
                if transient >= 4:
                    raise ProviderUnavailable(f"repeated transient errors: {str(e)[:120]}") from e
                time.sleep(min(20, 3 * 2 ** attempt) + random.random())
                continue
            except openai.APIStatusError as e:
                # e.g. 413: this one request is larger than the free tier's per-request
                # token limit. Not a daily quota, so the model stays usable for smaller calls.
                raise ProviderUnavailable(f"HTTP {e.status_code}: {str(e)[:160]}") from e
            text = (resp.choices[0].message.content or "") if resp.choices else ""
            usage = getattr(resp, "usage", None)
            return LLMResponse(
                text=text, role=role, provider=provider, model=model,
                prompt_tokens=getattr(usage, "prompt_tokens", 0) or 0,
                completion_tokens=getattr(usage, "completion_tokens", 0) or 0,
                latency_s=time.perf_counter() - t0,
            )
        raise ProviderUnavailable("repeated transient errors")

    # --------------------------------------------------------------- listing
    def list_models(self, provider: str) -> list[str]:
        if not self._api_key(provider):
            raise ProviderUnavailable(f"{provider}: no API key in .env")
        return sorted(m.id for m in self._openai(provider).models.list().data)


def _retry_after(err) -> float | None:
    """Seconds to wait from a 429 response, or None if unknown/very long."""
    headers = getattr(getattr(err, "response", None), "headers", {}) or {}
    for h in ("retry-after", "x-ratelimit-reset-requests", "x-ratelimit-reset-tokens"):
        val = headers.get(h)
        if not val:
            continue
        try:
            return float(val)
        except ValueError:
            # formats like "2m59.56s" or "7.66s"
            total, num = 0.0, ""
            for ch in val:
                if ch.isdigit() or ch == ".":
                    num += ch
                elif num:
                    total += float(num) * {"h": 3600, "m": 60, "s": 1}.get(ch, 0)
                    num = ""
            return total or None
    return 10.0  # no header: short back-off, then retry
