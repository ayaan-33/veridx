"""Independent verifiers (Gap 1).

Each verifier runs in a fresh context, on its own model family, and sees only
the case, the proposed diagnosis/differential and the claim-check summary.
It never sees the proposer's chain of thought or any other verifier's output.
The verifiers run in parallel threads and are only combined by the aggregator.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from ..llm import LLMClient
from ..schemas import Proposal, Verdict
from ..tools import Orphadata
from . import prompts
from .base import AgentError, run_tool_loop


def verify_one(client: LLMClient, role: str, case_text: str, proposal: Proposal, claim_summary: str,
               orpha: Orphadata, max_tool_calls: int = 3, tool_log: list | None = None,
               label: str | None = None, temperature: float = 0.0, sample_tag: str = "") -> Verdict:
    label = label or role
    user = prompts.VERIFIER_USER.format(case_text=case_text, diagnosis=proposal.most_likely_diagnosis,
                                        differential="; ".join(proposal.differential) or "(none)",
                                        claim_summary=claim_summary)
    v = run_tool_loop(client, role, prompts.VERIFIER_SYSTEM % max_tool_calls, user, task="verify",
                      tools={"orphadata_lookup": orpha.tool_call}, max_tool_calls=max_tool_calls,
                      schema=Verdict, tool_log=tool_log, agent_name=label, temperature=temperature,
                      sample_tag=sample_tag, max_tokens=3000)   # room for thinking models (Gemma)
    v.verifier, v.model = label, client.describe_role(role)
    return v


def verify_independently(client: LLMClient, roles: list[str], case_text: str, proposal: Proposal,
                         claim_summary: str, orpha: Orphadata, max_tool_calls: int = 3,
                         tool_log: list | None = None) -> tuple[list[Verdict], list[str]]:
    """Run all verifiers in parallel. Failed verifiers are reported, not hidden.

    If the same role appears more than once (the same-model ablation), each copy
    samples at temperature 0.7 with its own tag, so the copies are independent
    draws rather than identical cached answers.
    """
    duplicated = len(set(roles)) < len(roles)
    temp = 0.7 if duplicated else 0.0
    verdicts, errors = [], []
    with ThreadPoolExecutor(max_workers=len(roles)) as pool:
        futures = {}
        for i, r in enumerate(roles):
            label = f"{r}#{i}" if duplicated else r
            futures[label] = pool.submit(verify_one, client, r, case_text, proposal, claim_summary, orpha,
                                         max_tool_calls, tool_log, label, temp, f"v{i}" if duplicated else "")
        for label, fut in futures.items():
            try:
                verdicts.append(fut.result())
            except (AgentError, RuntimeError) as e:
                errors.append(f"{label}: {e}")
    return verdicts, errors
