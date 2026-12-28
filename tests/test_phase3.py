import pytest

from veridx.agents import blind
from veridx.agents.base import AgentError
from veridx.phase3 import freeze, masked, read
from veridx import config
from veridx.schemas import Claim, ClaimCheck, Proposal
from experiments.phase3_report import fit


def proposal(name):
    return Proposal(most_likely_diagnosis=name, rationale="Reason")


def test_majority():
    p = proposal("original")
    panel = dict(zip(blind.ROLES, map(proposal, ["New", "new", "original"])))
    assert blind.select(p,panel) == (panel["verifier_a"],2)
    panel["verifier_b"] = proposal("third")
    assert blind.select(p,panel) == (p,1)
    panel.pop("verifier_c")
    with pytest.raises(AgentError):
        blind.select(p,panel)


def test_blinding_and_gate(monkeypatch, cases):
    c = masked(cases[0])
    assert not any([c.gold,c.category,c.pmid,c.follow_up])
    seen = {}
    def fake(client, role, messages, **kwargs):
        seen[role] = messages
        return proposal("other answer"), None
    monkeypatch.setattr(blind, "call_json", fake)
    monkeypatch.setattr(blind, "extract_claims", lambda *args: [Claim(claim_id=i,text="fact") for i in range(2)])
    monkeypatch.setattr(blind, "check_claims", lambda *args, **kw: [
        ClaimCheck(claim_id=0,label="SUPPORTED"), ClaimCheck(claim_id=1,label="CONTRADICTED")])
    row = blind.verify(None,c,proposal("hidden proposal"),None)
    assert set(seen) == set(blind.ROLES)
    assert len({str(v) for v in seen.values()}) == 1
    assert "hidden proposal" not in str(seen) and "other answer" not in str(seen)
    assert row["votes"] == 3 and blind.decision(row,1) == "ESCALATE"
    assert blind.decision({"eligible":True},.6) == "ACCEPT"
    assert blind.decision({"eligible":True},.59) == "ESCALATE"


def test_freeze(tmp_path):
    path = tmp_path / "study.json"
    freeze(path, {"a":1})
    freeze(path, {"a":1})
    with pytest.raises(ValueError):
        freeze(path, {"a":2})


def test_only_dev_labels_accessed(cases):
    split = read(config.SPLIT_PATH)
    pilot = read(config.SPLITS_DIR / "eval_test20_v1.json")["case_ids"]
    plan = dict(dev=split["dev"],pilot=pilot,primary=sorted(set(split["test"])-set(pilot)),threshold=.6)
    assert list(map(lambda g: len(plan[g]), ("dev","primary","pilot"))) == [60,222,20]
    dev = {i:cases[0] for i in plan["dev"]}
    rows = {i:{"blind":{"prediction":c.gold,"raw_score":.4}} for i,c in dev.items()}
    _, params = fit(plan,dev,rows)
    assert params["correct"] == [1]*60
    with pytest.raises(ValueError):
        fit(dict(plan, pilot=plan["dev"]),dev,rows)
