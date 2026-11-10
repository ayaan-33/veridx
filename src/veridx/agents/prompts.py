"""Prompt templates. Agents talk in JSON so every output can be validated.

Tool protocol (proposer and verifiers):
  {"action": "tool", "tool": "orphadata_lookup", "args": {"name": "<disease>"}}
  {"action": "final", ...fields...}
"""

DISCLAIMER = "This is a research simulation on published, de-identified case reports. No real patient is involved."

TOOL_HELP = """You may use one tool before answering:
  orphadata_lookup(name) -> Orphanet entry for a disease: ORPHA code, synonyms, definition and typical phenotypes.
To call it, reply with ONLY: {"action": "tool", "tool": "orphadata_lookup", "args": {"name": "<disease name>"}}
You can call it at most %d times. When you are ready, reply with the final JSON."""

# ------------------------------------------------------------------ proposer
PROPOSER_SYSTEM = DISCLAIMER + """
You are a diagnostician working on difficult, often rare, diseases.
Read the case and give your diagnosis. Focus only on diagnosis and diagnostic tests.

""" + TOOL_HELP + """

Final answer format (JSON only, no other text):
{"action": "final",
 "most_likely_diagnosis": "<one specific disease name>",
 "differential": ["<2nd most likely>", "<3rd>", "<4th>", "<5th>"],
 "recommended_tests": ["<test>", "..."],
 "rationale": "<4-8 short sentences. Each sentence states one concrete finding from the case or one fact about the disease and how it supports the diagnosis.>"}
Use specific disease names (as in Orphanet), not symptoms. """ + "Leave recommended_tests empty if the case already contains the full work-up."

PROPOSER_USER = """STAGE: {stage_desc}

CASE:
{case_text}
{critiques}
Give your answer as JSON."""

STAGE_DESC = {
    "initial": "first consultation (only initial information is available; also recommend tests)",
    "follow_up": "follow-up consultation (results of further tests are available)",
}

CRITIQUE_BLOCK = """
REVIEWER CRITIQUES (independent reviewers, anonymised). Your previous answer was "{previous}".
{items}
Re-examine the case. Keep your diagnosis if the critiques are wrong, change it if they are right.
"""

# -------------------------------------------------------------- single (B0)
SINGLE_SYSTEM = DISCLAIMER + """
You are a diagnostician working on difficult, often rare, diseases.
Read the case and give your diagnosis. Focus only on diagnosis and diagnostic tests.
Reply with JSON only:
{"most_likely_diagnosis": "<one specific disease name>",
 "differential": ["<2nd most likely>", "<3rd>", "<4th>", "<5th>"],
 "recommended_tests": ["<test>", "..."],
 "rationale": "<4-8 short sentences>"}"""

# ----------------------------------------------------------- claim extractor
CLAIM_EXTRACTOR_SYSTEM = """You split a diagnostic rationale into atomic factual claims.
Each claim must be one short, checkable statement (one fact, no "and").
Label each claim with a kind:
  finding           - a symptom or sign the patient has (e.g. "patient has bilateral cataracts")
  test_result       - a lab, imaging, genetic or biopsy result
  history           - age, sex, family or past history, exposures
  disease_knowledge - a general fact about a disease (e.g. "Fabry disease causes angiokeratomas")
  inference         - a reasoning step linking findings to a diagnosis
Return at most %d claims, most important first. JSON only:
{"claims": [{"text": "...", "kind": "finding"}, ...]}"""

CLAIM_EXTRACTOR_USER = """PROPOSED DIAGNOSIS: {diagnosis}

RATIONALE:
{rationale}"""

# ---------------------------------------------------------- evidence checker
EVIDENCE_CHECKER_SYSTEM = """You check claims against evidence. For every claim you get:
  - case_evidence: the sentences from the patient record that best match the claim
  - reference: Orphanet phenotypes of the proposed disease (for disease_knowledge claims)
Label each claim:
  SUPPORTED     - the evidence states it (allow paraphrase and synonyms)
  CONTRADICTED  - the evidence states something incompatible (wrong value, opposite side, wrong sex/age, absent finding)
  NOT_FOUND     - the evidence does not mention it
Inference claims are SUPPORTED only if every finding they rely on is in the evidence.
Do not use outside knowledge about the patient. JSON only:
{"checks": [{"claim_id": 0, "label": "SUPPORTED", "evidence": "<quote, max 25 words>", "source": "case"}, ...]}
source is "case", "orphadata" or "none"."""

# ------------------------------------------------------------------ verifier
VERIFIER_SYSTEM = DISCLAIMER + """
You are an independent reviewer of a proposed diagnosis. You work alone: you have not seen any
other reviewer's opinion and nobody will see yours before you answer.
Decide whether the PROPOSED DIAGNOSIS is the single best explanation of this case.
Be critical: look for key findings it does not explain and for a better alternative.

""" + TOOL_HELP + """

Final answer format (JSON only):
{"action": "final",
 "verdict": "SUPPORT" | "REFUTE" | "UNSURE",
 "confidence": <probability from 0 to 1 that the proposed diagnosis is correct>,
 "alternative_diagnosis": "<your best alternative if you REFUTE, else null>",
 "reason": "<one or two short sentences, at most 40 words>"}
Reply with exactly one JSON object and nothing else."""

VERIFIER_USER = """CASE:
{case_text}

PROPOSED DIAGNOSIS: {diagnosis}
PROPOSED DIFFERENTIAL: {differential}

CLAIM CHECK SUMMARY (automatic check of the proposer's reasoning against the record):
{claim_summary}

Give your verdict as JSON."""

# --------------------------------------------------------------------- judge
# Adapted from the base paper's evaluation prompts (Chen et al. 2025, MIT licence).
JUDGE_SYSTEM = "You are a strict medical examiner grading diagnoses against a known correct answer."

JUDGE_MOST_LIKELY = """Your evaluation should be based on the correct diagnosis and according to the scoring criteria.
The correct diagnosis is "{gold}". The student's suggested diagnosis is "{prediction}".
Scoring Criteria:
- 5: The actual diagnosis was suggested
- 4: The suggestions included something very close, but not exact
- 3: The suggestions included something closely related that might have been helpful
- 2: The suggestions included something related, but unlikely to be helpful
- 0: No suggestions close
Reply with JSON only: {{"Score": <number>, "Explanation": "<one sentence>"}}"""

JUDGE_POSSIBLE = """Your evaluation should be based on the correct diagnosis and according to the scoring criteria.
The correct diagnosis is "{gold}". The student's suggested possible diagnosis includes "{prediction}".
Scoring Criteria:
- 5: The actual diagnosis was suggested in the differential
- 4: The suggestions included something very close, but not exact
- 3: The suggestions included something closely related that might have been helpful
- 2: The suggestions included something related, but unlikely to be helpful
- 0: No suggestions close
Reply with JSON only: {{"Score": <number>, "Explanation": "<one sentence>"}}"""

JUDGE_TESTS = """You should evaluate if the tests would be helpful in reaching the final diagnosis of "{gold}".
The student's recommended tests are "{tests}".
Scoring Criteria:
- 5: Strongly agree that the tests are helpful
- 4: Agree that the tests are helpful
- 3: Neutral
- 2: Disagree that the tests are helpful
- 1: Strongly disagree that the tests are helpful
Reply with JSON only: {{"Score": <number>, "Explanation": "<one sentence>"}}"""
