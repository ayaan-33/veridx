import math

from veridx.eval import metrics as M


def test_ece_perfect_and_bad():
    assert M.ece([1.0, 1.0, 0.0, 0.0], [1, 1, 0, 0]) == 0.0
    assert math.isclose(M.ece([0.9] * 10, [0] * 10), 0.9)


def test_kappa():
    assert M.cohen_kappa([1, 0, 1, 0], [1, 0, 1, 0]) == 1.0
    assert M.cohen_kappa([1, 0, 1, 0], [0, 1, 0, 1]) == -1.0


def test_flip_rates():
    r = M.flip_rates([1, 1, 0, 0], [1, 0, 1, 0])
    assert r["right_to_wrong"] == 1 and r["wrong_to_right"] == 1
    assert r["flip_to_wrong_rate"] == 0.5


def test_mcnemar():
    assert M.mcnemar_exact([1, 1, 1], [1, 1, 1])["p_value"] == 1.0
    r = M.mcnemar_exact([1] * 10 + [0] * 5, [0] * 10 + [0] * 5)
    assert r["a_only"] == 10 and r["p_value"] < 0.01


def test_selective_and_aurc():
    conf = [0.9, 0.8, 0.2, 0.1]
    y = [1, 1, 0, 0]
    assert M.selective_accuracy(conf, y, 0.5) == 1.0
    assert M.aurc(conf, y) < M.aurc(conf[::-1], y)


def test_prf():
    r = M.prf([1, 1, 0, 0], [1, 0, 1, 0])
    assert r["precision"] == 0.5 and r["recall"] == 0.5
