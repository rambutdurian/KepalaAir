# KepalaAir – Handover and Work Split

Last updated: 31 Dec 2026. Read this first if you are picking up the project. Then read `README.md`, `docs/architecture.md` and `docs/mqtt_protocol.md`, in that order.

## What changed on 31 Dec

- **The team chose the simple river model.** The water is poured in by hand from a jug, so no pump or valve is needed.
- **The siren transistor is now an S9013** instead of an S8050. It goes in the same breadboard holes, with the same leg order (E, B, C). No code change.
- **The servo capacitor is 470 µF 50 V** instead of 16 V. The higher voltage rating is fine; it is only a little bigger.

## What changed on 30 Dec

- **The river model is now much simpler:** a food jar with one 10 mm hole on a stack of books, and a food tray below. The one-page plan is `docs/simple_model.pdf`, with a 3D file in `docs/models/simple_model.stl`. It is checked by simulation only, not built yet.
- **No longer needed:** the corrugated board, the cut 1.5 L bottle, the splash card and the river stands. The zigzag plan (`docs/river_model.pdf`) stays in the repo as an optional bigger version.

## What changed on 27 Dec

- **All of these changes are on GitHub `main`.** Pull before you start working.
- **The docs now use the SVG diagrams.** The older PNG copies were removed from the repo.
- **Both nodes now use a Cytron Maker Feather AIoT S3.** The team owns two, so the ESP32 DevKit V1 is dropped. The downstream pins, firmware, diagrams and docs were updated to match.
- **Both firmware projects compile with no errors** (Arduino-ESP32 2.0.17, the pinned version). Neither has run on a real board yet.
- **New build guide:** `docs/wiring_guide.pdf` has a breadboard picture for each node and a wire-by-wire checklist.
- **New river and waterfall plan:** `docs/river_model.pdf` has the drawing with sizes, pieces to cut, build steps and an empty test table. The sizes are calculated and the model is not built or tested yet. A 3D file is in `docs/models/river_model.stl`, and `docs/hardware.md` §5.5 lists what goes inside and outside each electronics box.
- The servo PWM now uses 14 bits, because the ESP32-S3 does not support 16. The upstream battery reading now uses the datasheet factor (0.6).
- V-ONE (from the labs) was looked at. Recommendation: keep our own dashboard as the main one; mirroring readings to V-ONE from the VM is optional, after the prototype works.

## 1. Where the project stands

| Area | State | Verified how |
|---|---|---|
| Architecture, protocol, hardware docs and diagrams | Done | Reviewed |
| Cloud: ingest, hazard engine, MongoDB store, Flask API, SSE | Done | 29 pytest tests pass |
| Mosquitto with TLS, passwords and ACL | Done | End-to-end run on a real broker: EVACUATE in about 7 ms, ACL denies `upstream` → `alert` |
| Dashboard | Done | Run against the simulator |
| Simulator (`tools/simulate.py`) | Done | Interactive and `--auto` modes |
| Upstream and downstream firmware | **Compiles, not yet run on a board** | Both built for the Maker Feather on 27 Dec with placeholder `secrets.h`; the detector is checked against the shared vectors |
| Wiring guide for both nodes | Done | Signal wires checked against `config.h` and the Cytron pinout; not yet built on real parts |
| River model (simple jar version) | **Planned, not built** | Checked by simulation with the detection code; needs a round food jar, books, a food tray, a sponge, a 15 cm ruler and tape or hot glue |
| Parts | **Bought:** S9013. **In the cart:** 470 µF 50 V capacitor. **Still to confirm:** 3 water-level strips, 1 kΩ resistors | List in `docs/hardware.md` §6 |
| GCP VM deployment | **Not done** (no update since 8 Dec) | `docs/deployment.md` + `cloud/deploy/setup_vm.sh` are ready |
| Hardware build, calibration, validation runs | **Not done.** The upstream board, rain sensor and RTC can be wired now | Templates are in `docs/calibration.md` and `docs/test_results.md` |
| Report | Outline done; the team report doc has every heading in place (cover with GitHub link, numbered sections 1–9 with all subsections, unnumbered References and Appendices). No body text yet | `docs/report_outline.md` says what goes under each heading |
| Video | **On hold by team decision** until the hardware works and the report is drafted | Script and shot list will be written then |

## Next actions (in order)

1. **Buy the three water-level strips and small parts** from a physical shop, by 31 Dec. The river model uses things from home. Everything else waits for the strips.
2. **Create the GCP VM** with `docs/deployment.md`. Choose **Ubuntu 24.04 LTS**, not the 26.04 image from Lab 5, because `setup_vm.sh` installs MongoDB for 24.04. Use port 8883 (TLS), not Lab 5's open port 1883. Then point `tools/simulate.py` at it.
3. **Wire upstream** (board, rain, RTC) from `docs/wiring_guide.pdf`, create `secrets.h`, flash it and check the serial monitor.
4. Wire downstream, flash it, and connect both boards to the VM.
5. Write report sections 2, 3 and 4 in parallel. The design is fixed.

**Most urgent risk:** time. There are 4 days left (from 30 Dec), and the strips, the VM, calibration and the video are all still open.

## 2. Work split

The split follows the system boundary. `docs/mqtt_protocol.md` is the contract between the two sides. **Neither member changes a topic or payload without telling the other.**

Member B carries the hardware risk and the physical demo, so Member A takes the data analysis and the video script to keep the load even.

| Responsibility | **Member A – Cloud, data and report lead** | **Member B – Hardware, firmware and demo lead** |
|---|---|---|
| Cloud and dashboard | Lead: GCP VM, Mosquitto, ingest, API, dashboard, HTTPS | Support |
| Hardware and firmware | Integration support (MQTT/TLS problems, broker logs) | Lead: parts, wiring, compile and fix both firmware projects, river model |
| Calibration and validation | Logging, CSV processing, graphs, statistics for Section 7 | Experimental setup and running every test |
| Cloud failure tests | Lead (ingest restart, ACL, early ALL-CLEAR, replay, DB reset) | Physical failure tests (power cut, reboot, broker down) |
| Report | Sections 2, 4, 5, 6, 8, front matter, references; helps with 7 | Sections 3 and 7, photos, wiring figures |
| Video | Script and storyboard (lead), dashboard and architecture recording, captions, review | Filming the physical demo, video editing (lead) |
| Shared | Introduction, conclusion, proofread, link check, final submission | Same |

These roles were confirmed on 27 Dec. **One person owns each half end to end.**

### Where each rubric mark comes from

| Rubric component | Marks | Evidence | Owner |
|---|---|---|---|
| Design and implementation | 35 | Report sections 2–5 and 7, the GitHub repo, the physical demo | Both |
| Technical documentation | 35 | The whole report, diagrams, sensor justification, references, README | A leads, B for hardware |
| SDG 11 impact and innovation | 10 | Report sections 6 and 8 | A |
| Video | 20 | The YouTube demo | B leads, A scripts |

## 3. Timeline to 3 Jan 2027 (revised 27 Dec)

This replaces the 8 Dec timeline, whose hardware dates have passed. Take photos and short clips while building, so the report and video have footage.

| Date | Member A | Member B | Joint checkpoint |
|---|---|---|---|
| 28 Dec | Create the VM, run `setup_vm.sh`, simulator → online dashboard; start report sections 2 and 4 | Buy the parts; wire and flash the upstream board, rain sensor and RTC | Dashboard online; upstream board running |
| 29 Dec | Help with TLS and broker problems; continue sections 2 and 4 | Add WL1 and WL2; wire and flash the downstream node | Bench surge → siren → dashboard → ACK → ALL-CLEAR |
| 30 Dec | Fit calibration, graphs; sections 5, 6, 8 | Build the river model from `docs/simple_model.pdf`; calibrate the strips; draft section 3 | Thresholds frozen in `config.h` |
| 31 Dec | Process validation CSVs, statistics; cloud failure tests; video script | Validation runs (aim for ≥10 surges and ≥5 of each false-alarm type); physical failure tests; film the demo | `docs/test_results.md` complete |
| 1 Jan | Assemble the full report; record the dashboard | Edit and upload the video (unlisted); section 7 | Report draft and video link ready |
| 2 Jan | Proofread; check every link in a private window | Same | Push the final repo, tag `v1.0.0` |
| 3 Jan | **Submit the PDF on eLEARN@USM by midday**, well before the 11:59 pm deadline | | |

If time runs short, cut the number of validation runs before cutting the report or the video, and report the real number of runs.

## 4. How to continue working

- **Repo:** https://github.com/rambutdurian/KepalaAir. Clone it, branch per task (`fw-downstream`, `report-sec3`, …), and merge to `main` when it works.
- **Never commit** `secrets.h`, `.env` or the certificate private keys. They are in `.gitignore`. Keep checking `git status` before every commit.
- **Run the tests** before pushing cloud changes: `cd cloud && PYTHONPATH=. python -m pytest -q ../tests`.
- **Data:** calibration CSVs go in `experiments/calibration/`, final result CSVs in `experiments/validation/`. Naming rules are in `experiments/README.md`.
- **Changing thresholds:** edit `firmware/upstream/include/config.h`, then regenerate the vectors (`tools/make_vectors.py`) so the Python and C++ checks still agree.
- **If you get stuck on the protocol:** `docs/mqtt_protocol.md` is the source of truth. The code follows it, not the other way round.

## 5. Open decisions
- HTTPS for the dashboard: a free domain plus Let's Encrypt, or document plain HTTP as a known limitation.
- Video length: the brief gives no limit, so confirm with the lecturer (aim for 5–7 minutes).
- Whether to keep the VM running after submission so the dashboard link works for marking. The e2-small costs about USD 15 a month, so check your credits.
