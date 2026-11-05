"""Deterministic offline stand-in for an LLM.

It lets the whole pipeline, the baselines and the tests run with no API keys
and no network. Outputs follow the same JSON protocols as the real prompts,
and choices are derived from a hash of the input, so runs are repeatable.
Mock numbers are NOT research results; they only prove the plumbing works.
"""
from __future__ import annotations

import hashlib
import json
import re

from ..jsonparse import extract_json

_DIAGNOSES = [
    "Trisomy 18 syndrome", "Bardet-Biedl syndrome", "Sotos syndrome", "Fabry disease",
    "Wilson disease", "Gaucher disease", "Marfan syndrome", "Pompe disease",
]


def _h(*parts: str) -> int:
    return int(hashlib.md5("|".join(parts).encode()).hexdigest(), 16)


def _last_user(messages: list[dict]) -> str:
    for m in reversed(messages):
        if m["role"] == "user":
            return m["content"]
    return ""


def _all_text(messages: list[dict]) -> str:
    return "\n".join(m["content"] for m in messages)


def _section(text: str, name: str) -> str:
    m = re.search(rf"{name}:\s*(.*?)(?:\n[A-Z][A-Z _]+:|\Z)", text, re.S)
    return m.group(1).strip() if m else ""


class MockBackend:
    """If the dataset is downloaded, the mock 'knows' the gold answer for about
    half of the cases, so that accuracy and calibration metrics get exercised
    with both right and wrong answers."""

    def __init__(self):
        self._gold: dict[str, str] | None = None

    def _load_gold(self) -> dict[str, str]:
        if self._gold is not None:
            return self._gold
        self._gold = {}
        try:
            from ..data.loader import load_cases
            for c in load_cases():
                for t in (c.initial, c.follow_up):
                    self._gold[t[:200]] = c.gold
        except (ImportError, FileNotFoundError, OSError, ValueError):
            pass
        return self._gold

    def _gold_for(self, text: str) -> str | None:
        for prefix, gold in self._load_gold().items():
            if prefix in text:
                return gold
        return None

    def complete(self, task: str, messages: list[dict], sample_tag: str = "") -> str:
        fn = getattr(self, f"_{task}", None)
        if fn is None:
            return json.dumps({"note": f"mock has no handler for task {task!r}"})
        return fn(messages, sample_tag)

    # ----------------------------------------------------------- diagnosers
    def _pick(self, messages, sample_tag=""):
        text = _all_text(messages)
        case = _section(text, "CASE") or text
        i = _h(case[:400], sample_tag) % len(_DIAGNOSES)
        others = [d for d in _DIAGNOSES if d != _DIAGNOSES[i]][:4]
        gold = self._gold_for(text)
        if gold and _h(case[:300], "oracle-v2") % 2 == 0 and _h(case[:200], sample_tag) % 5:
            return gold, [_DIAGNOSES[i]] + others[:3]
        return _DIAGNOSES[i], others

    def _proposal_json(self, messages, sample_tag=""):
        top, diff = self._pick(messages, sample_tag)
        return {
            "most_likely_diagnosis": top,
            "differential": [top] + diff,
            "recommended_tests": ["Genetic testing", "Complete blood count"],
            "rationale": (f"The patient presents with findings described in the case. "
                          f"The pattern of symptoms fits {top}. Laboratory results support this. "
                          f"No family history is reported."),
        }

    def _single(self, messages, sample_tag):
        return "```json\n" + json.dumps(self._proposal_json(messages, sample_tag)) + "\n```"

    def _propose(self, messages, sample_tag):
        if "TOOL RESULT" not in _all_text(messages):
            top, _ = self._pick(messages, sample_tag)
            return json.dumps({"action": "tool", "tool": "orphadata_lookup", "args": {"name": top}})
        return json.dumps({"action": "final", **self._proposal_json(messages, sample_tag)})

    # --------------------------------------------------------------- claims
    def _extract_claims(self, messages, sample_tag):
        rationale = _section(_last_user(messages), "RATIONALE")
        sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", rationale) if len(s.strip()) > 8]
        return json.dumps({"claims": [{"text": s, "kind": "finding"} for s in sents]})

    def _check_claims(self, messages, sample_tag):
        payload = extract_json(_last_user(messages))
        checks = []
        for c in payload.get("claims", []):
            ev = " ".join(c.get("case_evidence", []))
            words = {w for w in re.findall(r"[a-z]{5,}", c["text"].lower())}
            hit = any(w in ev.lower() for w in words)
            checks.append({"claim_id": c["claim_id"], "label": "SUPPORTED" if hit else "NOT_FOUND",
                           "evidence": ev[:120], "source": "case" if hit else "none"})
        return json.dumps({"checks": checks})

    # ------------------------------------------------------------ verifiers
    def _verify(self, messages, sample_tag):
        text = _all_text(messages)
        if "TOOL RESULT" not in text and _h(text[:300]) % 3 == 0:
            dx = _section(text, "PROPOSED DIAGNOSIS").splitlines()[0] if "PROPOSED DIAGNOSIS" in text else "x"
            return json.dumps({"action": "tool", "tool": "orphadata_lookup", "args": {"name": dx}})
        r = _h(text, messages[0]["content"][:80], sample_tag) % 100
        verdict = "SUPPORT" if r < 60 else "REFUTE" if r < 85 else "UNSURE"
        conf = 0.5 + (r % 45) / 100
        alt = _DIAGNOSES[r % len(_DIAGNOSES)] if verdict == "REFUTE" else None
        return json.dumps({"action": "final", "verdict": verdict, "confidence": round(conf, 2),
                           "alternative_diagnosis": alt, "reason": "mock verdict"})

    # ------------------------------------------------------------------ MAC
    def _mac_doctor(self, messages, sample_tag):
        top, diff = self._pick(messages)
        return f"Based on the case I favour {top}; differential includes {', '.join(diff[:2])}."

    def _mac_supervisor(self, messages, sample_tag):
        top, diff = self._pick(messages)
        n_sup = sum(1 for m in messages if m["role"] == "assistant")
        body = json.dumps({"Most Likely Diagnosis": top, "Differential Diagnosis": diff,
                           "Recommended Tests": ["Genetic testing"], "Areas of Disagreement": []})
        return f"```json\n{body}\n```" + ("\nTERMINATE" if n_sup >= 1 else "")

    def _mac_select(self, messages, sample_tag):
        roles = re.findall(r"'([A-Za-z]+\d*)'", messages[0]["content"])
        return roles[_h(_all_text(messages)[-300:], sample_tag) % len(roles)] if roles else "Supervisor"

    # ---------------------------------------------------------------- judge
    def _judge(self, messages, sample_tag):
        t = _last_user(messages)
        gold = re.search(r'correct diagnosis\s+is\s+"([^"]*)"', t)
        pred = re.search(r'(?:suggested diagnosis is|possible diagnosis includes)\s+"([^"]*)"', t)
        g = gold.group(1).lower() if gold else ""
        p = pred.group(1).lower() if pred else ""
        score = 5 if g and g in p else 2
        return json.dumps({"Score": score, "Explanation": "mock judge"})

    def _judge_tests(self, messages, sample_tag):
        return json.dumps({"Score": 4, "Explanation": "mock judge"})
