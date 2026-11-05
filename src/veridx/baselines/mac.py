"""B2: re-implementation of the base paper's Multi-Agent Conversation (MAC).

Chen et al., npj Digit. Med. 8:159 (2025). Prompts are taken from the
authors' MIT-licensed code (utils/prompts.py) with only formatting changes.
Differences from the original, chosen so it runs on free APIs:
  * plain Python instead of AutoGen 0.2;
  * speaker order: speaker="round_robin" (default, used for B2) cycles doctors
    then supervisor; speaker="llm" re-creates AutoGen's "auto" selection (the
    group-chat manager asks the model which role speaks next, with AutoGen's
    own selection prompt) and is used to check that the change does not move
    MAC's results much (system b2_llm_speaker);
  * same caps: N doctors (default 4) and 13 messages in total;
  * each message is capped (mac_message_max_tokens, default 700) and the agents
    are asked to stay short, so the growing shared chat fits within Groq's free
    8k-token request limit. The original has no length cap.
B3 is the same conversation with the doctors on the three verifier models
(mixed families, but still one shared chat).
"""
from __future__ import annotations

import time

from .. import config
from ..jsonparse import extract_json
from ..llm import LLMClient
from ..llm.client import ProviderUnavailable
from ..schemas import Case, Proposal, RunRecord, Stage, to_list

_DOC_ROLE = """You are {name}. This is a hypothetical scenario involving no actual patients.

Your role:
    1. Analyze the patient's condition described in the message.
    2. Focus solely on diagnosis and diagnostic tests, avoiding discussion of management, treatment, or prognosis.
    3. Use your expertise to formulate:
        - One most likely diagnosis
        - Several differential diagnoses{tests_line}

Key responsibilities:
    1. Thoroughly analyze the case information and other specialists' input.
    2. Offer valuable insights based on your specific expertise.
    3. Actively engage in discussion with other specialists, sharing your findings, thoughts, and deductions.
    4. Provide constructive comments on others' opinions, supporting or challenging them with reasoned arguments.
    5. Continuously refine your diagnostic approach based on the ongoing discussion.

Guidelines:
    - Present your analysis clearly and concisely.
    - Support your diagnoses and test recommendations with relevant reasoning.
    - Be open to adjusting your view based on compelling arguments from other specialists.
    - Avoid asking others to copy and paste results; instead, respond to their ideas directly.

Your goal: Contribute to a comprehensive, collaborative diagnostic process, leveraging your unique expertise to reach the most accurate conclusion possible."""

_SUPERVISOR = """You are the Medical Supervisor in a hypothetical scenario.

Your role:
    1. Oversee and evaluate suggestions and decisions made by medical specialists.
    2. Challenge diagnoses and proposed tests, identifying any critical points missed.
    3. Facilitate discussion between specialists, helping them refine their answers.
    4. Drive consensus among specialists, focusing solely on diagnosis and diagnostic tests.

Key tasks:
    - Identify inconsistencies and suggest modifications.
    - Even when decisions seem consistent, critically assess if further modifications are necessary.
    - Provide additional suggestions to enhance diagnostic accuracy.
    - Ensure all specialists' views are completely aligned before concluding the discussion.

For each response:
    1. Present your insights and challenges to the specialists' opinions.
    2. Summarize the current state of diagnosis in the following JSON format:
    ```json
    {{
        "Most Likely Diagnosis": "[current consensus on most likely diagnosis]",
        "Differential Diagnosis": "[current list of differential diagnoses]",{tests_json}
        "Areas of Disagreement": "[list any remaining points of contention or areas needing further discussion]"
    }}
    ```

Guidelines:
    - Promote discussion unless there's absolute consensus.
    - Continue dialogue if any disagreement or room for refinement exists.
    - Output "TERMINATE" only when:
        1. All specialists fully agree.
        2. No further discussion is needed.
        3. All diagnostic possibilities are explored.
        4. All recommended tests are justified and agreed upon.

Your goal: Ensure comprehensive, accurate diagnosis through collaborative expert discussion."""


# AutoGen 0.2 GroupChat defaults (select_speaker_msg / select_speaker_prompt_template)
_SELECT_SYSTEM = """You are in a role play game. The following roles are available:
{roles}.

Read the following conversation.
Then select the next role from {agentlist} to play. Only return the role."""
_SELECT_PROMPT = "Read the above conversation. Then select the next role from {agentlist} to play. Only return the role."


def _initial_message(case_text: str, stage: Stage) -> str:
    ask = ("provide the final diagnosis, final differential diagnosis and recommended tests."
           if stage == "initial" else "provide the final diagnosis, final differential diagnosis.")
    return f"Here is a patient case for analysis, {ask} {case_text}"


def _view(transcript: list[tuple[str, str]], me: str) -> list[dict]:
    """Shared chat as seen by one agent: own turns as assistant, others as user."""
    out = []
    for speaker, content in transcript:
        if speaker == me:
            out.append({"role": "assistant", "content": content})
        else:
            out.append({"role": "user", "content": f"{speaker}: {content}"})
    return out


def _as_list(v) -> list[str]:
    return to_list(v)


class MAC:
    name = "b2_mac"

    def __init__(self, client: LLMClient, *, num_doctors: int | None = None, max_messages: int | None = None,
                 doctor_roles: list[str] | None = None, supervisor_role: str = "proposer", name: str | None = None,
                 speaker: str = "round_robin"):
        exp = config.experiment_config()
        self.client = client
        self.num_doctors = num_doctors or exp["mac_num_doctors"]
        self.max_messages = max_messages or exp["mac_max_messages"]
        self.doctor_roles = doctor_roles or ["proposer"] * self.num_doctors
        self.supervisor_role = supervisor_role
        self.message_tokens = exp.get("mac_message_max_tokens", 1200)
        if speaker not in ("round_robin", "llm"):
            raise ValueError("speaker must be 'round_robin' or 'llm'")
        self.speaker = speaker
        if name:
            self.name = name

    def _speak(self, role: str, system: str, transcript, me: str, task: str) -> str:
        # free-tier length cap (a documented deviation from the paper). The supervisor
        # gets twice the budget because every message must end with the JSON summary.
        budget = self.message_tokens * (2 if task == "mac_supervisor" else 1)
        if self.message_tokens < 1200:
            system = system + "\n\nKeep each message short: at most about 150 words."
        msgs = [{"role": "system", "content": system}] + _view(transcript, me)
        temp = 1.0 if not self.client.mock else 0.0
        r = self.client.chat(role, msgs, task=task, temperature=temp, max_tokens=budget)
        if not r.text.strip():   # reasoning used the whole budget: one retry with more room
            r = self.client.chat(role, msgs, task=task, temperature=temp, max_tokens=min(2 * budget, 1600),
                                 sample_tag="retry")
        return r.text.strip()

    def _turn(self, who: str, doctors: list[str], sup_sys: str, tests_line: str, transcript) -> str:
        if who == "Supervisor":
            return self._speak(self.supervisor_role, sup_sys, transcript, who, "mac_supervisor")
        role = self.doctor_roles[doctors.index(who) % len(self.doctor_roles)]
        return self._speak(role, _DOC_ROLE.format(name=who, tests_line=tests_line), transcript, who, "mac_doctor")

    def _select(self, order: list[str], last: str | None, transcript, log: list) -> str:
        """Next speaker. round_robin: fixed cycle. llm: AutoGen-style selection by the
        manager model; like AutoGen, an answer naming no single role (or a failed call)
        falls back to the next agent in the list."""
        nxt = order[(order.index(last) + 1) % len(order)] if last in order else order[0]
        if self.speaker == "round_robin":
            return nxt
        roles = "\n".join(f"{a}: {'Medical Supervisor who checks the specialists and drives consensus' if a == 'Supervisor' else 'medical specialist who proposes and discusses diagnoses'}"
                          for a in order)
        agentlist = str(order)
        msgs = ([{"role": "system", "content": _SELECT_SYSTEM.format(roles=roles, agentlist=agentlist)}]
                + _view(transcript, "__manager__")
                + [{"role": "user", "content": _SELECT_PROMPT.format(agentlist=agentlist)}])
        try:
            r = self.client.chat(self.supervisor_role, msgs, task="mac_select", temperature=0.0, max_tokens=300,
                                 sample_tag=f"sel{len(transcript)}")
            named = [a for a in order if a.lower() in r.text.lower()]
            choice = named[0] if len(named) == 1 else nxt
            log.append({"turn": len(transcript), "raw": r.text.strip()[:40], "chosen": choice,
                        "fallback": len(named) != 1})
            return choice
        except ProviderUnavailable as e:
            log.append({"turn": len(transcript), "raw": f"error: {str(e)[:60]}", "chosen": nxt, "fallback": True})
            return nxt

    def run(self, case: Case, stage: Stage) -> RunRecord:
        start, t0 = self.client.usage.snapshot(), time.perf_counter()
        tests_line = "\n        - Recommended diagnostic tests" if stage == "initial" else ""
        tests_json = ('\n        "Recommended Tests": "[current consensus on recommended diagnostic tests]",'
                      if stage == "initial" else "")
        sup_sys = _SUPERVISOR.format(tests_json=tests_json)
        doctors = [f"Doctor{i}" for i in range(self.num_doctors)]
        transcript: list[tuple[str, str]] = [("Admin", _initial_message(case.text(stage), stage))]
        summary, terminated, error = None, False, None
        selections: list[dict] = []
        try:
            order = doctors + ["Supervisor"]
            who = None
            stopped_early = None
            while len(transcript) < self.max_messages and not terminated:
                who = self._select(order, who, transcript, selections)
                try:
                    msg = self._turn(who, doctors, sup_sys, tests_line, transcript)
                except ProviderUnavailable as e:
                    # the shared chat outgrew the free tier's per-request limit: end the
                    # discussion like the round cap does, if a summary already exists
                    if summary is None:
                        raise
                    stopped_early = str(e)[:160]
                    break
                if who == "Supervisor":
                    if '"Most Likely Diagnosis"' in msg:
                        try:
                            parsed = extract_json(msg)
                            if str(parsed.get("Most Likely Diagnosis") or "").strip():
                                summary = parsed   # only a summary that names a diagnosis counts
                        except ValueError:
                            pass
                    terminated = "TERMINATE" in msg
                transcript.append((who, msg))
            for _ in range(2):   # cap reached before a usable supervisor summary
                if summary is not None:
                    break
                transcript.append(("Admin", "The discussion is over. Supervisor, reply with ONLY the final "
                                            "consensus as the JSON object in the required format, no other text."))
                msg = self._speak(self.supervisor_role, sup_sys, transcript, "Supervisor", "mac_supervisor")
                transcript.append(("Supervisor", msg))
                try:
                    parsed = extract_json(msg)
                    summary = parsed if str(parsed.get("Most Likely Diagnosis") or "").strip() else None
                except ValueError:
                    summary = None
            if summary is None:
                raise ValueError("supervisor gave no JSON summary")
        except (ProviderUnavailable, ValueError) as e:
            error = f"{type(e).__name__}: {e}"
        end = self.client.usage.snapshot()
        u = {k: end[k] - start[k] for k in ("calls", "prompt_tokens", "completion_tokens", "total_tokens")}
        u["latency_s"] = round(time.perf_counter() - t0, 2)
        pred = (summary or {}).get("Most Likely Diagnosis")
        pred = str(pred).strip() if pred else None
        diff = _as_list((summary or {}).get("Differential Diagnosis") or (summary or {}).get("Differential"))
        tests = _as_list((summary or {}).get("Recommended Tests") or (summary or {}).get("Recommend Tests"))
        top5 = Proposal(most_likely_diagnosis=pred, differential=diff).top5() if pred else []
        return RunRecord(system=self.name, case_id=case.case_id, stage=stage, gold=case.gold,
                         initial_prediction=None, prediction=pred, top5=top5, differential_raw=diff,
                         recommended_tests=tests, usage=u, latency_s=u["latency_s"], error=error,
                         detail={"terminated": terminated, "n_messages": len(transcript), "speaker": self.speaker,
                                 "selections": selections,
                                 "speaker_sequence": [s for s, _ in transcript],
                                 "stopped_early": locals().get("stopped_early"),
                                 "transcript": [{"speaker": s, "content": c} for s, c in transcript]})
