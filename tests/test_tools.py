from veridx.jsonparse import extract_json
from veridx.tools import case_search, diagnosis_match
from veridx.tools.text import norm_name, token_set_similarity


def test_extract_json_variants():
    assert extract_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert extract_json('<think>{"x": 0}</think> Final: {"a": 2,}') == {"a": 2}
    assert extract_json('prose {"a": {"b": "}"}} more') == {"a": {"b": "}"}}


def test_norm_name():
    assert norm_name("Bardet-Biedl Syndrome") == norm_name("bardet biedl syndrome")
    assert norm_name("Mucopolysaccharidosis type II") == "mucopolysaccharidosis type 2"
    assert norm_name("OBSOLETE: Vibratory angioedema") == "vibratory angioedema"


def test_token_similarity():
    assert token_set_similarity("Trisomy 18 syndrome", "trisomy 18") == 1.0
    assert token_set_similarity("Marfan syndrome", "Trisomy 18") == 0.0


def test_diagnosis_match_offline():
    assert diagnosis_match("Bardet Biedl syndrome", "Bardet-Biedl syndrome").match
    assert diagnosis_match("Trisomy 18 (Edwards syndrome)", "Trisomy 18").match
    assert not diagnosis_match("Marfan syndrome", "Trisomy 18").match
    assert diagnosis_match("", "Trisomy 18").method == "empty"


def test_case_search_finds_relevant_sentence(cases):
    c5 = next(c for c in cases if c.case_id == 5)
    hits = case_search("vibration triggers angioedema", c5.initial, k=2)
    assert hits and "angioedema" in hits[0].sentence.lower()
