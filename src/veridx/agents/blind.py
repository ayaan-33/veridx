"""Phase 3: commit independent diagnoses before comparing candidates."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from ..baselines.single import _messages
from ..tools.text import norm_name
from ..schemas import Proposal
from .base import AgentError, call_json
from .claims import extract_claims, check_claims

ROLES = ("verifier_a", "verifier_b", "verifier_c")


def diagnose(client, case, role):
    proposal, _ = call_json(client, role, _messages(case, "initial"), task="single",
                            temperature=0.3, max_tokens=2000, schema=Proposal, sample_tag=role)
    if not norm_name(proposal.most_likely_diagnosis) or not proposal.rationale.strip():
        raise AgentError("Empty diagnosis or rationale")
    return proposal


def select(proposal, panel):
    if set(panel) != set(ROLES):
        raise AgentError("Incomplete blind panel")
    names = [norm_name(panel[k].most_likely_diagnosis) for k in ROLES]
    winner, votes = Counter(names).most_common(1)[0]
    if votes < 2:
        return proposal, 1 if norm_name(proposal.most_likely_diagnosis) in names else 0
    if winner == norm_name(proposal.most_likely_diagnosis):
        return proposal, votes
    return panel[ROLES[names.index(winner)]], votes


def verify(client, case, proposal, orpha):
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs = {r: pool.submit(diagnose, client, case, r) for r in ROLES}
        panel = {r: job.result() for r, job in jobs.items()}
    selected, votes = select(proposal, panel)
    tools = []
    claims = extract_claims(client, selected, 12)
    if not claims:
        raise AgentError("No claims extracted")
    checks = check_claims(client, claims, case.initial, selected, orpha, tool_log=tools)
    counts = Counter(ch.label for ch in checks)
    penalty = (counts["CONTRADICTED"] + .25 * counts["NOT_FOUND"]) / len(checks)
    return dict(prediction=selected.most_likely_diagnosis, votes=votes,
                panel={k: p.model_dump() for k, p in panel.items()},
                raw_score=(votes / 3) * (1 - penalty),
                eligible=votes >= 2 and not counts["CONTRADICTED"] and counts["SUPPORTED"] > 0,
                claims=[c.model_dump() for c in claims], checks=[c.model_dump() for c in checks],
                tool_calls=len(tools))


def decision(row, calibrated):
    return "ACCEPT" if row["eligible"] and calibrated >= .6 else "ESCALATE"
