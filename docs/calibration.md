# Calibration and validation procedure

The thresholds in `firmware/upstream/include/config.h` are starting values. This page turns
them into **measured** values and produces the evidence tables for the report.

## 1. Water-level strips (ADC mV → cm)

1. Mount WL1 and WL2 as in `docs/hardware.md` §5.2, and use the ruler they are fixed to for the depth, counting from the bottom edge of WL1.
2. Flash the upstream node, open the serial monitor and save it: `pio device monitor -d firmware/upstream | tee experiments/calibration/cal_wl.log`
3. Hold the user button 3 s. The LED turns white (calibration mode) and `RAW,…` lines start.
4. Tape over the hole in the jar and fill to the top of WL2 (about 7 cm). Lower the water 0.5 cm at a time with a syringe/cup. At every step, wait 3 s, then press the button once to print a `MARK,n,wl1_mV,wl2_mV` line.
5. Write the true depth of each mark (one per line) in `experiments/calibration/depths.txt`.
6. `python tools/fit_calibration.py experiments/calibration/cal_wl.log experiments/calibration/depths.txt` and paste the output into `calibration.h`.
7. Repeat the whole thing once more on another day. If the two tables differ by more than about 0.3 cm, the strips are corroding or the water conductivity changed, so note it in the report as a limitation.

**WL3 (downstream):** only the dry/wet threshold matters. Read the mV value dry and just touching water, then set `WL3_WET_MV` halfway between them.

**Raindrop module:** read the mV value with the plate dry and fully wet, then set `RAIN_DRY_MV` and `RAIN_WET_MV`.

## 2. Detection thresholds (calibration runs)

Record **5 runs of each** with the serial log and the dashboard running. Save each run's telemetry with:
`mongoexport --db kepalaair --collection readings --query '{"node":"upstream"}' --type csv --fields ts,level_cm,rise_cms,wl1_cm,wl2_cm --out experiments/calibration/<run>.csv`

| Run type | How | Expected |
|---|---|---|
| Slow pour | pour 200 mL steadily over 10 to 15 s | rise 0.1–0.4 cm/s, no surge |
| Sudden surge | pour 600 mL from a jug in about 2 s | surge detected |
| Splash | flick water at the strips, no level change | no surge |
| Sustained high water | fill slowly to 3+ cm and hold | WATCH, no surge |
| Sensor disconnection | pull WL2's signal wire during a run | `sensor_fault` in heartbeat, no false surge |

Plot peak rise rate per run (slow pours vs surges). Choose `R_EVAC_CMS` in the gap between the two groups, nearer the slow-pour side for safety. Also compare `MEDIAN_N` 3 vs 5 and `WINDOW_N` 5 / 10 / 15 (0.5 / 1.0 / 1.5 s): pick the fastest setting that still rejects every splash.

**Then freeze `config.h`, commit it, and note the commit hash.**

## 3. Validation runs (after freezing)

New runs, same five types, **at least 10 surges**. Record for each surge: detected (yes/no), detection type (WL2/OVERRIDE), latency (ms), lead time (s). Fill in `docs/test_results.md`. Report the false-alarm count from the non-surge runs. Only these validation runs go into the report's results, because the calibration runs were used to choose the thresholds.

## 4. Checking the firmware against the shared test vectors

`python tools/check_firmware_detector.py` compiles `detector.cpp` on the PC and replays
`tests/vectors/rise_rate.json`. If you change `config.h` thresholds, regenerate the vectors
(`python tools/make_vectors.py` after editing `DetectorParams` in `cloud/kepalaair/riserate.py`
to the same values) and check that both still agree.
