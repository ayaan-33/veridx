"""Claim extractor + evidence checker (Gap 3: claim-level grounding)."""
from __future__ import annotations

import json

from pydantic import BaseModel

from ..llm import LLMClient
from ..schemas import Claim, ClaimCheck, Proposal
from ..tools import Orphadata, case_search
from . import prompts
from .base import call_json


class _ClaimList(BaseModel):
    claims: list[dict]


class _CheckList(BaseModel):
    checks: list[ClaimCheck]


_KINDS = {"finding", "test_result", "history", "disease_knowledge", "inference"}


def extract_claims(client: LLMClient, proposal: Proposal, max_claims: int = 12) -> list[Claim]:
    if not proposal.rationale.strip():
        return []
    messages = [
        {"role": "system", "content": prompts.CLAIM_EXTRACTOR_SYSTEM % max_claims},
        {"role": "user", "content": prompts.CLAIM_EXTRACTOR_USER.format(
            diagnosis=proposal.most_likely_diagnosis, rationale=proposal.rationale)},
    ]
    out, _ = call_json(client, "claim_extractor", messages, task="extract_claims", schema=_ClaimList)
    claims = []
    for c in out.claims[:max_claims]:
        text = str(c.get("text", "")).strip()
        if not text:
            continue
        kind = c.get("kind") if c.get("kind") in _KINDS else "finding"
        claims.append(Claim(claim_id=len(claims), text=text, kind=kind))
    return claims


def check_claims(client: LLMClient, claims: list[Claim], case_text: str, proposal: Proposal,
                 orpha: Orphadata, tool_log: list | None = None) -> list[ClaimCheck]:
    """Retrieve evidence with tools (case_search, Orphadata), then one batched LLM call labels all claims."""
    if not claims:
        return []
    reference = []
    if any(c.kind == "disease_knowledge" for c in claims):
        entry = orpha.lookup(proposal.most_likely_diagnosis)
        result = {"found": entry is not None}
        if entry:
            result.update(entry.brief(n_pheno=25))
        if tool_log is not None:
            tool_log.append({"agent": "evidence_checker", "tool": "orphadata_lookup",
                             "args": {"name": proposal.most_likely_diagnosis}, "result": result,
                             "executed": True, "found": entry is not None})
        if entry:
            reference = entry.phenotypes[:25]
    payload = {"proposed_diagnosis": proposal.most_likely_diagnosis, "claims": []}
    for c in claims:
        hits = case_search(c.text, case_text, k=3)
        if tool_log is not None:
            tool_log.append({"agent": "evidence_checker", "tool": "case_search",
                             "args": {"query": c.text, "case_text": case_text, "k": 3},
                             "result": [h.model_dump() for h in hits],
                             "executed": True, "found": bool(hits)})
        item = {"claim_id": c.claim_id, "kind": c.kind, "text": c.text,
                "case_evidence": [h.sentence for h in hits]}
        if c.kind == "disease_knowledge":
            item["reference"] = reference
        payload["claims"].append(item)
    messages = [
        {"role": "system", "content": prompts.EVIDENCE_CHECKER_SYSTEM},
        {"role": "user", "content": "Check these claims.\n```json\n"
                                    + json.dumps(payload, ensure_ascii=False, indent=1) + "\n```"},
    ]
    out, _ = call_json(client, "evidence_checker", messages, task="check_claims", schema=_CheckList,
                       max_tokens=2500)
    by_id = {c.claim_id: c for c in out.checks}
    # every claim gets a label; missing ones count as NOT_FOUND
    return [by_id.get(c.claim_id, ClaimCheck(claim_id=c.claim_id, label="NOT_FOUND")) for c in claims]


def summarise_checks(claims: list[Claim], checks: list[ClaimCheck]) -> str:
    if not claims:
        return "No claims were extracted."
    n = len(checks)
    counts = {k: sum(1 for c in checks if c.label == k) for k in ("SUPPORTED", "CONTRADICTED", "NOT_FOUND")}
    lines = [f"{n} claims: {counts['SUPPORTED']} supported, {counts['CONTRADICTED']} contradicted, "
             f"{counts['NOT_FOUND']} not found in the record."]
    text = {c.claim_id: c.text for c in claims}
    for ch in checks:
        if ch.label != "SUPPORTED":
            lines.append(f"- {ch.label}: {text.get(ch.claim_id, '')}")
    return "\n".join(lines)
