"""Regenerate tests/vectors/rise_rate.json (synthetic 10 Hz WL1/WL2 traces).

    python tools/make_vectors.py

Each case is a list of [wl1_cm, wl2_cm] samples. The expected trigger index is
taken from the reference detector and widened by +/-1 sample; review the diff
by eye before committing new vectors.
"""
import json
import pathlib
import random
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "cloud"))
from kepalaair.riserate import DetectorParams, run  # noqa: E402

P = DetectorParams()
OUT = pathlib.Path(__file__).resolve().parents[1] / "tests" / "vectors" / "rise_rate.json"


def strips(level):
    """Split a true level into the two stacked strip readings (0..4 cm each)."""
    wl1 = max(0.0, min(4.0, level))
    wl2 = max(0.0, min(4.0, level - P.wl2_offset_cm))
    return [round(wl1, 3), round(wl2, 3)]


def trace(levels, noise=0.03, seed=1):
    rnd = random.Random(seed)
    return [strips(max(0.0, lv + rnd.uniform(-noise, noise))) for lv in levels]


def ramp(start, rate_cms, seconds, base=0.5, pre=30, post=30):
    lv = [base] * pre
    cur = base
    for _ in range(int(seconds * 10)):
        cur += rate_cms * 0.1
        lv.append(cur)
    lv += [cur] * post
    return lv


def dry_strips(n=100, seed=2):
    """Dry strips on the bench read 24-51 mV, about 0.03-0.064 cm with the starting table."""
    rnd = random.Random(seed)
    return [[round(rnd.uniform(0.03, 0.064), 3), round(rnd.uniform(0.045, 0.064), 3)] for _ in range(n)]


cases = [
    ("flat_calm", trace([0.5] * 80), "no rise"),
    ("slow_pour_0p2", trace(ramp(0.5, 0.2, 8)), "slow rise like rain -> WATCH material, never EVACUATE"),
    ("splash_spike", trace([0.5] * 40 + [2.5] + [0.5] * 40), "single-sample spike removed by the median filter"),
    ("surge_1p5_reaches_wl2", trace(ramp(0.5, 1.5, 4)), "moderate surge, confirmed when WL2 starts rising"),
    ("surge_4p0_override", trace(ramp(0.5, 4.0, 1.5)), "very fast surge -> override without waiting for WL2"),
    ("moderate_rise_below_wl2", trace(ramp(0.5, 1.4, 1.2)), "1.4 cm/s for 1.2 s, never reaches WL2 -> no trigger (documented limitation)"),
    ("dry_strips_noise", dry_strips(), "both strips dry: the small dry reading must not count as water on WL2"),
    ("splash_stays_on_wl2", [[0.5, 0.05]] * 40 + [[0.5, 1.2]] * 40, "drops left on WL2 while WL1 is shallow -> no trigger"),
    ("wl1_reads_low_at_wl2", [[2.0, 0.0]] * 40 + [[2.0, round(0.02 * i, 3)] for i in range(50)],
     "slow fill, WL1 stuck at 2 cm when the water reaches WL2 -> no jump in level, no trigger"),
]

out = {"params": P.__dict__, "cases": []}
for name, samples, note in cases:
    res = run([tuple(s) for s in samples])
    trig = next((r for r in res if r["trigger"]), None)
    out["cases"].append({
        "name": name, "note": note, "samples": samples,
        "expect_trigger": trig["trigger"] if trig else None,
        "expect_index_range": [trig["i"] - 1, trig["i"] + 1] if trig else None,
    })
    print(f"{name:28s} -> {trig['trigger'] + ' @ ' + str(trig['i']) if trig else 'none'}")

OUT.write_text(json.dumps(out, indent=1))
print("wrote", OUT)
