"""Reference detector tests + shared test vectors (tests/vectors/rise_rate.json).

The same vectors are meant to be replayed through the firmware detector
(see docs/calibration.md, "Checking the firmware against the vectors").
"""
import json
import pathlib

import pytest

from kepalaair.riserate import interp, median, run, slope_per_s

VECTORS = json.loads((pathlib.Path(__file__).parent / "vectors" / "rise_rate.json").read_text())


def test_median_and_slope():
    assert median([3, 1, 2]) == 2
    assert median([4, 1, 3, 2]) == 2.5
    assert slope_per_s([0, 0.1, 0.2, 0.3], 0.1) == pytest.approx(1.0)
    assert slope_per_s([5, 5, 5], 0.1) == 0


def test_interp_table():
    table = [(0, 0.0), (1000, 1.0), (2000, 3.0)]
    assert interp(table, -5) == 0.0
    assert interp(table, 500) == pytest.approx(0.5)
    assert interp(table, 1500) == pytest.approx(2.0)
    assert interp(table, 9999) == 3.0


@pytest.mark.parametrize("case", VECTORS["cases"], ids=lambda c: c["name"])
def test_vectors(case):
    out = run([tuple(s) for s in case["samples"]])
    triggers = [o for o in out if o["trigger"]]
    if case["expect_trigger"] is None:
        assert not triggers, f"unexpected trigger at sample {triggers[0]['i'] if triggers else None}"
    else:
        assert triggers, "expected a trigger"
        first = triggers[0]
        assert first["trigger"] == case["expect_trigger"]
        lo, hi = case["expect_index_range"]
        assert lo <= first["i"] <= hi
