"""Proposer agent: reads the case, may look diseases up, proposes a diagnosis."""
from __future__ import annotations

from ..llm import LLMClient
from ..schemas import Proposal, Stage, Verdict
from ..tools import Orphadata
from . import prompts
from .base import run_tool_loop


def _critique_block(previous: str, verdicts: list[Verdict]) -> str:
    items = []
    for i, v in enumerate(verdicts, 1):
        alt = f"; suggests: {v.alternative_diagnosis}" if v.alternative_diagnosis else ""
        items.append(f"- Reviewer {i}: {v.verdict} (confidence {v.confidence:.2f}){alt}. {v.reason}")
    return prompts.CRITIQUE_BLOCK.format(previous=previous, items="\n".join(items))


def propose(client: LLMClient, case_text: str, stage: Stage, orpha: Orphadata, *,
            max_tool_calls: int = 3, previous: Proposal | None = None,
            critiques: list[Verdict] | None = None, tool_log: list | None = None,
            role: str = "proposer") -> Proposal:
    critique = _critique_block(previous.most_likely_diagnosis, critiques) if previous and critiques else ""
    system = prompts.PROPOSER_SYSTEM % max_tool_calls
    user = prompts.PROPOSER_USER.format(stage_desc=prompts.STAGE_DESC[stage], case_text=case_text,
                                        critiques=critique)
    return run_tool_loop(client, role, system, user, task="propose",
                         tools={"orphadata_lookup": orpha.tool_call}, max_tool_calls=max_tool_calls,
                         schema=Proposal, tool_log=tool_log, agent_name="proposer", max_tokens=2000)
