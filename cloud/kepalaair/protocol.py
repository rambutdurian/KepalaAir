"""MQTT topic names and message constants. Mirror of docs/mqtt_protocol.md.

Firmware keeps the same strings in firmware/lib/KaCommon/src/ka_protocol.h.
If you change anything here, change it there and in the doc too.
"""

ROOT = "kepalaair"

# hazard states
NORMAL = "NORMAL"
WATCH = "WATCH"
EVACUATE = "EVACUATE"
HAZARDS = (NORMAL, WATCH, EVACUATE)

# acknowledgement states
ACK_NONE = "NONE"          # no active incident
ACK_PENDING = "PENDING"
ACK_DONE = "ACKNOWLEDGED"

# downstream event types
DOWN_WARNING_ACTIVE = "WARNING_ACTIVE"
DOWN_ARRIVAL = "ARRIVAL"
DOWN_LOCAL_TRIGGER = "LOCAL_TRIGGER"
DOWN_MANUAL_ALARM = "MANUAL_ALARM"
DOWN_TEST = "TEST"
DOWN_LOCAL_SILENCE = "LOCAL_SILENCE"

NODE_UP = "upstream"
NODE_DOWN = "downstream"


def topic(site: str, suffix: str) -> str:
    return f"{ROOT}/{site}/{suffix}"


class Topics:
    def __init__(self, site: str):
        self.site = site
        self.up_telemetry = topic(site, "up/telemetry")
        self.up_surge = topic(site, "up/surge")
        self.up_heartbeat = topic(site, "up/heartbeat")
        self.up_status = topic(site, "up/status")
        self.down_event = topic(site, "down/event")
        self.down_heartbeat = topic(site, "down/heartbeat")
        self.down_status = topic(site, "down/status")
        self.alert = topic(site, "alert")
        self.ranger_ack = topic(site, "ranger/ack")
        self.ranger_clear = topic(site, "ranger/clear")
        self.cmd_test = topic(site, "cmd/test")
        self.all = topic(site, "#")
