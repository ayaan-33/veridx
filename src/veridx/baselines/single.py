"""B0 (single LLM, one call) and B1 (Self-Consistency, majority vote)."""
from __future__ import annotations

import time
from collections import Counter

from .. import config
from ..agents import AgentError, call_json, prompts
from ..llm import LLMClient
from ..llm.client import ProviderUnavailable
from ..schemas import Case, Proposal, RunRecord, Stage
from ..tools.text import norm_name


def _messages(case: Case, stage: Stage) -> list[dict]:
    user = prompts.PROPOSER_USER.format(stage_desc=prompts.STAGE_DESC[stage], case_text=case.text(stage),
                                        critiques="")
    return [{"role": "system", "content": prompts.SINGLE_SYSTEM}, {"role": "user", "content": user}]


def _usage_delta(client: LLMClient, start: dict, t0: float) -> dict:
    end = client.usage.snapshot()
    u = {k: end[k] - start[k] for k in ("calls", "prompt_tokens", "completion_tokens", "total_tokens")}
    u["latency_s"] = round(time.perf_counter() - t0, 2)
    return u


class SingleLLM:
    """B0: the non-agentic baseline. Same model as the VeriDx proposer, one call."""
    name = "b0_single"

    def __init__(self, client: LLMClient, role: str = "proposer", name: str | None = None):
        self.client, self.role = client, role
        if name:
            self.name = name

    def run(self, case: Case, stage: Stage) -> RunRecord:
        start, t0 = self.client.usage.snapshot(), time.perf_counter()
        try:
            p, _ = call_json(self.client, self.role, _messages(case, stage), task="single", schema=Proposal,
                             max_tokens=2000)
            err = None
        except (AgentError, ProviderUnavailable) as e:
            p, err = None, f"{type(e).__name__}: {e}"
        u = _usage_delta(self.client, start, t0)
        return RunRecord(system=self.name, case_id=case.case_id, stage=stage, gold=case.gold,
                         initial_prediction=p.most_likely_diagnosis if p else None,
                         prediction=p.most_likely_diagnosis if p else None, top5=p.top5() if p else [],
                         differential_raw=p.differential if p else [],
                         recommended_tests=p.recommended_tests if p else [],
                         usage=u, latency_s=u["latency_s"], error=err,
                         detail={"rationale": p.rationale if p else "",
                                 "model": self.client.describe_role(self.role)})


class SelfConsistency:
    """B1: n samples at temperature T, majority vote on the most likely diagnosis.
    The vote share is used as the confidence (compared with VeriDx for Gap 2)."""
    name = "b1_self_consistency"

    def __init__(self, client: LLMClient, role: str = "proposer", n: int | None = None,
                 temperature: float | None = None):
        exp = config.experiment_config()
        self.client, self.role = client, role
        self.n = n or exp["self_consistency_samples"]
        self.temperature = exp["self_consistency_temperature"] if temperature is None else temperature

    def run(self, case: Case, stage: Stage) -> RunRecord:
        start, t0 = self.client.usage.snapshot(), time.perf_counter()
        samples, errors = [], []
        for i in range(self.n):
            try:
                p, _ = call_json(self.client, self.role, _messages(case, stage), task="single", schema=Proposal,
                                 temperature=self.temperature, max_tokens=2000, sample_tag=f"sc{i}")
                samples.append(p)
            except (AgentError, ProviderUnavailable) as e:
                errors.append(str(e))
        u = _usage_delta(self.client, start, t0)
        if not samples:
            return RunRecord(system=self.name, case_id=case.case_id, stage=stage, gold=case.gold, usage=u,
                             latency_s=u["latency_s"], error="; ".join(errors)[:500])
        votes = Counter(norm_name(p.most_likely_diagnosis) for p in samples)
        top_key, top_n = votes.most_common(1)[0]
        winner = next(p for p in samples if norm_name(p.most_likely_diagnosis) == top_key)
        # differential: rank every mentioned diagnosis by how many samples list it
        mentions = Counter()
        display = {}
        for p in samples:
            for d in p.top5():
                k = norm_name(d)
                mentions[k] += 1
                display.setdefault(k, d)
        ranked = [display[k] for k, _ in mentions.most_common()]
        top5 = [winner.most_likely_diagnosis] + [d for d in ranked if norm_name(d) != top_key][:4]
        return RunRecord(system=self.name, case_id=case.case_id, stage=stage, gold=case.gold,
                         initial_prediction=samples[0].most_likely_diagnosis,
                         prediction=winner.most_likely_diagnosis, top5=top5, differential_raw=ranked,
                         recommended_tests=winner.recommended_tests, confidence=top_n / len(samples),
                         usage=u, latency_s=u["latency_s"], error="; ".join(errors)[:500] or None,
                         detail={"votes": dict(votes), "n_samples": len(samples)})
