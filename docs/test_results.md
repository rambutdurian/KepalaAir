# Test results (fill in during 25–28 Dec)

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

`cd cloud && python -m pytest -q ../tests` → __ passed (CI badge in README)
`python tools/check_firmware_detector.py` → all vectors PASS
