from veridx.data.loader import make_split, render_presentation


def test_fixture_cases_parse(cases):
    assert [c.case_id for c in cases] == [0, 5, 54]
    for c in cases:
        assert c.gold and c.category and c.pmid
        assert "Basic Information:" in c.initial
        assert len(c.follow_up) >= len(c.initial)


def test_control_characters_are_tolerated(cases):
    # case 54 contains raw control characters that strict JSON rejects
    c54 = next(c for c in cases if c.case_id == 54)
    assert "Clinical Presentation:" in c54.initial


def test_render_plain_string():
    assert render_presentation('"just text"') == "just text"


def test_split_is_stratified_and_complete(cases):
    many = [cases[0].model_copy(update={"case_id": i, "category": "a" if i % 3 else "b"}) for i in range(30)]
    s = make_split(many, n_dev=6, seed=1)
    assert s["n_dev"] == 6 and s["n_test"] == 24
    assert set(s["dev"]).isdisjoint(s["test"])
    assert sorted(s["dev"] + s["test"]) == list(range(30))
    assert make_split(many, 6, 1) == s  # deterministic
