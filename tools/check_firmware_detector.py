"""Compile the firmware surge detector on the PC (g++) and replay the shared test vectors.

    python tools/check_firmware_detector.py

Proves the C++ detector (firmware/upstream/src/detector.cpp) gives the same
trigger type and sample index as the Python reference for every vector.
Needs g++ (Linux/macOS, or MSYS2/WSL on Windows). Also runs in CI.
"""
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
FW = ROOT / "firmware" / "upstream"
VECTORS = json.loads((ROOT / "tests" / "vectors" / "rise_rate.json").read_text())

HARNESS = r"""
#include <cstdio>
#include "detector.h"
int main() {
  int ncase; if (scanf("%d", &ncase) != 1) return 2;
  for (int c = 0; c < ncase; c++) {
    int n; scanf("%d", &n);
    SurgeDetector d; int first = -1; int type = 0;
    for (int i = 0; i < n; i++) {
      float a, b; scanf("%f %f", &a, &b);
      SurgeDetector::Trigger t = d.step(a, b);
      if (t != SurgeDetector::NONE && first < 0) { first = i; type = (int)t; }
    }
    printf("%d %d\n", first, type);
  }
  return 0;
}
"""


def main() -> int:
    if not shutil.which("g++"):
        print("g++ not found; skipping (install build-essential / MSYS2 to run this check)")
        return 0
    with tempfile.TemporaryDirectory() as tmp:
        h = pathlib.Path(tmp) / "harness.cpp"
        h.write_text(HARNESS)
        exe = pathlib.Path(tmp) / "det"
        subprocess.run(["g++", "-std=c++17", "-O1", "-w", f"-I{FW / 'include'}", f"-I{FW / 'src'}",
                        str(h), str(FW / "src" / "detector.cpp"), "-o", str(exe)], check=True)
        lines = [str(len(VECTORS["cases"]))]
        for case in VECTORS["cases"]:
            lines.append(str(len(case["samples"])))
            lines += [f"{a} {b}" for a, b in case["samples"]]
        out = subprocess.run([str(exe)], input="\n".join(lines), capture_output=True, text=True, check=True).stdout.split("\n")
    names = {0: None, 1: "WL2", 2: "OVERRIDE"}
    ok = True
    for case, line in zip(VECTORS["cases"], out):
        idx, typ = map(int, line.split())
        got = names[typ] if idx >= 0 else None
        exp = case["expect_trigger"]
        good = got == exp and (exp is None or case["expect_index_range"][0] <= idx <= case["expect_index_range"][1])
        ok &= good
        print(f"{'PASS' if good else 'FAIL'}  {case['name']:28s} expected {exp} got {got} @ {idx}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
