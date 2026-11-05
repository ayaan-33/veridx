"""Scoring a prediction against the gold diagnosis.

Step 1: diagnosis_match (exact / Orphanet code / synonym / spelling) -> score 5, no LLM.
Step 2: otherwise the LLM judge scores on the base paper's 5-point scale.
A prediction counts as correct only with score 5 ("the actual diagnosis was
suggested"), as in the base paper. Judge decisions are cached by the client.
"""
from __future__ import annotations

from pydantic import BaseModel

from ..agents import AgentError, call_json, prompts
from ..llm import LLMClient
from ..llm.client import ProviderUnavailable
from ..tools import Orphadata, diagnosis_match


class Score(BaseModel):
    score: int | None
    method: str          # exact | orpha_code | ... | llm_judge | judge_failed | empty
    explanation: str = ""
    model: str = ""      # judge model that gave the score (empty when no LLM was needed)

    @property
    def correct(self) -> bool | None:
        return None if self.score is None else self.score >= 5


def _llm(client: LLMClient, template: str, task: str, **kw) -> Score:
    messages = [{"role": "system", "content": prompts.JUDGE_SYSTEM},
                {"role": "user", "content": template.format(**kw)}]
    try:
        out, r = call_json(client, "judge", messages, task=task, max_tokens=300)
        raw = out.get("Score", out.get("score"))
        return Score(score=int(float(str(raw).strip("[] "))), method="llm_judge",
                     explanation=str(out.get("Explanation", ""))[:300], model=f"{r.provider}/{r.model}")
    except (AgentError, ProviderUnavailable, ValueError, TypeError) as e:
        return Score(score=None, method="judge_failed", explanation=str(e)[:200])


def judge_most_likely(pred: str, gold: str, client: LLMClient) -> Score:
    """The LLM judge alone, without the Orphanet matcher (used by the judge audit)."""
    return _llm(client, prompts.JUDGE_MOST_LIKELY, "judge", gold=gold, prediction=pred)


def score_most_likely(pred: str | None, gold: str, client: LLMClient, orpha: Orphadata) -> Score:
    if not pred:
        return Score(score=0, method="empty")
    m = diagnosis_match(pred, gold, orpha)
    if m.match:
        return Score(score=5, method=m.method)
    return _llm(client, prompts.JUDGE_MOST_LIKELY, "judge", gold=gold, prediction=pred)


def score_list(preds: list[str], gold: str, client: LLMClient, orpha: Orphadata) -> Score:
    """Is the gold diagnosis anywhere in the list (top-5 or the raw differential)?"""
    preds = [p for p in preds if p]
    if not preds:
        return Score(score=0, method="empty")
    for p in preds:
        m = diagnosis_match(p, gold, orpha)
        if m.match:
            return Score(score=5, method=m.method)
    return _llm(client, prompts.JUDGE_POSSIBLE, "judge", gold=gold, prediction="; ".join(preds))


def score_tests(tests: list[str], gold: str, client: LLMClient) -> Score:
    if not tests:
        return Score(score=None, method="empty")
    return _llm(client, prompts.JUDGE_TESTS, "judge_tests", gold=gold, tests="; ".join(tests))
