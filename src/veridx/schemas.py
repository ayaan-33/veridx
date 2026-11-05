"""Structured contracts between agents (validated JSON) and the per-case state."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

Stage = Literal["initial", "follow_up"]


class Case(BaseModel):
    case_id: int
    pmid: str
    category: str
    gold: str
    initial: str
    follow_up: str

    def text(self, stage: Stage) -> str:
        return self.initial if stage == "initial" else self.follow_up


def to_list(v) -> list[str]:
    """Accept a list, a comma/semicolon/newline separated string, or None."""
    if v is None:
        return []
    if isinstance(v, str):
        parts = [p.strip(" -*\u2022") for p in v.replace(";", ",").replace("\n", ",").split(",")]
        return [p for p in parts if p]
    return [str(x) for x in v]


class Proposal(BaseModel):
    most_likely_diagnosis: str = Field(min_length=2)
    differential: list[str] = Field(default_factory=list)
    recommended_tests: list[str] = Field(default_factory=list)
    rationale: str = ""

    @field_validator("differential", "recommended_tests", mode="before")
    @classmethod
    def _to_list(cls, v):
        if v is None:
            return []
        if isinstance(v, str):
            parts = [p.strip(" -*•") for p in v.replace(";", ",").replace("\n", ",").split(",")]
            return [p for p in parts if p]
        return [str(x) for x in v]

    def top5(self) -> list[str]:
        """Top-5 list with the most likely diagnosis first (no duplicates)."""
        out = [self.most_likely_diagnosis]
        for d in self.differential:
            if d.strip().lower() not in {o.lower() for o in out}:
                out.append(d)
        return out[:5]


ClaimKind = Literal["finding", "test_result", "history", "disease_knowledge", "inference"]


class Claim(BaseModel):
    claim_id: int
    text: str
    kind: ClaimKind = "finding"


class ClaimCheck(BaseModel):
    claim_id: int
    label: Literal["SUPPORTED", "CONTRADICTED", "NOT_FOUND"]
    evidence: str = ""
    source: Literal["case", "orphadata", "none"] = "none"


class Verdict(BaseModel):
    verifier: str = ""
    model: str = ""
    verdict: Literal["SUPPORT", "REFUTE", "UNSURE"]
    confidence: float = Field(ge=0.0, le=1.0)
    alternative_diagnosis: Optional[str] = None
    reason: str = ""

    @field_validator("verdict", mode="before")
    @classmethod
    def _upper(cls, v):
        return str(v).strip().upper()

    @field_validator("confidence", mode="before")
    @classmethod
    def _clip(cls, v):
        v = float(v)
        if v > 1.0:  # some models answer on a 0-100 scale
            v = v / 100.0
        return min(max(v, 0.0), 1.0)


Decision = Literal["ACCEPT", "REPROPOSE", "ESCALATE"]


class CaseState(BaseModel):
    """Single source of truth for one case/stage. Only the orchestrator writes it;
    each agent receives a minimal view built from it."""
    case: Case
    stage: Stage
    system: str = "veridx"
    proposals: list[Proposal] = Field(default_factory=list)
    claims: list[Claim] = Field(default_factory=list)
    claim_checks: list[ClaimCheck] = Field(default_factory=list)
    verdicts: list[Verdict] = Field(default_factory=list)
    verdict_history: list[list[Verdict]] = Field(default_factory=list)
    claim_history: list[dict] = Field(default_factory=list)
    raw_score: Optional[float] = None
    confidence: Optional[float] = None
    decision: Optional[Decision] = None
    loops: int = 0
    tool_calls: list[dict] = Field(default_factory=list)
    trace: list[dict] = Field(default_factory=list)
    usage: dict = Field(default_factory=dict)
    errors: list[str] = Field(default_factory=list)

    @property
    def final(self) -> Optional[Proposal]:
        return self.proposals[-1] if self.proposals else None

    def log(self, step: str, **info) -> None:
        self.trace.append({"step": step, **info})


class RunRecord(BaseModel):
    """What every system (baselines and VeriDx) writes per case/stage."""
    system: str
    case_id: int
    stage: Stage
    gold: str
    initial_prediction: Optional[str] = None   # first proposer answer (for flip analysis)
    prediction: Optional[str] = None
    top5: list[str] = Field(default_factory=list)
    differential_raw: list[str] = Field(default_factory=list)
    recommended_tests: list[str] = Field(default_factory=list)
    confidence: Optional[float] = None
    decision: Optional[str] = None
    agent_predictions: dict[str, Optional[str]] = Field(default_factory=dict)
    usage: dict = Field(default_factory=dict)
    latency_s: float = 0.0
    error: Optional[str] = None
    detail: dict = Field(default_factory=dict)
