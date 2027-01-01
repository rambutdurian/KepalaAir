# KepalaAir – System Architecture

> Deliverable 1 of the CPC357 report (System architecture: diagram, component descriptions, interactions).
> Full message formats: [`mqtt_protocol.md`](mqtt_protocol.md). This file lives in the repo as `docs/architecture.md`; the images are in `docs/img/`
> and are regenerated from `docs/src/diagrams.py`.

![KepalaAir architecture](img/architecture.svg)

## 1. Design goals

| # | Goal | How the architecture meets it |
|---|------|-------------------------------|
| G1 | Warn the picnic area **before** the surge arrives | Detection runs on the upstream node itself (edge), and its `up/surge` message is relayed by the broker straight to the downstream node. The siren never waits for the Python service or the database. |
| G2 | A silent sensor must never look "safe" | Heartbeats + MQTT Last Will on both nodes, a 6 s watchdog in the cloud, and an 8 s local failsafe on the downstream node. Connectivity is tracked separately from the hazard, so a lost link shows **OFFLINE** (never green) without cancelling an active EVACUATE. |
| G3 | Prove the warning is useful | **Measured lead time** (warning active → surge arrival) is timed entirely on the downstream node's own clock, so there is no clock-sync error. **End-to-end latency** (detection → warning active) uses NTP-synced timestamps. |
| G4 | Humans stay in the loop | Rangers acknowledge from the dashboard; the acknowledgement travels back to the picnic area. EVACUATE is latched until a ranger issues ALL-CLEAR. |
| G5 | Cheap and reproducible | Two ESP32-S3 boards (Maker Feather AIoT S3), three RM6 water-level strips, one small GCP VM, all open-source software. |

## 2. Components

### 2.1 Upstream sensor node (Maker Feather AIoT S3, ESP32-S3)
Placed upstream, out of sight of the picnickers.

* **Sensing:** two analog water-level strips stacked 3 cm apart (WL1 lower, WL2 upper) give a ~0–7 cm level range at model scale and a second opinion on every rise. A raindrop sensor gives rain context. A DS3231 RTC keeps time when NTP is unavailable.
* **Edge processing (10 Hz):**
  1. Power each strip from a GPIO only while sampling (reduces corrosion).
  2. Average 20 ADC readings per sample (1 ms apart), convert mV → cm with a calibration table, then apply a median-of-5 filter per strip to remove splash spikes.
  3. **Rise rate** = slope of a least-squares line over the last 10 samples (0.9 s from first to last at 10 Hz), in cm/s. A slope is far less noisy than "last minus first".
  4. Local rule: if rise ≥ `R_EVAC` **and** level rose ≥ 1 cm in that window, **and** either WL2 also starts rising within a 1.5 s confirmation window **or** WL1's rise is very fast (≥ 2 × `R_EVAC`, a high-confidence override), publish `up/surge` immediately with QoS 1 and a new `event_id`. Requiring WL2 strictly at the same moment would delay detection until water physically reaches the upper strip. A local beep on the onboard buzzer confirms the detection during demos.
  5. Sensor-fault check: a strip reading above 3100 mV (`ADC_RAIL`), or WL2 wet while WL1 stays dry for 5 s (`WL_ORDER`), is reported as `sensor_fault` in the heartbeat.
* **MQTT client:** ESP-IDF's `esp-mqtt` client (built into the Arduino-ESP32 core), or another client that supports QoS 1 **publishing**. The common `PubSubClient` library can only publish at QoS 0, so it is not used.
* **Reliability:** every message carries `boot_id` (random at each boot) and a sequence number. If Wi-Fi/MQTT is down, telemetry goes into a RAM ring buffer of 300 readings (about 5 minutes at 1 Hz) and is sent in order on reconnect with `"replay":true`, on the telemetry topic only. The buffer is lost if the node restarts, and the oldest readings are overwritten in a longer outage. Old surges are never replayed on `up/surge`, and `up/surge` carries `ts_detect` so receivers can ignore stale events. The database ignores duplicates by `(node, boot_id, seq)`.
* **Health:** heartbeat every 2 s with uptime, Wi-Fi RSSI, battery voltage (onboard monitor on GPIO13) and queue length. The MQTT Last Will sets `up/status` to `offline` if the node drops.

### 2.2 Downstream warning node (second Maker Feather AIoT S3)
Placed at the picnic area.

* **Outputs:** siren (active buzzer via transistor), red/yellow/green LEDs, SG90 servo flag ("GET OUT OF THE WATER"), onboard status LED for "ranger acknowledged". The status topic reports what was *commanded* (siren on, flag up); the hardware has no feedback sensor that confirms they physically worked.
* **Inputs:** WL3 water-level strip at the picnic-area edge. It has two jobs: it timestamps the surge's arrival, and it acts as a **last-resort local trigger**, so if water reaches it while the node is in NORMAL or WATCH, the node goes to EVACUATE on its own with no cloud needed; BTN_TEST, the onboard user button (short press: self-test, long press: silence siren locally without clearing the alert); BTN_MANUAL (on-site ranger can raise EVACUATE manually).
* **Subscriptions:** `up/surge` (fast path), `alert` (authoritative state, retained so a rebooted node gets the current state instantly), `cmd/test`. It learns about acknowledgement and ALL-CLEAR through the versioned `alert`, so there is a single source of truth.
* **Reporting:** publishes `down/event` when the warning becomes active (`WARNING_ACTIVE`), when WL3 detects arrival (`ARRIVAL`), and for button presses. Status is retained with a Last Will.
* **Local failsafe:** if the broker connection is lost for more than 8 s, the node shows the OFFLINE pattern, unless EVACUATE is active, in which case EVACUATE stays. After reconnecting it waits for the retained `alert` before it is allowed to show green.
* **Latched evacuation:** the EVACUATE latch and its `event_id` are saved in NVS (flash), so a reboot or brown-out during an evacuation brings the siren straight back.
* **Duplicates:** QoS 1 can deliver a message twice. The node handles each `event_id` once and ignores `alert` messages with neither a higher `version` nor a newer `ts_issued` than the one it already has.

### 2.3 GCP Compute Engine VM
One Ubuntu 24.04 LTS VM (e2-small, **asia-southeast1 / Singapore** for low latency from Malaysia; static external IP). Four services run under `systemd` so they restart automatically:

| Service | Role | Port |
|---|---|---|
| **Mosquitto 2.x** | MQTT broker with persistence on. `allow_anonymous false`, one username/password per device and per service, ACL file restricting each identity to its own topics. TLS on 8883 with a project CA (CA cert flashed into the firmware); 1883 bound to localhost for the Python services. | 8883 (public), 1883 (localhost) |
| **kepalaair-ingest** (Python 3, paho-mqtt, pymongo) | Subscribes to `kepalaair/#`. Validates JSON, runs the hazard **state machine** and the **heartbeat watchdog**, links the events of one surge into an incident, and computes lead time and latency. It does not repeat the rise-rate calculation: surge detection is done on the upstream node. It is the only publisher of `alert`. Alert decisions are made first and database writes go through a queue, so a slow write never delays a warning. On restart it reloads any unresolved incident from MongoDB. | – |
| **MongoDB 8.0 Community** | Stores readings, alerts, acknowledgements and node health (schema below). Bound to localhost only. | 27017 (localhost) |
| **kepalaair-api** (Flask + gunicorn `gthread` workers, behind nginx with `proxy_buffering off` on `/api/stream` and a 15 s SSE keep-alive) | REST API and Server-Sent Events for the dashboard (live state is read from MongoDB, not kept in worker memory), ranger login, and publishing ranger commands (`ranger/ack`, `ranger/clear`, `cmd/test`) to MQTT. nginx also serves the static dashboard files. | 80 via nginx (HTTP). 443 only if HTTPS is added later |

**Firewall (VPC rules):** allow 8883 (MQTT over TLS) and 80 (dashboard) from anywhere. 443 is opened too, but is only used if HTTPS is added. SSH (22) follows the GCP default rule; limiting it to your own IP or IAP is safer. MongoDB (27017) and plain MQTT (1883) are never opened.

**Single point of failure (state it honestly in the report):** both alert paths go through the same broker on one VM. The design gives *processing* redundancy, not *communication* redundancy. Our mitigations are the downstream failsafe (OFFLINE pattern) and WL3's local trigger. A field version would add a second broker or a direct LoRa link between the nodes.

**Cost note:** e2-small in Singapore costs roughly US$15/month (check the GCP pricing calculator); the GCP free trial credit covers the whole project. The always-free e2-micro only exists in US regions, which adds about 200 ms of latency per hop. That is acceptable but worse for the lead-time story, so mention the trade-off in the report.

### 2.4 Ranger dashboard (HTML/CSS/JS + Chart.js)
Served by nginx, data from the Flask API.

* **Live view:** big state banner (NORMAL / WATCH / EVACUATE / OFFLINE) with the time since the last upstream heartbeat; live chart of upstream level and rise rate over the last 5 minutes (the EVACUATE threshold is written on the rise-rate tile); rain indicator; node health cards (online/offline, last seen, RSSI, and for upstream the battery, buffered messages and sensor fault, for downstream the WL3 level).
* **Event view:** one row per surge event with detection time, end-to-end latency, measured lead time, who acknowledged and how fast. Clicking a row opens a timeline chart that lines up upstream level, warning-active and arrival on the same time axis. That chart is the "proof" screenshot for the report and video.
* **Actions (logged-in ranger only):** ACKNOWLEDGE, ALL-CLEAR, TEST SIREN.

## 3. MQTT topic design

Root: `kepalaair/<site>/…` with `<site>` = `demo01` for the prototype. Supporting several sites is just another value of `<site>`, which helps the scalability discussion in the report.

| Topic | Publisher → Subscriber | QoS | Retain | Payload (JSON) | Rate |
|---|---|---|---|---|---|
| `up/telemetry` | upstream → ingest | 0 | no | `{boot_id, seq, ts, ts_synced, wl1_cm, wl2_cm, level_cm, rise_cms, rain_pct}` | 1 Hz, 5 Hz for 30 s after a surge |
| `up/surge` | upstream → **downstream** + ingest | 1 | no | `{event_id, boot_id, seq, ts_detect, level_cm, rise_cms, confirm:"WL2"\|"OVERRIDE"}` | on detection (live only, never replayed) |
| `up/heartbeat` | upstream → ingest | 0 | no | `{boot_id, seq, ts, uptime_s, rssi, batt_v, queued, sensor_fault}` | every 2 s |
| `up/status` | upstream (LWT) → ingest | 1 | **yes** | `{"state":"online", fw, ip}` / LWT `{"state":"offline"}` | on connect / drop |
| `alert` | **ingest only** → downstream | 1 | **yes** | `{version, hazard, up_online, down_online, event_id, reason, ts_issued, ack:"PENDING"\|"ACKNOWLEDGED", acked_by}` | on change |
| `down/event` | downstream → ingest | 1 | no | `{type: WARNING_ACTIVE\|ARRIVAL\|LOCAL_TRIGGER\|TEST\|MANUAL_ALARM\|LOCAL_SILENCE, event_id, ts, lead_time_ms}` | on event |
| `down/heartbeat` | downstream → ingest | 0 | no | `{boot_id, seq, ts, uptime_s, rssi, wl3_cm}` | every 2 s |
| `down/status` | downstream (LWT) → ingest | 1 | **yes** | `{state, siren, flag, ts}` / LWT `{"state":"offline"}` | on change |
| `ranger/ack` | API → ingest (→ `alert.ack`) | 1 | no | `{event_id, ranger, ts}` | on click |
| `ranger/clear` | API → ingest (→ `alert`) | 1 | no | `{event_id, ranger, ts}` | on click |
| `cmd/test` | API → downstream | 1 | no | `{ts, by}` | on click |

**Message ordering rule:** `alert` carries a `version` that only increases. A node applies an `alert` only if its `version` is higher or its `ts_issued` is newer, so a stale retained NORMAL can never cancel an EVACUATE received on the fast path.

**ACL summary:** `upstream` may write only `kepalaair/+/up/#`; `downstream` may write `kepalaair/+/down/#` and read `up/surge`, `alert`, `cmd/#`; `ingest` reads `#` and writes `alert`; `api` writes `ranger/#` and `cmd/#`.

**Why two alert paths?** `up/surge` is the *fast path*: one broker hop, expected to take about 50–150 ms within Malaysia/Singapore (not measured yet). `alert` is the *authoritative path*: it also covers OFFLINE, WATCH, acknowledgement and all-clear, and it is retained. The downstream node acts on whichever arrives first. That covers both speed (G1) and correctness (G2).

## 4. Alert logic

![Alert model](img/alert_state_machine.svg)

Three things are tracked **independently**, so the dashboard can show, for example, *EVACUATE + upstream OFFLINE + ACKNOWLEDGED* at the same time:

| Variable | Values |
|---|---|
| Hazard | NORMAL, WATCH, EVACUATE |
| Connectivity (per node) | ONLINE, OFFLINE |
| Acknowledgement (per incident) | PENDING, ACKNOWLEDGED |

| Hazard | Enter when | Downstream output |
|---|---|---|
| NORMAL | Default; or ranger ALL-CLEAR | Green steady, flag down. Shown only when the link is healthy and the state is fresh. |
| WATCH | Rain ≥ 10 s **and** rise ≥ `R_WATCH` sustained 3 s, **or** level ≥ `L_WATCH` | Yellow slow blink, short chirp every 30 s |
| EVACUATE | `up/surge` from the upstream node, **or** WL3 detects water locally, **or** BTN_MANUAL | Red fast flash, siren, flag up. Latched in NVS. |

| Connectivity situation | Downstream output |
|---|---|
| Upstream offline (no heartbeat 6 s, or LWT) / downstream lost broker 8 s after the MQTT client notices the drop, which takes up to about 15 s with a 10 s keepalive, while NORMAL or WATCH | Red + yellow alternating, single chirp per minute; dashboard shows "UPSTREAM OFFLINE – monitoring lost" |
| Any node offline while EVACUATE | EVACUATE output continues unchanged |
| Reconnected | Re-sync the retained `alert` first; green only after a fresh NORMAL |

* **EVACUATE is latched.** It only returns to NORMAL when a ranger presses ALL-CLEAR, after a confirmation dialog, with both nodes online and the upstream level near baseline for ≥ 60 s. Water dropping once is not proof of safety, because a second surge often follows.
* **ACK** only means "a ranger is responding": the status LED turns on, and the siren and red LEDs **keep going**.
* **Starting thresholds (model scale, to be confirmed in the jar tests):** `R_WATCH` = 0.2 cm/s, `R_EVAC` = 1.0 cm/s, `L_WATCH` = 3 cm. Also compare slope windows of 0.5 / 1.0 / 1.5 s and median-of-3 vs median-of-5, then pick the fastest setting that rejects splashes.
* **Calibration and validation are separate.** Fix the thresholds from calibration runs (5 slow pours, 5 surges, 5 splashes, 5 sustained high-water, 5 sensor disconnections). Then **freeze them** and report results on a new set of validation runs. Reporting accuracy on the same runs used to pick the thresholds would make the results look better than they are.

## 5. Measuring lead time and latency

| Metric | Definition | Clock used |
|---|---|---|
| **Warning lead time** (headline number) | `t_arrival − t_warning`: siren on → WL3 detects water | **Downstream monotonic clock** (`esp_timer_get_time()`). Both events happen on the same board, so no synchronisation error at all. Sent as `lead_time_ms` in the `ARRIVAL` event. |
| End-to-end latency | `t_warning − t_detect`: upstream detection → downstream siren on | NTP-synced UTC timestamps (both boards sync to `time.google.com` at boot and every 10 min). NTP over Wi-Fi is typically within about 10–50 ms. |
| Detection time | First sample above threshold → `up/surge` published | Not recorded by the system. It can only be estimated from saved telemetry |
| Historical timestamps | Everything stored in MongoDB | UTC wall clock; DS3231 fallback upstream |

Rules: a run where either board's NTP sync failed is flagged `ts_synced:false` and excluded from latency results. The DS3231 only has 1-second resolution, so it is never used for sub-second measurements. `t_warning` is the moment the siren is *commanded* on; say this in the report.

## 6. MongoDB schema

Plain (non-time-series) collections are used, because MongoDB does not allow unique indexes on time-series collections and we need one for de-duplication. At prototype data volumes a normal collection with a timestamp index is enough.

| Collection | Key fields | Indexes |
|---|---|---|
| `readings` | `site, node, boot_id, seq, ts, wl1_cm, wl2_cm, wl3_cm, level_cm, rise_cms, rain_pct, ts_synced` | `{node:1, boot_id:1, seq:1}` **unique** (drops duplicates after an offline flush); `{site:1, ts:-1}`; TTL 30 days on `received_at` |
| `alerts` (incidents) | `_id = event_id, site, reason, t_start, t_detect, t_issued, t_warning, t_arrival, latency_ms, lead_time_ms, peak_level_cm, ts_synced, ack, acked_by, t_ack, cleared_by, t_clear, resolved` | `_id` unique; `{site:1, t_start:-1}`; `{resolved:1}` (reloaded on restart) |
| `node_health` | `site, node, boot_id, last_seen, online, rssi, batt_v, queued, sensor_fault, fw` | `{site:1, node:1}` unique |
| `state` | Current alert and engine state for the site, reloaded after a restart | `_id` |
| `rangers` | `username, password_hash, name` | `{username:1}` unique |
| `audit` | Ranger actions: acknowledge, all-clear and siren test requests | `{site:1, ts:-1}` |

## 7. Flask API

| Method & path | Purpose |
|---|---|
| `GET /api/health` | API, database and ingest service status |
| `GET /api/sites/<site>/live` | Current alert, last reading, node health |
| `GET /api/sites/<site>/readings?node=&minutes=` (or `from=&to=`) | Chart data (down-sampled server-side) |
| `GET /api/sites/<site>/alerts?limit=` | Event history with lead time |
| `GET /api/alerts/<event_id>` | One event + its timeline readings |
| `POST /api/alerts/<event_id>/ack` | Ranger acknowledges (login) → MQTT `ranger/ack` |
| `POST /api/alerts/<event_id>/clear` | Ranger all-clear (login, confirm dialog). Rejected unless both nodes are online and the upstream level has been near baseline for ≥ 60 s. Then → MQTT `ranger/clear` |
| `POST /api/sites/<site>/test` | Siren self-test (login) → MQTT `cmd/test` |
| `GET /api/stream?site=` | Server-Sent Events: pushes new readings and alert changes, with a keep-alive comment every 15 s (nginx buffering off). The browser does not poll; the server checks MongoDB every 0.5 s |
| `POST /api/login`, `POST /api/logout` | Session login (hashed passwords, secret key from `.env`) |
| `GET /api/me` | Who is logged in, and the CSRF token |

## 8. End-to-end sequence (the demo moment)

1. Upstream node is at 10 Hz, NORMAL. Dashboard is green and live.
2. Partner releases water upstream. Within about 1 s the rise rate crosses `R_EVAC` and WL2 confirms. Upstream publishes `up/surge` (`t_detect`).
3. Mosquitto relays it to the downstream node, which sets the siren, red LEDs and flag (`t_warning`) while its own water is still calm. In parallel, ingest publishes `alert = EVACUATE` (retained) and the dashboard banner turns red through SSE.
4. Seconds later the surge reaches WL3, and downstream publishes `ARRIVAL` (`t_arrival`). Ingest computes lead time and the dashboard shows it.
5. Ranger clicks ACKNOWLEDGE. The API publishes `ranger/ack`, ingest validates it and republishes `alert` with `ack = ACKNOWLEDGED`, and the downstream status LED turns on; the siren keeps sounding until ALL-CLEAR.
6. After the "area is clear", the ranger clicks ALL-CLEAR and everything returns to NORMAL / green.

## 9. Security and safety notes for the report
* No anonymous MQTT; per-device credentials; ACLs; TLS on the public port; secrets only in `.env` / `secrets.h`, which are git-ignored (commit `.env.example` and `secrets.example.h`).
* MongoDB and plain MQTT 1883 are not exposed to the internet.
* The dashboard uses plain HTTP unless HTTPS is added (`deployment.md` §7), so the ranger password is not encrypted on the way to the server. Live and history pages can be read without a login.
* **Disclaimer:** KepalaAir is an educational prototype, not a certified warning system. Real-world lead time depends on river geometry, distance between nodes and connectivity. Remote waterfalls often lack Wi-Fi/4G, so a field version would need LoRa or cellular backhaul and field validation.

## 10. Design review log (from 8 Dec 2026)

The first draft was reviewed by the team before coding. Changes made (useful for the report's "design iteration" discussion):

| Issue found | Change |
|---|---|
| A stale retained NORMAL could cancel a fast-path EVACUATE | `alert` now carries an increasing `version`; EVACUATE is latched locally |
| Review: is `version` OR `ts_issued` too loose? | Kept on purpose: a delayed copy is older in both fields, and `ts_issued` only lets a cloud that lost its saved counter be heard again. The latch rule stops it releasing an EVACUATE. Reasoning added to `mqtt_protocol.md` |
| Review: README claims could overstate results | README states simulator vs hardware results separately and avoids "prevents" / "guarantees" wording |
| Hazard and connectivity mixed in one state | Split into hazard / connectivity / acknowledgement |
| Downstream reboot during evacuation lost the alarm | EVACUATE latch saved in NVS |
| Cloud outage right before a surge = no warning | WL3 now also triggers EVACUATE locally; failsafe timeout cut from 20 s to 8 s |
| ACK silenced the siren | ACK only turns on the status LED |
| Unique index on a time-series collection is not supported | Plain collections; dedupe key `(node, boot_id, seq)` |
| Sequence number resets after reboot | Added `boot_id` |
| PubSubClient cannot publish QoS 1 | Use esp-mqtt (or another QoS 1-capable client) |
| Lead time depended on two clocks | Lead time measured on the downstream monotonic clock only |
| Strict WL2 agreement delays detection | WL2 confirmation window + very-fast-rise override |
| Thresholds tested on the same runs that set them | Separate calibration and validation runs |
| First run on the real board (1 Jan 2027): dry strips read about 45 mV, which counted as water on WL2 and gave a false WATCH | A strip below 0.4 cm counts as dry, and WL2 is ignored while WL1 is below 1.5 cm. WL2 is added on top of WL1, so the level has no jump where the strips overlap |
| Single ADC readings moved by about 150 mV in still water | Each sample is the average of 20 readings, 1 ms apart (spread now about 10 mV) |
