"""Turn calibration-mode serial output into the CAL_WL1 / CAL_WL2 tables for calibration.h.

1. Put the upstream node in calibration mode (hold the user button 3 s; the LED turns white).
2. Start with the water at the TOP of WL2 and lower it in 0.5 cm steps (or raise it from empty).
   At every step press the button once: the node prints  MARK,<n>,<wl1_mV>,<wl2_mV>
3. Save the serial log (PlatformIO: `pio device monitor | tee cal.log`) and write the true
   depth of each mark (cm, measured with a ruler on the channel wall) in a second file, one per line.

    python tools/fit_calibration.py cal.log depths.txt

Depth is measured from the bottom edge of WL1. WL2 depth = depth - WL2_OFFSET_CM.
"""
import sys

WL2_OFFSET_CM = 3.0


def main(log_path: str, depth_path: str) -> None:
    marks = []
    for line in open(log_path, encoding="utf-8", errors="ignore"):
        if line.startswith("MARK,"):
            _, n, mv1, mv2 = line.strip().split(",")[:4]
            marks.append((int(n), float(mv1), float(mv2)))
    depths = [float(x) for x in open(depth_path) if x.strip()]
    if len(depths) != len(marks):
        sys.exit(f"{len(marks)} MARK lines but {len(depths)} depths: they must match")

    def table(points):
        pts = {}
        for mv, cm in points:
            if 0 <= cm <= 4.0:
                pts[round(mv)] = cm
        rows = sorted(pts.items())
        # keep it monotonic: drop points whose depth goes down as mV goes up (noise)
        clean, best = [], -1.0
        for mv, cm in rows:
            if cm > best:
                clean.append((mv, cm))
                best = cm
        return clean

    wl1 = table([(m[1], d) for m, d in zip(marks, depths)])
    wl2 = table([(m[2], d - WL2_OFFSET_CM) for m, d in zip(marks, depths)])
    for name, rows in (("CAL_WL1", wl1), ("CAL_WL2", wl2)):
        body = ", ".join(f"{{ {mv:4d}, {cm:.1f}f }}" for mv, cm in rows)
        print(f"static const CalPoint {name}[] = {{ {body} }};")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
