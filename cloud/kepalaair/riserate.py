"""Reference implementation of the upstream signal processing.

The *authoritative* detector runs in the upstream firmware
(firmware/upstream/src/detector.cpp). This Python copy exists so that:
  * the simulator produces realistic numbers,
  * calibration/validation CSV logs can be re-analysed offline
    (tools/analyze_run.py), and
  * both implementations can be checked against the same test vectors
    (tests/vectors/rise_rate.json).
Keep the two in step.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Iterable, Sequence


def median(values: Sequence[float]) -> float:
    s = sorted(values)
    n = len(s)
    mid = n // 2
    return s[mid] if n % 2 else (s[mid - 1] + s[mid]) / 2.0


def slope_per_s(values: Sequence[float], dt_s: float) -> float:
    """Least-squares slope of equally spaced samples, in units per second."""
    n = len(values)
    if n < 2:
        return 0.0
    mean_x = (n - 1) / 2.0
    mean_y = sum(values) / n
    num = sum((i - mean_x) * (y - mean_y) for i, y in enumerate(values))
    den = sum((i - mean_x) ** 2 for i in range(n))
    return (num / den) / dt_s


def interp(table: Sequence[tuple[float, float]], x: float) -> float:
    """Piecewise-linear lookup. table = [(raw_mv, cm), ...] sorted by raw_mv."""
    if x <= table[0][0]:
        return table[0][1]
    for (x0, y0), (x1, y1) in zip(table, table[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0) if x1 != x0 else y1
    return table[-1][1]


@dataclass
class DetectorParams:
    dt_s: float = 0.1               # 10 Hz
    median_n: int = 5
    window_n: int = 10              # 1.0 s slope window
    r_evac_cms: float = 1.0
    delta_min_cm: float = 1.0
    r_confirm_cms: float = 0.3      # WL2 counts as "rising" above this
    confirm_window_s: float = 1.5
    override_factor: float = 2.0    # rise >= 2 x R_EVAC skips WL2 confirmation
    wl2_offset_cm: float = 3.0      # WL2 bottom edge above WL1 bottom edge
    wl1_full_cm: float = 3.8        # WL1 reading treated as "full"
    wl_wet_cm: float = 0.4          # below this a strip counts as dry
    wl1_min_for_wl2_cm: float = 1.5 # WL2 only adds to the level when WL1 is at least this deep


class SurgeDetector:
    """Same algorithm as the firmware: median filter -> level -> LSQ slope -> rule."""

    def __init__(self, p: DetectorParams | None = None):
        self.p = p or DetectorParams()
        self._raw1: deque[float] = deque(maxlen=self.p.median_n)
        self._raw2: deque[float] = deque(maxlen=self.p.median_n)
        self._lvl: deque[float] = deque(maxlen=self.p.window_n)
        self._wl2: deque[float] = deque(maxlen=self.p.window_n)
        self._candidate_left = 0          # samples left in confirmation window
        self.level_cm = 0.0
        self.rise_cms = 0.0

    def combined_level(self, wl1_cm: float, wl2_cm: float) -> float:
        # A wet WL2 above a shallow WL1 is a splash or a wiring fault. WL2 is added on top of WL1, so
        # the level has no step if WL1 reads low when the water reaches WL2.
        if wl2_cm < self.p.wl_wet_cm or wl1_cm < self.p.wl1_min_for_wl2_cm:
            return wl1_cm
        return max(wl1_cm, min(wl1_cm, self.p.wl2_offset_cm) + wl2_cm)

    def step(self, wl1_cm: float, wl2_cm: float) -> str | None:
        """Feed one 100 ms sample (already in cm). Returns 'WL2', 'OVERRIDE' or None."""
        p = self.p
        self._raw1.append(wl1_cm)
        self._raw2.append(wl2_cm)
        f1 = median(self._raw1)
        f2 = median(self._raw2)
        self.level_cm = self.combined_level(f1, f2)
        self._lvl.append(self.level_cm)
        self._wl2.append(f2)
        if len(self._lvl) < p.window_n:
            return None
        self.rise_cms = slope_per_s(list(self._lvl), p.dt_s)
        delta = self._lvl[-1] - self._lvl[0]
        wl2_rising = slope_per_s(list(self._wl2), p.dt_s) >= p.r_confirm_cms or f1 >= p.wl1_full_cm

        fast = self.rise_cms >= p.r_evac_cms and delta >= p.delta_min_cm
        if fast and self.rise_cms >= p.override_factor * p.r_evac_cms:
            self._candidate_left = 0
            return "OVERRIDE"
        if fast and self._candidate_left == 0:
            self._candidate_left = int(round(p.confirm_window_s / p.dt_s))
        if self._candidate_left > 0:
            if wl2_rising:
                self._candidate_left = 0
                return "WL2"
            self._candidate_left -= 1
        return None


def run(samples: Iterable[tuple[float, float]], p: DetectorParams | None = None) -> list[dict]:
    """Run the detector over (wl1_cm, wl2_cm) samples; returns per-sample output."""
    d = SurgeDetector(p)
    out = []
    for i, (a, b) in enumerate(samples):
        trig = d.step(a, b)
        out.append({"i": i, "level_cm": round(d.level_cm, 4), "rise_cms": round(d.rise_cms, 4), "trigger": trig})
    return out
