# KepalaAir – Technical Report Outline

Submitted as one PDF on eLEARN@USM, due **3 January 2027, 11:59 pm (MY time)**.

The outline follows the five required deliverables in the CPC357 brief and is weighted by the rubric:

| Rubric criterion | Weight | Where it is earned |
|---|---|---|
| IoT system design concepts, plan and implementation | 35% | Sections 2–5 and 7: architecture, sensor justification, hardware–cloud integration, dashboard, test evidence |
| Technical documentation | 35% | The whole PDF: clear diagrams, hardware guide, repository and README, **working links** |
| SDG 11 impact and innovation | 10% | Sections 6 and 8: SDG 11 analysis, comparison with prior Malaysian work |
| Presentation (video) | 20% | The video itself. The report only carries the link, but **a missing or broken link costs marks under documentation too** |

**Target length:** about 24–25 pages, excluding appendices. Each section below lists a page budget, its content, the figures and tables, and the evidence to collect. Implementation and results get the most space; long material (full payload schemas, design review log, raw test logs) goes to the appendices.

| Section | Pages |
|---|---|
| Front matter | 2 |
| 1 Introduction | 1 |
| 2 Architecture | 3 |
| 3 Hardware | 3 |
| 4 Cloud and software | 4 |
| 5 Visualisation | 2 |
| 6 SDG 11 | 1.5 |
| 7 Testing and results | 4 |
| 8 Related work and innovation | 1.5 |
| 9 Conclusion | 1 |
| References | 1–2 |

---

## Front matter (not counted)

- **Cover page:** course, title *"KepalaAir: Distributed River Surge Detection and Downstream Evacuation Warning for Recreational Areas"*, both names and matric numbers, lecturer, date.
- **Links box, on page 1 (do not bury it):**
  - GitHub: https://github.com/rambutdurian/KepalaAir
  - YouTube (unlisted): `<link>`
  - Dashboard (optional, if the VM is still running): `http://<static-ip>/`
- **Project links** (its own short page or box straight after the cover, before the abstract).
- **Abstract:** about 150–200 words covering problem, approach, key result (lead time) and SDG 11.
- Table of contents, list of figures, list of tables.

## 1. Introduction (1 page)

### 1.1 Problem

*Kepala air* (sudden river surges) at Malaysian waterfalls and picnic rivers. The danger forms upstream and out of sight, often under a clear local sky. Cite a news report or agency statement for 1–2 real incidents (find these yourselves, with dates).

### 1.2 Why existing practice is not enough

Signboards and ranger patrols give no real-time signal, and a phone alert does not reach people who are in the water.

### 1.3 Objectives

Map them one-to-one to the four objectives in the brief.

1. Design and build a two-node IoT system.
2. Apply a layered IoT architecture.
3. Use cloud processing and analytics (rise rate, incidents, lead time).
4. Visualise live and historical data on a web dashboard.

### 1.4 Scope and disclaimer

A bench-scale prototype on a model river, not a certified warning system.

## 2. System architecture (deliverable 1, 3 pages)

### 2.1 Architecture diagram

`docs/img/architecture.svg` as a full-width figure.

### 2.2 Layered view (table)

Perception (strips, rain, RTC) → Edge (ESP32-S3 detector, downstream latch) → Network (Wi-Fi, MQTT over TLS) → Cloud (Mosquitto, ingest, MongoDB, Flask) → Application (dashboard, siren).

### 2.3 Component descriptions

One short paragraph each:

- Upstream node.
- Downstream node.
- Mosquitto.
- Ingest and hazard engine.
- MongoDB collections.
- Flask API and SSE.
- Dashboard.

### 2.4 Interactions

- The MQTT topic table, condensed from `docs/mqtt_protocol.md`.
- A **sequence diagram of one surge:** t_detect → fast path → siren on → cloud alert → dashboard → ACK → arrival → ALL-CLEAR. Draw it new for the report.

### 2.5 Alert state machine

`docs/img/alert_state_machine.svg`. Explain why hazard, connectivity and acknowledgement are kept separate.

### 2.6 Design decisions and trade-offs (table)

- Rise rate instead of fixed level.
- Fast path plus authoritative retained alert.
- The NVS latch.
- Polling MongoDB for SSE instead of change streams.
- esp-mqtt for QoS 1.
- The GCP e2-small VM instead of a managed IoT service.

Summarise the design iteration in 3–4 lines here and put the full review log (`docs/architecture.md` §10) in an appendix.

## 3. Hardware documentation (deliverable 2, 3 pages)

### 3.1 Component list

The two tables from `docs/hardware.md` §1, with cost (new parts about RM16–20; both controllers were already owned).

### 3.2 Sensor justification

This section carries real marks. Explain:

- Why two *stacked* strips (rate plus confirmation).
- Why rain is context only.
- Why a third strip downstream (to measure lead time).
- Why the DS3231.
- A short "**deliberately not used**" table (MQ-2, PIR, RFID, …) to show the choice was deliberate.

### 3.3 GPIO tables and wiring diagrams

`breadboard_upstream.svg` and `breadboard_downstream.svg` (main figures), `wiring_upstream.svg` and `wiring_downstream.svg` (schematics), plus a short ADC1 / Wi-Fi note.

### 3.4 Setup and configuration guide

Short numbered steps, with details in the repo.

1. Flash with PlatformIO.
2. Create `secrets.h`.
3. Calibrate (`docs/calibration.md`).
4. Mount the strips on the model.
5. Power both nodes.
6. Check the status LED colours.

### 3.5 Photos

The real build (both nodes, the river model). Take these yourselves.

## 4. Cloud and software implementation (4 pages)

### 4.1 GCP deployment

- VM spec, region, firewall ports.
- Mosquitto with TLS, passwords and ACL (show the ACL excerpt).
- The systemd services.

### 4.2 Edge detection algorithm

- median-5 filter → combined level → least-squares slope over 10 samples (0.9 s).
- The EVACUATE rule and the WL2 confirmation.
- Pseudocode, plus **one plot of a real surge showing level, slope and the trigger point.**

### 4.3 Cloud logic

- The hazard engine.
- Incident records.
- The ALL-CLEAR safety checks.
- Dedupe on (node, boot_id, seq).

### 4.4 Security

- TLS.
- Per-device credentials and ACL.
- Dashboard login with CSRF protection.
- Secrets kept out of git.

### 4.5 Reliability features

The heartbeat and Last Will, the 8 s failsafe, the NVS latch, the offline buffer with `replay:true`.

## 5. Data visualisation (2 pages)

Each screenshot gets a figure number and one caption saying what the ranger learns from it. Show both views, since the brief accepts either and showing both is stronger.

### 5.1 Real-time view (SSE)

- The NORMAL dashboard.
- EVACUATE with the banner and lead time.
- Node OFFLINE.

### 5.2 Historical view

- The historical level and rise-rate chart.
- The incidents table and the incident detail modal.

## 6. SDG 11 impact analysis (deliverable 3, 1.5 pages)

### 6.1 Targets addressed (weighted, not equal coverage)

- **11.5 (primary):** reduce deaths and people affected by disasters, including water-related ones.
- **11.b (secondary):** integrated disaster-risk management at local level.
- **11.7 (supporting):** safe, inclusive public green and recreational spaces.

### 6.2 How the system addresses the smart-city challenge

Recreational rivers near towns, such as Hulu Langat and Gunung Pulai, are urban-edge public spaces. Connected sensing turns an invisible upstream hazard into a timed, local, physical warning and an auditable incident record for the park authority.

### 6.3 Potential real-world impact

- Who benefits: visitors, rangers, Bomba (fire and rescue), the local council.
- What changes: seconds or minutes of warning, plus logged evidence for closing a site.
- Use the **measured lead time** from section 7 to argue it with numbers, not adjectives.
- Keep two things apart: the bench result shows *technical feasibility*; it does not show a real reduction in injuries or deaths.

### 6.4 Path to deployment (honest)

- Replace the strips with pressure or radar sensors.
- Use LoRa or cellular for the upstream link.
- Solar power.
- Calibrate per river.
- Cost estimate per site.

### 6.5 Limitations and risks

False confidence, maintenance, vandalism, and the fact that the warning only works if people react. Mention signage and drills.

## 7. Testing and results (4 pages)

Fill this in from `docs/test_results.md`. **Use validation runs only, never the runs you used to tune thresholds.**

### 7.1 Test setup and method

- Channel dimensions, sensor positions, distance between nodes, surge volume, number of runs.
- **Ground truth:** what counts as a surge and as arrival (e.g. WL3 crossing its wet threshold), defined before testing.
- Calibration procedure, kept separate from the validation results.
- **Bench checks and the false WATCH:** use `docs/test_results.md` section 0. Finding a bug on real hardware, fixing it and adding test vectors for it is good evidence of the engineering process.
- State that the strip calibration is provisional and approximate, unless it is repeated.

### 7.2 Detection results

- Detection rate over N surges, including **missed detections** and warnings that came too late.
- Latency t_warning − t_detect (NTP-synced runs only).
- **Lead time: minimum, mean and maximum over all runs.** Report negative lead times if any occur, and never average only the successful runs without saying which were excluded.
- Measurement uncertainty (sampling period, clock sync).

### 7.3 False-alarm runs

Slow pour, splash, sustained high water. Number of EVACUATE alarms raised (target 0) and the false-alarm rate.

### 7.4 Failure tests

The table of power cut, reboot, broker down, ingest restart, ACL, early ALL-CLEAR, replay. One line of evidence for each (log line or screenshot).

### 7.5 Automated tests

The pytest count and the CI badge or screenshot.

### 7.6 Discussion

- What worked.
- What the numbers mean.
- Threats to validity: model scale, travel distance, strip drift. Ten surges are enough for a prototype, not for a general reliability claim.

## 8. Innovation and comparison with related work (1.5 pages)

### 8.1 Related work

Cite each work properly in the reference list. Describe **what they report**, then what KepalaAir does differently. Keep it factual: write **"not reported"**, never "not supported", when a paper is silent. Re-check every row against the original paper before submitting.

In the report, turn this into one table with the same columns for every work: sensing, detection method, communication and cloud, warning (local and remote), reliability features, evaluation (lab, field or simulated), and reported latency or lead time. The table below is the starting point.

| Work | What it reports (from the published abstract) | How KepalaAir differs |
|---|---|---|
| Boudville et al., *Development of IoT-based Headwater Phenomenon Monitoring and Warning System*, IEEE ICCSCE 2024 (UiTM) | A pair of water-level sensors based on micro limit switches; Firebase and Google Sheets; LCD and buzzer alerts | Continuous analog level with **rate-of-rise** detection; a separate downstream node with **measured lead time** |
| Boudville et al., *IoT-Based Intelligent System for Headwater Phenomenon Detection and Alerts Using ESP32*, ESTEEM Academic Journal 21, 2025 (UiTM) | Multiple ESP32s with water-level and rainfall sensors; a rule correlating rain with level change; LCD, buzzer, Telegram; Firebase | Alarms go to the people **at the picnic area** without needing their phones; fail-safe latch and offline state; ranger ACK and ALL-CLEAR with safety checks |
| Ramizi & Abd Halim, *Early Warning System for Rapid Flood at Recreational Area Sites Using LoRa Network*, REMACS 6.0, 2023 (UiTM Perlis) | ESP32 with ultrasonic, water-flow, temperature and humidity sensors; Firebase; field check at Puncak Janing Waterfall | Self-hosted cloud on GCP with TLS, ACL and authenticated control; **quantified** warning time and false-alarm tests |
| Othman & Abdul Kadir, *Buoy-based Observation Module (B.O.M.) for Headwater Monitoring and Early Warning System*, EEEE 6(2), 2025 (UTHM) | Solar buoy sensing vibration, tilt, rain, temperature and humidity; LoRa; ThingSpeak | Measures water level and its rise rate directly; drives an on-site evacuation actuator; tracks incidents end to end |

### 8.2 Innovation summary

Also in the README. The claim is the *combination* of these features plus the measured evaluation, not being the first river warning system:

1. Rise-rate detection with a second strip confirming.
2. Two physical nodes with a fast path.
3. Lead time measured on the downstream clock.
4. Separate hazard, connectivity and acknowledgement states; a silent sensor never looks "safe".
5. Fail-safe latch.
6. Python and C++ detectors checked against the same vectors.

## 9. Conclusion and future work (1 page)

### 9.1 Conclusion

What was achieved against each of the four objectives in 1.3, with the key numbers from section 7.

### 9.2 Future work

LoRa or cellular uplink, a better level sensor, a multi-site dashboard, SMS or cell-broadcast integration with the authorities.

## References

- IEEE style.
- The four works above, plus SDG 11 targets (UN), the Mosquitto, ESP-IDF esp-mqtt and MongoDB docs, and any news or agency sources used in 1.1.
- Cite the libraries the code uses (ArduinoJson, RTClib, paho-mqtt, Flask, Chart.js).

## Appendices

- A. Full MQTT protocol and payload schemas (from `docs/mqtt_protocol.md`), and the design review log.
- B. Calibration tables and fit.
- C. Full test log tables.
- D. Work split between members (from `docs/HANDOVER.md`).

---

## Pre-submission checklist

- [ ] GitHub repo is **public**, or shared with the lecturer, and opens in a private browser window.
- [ ] YouTube video is **public or unlisted** (not private) and opens in a private browser window.
- [ ] Both links are on page 1 and in the conclusion, and are clickable in the exported PDF. The optional dashboard link never replaces either of them.
- [ ] Final commit tagged `v1.0.0`; README screenshot and video link filled in.
- [ ] Every figure has a number and caption and is referenced in the text.
- [ ] Results come from `experiments/validation/` only.
- [ ] All text is written in your own words. Every outside source and library is cited.
- [ ] PDF uploaded to eLEARN@USM before **3 Jan 2027, 11:59 pm**.
