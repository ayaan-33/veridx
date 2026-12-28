from experiments.claim_audit import inspect_claim, counts, metrics, bootstrap
from experiments.paired_audit import paired


def test_review_routes_and_source():
    text = "Test: Left ankle pain for 7 days."
    for claim,reason in [("Right ankle pain","opposing_attribute"),
                         ("Ankle pain for 9 days","unmatched_number"),
                         ("No ankle pain","check_negation"),
                         ("Left ankle pain","lexical_match")]:
        result = inspect_claim(claim,"finding",text)
        assert result["status"] == reason
        assert text[result["offset"]:][:result["length"]] == "Left ankle pain for 7 days."
    assert inspect_claim("Diagnosis","inference",text)["status"] == "external_review"
    assert inspect_claim("New symptom","finding","")["flag"]


def test_case_resampling_and_discordance():
    c = counts([(True,True),(True,False),(False,True)])
    assert metrics(c)["f1"] == .5
    assert bootstrap([[c,c],[c,c]])["difference"] == [0,0]
    s = paired([True,False,True],[False,True,True])
    assert s["a_only"] == s["b_only"] == 1 and s["p_value"] == 1
