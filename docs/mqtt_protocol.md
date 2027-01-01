# KepalaAir MQTT protocol (the contract between firmware and cloud)

Agree on this file before changing either side. Constants live in
`cloud/kepalaair/protocol.py` and `firmware/lib/KaCommon/src/ka_protocol.h`.

* Root: `kepalaair/<site>/…`, prototype site = `demo01`
* All payloads are JSON (UTF-8). Times are **UTC epoch milliseconds**.
* Every node message carries `boot_id` (random per boot) and `seq` (per boot, increasing). `(node, boot_id, seq)` is unique, and MongoDB uses it to drop duplicates.
* `ts_synced` = the sender's clock came from NTP. Runs with `false` are excluded from latency results.

## Topics

| Topic | From → To | QoS | Retain | When |
|---|---|---|---|---|
| `up/telemetry` | upstream → ingest | 0 | no | 1 Hz, 5 Hz for 30 s after a surge; buffered copies sent later with `"replay":true` |
| `up/surge` | upstream → downstream, ingest | 1 | no | on detection, live only (never replayed) |
| `up/heartbeat` | upstream → ingest | 0 | no | every 2 s |
| `up/status` | upstream → ingest | 1 | **yes** | `online` on connect; Last Will `offline` |
| `down/event` | downstream → ingest | 1 | no | on events |
| `down/heartbeat` | downstream → ingest | 0 | no | every 2 s |
| `down/status` | downstream → ingest | 1 | **yes** | on change; Last Will `offline` |
| `alert` | **ingest only** → downstream (the API reads the state from MongoDB) | 1 | **yes** | on every state change |
| `ranger/ack` | API → ingest | 1 | no | ranger clicks ACKNOWLEDGE |
| `ranger/clear` | API → ingest | 1 | no | ranger clicks ALL-CLEAR |
| `cmd/test` | API → downstream | 1 | no | ranger clicks TEST SIREN |

## Payloads

```jsonc
// up/telemetry
{"boot_id":"3fa9c210","seq":812,"ts":1796730000123,"ts_synced":true,
 "wl1_cm":1.12,"wl2_cm":0.00,"level_cm":1.12,"rise_cms":0.031,"rain_pct":3,
 "local_state":"NORMAL"}                     // or "WATCH" + "watch_reason":"rain + slow rise upstream"
                                              // buffered copies add "replay":true (stored, never acted on)

// up/surge
{"event_id":"up-3fa9c210-1","boot_id":"3fa9c210","seq":813,"ts_detect":1796730001100,"ts_synced":true,
 "level_cm":2.40,"rise_cms":1.62,"confirm":"WL2"}          // confirm: "WL2" | "OVERRIDE"

// up/heartbeat
{"boot_id":"3fa9c210","seq":814,"ts":…,"uptime_s":3600,"rssi":-61,"batt_v":3.92,"queued":0,
 "sensor_fault":null,"rtc_ok":true,"ts_synced":true}       // sensor_fault: null | "ADC_RAIL" | "WL_ORDER"

// up/status, down/status (retained)
{"state":"online","fw":"Dec  8 2026","boot_id":"3fa9c210","ip":"192.168.1.20"}
{"state":"offline"}                                         // Last Will, published by the broker

// down/event
{"type":"WARNING_ACTIVE","event_id":"up-3fa9c210-1","boot_id":"…","seq":…,"ts":…,"ts_synced":true}
{"type":"ARRIVAL","event_id":"up-3fa9c210-1",…,"lead_time_ms":10820}   // measured on the downstream monotonic clock
{"type":"LOCAL_TRIGGER","event_id":"dn-77ab01c2-1",…,"lead_time_ms":0} // WL3 got wet with no warning received
{"type":"MANUAL_ALARM","event_id":"dn-77ab01c2-2",…}
{"type":"TEST","event_id":"",…}
{"type":"LOCAL_SILENCE","event_id":"up-3fa9c210-1",…}  // on-site long press, mutes the siren 60 s

// alert (retained, ingest only)
{"version":12,"hazard":"EVACUATE","event_id":"up-3fa9c210-1","reason":"fast rise 1.62 cm/s (confirm WL2)",
 "ts_issued":1796730001190,"ack":"PENDING","acked_by":null,"cleared_event_id":null,
 "up_online":true,"down_online":true}

// ranger/ack, ranger/clear
{"event_id":"up-3fa9c210-1","ranger":"ranger1","ts":…}

// cmd/test
{"by":"ranger1","ts":…}
```

## Rules both sides must follow

1. **Only newer alerts count.** A node applies an `alert` only if `version` is higher **or** `ts_issued` is newer than the last one it applied. A stale retained message is ignored. Why both: `version` is saved with the cloud state and normally decides on its own, because a delayed or retained copy is older in both fields. `ts_issued` only matters if the cloud lost its saved state (for example the database was reset) and restarted its counter at 1; without it the downstream node would ignore the cloud until the counter caught up. Rule 2 still applies either way, so a reset cloud can never release a latched EVACUATE with a plain NORMAL.
2. **EVACUATE is latched** on the downstream node (saved in NVS). It is released **only** by an `alert` whose `cleared_event_id` equals the latched `event_id`. A plain `NORMAL` never releases it.
3. **The downstream node adopts the cloud's `event_id`.** When an `alert` with `EVACUATE` names a different `event_id`, the downstream node switches its latch to that id, so the later ALL-CLEAR matches.
4. **Idempotent by `event_id`.** Duplicate `up/surge` or `down/event` messages (QoS 1 can deliver twice) change nothing.
5. **Stale surges never start an alarm:** `up/surge` older than 30 s (when both clocks are synced) is ignored.
6. **Green only when complete and fresh:** the downstream node shows NORMAL only after it has received an `alert` since its last (re)connect, the broker link is up, and `up_online` is true.
7. **ACK never silences.** It only turns on the status LED. ALL-CLEAR is accepted only when both nodes are online and the upstream level has been back near baseline for 60 s (checked by the API and again by the ingest service).
