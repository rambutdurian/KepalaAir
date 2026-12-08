// KepalaAir MQTT protocol constants (mirror of cloud/kepalaair/protocol.py and docs/mqtt_protocol.md)
#pragma once

#define KA_ROOT "kepalaair"

// topic suffixes, full topic = kepalaair/<site>/<suffix>
#define KA_T_UP_TELEMETRY   "up/telemetry"
#define KA_T_UP_SURGE       "up/surge"
#define KA_T_UP_HEARTBEAT   "up/heartbeat"
#define KA_T_UP_STATUS      "up/status"
#define KA_T_DOWN_EVENT     "down/event"
#define KA_T_DOWN_HEARTBEAT "down/heartbeat"
#define KA_T_DOWN_STATUS    "down/status"
#define KA_T_ALERT          "alert"
#define KA_T_CMD_TEST       "cmd/test"

#define KA_NORMAL   "NORMAL"
#define KA_WATCH    "WATCH"
#define KA_EVACUATE "EVACUATE"

#define KA_ACK_DONE "ACKNOWLEDGED"

#define KA_EV_WARNING_ACTIVE "WARNING_ACTIVE"
#define KA_EV_ARRIVAL        "ARRIVAL"
#define KA_EV_LOCAL_TRIGGER  "LOCAL_TRIGGER"
#define KA_EV_MANUAL_ALARM   "MANUAL_ALARM"
#define KA_EV_TEST           "TEST"
#define KA_EV_LOCAL_SILENCE  "LOCAL_SILENCE"

// A surge older than this is never allowed to start an alarm (e.g. delivered late after a reconnect).
#define KA_STALE_SURGE_MS 30000LL
