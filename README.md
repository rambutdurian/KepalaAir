# KepalaAir: a two-node upstream surge warning for river recreation areas

KepalaAir is a CPC357 (IoT Architecture and Smart Applications, USM) prototype that warns people at a riverside picnic spot **before** a sudden upstream water surge (*kepala air*) reaches them.

An upstream node watches how fast the water is rising, not just how high it is. When the rise rate crosses a threshold, it fires a surge message straight to a downstream node at the picnic area, which sounds a siren, turns on a red light and raises a flag. A cloud service on Google Cloud records everything, owns the official alert state, and gives rangers a live dashboard to acknowledge the alert and declare the all-clear.

The number we measure and report is **lead time**: how many seconds of warning the downstream node gave before the water actually arrived there.

![System architecture](docs/img/architecture.svg)

## Contents
1. [Why it matters (SDG 11)](#why-it-matters-sdg-11)
2. [What is original here](#what-is-original-here)
3. [How it works](#how-it-works)
4. [Repository layout](#repository-layout)
5. [Hardware](#hardware)
6. [Quick start without hardware](#quick-start-without-hardware)
7. [Flashing the nodes](#flashing-the-nodes)
8. [Deploying to Google Cloud](#deploying-to-google-cloud)
9. [Tests](#tests)
10. [Results, screenshots and video](#results-screenshots-and-video)
11. [Limitations](#limitations)
12. [Team and licence](#team-and-licence)

## Why it matters (SDG 11)
Flash surges at Malaysian river recreation areas often arrive under a clear sky, because the rain fell in the hills upstream. Visitors in the water have very little time to react. KepalaAir supports **SDG 11 (Sustainable Cities and Communities)**, in particular target **11.5** (reduce deaths and people affected by water-related disasters) and **11.b** (local disaster risk reduction plans). It does this by giving the people at the site and the rangers who manage it an early, measurable warning that does not depend on someone upstream phoning in. The report covers this in full.

## What is original here
Earlier student work on *kepala air* alerts mostly measures a water level at one point and sends a phone notification when it passes a fixed height. KepalaAir is built around different ideas:

| Idea | What we do |
|---|---|
| Warn on **rate of rise**, not height | A least-squares slope over 10 filtered readings (0.9 s at 10 Hz), confirmed by a second stacked strip, catches a surge while the water is still low. |
| **Two physical nodes** with a fast path | The upstream surge message is relayed to the downstream siren directly, without waiting for the database or the dashboard. |
| **Measured lead time** | A third strip at the picnic area timestamps the moment the water arrives, using the downstream node's own monotonic clock. |
| **Fail-safe alert state** | EVACUATE is latched in flash and survives a reboot. Losing the cloud for 8 s puts the downstream node into a local failsafe. The ranger's ACK never silences the siren, and ALL-CLEAR is refused until both nodes are online and the water has been calm for 60 s. |
| **One source of truth** | Only the ingest service may publish the retained, versioned `alert` message. The Mosquitto ACL enforces this, so a node cannot clear its own alarm. |
| **Same detector in two languages** | The Python reference detector and the C++ firmware detector are checked against the same shared test vectors in CI. |

## How it works
```
Upstream node (ESP32-S3)                Cloud VM (GCP e2-small)                     Downstream node (ESP32-S3)
WL1 + WL2 strips, rain, RTC             Mosquitto  (TLS 8883, passwords, ACL)       WL3 strip, siren, LEDs, flag servo
  │ 10 Hz sampling, median-5 filter       │                                            ▲
  │ slope over 10 samples                 ├── ingest service (Python) ── MongoDB       │
  ├── up/surge (QoS 1) ─────────────────► │     owns alert state, publishes           │
  │                                       │     retained versioned "alert" ───────────┤
  │                                       └── Flask API + SSE ── nginx ── dashboard   │
  └── fast path: surge relayed directly to the downstream node ───────────────────────┘
```
* **Hazard state:** NORMAL → WATCH (rain together with a slow rise, or a high level) → EVACUATE (fast rise confirmed, water at WL3, or the manual button). Connectivity (online/offline per node) and the ranger's acknowledgement are tracked separately from the hazard. See the state diagram in `docs/img/alert_state_machine.svg`.
* **Timing:** heartbeats every 2 s, cloud watchdog 6 s, downstream failsafe 8 s.
* **Protocol:** every topic, payload and rule is listed in [`docs/mqtt_protocol.md`](docs/mqtt_protocol.md).
* **Design reasoning:** see [`docs/architecture.md`](docs/architecture.md), including the design review log.
* **Team handover, work split and timeline:** [`docs/HANDOVER.md`](docs/HANDOVER.md). Report structure: [`docs/report_outline.md`](docs/report_outline.md).

## Repository layout
```
kepalaair/
├── firmware/
│   ├── lib/KaCommon/      shared C++: protocol constants, MQTT wrapper (esp-mqtt), time sync
│   ├── upstream/          ESP32-S3 sensor node (PlatformIO)
│   └── downstream/        ESP32-S3 warning node (PlatformIO)
├── cloud/
│   ├── kepalaair/         Python package: config, protocol, riserate, hazard engine, store, ingest, api
│   ├── mosquitto/         broker config, ACL, certificate and password scripts
│   └── deploy/            VM setup script, systemd units, nginx site
├── dashboard/             static ranger dashboard (HTML/CSS/JS, Chart.js)
├── tools/                 simulator, test-vector generator, firmware detector check, calibration fit
├── tests/                 pytest suites and shared vectors
├── experiments/           calibration and validation CSVs (kept separate)
└── docs/                  architecture, hardware, protocol, calibration, deployment, test results, diagrams
```

## Hardware
Full GPIO tables, wiring diagrams, component justification and the shopping list (about RM16 to RM20 of new parts) are in [`docs/hardware.md`](docs/hardware.md).

| Upstream wiring | Downstream wiring |
|---|---|
| ![Upstream](docs/img/breadboard_upstream.svg) | ![Downstream](docs/img/breadboard_downstream.svg) |

Both nodes use a Cytron Maker Feather AIoT S3. A printable version with a wire-by-wire checklist is in [`docs/wiring_guide.pdf`](docs/wiring_guide.pdf).

The bench river model (a jar with one hole on a stack of books, falling into a picnic tray) has a one-page plan with an empty test table in [`docs/simple_model.pdf`](docs/simple_model.pdf). It is being built; no jar tests have been run yet.

![River model](docs/img/simple_model.svg)

## Quick start without hardware
You can run the whole cloud side and a simulated pair of nodes on one laptop.

**Requirements:** Python 3.11 or newer, Mosquitto 2.x, MongoDB 7 or 8 (or use the test suite, which needs neither).

```bash
git clone https://github.com/rambutdurian/KepalaAir.git
cd KepalaAir
python3 -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env                                  # set KA_SECRET_KEY; leave the MQTT passwords empty for a local broker
```

Start a local broker that allows anonymous clients (**development only**):
```bash
mosquitto -p 1883 -v
```

Then, in three terminals from the `cloud/` folder:
```bash
# 1. ingest service: owns the alert state and writes to MongoDB
KEPALAAIR_ENV_FILE=../.env python -m kepalaair.ingest

# 2. API + dashboard (http://127.0.0.1:5000)
KEPALAAIR_ENV_FILE=../.env python -m kepalaair.api create-ranger demo "Demo Ranger"
KEPALAAIR_ENV_FILE=../.env flask --app kepalaair.api run

# 3. simulated nodes
python ../tools/simulate.py --travel 10          # interactive
python ../tools/simulate.py --auto               # scripted demo
```
Simulator keys: `s` surge, `r` rain, `w` slow rise, `u`/`d` take the upstream/downstream node offline and back, `m` manual button, `q` quit. Log in to the dashboard, press `s`, and watch the banner go to EVACUATE, then the simulated water reach the picnic area and the lead time appear.

## Flashing the nodes
1. Install [PlatformIO](https://platformio.org/) (VS Code extension or `pip install platformio`).
2. In each of `firmware/upstream/include/` and `firmware/downstream/include/`, copy `secrets.example.h` to `secrets.h` and fill in the Wi-Fi details, broker address, MQTT password and CA certificate. `secrets.h` is git-ignored.
3. Build and upload:
   ```bash
   cd firmware/upstream   && pio run -t upload && pio device monitor
   cd firmware/downstream && pio run -t upload && pio device monitor
   ```
   To check the upstream board on its own first, without Wi-Fi or a broker, use the bench build: `pio run -e bench -t upload && pio device monitor`.
4. Calibrate the strips before any measured run. Follow [`docs/calibration.md`](docs/calibration.md), then fit the tables with `tools/fit_calibration.py` and paste them into `firmware/upstream/include/calibration.h`.

PlatformIO pins `espressif32@6.9.0` (Arduino core 2.0.17), RTClib 2.1.4 and ArduinoJson 7.2.1, and the automatic build check uses that. **The boards that are online were flashed from Arduino IDE with Arduino-ESP32 core 3.0.5.** Use that version for a broker certificate issued for an IP address (see [`docs/deployment.md`](docs/deployment.md)).

## Deploying to Google Cloud
Step-by-step guide: [`docs/deployment.md`](docs/deployment.md). In short: an e2-small Ubuntu 24.04 VM in `asia-southeast1` with a static IP, firewall open on 8883/80/443, then
```bash
sudo bash cloud/deploy/setup_vm.sh <STATIC_IP>
```
installs Mosquitto (TLS, passwords, ACL), MongoDB, the Python services as systemd units, and nginx in front of the dashboard.

## Tests
```bash
cd cloud
PYTHONPATH=. python -m pytest -q ../tests              # hazard engine, detector vectors, API (mongomock)
python ../tools/check_firmware_detector.py             # compiles the C++ detector with g++ and runs the same vectors
```
GitHub Actions (`.github/workflows/ci.yml`) runs both and builds both firmware projects on every push.

## Results, screenshots and video
Results are labelled by where they came from. **Simulator / broker tests** (no hardware): surge to EVACUATE published by the broker in about 7 ms, and a 5.4 s lead time with a simulated 10 s travel time. These show the software path works; they are not field results. **Bench checks of each board** (1 Jan 2027, no Wi-Fi): every sensor and output works on the real hardware. **First online run** (2 Jan 2027): both boards connected to the cloud server over a phone hotspot, a hand-dipped sensor raised EVACUATE, and the dashboard's Test siren button worked. Detection and lead time with the river model are not measured yet. **Bench hardware runs** are reported only from `experiments/validation/`, with min, mean and max lead time and the false-alarm count.

* Test plan and result tables: [`docs/test_results.md`](docs/test_results.md) (filled in from `experiments/validation/` only).
* Dashboard screenshot: *to be added* (`docs/img/dashboard.png`).
* Demo video: *link to be added*.

## Limitations
* This is a **classroom prototype on a bench-scale river model**. It is not a certified warning system and must not be relied on for real safety decisions.
* Resistive water-level strips corrode and drift, and their output flattens above about 1 cm of water, so the cm values are approximate. The current calibration table is provisional. A real deployment would use a pressure or ultrasonic/radar level sensor.
* The upstream node needs Wi-Fi. A real site would use LoRa or cellular, and the fast path would need a link that does not depend on the internet.
* Offline readings are kept in memory only (about 5 minutes), so they are lost if the upstream node restarts.
* The dashboard uses plain HTTP unless a domain and certificate are added, so the ranger password is not encrypted in transit.
* Thresholds are tuned on our model and would need re-tuning for each real river.

## Team and licence
The final submitted version is tagged `v1.0.0`.

Developed by the KepalaAir team for CPC357, Universiti Sains Malaysia, 2026/2027. Released under the MIT licence (see `LICENSE`).
