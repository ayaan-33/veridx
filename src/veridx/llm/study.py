"""Single-target seeded transport. No unrecorded provider substitutions."""
import copy
import time
import requests
from .. import config
from .client import LLMClient, LLMResponse, ProviderUnavailable
from .cache import ResponseCache


def settings():
    cfg = copy.deepcopy(config.models_config())
    cfg["roles"] = {r: targets[:1] for r, targets in cfg["roles"].items()}
    for p in ("groq", "gemini"):
        cfg["providers"][p]["supports_seed"] = True
    return cfg


class StudyClient(LLMClient):
    def __init__(self, root, mock):
        super().__init__(mock=mock, use_cache=False, models_cfg=settings())
        if not mock:
            self.cache = ResponseCache(root / "private" / "calls.sqlite")

    def _call(self, provider, model, role, messages, temperature, max_tokens):
        if provider != "gemini":
            return super()._call(provider, model, role, messages, temperature, max_tokens)
        self._limiters[provider].wait()
        start = time.perf_counter()
        body = {"systemInstruction": {"parts": [{"text": messages[0]["content"]}]},
                "contents": [{"role": "model" if m["role"] == "assistant" else "user",
                              "parts": [{"text": m["content"]}]} for m in messages[1:]],
                "generationConfig": {"seed": self.seed, "temperature": temperature,
                                     "maxOutputTokens": max_tokens, "responseMimeType": "application/json"}}
        try:
            r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                              headers={"x-goog-api-key": self._api_key(provider)}, json=body, timeout=45)
            if r.status_code == 429:
                self._exhausted.add((provider, model))
            r.raise_for_status()
            d = r.json()
            content = "".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"]
                              if not p.get("thought"))
            usage = d["usageMetadata"]
            prompt = usage["promptTokenCount"]
            return LLMResponse(content, role, provider, model, prompt, usage["totalTokenCount"] - prompt,
                               time.perf_counter() - start)
        except (requests.RequestException, ValueError, KeyError, IndexError) as exc:
            raise ProviderUnavailable(f"Gemini {type(exc).__name__}") from exc
