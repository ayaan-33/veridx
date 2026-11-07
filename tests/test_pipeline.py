"""End-to-end tests with the offline mock model (no keys, no network)."""
from veridx.agents import Calibrator, decide, raw_score
from veridx.baselines import MAC, SelfConsistency, SingleLLM
from veridx.pipeline import VeriDx
from veridx.schemas import ClaimCheck, RunRecord, Verdict
from veridx.tools import Orphadata


def _orpha():
    return Orphadata(offline=True)


def test_veridx_end_to_end(cases, mock_client):
    system = VeriDx(mock_client, _orpha(), calibrator=Calibrator())
    for case in cases:
        for stage in ("initial", "follow_up"):
            st = system.run_case(case, stage)
            assert not st.errors, st.errors
            assert st.proposals and st.decision in {"ACCEPT", "ESCALATE"}
            assert len(st.verdicts) == 3                       # three isolated verifiers
            assert len(st.claim_checks) == len(st.claims)      # every claim labelled
            assert 0.0 <= st.confidence <= 1.0
            assert st.loops <= 2
            assert [t["step"] for t in st.trace][:3] == ["propose", "check", "verify"]
            assert st.trace[0]["input"]["case_text"] == case.text(stage)
            assert st.trace[0]["output"]["most_likely_diagnosis"] == st.proposals[0].most_likely_diagnosis
            assert all("input" in event and "output" in event for event in st.trace)
            assert st.tool_calls
            assert all({"args", "result", "executed"} <= event.keys() for event in st.tool_calls)
            rec = system.run(case, stage)
            assert isinstance(rec, RunRecord) and rec.prediction
            assert rec.detail["trace"] and rec.detail["tool_calls"]


def test_verifiers_do_not_see_each_other(cases, mock_client):
    """Independence is enforced by construction: each verifier prompt holds only
    the case, the proposal and the claim summary, never another verdict."""
    seen = []
    orig = mock_client.chat

    def spy(role, messages, **kw):
        if kw.get("task") == "verify":
            # everything the verifier is given apart from its fixed instructions
            seen.append((role, " ".join(m["content"] for m in messages if m["role"] != "system")))
        return orig(role, messages, **kw)

    mock_client.chat = spy
    VeriDx(mock_client, _orpha(), calibrator=Calibrator(), max_loops=0).run_case(cases[0], "initial")
    roles = {r for r, _ in seen}
    assert roles == {"verifier_a", "verifier_b", "verifier_c"}
    for _, text in seen:
        assert "PROPOSED DIAGNOSIS" in text
        assert "mock verdict" not in text            # no other verifier's reason
        assert "verifier_" not in text and "Reviewer" not in text
        assert "RATIONALE" not in text               # no proposer chain of thought


def test_baselines_run(cases, mock_client):
    for system in (SingleLLM(mock_client), SelfConsistency(mock_client, n=3), MAC(mock_client)):
        rec = system.run(cases[1], "initial")
        assert rec.prediction and rec.top5 and rec.error is None
    rec = MAC(mock_client).run(cases[1], "follow_up")
    assert rec.detail["n_messages"] <= 13 + 2


def test_aggregator_and_decision():
    w = {"verdict": 0.6, "claim_support": 0.3, "contradiction_penalty": 0.4}
    good = [Verdict(verdict="SUPPORT", confidence=0.9)] * 3
    bad = [Verdict(verdict="REFUTE", confidence=0.9, alternative_diagnosis="X")] * 3
    checks = [ClaimCheck(claim_id=i, label="SUPPORTED") for i in range(4)]
    contra = [ClaimCheck(claim_id=i, label="CONTRADICTED") for i in range(4)]
    assert raw_score(good, checks, w) > raw_score(bad, checks, w)
    assert raw_score(good, checks, w) > raw_score(good, contra, w)
    assert decide(0.9, good, 0, tau_accept=0.6, max_loops=2) == "ACCEPT"
    assert decide(0.2, bad, 0, tau_accept=0.6, max_loops=2) == "REPROPOSE"
    assert decide(0.2, bad, 2, tau_accept=0.6, max_loops=2) == "ESCALATE"


def test_calibrator_monotone():
    cal = Calibrator().fit([0.1, 0.2, 0.8, 0.9] * 5, [0, 0, 1, 1] * 5)
    assert cal(0.15) <= cal(0.85)
    assert Calibrator()(0.42) == 0.42  # unfitted = identity


def test_verdict_confidence_normalised():
    assert Verdict(verdict="support", confidence=85).confidence == 0.85
