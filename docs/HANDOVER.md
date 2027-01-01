# KepalaAir – Handover and Work Split

Last updated: 2 Jan 2027, 5:10 am (MY time). Read this first if you are picking up the project. Then read `README.md`, `docs/architecture.md` and `docs/mqtt_protocol.md`, in that order.

## What changed on 2 Jan

- **The server and dashboard are online** on Google Cloud, and **both real boards are connected to them** over a phone hotspot. Details are in `docs/test_results.md` section 0b.
- **Two connection bugs fixed:** the MQTT keepalive was too short for a hotspot, and telemetry and heartbeats were never sent.
- **Use Arduino-ESP32 core 3.0.5** in Arduino IDE for both boards.
- **The alarm path works on real hardware.** Dipping WL1 raised EVACUATE in the cloud. After ACKNOWLEDGE and ALL-CLEAR the downstream board released its alarm and went back to NORMAL.
- **Test siren works** from the dashboard on the real downstream board.
- **Two incidents on the dashboard are not test results:** 3:59 am (simulator) and 4:41 am (WL1 dipped by hand while downstream was not connected yet).
- **Stopped here for the night.** The next job is the river model and the jar tests.

## What changed on 1 Jan

- **Both boards are wired and passed their bench tests.** This is the first time our code ran on real hardware. Readings are in `docs/test_results.md` section 0.
- **Bug found and fixed in the surge detector.** Dry strips read about 45 mV, and the old code took that as water on WL2, so it showed WATCH when everything was dry. Now a strip under 0.4 cm counts as dry, and WL2 only counts when WL1 is at least 1.5 cm deep. NORMAL when dry is confirmed on the real board.
- **Steadier readings.** Each sample is now the average of 20 quick readings. In still water the reading moves by about 10 mV instead of about 150 mV.
- **First real calibration table** for WL1 and WL2 in `calibration.h`. It is **provisional**: the depths were not labelled when the readings were taken, so cm values can be off by 1 cm or more.
- **The river model uses a round clear tub.** It looks wider than the planned 12 cm, so the surge needs more water. Amounts by width are in `docs/hardware.md` §5.5.
- **Mosquitto setup fixed.** On Ubuntu 24.04 the broker refused to start with our old `kepalaair.conf` ("Duplicate persistence_location"). The corrected file was started on Ubuntu 24.04 with TLS, and a wrong password was refused.

- **Docs and diagrams checked against the code.** Corrected: offline readings are kept in RAM (not in flash), the cloud does not recalculate the rise rate, the dashboard uses HTTP, readings expire 30 days after they are received, and the topic and API tables. No code changed.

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
| Cloud code: ingest, hazard engine, MongoDB store, Flask API, SSE | Done, **running on the VM** (2 Jan) | 32 pytest tests pass; 9 detector vectors match between Python and C++ |
| Mosquitto with TLS, passwords and ACL | Done, **running on the VM** (2 Jan) | Config started on Ubuntu 24.04 (1 Jan); earlier end-to-end run: EVACUATE in about 7 ms |
| Dashboard | Done, **online** (2 Jan) | Simulator, then live data from both boards |
| Simulator (`tools/simulate.py`) | Done | Interactive and `--auto` modes |
| Upstream board | **Wired and bench-tested** (1 Jan) | Dry = NORMAL; WL1, WL2, rain and clock respond. Online since 2 Jan; the clock is now set from the internet |
| Downstream board | **Wired and bench-tested** (1 Jan) | 3 LEDs, siren, servo flag, MANUAL button and WL3 all work. Online since 2 Jan; Test siren works from the dashboard |
| Strip calibration | **Provisional** | One set of dips, depths not labelled |
| Wi-Fi and MQTT on the boards | **Done** (2 Jan) | Both boards ONLINE on the dashboard, state NORMAL |
| River model | **In progress** | Sensors wrapped and fixed to the ruler, hole position marked. Tub width still to be measured |
| Jar tests (splash, slow pour, fast pour) | **Not done** | Steps in `docs/calibration.md` §2 |
| GCP VM and online dashboard | **Done** (2 Jan) | `docs/deployment.md` |
| Full test: surge → siren → dashboard, and lead time | **Not done** | Needs the river model; the VM and boards are ready |
| Report | **Full draft in Word** (1 Jan), all 9 sections. Not ready to submit | Yellow parts still need the real cloud screenshots, test results and video link |
| Video | **Not started** | Needs the full test to work first |

## Next actions (in order)

1. **Finish the model and do the jar tests.** Measure the tub's inside width first, because it decides how much water to pour.
2. **Full test:** fast pour → siren and flag → dashboard shows EVACUATE → ACK → ALL-CLEAR. Save the lead time of every run.
3. **Film the demo** while it works, then edit and upload.
4. **Finish the report.** Put in the real cloud and dashboard screenshots now, and the test results after step 2. Replace every yellow part, and both members read it and put it in their own words.

**Most urgent risk:** time. The jar tests, the full test, the video and the report all have to be finished by 3 Jan.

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

## 3. Timeline to 3 Jan 2027 (revised 2 Jan)

This replaces the 27 Dec timeline. It is a proposal, so change it to fit both members.

| When | Member A | Member B | Joint checkpoint |
|---|---|---|---|
| 1 Jan, night | **Done:** VM, dashboard, both boards on Wi-Fi, Test siren | | Both boards show ONLINE |
| 2 Jan, morning | Measure the tub, take dashboard screenshots for the report | Finish the tub: make the hole, water-only test. Then jar tests: splash, slow pour, fast pour | Model holds water and drips from the hole |
| 2 Jan, afternoon | Record the dashboard, save the run data | Surge runs and false-alarm runs; film the demo | `docs/test_results.md` filled in with real numbers |
| 2 Jan, night | Finish report sections 2, 4, 5, 6 and 8 | Finish report sections 3 and 7; edit and upload the video (unlisted) | Full draft and video link |
| 3 Jan, morning | Proofread, check every link in a private window, push the final repo, tag `v1.0.0` | Same | Final PDF |
| 3 Jan, midday | **Submit on eLEARN@USM**, well before the 11:59 pm deadline | | |

If time runs short, cut the number of test runs before cutting the report or the video, and report the real number of runs.

## 4. How to continue working

- **Repo:** https://github.com/rambutdurian/KepalaAir. Clone it, branch per task (`fw-downstream`, `report-sec3`, …), and merge to `main` when it works.
- **Never commit** `secrets.h`, `.env` or the certificate private keys. They are in `.gitignore`. Keep checking `git status` before every commit.
- **Run the tests** before pushing cloud changes: `cd cloud && PYTHONPATH=. python -m pytest -q ../tests`.
- **Data:** calibration CSVs go in `experiments/calibration/`, final result CSVs in `experiments/validation/`. Naming rules are in `experiments/README.md`.
- **Bench test without Wi-Fi:** `pio run -e bench -t upload` in `firmware/upstream` prints every reading to the serial monitor.
- **Changing thresholds:** edit `firmware/upstream/include/config.h` and `DetectorParams` in `cloud/kepalaair/riserate.py` to the same values, then regenerate the vectors (`tools/make_vectors.py`) so the Python and C++ checks still agree.
- **If you get stuck on the protocol:** `docs/mqtt_protocol.md` is the source of truth. The code follows it, not the other way round.

## 5. Open decisions
- HTTPS for the dashboard: a free domain plus Let's Encrypt, or document plain HTTP as a known limitation.
- Video length: the brief gives no limit, so confirm with the lecturer (aim for 5–7 minutes).
- Whether to keep the VM running after submission so the dashboard link works for marking. The e2-small costs about USD 15 a month, so check your credits.
