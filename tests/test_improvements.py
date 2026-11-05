"""Tests for the changes made after the Phase 1 review (supervisor points 1-5)."""
import numpy as np

from veridx.agents import Calibrator
from veridx.baselines import MAC, SingleLLM
from veridx.eval import metrics as M
from veridx.eval.calibrate import _cv
from veridx.eval.error_analysis import _check_flags, summarise
from veridx.eval.judge_audit import _agreement, _label
from veridx.pipeline import VeriDx
from veridx.tools import Orphadata


def _xy(n=120, seed=0):
    rng = np.random.default_rng(seed)
    x = rng.uniform(0, 1, n)
    return x, (rng.uniform(0, 1, n) < x).astype(int)


# --- point 5: calibration ---------------------------------------------------
def test_platt_calibrator_monotone_and_roundtrip(tmp_path):
    x, y = _xy()
    cal = Calibrator(method="platt").fit(x.tolist(), y.tolist())
    vals = [cal(t) for t in (0.1, 0.5, 0.9)]
    assert vals == sorted(vals) and 0 < vals[0] < vals[-1] < 1
    cal.save(tmp_path / "c.json")
    again = Calibrator.load(tmp_path / "c.json")
    assert again.method == "platt" and abs(again(0.5) - cal(0.5)) < 1e-12


def test_old_isotonic_file_still_loads(tmp_path):
    p = tmp_path / "old.json"
    p.write_text('{"xs": [0.0, 1.0], "ys": [0.2, 0.8]}')
    cal = Calibrator.load(p)
    assert cal.method == "isotonic" and abs(cal(0.5) - 0.5) < 1e-9


def test_platt_single_class_does_not_crash():
    cal = Calibrator(method="platt").fit([0.2, 0.4, 0.6], [1, 1, 1])
    assert cal(0.5) > 0.9


def test_cross_validated_calibration_is_out_of_sample():
    x, y = _xy()
    p_cv = _cv("isotonic", x, y)
    p_in = np.array([Calibrator().fit(x.tolist(), y.tolist())(v) for v in x])
    assert M.ece(p_cv, y) >= M.ece(p_in, y)        # in-sample isotonic is optimistic
    assert np.allclose(_cv("raw", x, y), x)


def test_bootstrap_metric_ci_contains_point_estimate():
    x, y = _xy()
    lo, hi = M.bootstrap_metric_ci(M.brier, x, y)
    assert lo <= M.brier(x, y) <= hi


def test_auroc():
    assert M.auroc([0.9, 0.8, 0.1], [True, True, False]) == 1.0
    assert M.auroc([0.1, 0.2, 0.9], [True, True, False]) == 0.0
    assert M.auroc([0.5, 0.5], [True, False]) == 0.5


# --- point 1: proposer can be swapped ---------------------------------------
def test_alternative_proposer_role_is_used(cases, mock_client):
    roles = []
    orig = mock_client.chat

    def spy(role, messages, **kw):
        roles.append((role, kw.get("task")))
        return orig(role, messages, **kw)

    mock_client.chat = spy
    VeriDx(mock_client, Orphadata(offline=True), calibrator=Calibrator(),
           proposer_role="proposer_alt").run_case(cases[0], "initial")
    SingleLLM(mock_client, role="proposer_alt").run(cases[0], "initial")
    propose_roles = {r for r, t in roles if t in ("propose", "single")}
    assert propose_roles == {"proposer_alt"}
    assert ("proposer", "propose") not in roles


def test_claim_history_keeps_first_round(cases, mock_client):
    st = VeriDx(mock_client, Orphadata(offline=True), calibrator=Calibrator()).run_case(cases[0], "initial")
    assert len(st.claim_history) == len(st.verdict_history) >= 1
    assert st.claim_history[0]["diagnosis"] == st.proposals[0].most_likely_diagnosis


# --- point 4: MAC speaker selection -----------------------------------------
def test_mac_llm_speaker_mode(cases, mock_client):
    rec = MAC(mock_client, speaker="llm").run(cases[0], "initial")
    assert rec.prediction and rec.detail["speaker"] == "llm"
    assert rec.detail["selections"], "the LLM selector was never asked"
    rr = MAC(mock_client).run(cases[0], "initial")
    seq = rr.detail["speaker_sequence"][1:5]
    assert seq == ["Doctor0", "Doctor1", "Doctor2", "Doctor3"]   # round-robin unchanged


# --- points 2 and 3: analysis helpers ----------------------------------------
def test_check_flags_and_summary():
    f = _check_flags([{"label": "SUPPORTED"}, {"label": "CONTRADICTED"}, {"label": "NOT_FOUND"}])
    assert f["contradicted"] and f["unsupported"] and abs(f["unsupported_share"] - 2 / 3) < 1e-9
    items = [{"wrong": True, "contradicted": True, "unsupported": True, "unsupported_share": 0.8},
             {"wrong": False, "contradicted": False, "unsupported": True, "unsupported_share": 0.2}]
    s = summarise(items)
    assert s["flags"]["contradicted"]["detection"] == 1.0
    assert s["flags"]["contradicted"]["false_alarm"] == 0.0
    assert s["unsupported_share_auroc"] == 1.0


def test_label_parsing_and_agreement():
    assert [_label(v) for v in ("1", "yes", "0", "N", "", "maybe")] == [1, 1, 0, 0, None, None]
    a = _agreement([1, 1, 0, 0], [1, 0, 0, 0])
    assert a["agreement"] == 0.75 and a["first_only_correct"] == 1
