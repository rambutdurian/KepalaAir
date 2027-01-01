# Test results

Sections A to C are still empty because those tests have not been run. Fill them in with real numbers only.

## 0. Bench checks of each board (1 Jan 2027, no Wi-Fi, no cloud)

These show that the wiring and each part work. They are not surge or lead-time results.

| Board | Check | Result |
|---|---|---|
| Upstream | Both strips dry | 42 to 52 mV, 0.0 cm, state NORMAL |
| Upstream | WL1 held in water | 1039 to 1049 mV (spread about 10 mV) |
| Upstream | Rain plate dry, then wet | 3059 mV (0%), then about 1400 to 1460 mV (73 to 76%) |
| Upstream | DS3231 clock | Counts up; time set on 2 Jan (section 0b) |
| Downstream | Red, yellow and green LED, siren, servo flag, all together | All work |
| Downstream | MANUAL button | Detected |
| Downstream | WL3 dry, then dipped | 0 to 131 mV (dry), then 1214 to 1647 mV (WET) |

**Problem found and fixed:** on the first run the upstream board showed WATCH with everything dry. A dry strip reads about 45 mV, and the detector counted that as water on WL2, which added 3 cm to the level. The detector now ignores a strip below 0.4 cm, and ignores WL2 while WL1 is below 1.5 cm. Three new test vectors cover this.

## 0b. First run online (2 Jan 2027, both boards on a phone hotspot, server on Google Cloud)

These show that the whole chain is connected. They are not surge or lead-time results.

| Check | Result |
|---|---|
| Upstream board to dashboard | ONLINE, live readings, Wi-Fi about -32 to -66 dBm, supply 4.68 V |
| Downstream board to dashboard | ONLINE, Wi-Fi about -30 dBm, Serial Monitor shows NORMAL |
| Upstream clock | Serial Monitor shows "NTP synced (RTC updated)" |
| WL1 dipped in water by hand | EVACUATE raised: fast rise 2.231 cm/s, confirm OVERRIDE, peak 4.0 cm (provisional calibration) |
| Ranger ACKNOWLEDGE and ALL-CLEAR | Accepted; downstream printed "ALL-CLEAR: latch released" and went to NORMAL |
| Test siren button on the dashboard | Worked on the real downstream board |

**Problem found and fixed:** with a 4 s MQTT keepalive, the upstream board kept losing the server on the phone hotspot. The keepalive is now 10 s. Telemetry and heartbeats were also not being sent, because the MQTT library does not queue QoS 0 messages by default. Messages now go out through a separate sender task.

**Do not use as results:** the incident at 3:59 am came from the simulator (lead time 9.4 s, latency 1 ms). The incident at 4:41 am is the hand dip above. It started while the downstream board was not connected, so its latency (795553 ms) is mostly the time until that board came online.

## Validation setup

Firmware commit used for validation: `________` (thresholds frozen in `config.h`)
Model: channel length ___ m, slope ___, distance upstream→picnic probe ___ m.

## A. Surge detection and lead time (validation runs only)

| # | Date/time | Detected? | Confirm | Latency t_warning − t_detect (ms) | Lead time (s) | Peak level (cm) | Notes |
|---|---|---|---|---|---|---|---|
| 1 | | | | | | | |
| 2 | | | | | | | |
| … | | | | | | | |

Summary: detected __/__ surges; median latency ___ ms (min ___, max ___); median lead time ___ s.

## B. False alarms

| Run type | Runs | Surges raised (should be 0) | WATCH raised |
|---|---|---|---|
| Slow pour | | | |
| Splash | | | |
| Sustained high water | | | |

## C. Failure tests

| Test | How | Expected | Result |
|---|---|---|---|
| Upstream power cut | unplug upstream | dashboard + downstream show OFFLINE within ~8 s, never green | |
| Downstream reboot during EVACUATE | press EN during alarm | siren back immediately (NVS latch) | |
| Cloud down before a surge | `sudo systemctl stop mosquitto`, release surge | WL3 local trigger fires, `lead_time_ms = 0` logged after reconnect | |
| Ingest restart during EVACUATE | `sudo systemctl restart kepalaair-ingest` | incident restored, alert still EVACUATE | |
| Duplicate / replayed messages | re-publish an old `up/surge` with `mosquitto_pub` | ignored (stale / same event_id) | |
| Wrong MQTT password | change it in secrets.h | connection refused | |
| ACL | publish to `alert` as `upstream` | denied in mosquitto log | |
| ALL-CLEAR too early | click ALL-CLEAR while water is high | refused with a reason | |
| Wi-Fi loss upstream 60 s | switch off hotspot | telemetry buffered, replayed with `replay:true` | |
| Old retained NORMAL while latched | `mosquitto_pub -r` an older NORMAL `alert` (as `ingest`) during EVACUATE | ignored, siren stays on | |
| ALL-CLEAR without login | `curl -X POST .../api/clear` with no session | 401, nothing published | |
| Cloud DB reset during EVACUATE | stop ingest, drop the `state` collection, restart ingest, then re-publish an older alert | downstream stays latched; new alerts (version restarted) are accepted; the old copy is ignored | |
| Replayed readings vs ALL-CLEAR | reconnect upstream after a long outage during EVACUATE | replayed rows stored, calm timer not started by them | |

## D. Automated tests

`cd cloud && python -m pytest -q ../tests` → 32 passed (1 Jan 2027)
`python tools/check_firmware_detector.py` → all 9 vectors PASS (1 Jan 2027)
