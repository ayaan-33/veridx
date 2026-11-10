"""VeriDx orchestrator: an explicit state machine over CaseState.

PROPOSE -> EXTRACT -> CHECK -> VERIFY (parallel, isolated) -> AGGREGATE -> DECIDE
DECIDE: ACCEPT (stop) | REPROPOSE (back to PROPOSE with anonymised critiques) | ESCALATE (human)
"""
from __future__ import annotations

import time

from .. import config
from ..agents import (AgentError, Calibrator, check_claims, decide, extract_claims, propose,
                      raw_score, summarise_checks, verify_independently)
from ..llm import LLMClient
from ..llm.client import ProviderUnavailable
from ..schemas import Case, CaseState, RunRecord, Stage
from ..tools import Orphadata

def calibrator_path(mock: bool):
    # holds an isotonic or a Platt calibrator (see Calibrator.method)
    return config.RESULTS_DIR / "calibration" / ("mock" if mock else "live") / "veridx_calibrator.json"


class BudgetExceeded(RuntimeError):
    pass


class VeriDx:
    name = "veridx"

    def __init__(self, client: LLMClient, orpha: Orphadata | None = None, *,
                 verifiers: list[str] | None = None, use_claim_check: bool = True,
                 max_loops: int | None = None, calibrator: Calibrator | None = None, name: str | None = None,
                 proposer_role: str = "proposer"):
        exp = config.experiment_config()
        self.client = client
        self.orpha = orpha or Orphadata(offline=client.mock)
        self.verifiers = verifiers or exp["verifiers"]
        self.proposer_role = proposer_role   # "proposer_alt" swaps the proposer model (supervisor point 1)
        self.use_claim_check = use_claim_check
        self.max_loops = exp["max_repropose_loops"] if max_loops is None else max_loops
        self.max_tool_calls = exp["max_tool_calls"]
        self.verifier_tool_calls = exp.get("verifier_max_tool_calls", self.max_tool_calls)
        self.max_claims = exp["max_claims"]
        self.tau = exp["tau_accept"]
        self.weights = exp["agg_weights"]
        self.budget = exp["max_tokens_per_case"]
        self.calibrator = calibrator if calibrator is not None else Calibrator.load(calibrator_path(client.mock))
        if name:
            self.name = name

    # ------------------------------------------------------------------
    def _check_budget(self, start_tokens: int) -> None:
        used = self.client.usage.snapshot()["total_tokens"] - start_tokens
        if used > self.budget:
            raise BudgetExceeded(f"case used {used} tokens > cap {self.budget}")

    def run_case(self, case: Case, stage: Stage) -> CaseState:
        st = CaseState(case=case, stage=stage, system=self.name)
        text = case.text(stage)
        start = self.client.usage.snapshot()
        t0 = time.perf_counter()
        try:
            # PROPOSE
            proposal = propose(self.client, text, stage, self.orpha, max_tool_calls=self.max_tool_calls,
                               tool_log=st.tool_calls, role=self.proposer_role)
            st.proposals.append(proposal)
            st.log("propose", input={"case_id": case.case_id, "stage": stage, "case_text": text},
                   output=proposal.model_dump(), diagnosis=proposal.most_likely_diagnosis)
            while True:
                self._check_budget(start["total_tokens"])
                # EXTRACT + CHECK (Gap 3)
                if self.use_claim_check:
                    st.claims = extract_claims(self.client, proposal, self.max_claims)
                    st.claim_checks = check_claims(self.client, st.claims, text, proposal, self.orpha,
                                                   tool_log=st.tool_calls)
                    summary = summarise_checks(st.claims, st.claim_checks)
                    # keep every round's claims: the error analysis needs the checks made on
                    # the FIRST proposal, before any re-proposal replaced it
                    st.claim_history.append({"diagnosis": proposal.most_likely_diagnosis,
                                             "claims": [c.model_dump() for c in st.claims],
                                             "checks": [c.model_dump() for c in st.claim_checks]})
                    st.log("check", input={"diagnosis": proposal.most_likely_diagnosis,
                                           "claims": [c.model_dump() for c in st.claims]},
                           output=[c.model_dump() for c in st.claim_checks], n_claims=len(st.claims),
                           contradicted=sum(c.label == "CONTRADICTED" for c in st.claim_checks))
                else:
                    st.claims, st.claim_checks, summary = [], [], "Claim checking disabled."
                    st.log("check", input={"diagnosis": proposal.most_likely_diagnosis},
                           output={"enabled": False})
                # VERIFY (Gap 1): isolated, parallel, mixed model families
                verdicts, errs = verify_independently(self.client, self.verifiers, text, proposal, summary,
                                                      self.orpha, self.verifier_tool_calls, tool_log=st.tool_calls)
                st.errors += errs
                st.verdicts = verdicts
                st.verdict_history.append(verdicts)
                st.log("verify", input={"case_id": case.case_id, "stage": stage,
                                        "diagnosis": proposal.most_likely_diagnosis,
                                        "differential": proposal.differential, "claim_summary": summary},
                       output={"verdicts": [v.model_dump() for v in verdicts], "errors": errs},
                       verdicts=[f"{v.verifier}:{v.verdict}:{v.confidence:.2f}" for v in verdicts])
                # AGGREGATE + DECIDE (Gap 2)
                st.raw_score = raw_score(verdicts, st.claim_checks, self.weights)
                st.confidence = self.calibrator(st.raw_score)
                st.decision = decide(st.confidence, verdicts, st.loops, tau_accept=self.tau,
                                     max_loops=self.max_loops)
                st.log("decide", input={"raw_score": st.raw_score, "confidence": st.confidence,
                                        "tau_accept": self.tau, "loops": st.loops,
                                        "max_loops": self.max_loops,
                                        "verdicts": [v.model_dump() for v in verdicts]},
                       output=st.decision, raw=round(st.raw_score, 3),
                       confidence=round(st.confidence, 3), decision=st.decision)
                if st.decision != "REPROPOSE":
                    break
                st.loops += 1
                previous = proposal
                proposal = propose(self.client, text, stage, self.orpha, max_tool_calls=self.max_tool_calls,
                                   previous=previous, critiques=verdicts, tool_log=st.tool_calls,
                                   role=self.proposer_role)
                st.proposals.append(proposal)
                st.log("repropose", input={"case_id": case.case_id, "stage": stage,
                                           "previous_diagnosis": previous.most_likely_diagnosis,
                                           "critiques": [v.model_dump() for v in verdicts]},
                       output=proposal.model_dump(), loop=st.loops,
                       diagnosis=proposal.most_likely_diagnosis)
        except (AgentError, ProviderUnavailable, BudgetExceeded) as e:
            st.errors.append(f"{type(e).__name__}: {e}")
            st.log("error", input={"case_id": case.case_id, "stage": stage},
                   output={"type": type(e).__name__, "message": str(e)})
            if st.decision is None:
                st.decision = "ESCALATE"   # fail safe: anything broken goes to a human
        end = self.client.usage.snapshot()
        st.usage = {k: end[k] - start[k] for k in ("calls", "prompt_tokens", "completion_tokens", "total_tokens")}
        st.usage["latency_s"] = round(time.perf_counter() - t0, 2)
        return st

    # ------------------------------------------------------------------
    def run(self, case: Case, stage: Stage) -> RunRecord:
        st = self.run_case(case, stage)
        final = st.final
        agent_preds = {}
        for v in st.verdicts:
            agent_preds[v.verifier] = (final.most_likely_diagnosis if v.verdict == "SUPPORT"
                                       else v.alternative_diagnosis) if final else None
        return RunRecord(
            system=self.name, case_id=case.case_id, stage=stage, gold=case.gold,
            initial_prediction=st.proposals[0].most_likely_diagnosis if st.proposals else None,
            prediction=final.most_likely_diagnosis if final else None,
            top5=final.top5() if final else [],
            differential_raw=final.differential if final else [],
            recommended_tests=final.recommended_tests if final else [],
            confidence=st.confidence, decision=st.decision, agent_predictions=agent_preds,
            usage=st.usage, latency_s=st.usage.get("latency_s", 0.0),
            error="; ".join(st.errors) or None,
            detail={"raw_score": st.raw_score, "loops": st.loops,
                    "claims": [c.model_dump() for c in st.claims],
                    "claim_checks": [c.model_dump() for c in st.claim_checks],
                    "claim_history": st.claim_history,
                    "proposer_model": self.client.describe_role(self.proposer_role),
                    "verdict_history": [[v.model_dump() for v in vs] for vs in st.verdict_history],
                    "proposals": [p.model_dump() for p in st.proposals],
                    "tool_calls": st.tool_calls, "trace": st.trace},
        )
