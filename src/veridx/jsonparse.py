"""Robust extraction of a JSON object from LLM text output."""
from __future__ import annotations

import json
import re

_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.S | re.I)
_THINK = re.compile(r"<(think|thought)>.*?</\1>", re.S | re.I)


def _balanced_objects(text: str) -> list[str]:
    """Return every top-level {...} substring, respecting strings."""
    out, depth, start, in_str, esc = [], 0, -1, False, False
    for i, ch in enumerate(text):
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}" and depth:
            depth -= 1
            if depth == 0:
                out.append(text[start : i + 1])
    return out


def _loads_lenient(s: str):
    try:
        return json.loads(s, strict=False)
    except json.JSONDecodeError:
        # common LLM slips: trailing commas, single quotes around keys
        fixed = re.sub(r",\s*([}\]])", r"\1", s)
        return json.loads(fixed, strict=False)


def extract_json(text: str) -> dict:
    """Return the last valid JSON object found in ``text``.

    Reasoning models (Qwen3, gpt-oss) may emit <think> blocks or prose
    around the JSON, so we strip those and prefer fenced blocks.
    Raises ValueError if nothing parses.
    """
    if not text:
        raise ValueError("empty model output")
    text = _THINK.sub("", text)
    candidates = [m.strip() for m in _FENCE.findall(text)]
    candidates += _balanced_objects(text)
    for cand in reversed(candidates):
        try:
            obj = _loads_lenient(cand)
        except (json.JSONDecodeError, ValueError):
            continue
        if isinstance(obj, dict):
            return obj
    raise ValueError(f"no JSON object found in output: {text[:200]!r}")
