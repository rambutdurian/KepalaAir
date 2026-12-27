"""KepalaAir hardware simulator: fake upstream + downstream nodes over real MQTT.

Lets you test the broker, ingest service, API and dashboard before the
hardware exists. Both fake nodes speak exactly the protocol in
docs/mqtt_protocol.md, including Last Will, heartbeats, boot_id/seq, the
fast-path surge and the downstream latch / lead-time measurement.

    python tools/simulate.py                 # interactive, type a command + Enter
    python tools/simulate.py --auto          # scripted demo loop
    python tools/simulate.py --host 34.x.x.x --port 8883 --ca cloud/mosquitto/certs/ca.crt \
        --up-pass ... --down-pass ...

Interactive commands:
    s  surge upstream          r  toggle rain          w  slow rise (WATCH)
    u  kill/revive upstream    d  kill/revive downstream
    m  manual alarm button     q  quit
"""
from __future__ import annotations

import argparse
import json
import pathlib
import random
import secrets
import ssl
import sys
import threading
import time

import paho.mqtt.client as mqtt

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "cloud"))
from kepalaair import protocol as P  # noqa: E402
from kepalaair.riserate import SurgeDetector  # noqa: E402


def now_ms() -> int:
    return int(time.time() * 1000)


class River:
    """Very small model: a surge travels from upstream to downstream in `travel_s` seconds."""

    def __init__(self, travel_s: float):
        self.travel_s = travel_s
        self.base = 0.6
        self.surges: list[float] = []      # start times
        self.rain = False
        self.slow_rise_until = 0.0
        self.slow_extra = 0.0

    def surge_profile(self, t: float) -> float:
        """Extra depth (cm) t seconds after a surge front passes: fast rise to ~5 cm, slow decay."""
        if t < 0:
            return 0.0
        if t < 1.5:
            return 4.5 * (t / 1.5)
        return max(0.0, 4.5 - 0.08 * (t - 1.5))

    def level(self, where: str, now: float) -> float:
        lag = 0.0 if where == "up" else self.travel_s
        extra = sum(self.surge_profile(now - s - lag) for s in self.surges)
        if now < self.slow_rise_until:
            self.slow_extra = min(1.8, self.slow_extra + 0.02)   # 0.2 cm/s at 10 Hz
        else:
            self.slow_extra = max(0.0, self.slow_extra - 0.005)
        down_scale = 0.8 if where == "down" else 1.0
        return (self.base + self.slow_extra + extra) * down_scale + random.uniform(-0.03, 0.03)


class Node:
    def __init__(self, args, name: str, user: str, pw: str):
        self.args, self.name = args, name
        self._creds = (user, pw)
        self.t = P.Topics(args.site)
        self.boot_id = secrets.token_hex(2)
        self.seq = 0
        self.alive = True
        self.status_topic = self.t.up_status if name == P.NODE_UP else self.t.down_status
        self.c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"sim-{name}-{self.boot_id}")
        self.c.username_pw_set(user, pw or None)
        if args.ca:
            self.c.tls_set(ca_certs=args.ca, tls_version=ssl.PROTOCOL_TLS_CLIENT)
        self.c.will_set(self.status_topic, json.dumps({"state": "offline"}), qos=1, retain=True)
        self.c.on_connect = self._on_connect

    def _on_connect(self, c, u, f, rc, props):
        self.c.publish(self.status_topic, json.dumps({"state": "online", "fw": "sim", "boot_id": self.boot_id}),
                       qos=1, retain=True)
        self.on_connected()

    def on_connected(self):
        pass

    def start(self):
        self.c.connect(self.args.host, self.args.port, keepalive=4)
        self.c.loop_start()

    def kill(self):
        """Simulate power loss: drop the socket without DISCONNECT so the broker fires the Last Will."""
        self.alive = False
        self.c.loop_stop()
        try:
            self.c.socket().close()
        except Exception:
            pass

    def revive(self):
        """Simulate the node rebooting: new boot_id, seq restarts at 0, fresh MQTT session."""
        Node.__init__(self, self.args, self.name, *self._creds)
        if hasattr(self, "_on_message"):
            self.c.on_message = self._on_message
        self.start()

    def pub(self, topic: str, payload: dict, qos: int = 0):
        if not self.alive:
            return
        self.seq += 1
        payload = {"boot_id": self.boot_id, "seq": self.seq, "ts": now_ms(), "ts_synced": True, **payload}
        self.c.publish(topic, json.dumps(payload), qos=qos)


class Upstream(Node):
    def __init__(self, args, river: River):
        super().__init__(args, P.NODE_UP, args.up_user, args.up_pass)
        self.river = river
        self.det = SurgeDetector()
        self.events = 0
        self.cooldown_until = 0.0
        self.rain_since = None
        self.watch_since = None

    def loop(self):
        tick, last_tel, last_hb = 0, 0.0, 0.0
        fast_until = 0.0
        while True:
            time.sleep(0.1)
            if not self.alive:
                continue
            now = time.time()
            lvl = self.river.level("up", now)
            wl1 = max(0.0, min(4.0, lvl))
            wl2 = max(0.0, min(4.0, lvl - 3.0))
            trig = self.det.step(wl1, wl2)
            if trig and now >= self.cooldown_until:
                self.events += 1
                eid = f"up-{self.boot_id}-{self.events}"
                self.pub(self.t.up_surge, {"event_id": eid, "ts_detect": now_ms(), "level_cm": round(self.det.level_cm, 2),
                                           "rise_cms": round(self.det.rise_cms, 2), "confirm": trig}, qos=1)
                print(f"[up] SURGE detected ({trig}) rise={self.det.rise_cms:.2f} cm/s -> {eid}")
                self.cooldown_until = now + 60
                fast_until = now + 30
            # local WATCH rule: rain >= 10 s and slow rise >= 0.2 cm/s, or level >= 3 cm
            self.rain_since = (self.rain_since or now) if self.river.rain else None
            raining = self.rain_since is not None and now - self.rain_since >= 10
            local = P.WATCH if (raining and self.det.rise_cms >= 0.15) or self.det.level_cm >= 3.0 else P.NORMAL
            if local == P.WATCH:
                self.watch_since = now
            elif self.watch_since and now - self.watch_since < 30:
                local = P.WATCH  # hold WATCH for 30 s after the last trigger
            period = 0.2 if now < fast_until else 1.0
            if now - last_tel >= period:
                last_tel = now
                self.pub(self.t.up_telemetry, {"wl1_cm": round(wl1, 2), "wl2_cm": round(wl2, 2),
                                               "level_cm": round(self.det.level_cm, 2), "rise_cms": round(self.det.rise_cms, 2),
                                               "rain_pct": 80 if self.river.rain else 2, "local_state": local})
            if now - last_hb >= 2:
                last_hb = now
                self.pub(self.t.up_heartbeat, {"uptime_s": int(tick / 10), "rssi": -60 + random.randint(-5, 5),
                                               "batt_v": 3.95, "queued": 0, "sensor_fault": None})
            tick += 1


class Downstream(Node):
    def __init__(self, args, river: River):
        super().__init__(args, P.NODE_DOWN, args.down_user, args.down_pass)
        self.river = river
        self.latched_event = None
        self.alert_version = -1
        self.alert_issued = -1
        self.hazard = "BOOT"
        self.ack = P.ACK_NONE
        self.warning_mono = None
        self.arrived = False
        self.events = 0
        self.c.on_message = self._on_message

    def on_connected(self):
        self.c.subscribe([(self.t.alert, 1), (self.t.up_surge, 1), (self.t.cmd_test, 1)])

    def latch(self, event_id: str, why: str):
        if self.latched_event:
            return
        self.latched_event = event_id
        self.warning_mono = time.monotonic()
        self.arrived = False
        print(f"[down] *** EVACUATE *** siren ON, red flashing, flag UP ({why}, {event_id})")
        self.pub(self.t.down_event, {"type": P.DOWN_WARNING_ACTIVE, "event_id": event_id}, qos=1)

    def _on_message(self, c, u, m):
        try:
            msg = json.loads(m.payload or b"{}")
        except ValueError:
            return
        if m.topic == self.t.up_surge:
            if now_ms() - msg.get("ts_detect", 0) < 30_000:
                self.latch(msg["event_id"], "fast path")
        elif m.topic == self.t.alert:
            # same staleness rule as the firmware: newer version OR newer issue time
            if msg.get("version", 0) <= self.alert_version and msg.get("ts_issued", 0) <= self.alert_issued:
                return
            self.alert_version = msg.get("version", 0)
            self.alert_issued = msg.get("ts_issued", 0)
            self.ack = msg.get("ack", P.ACK_NONE)
            if msg.get("hazard") == P.EVACUATE:
                if not self.latched_event:
                    self.latch(msg["event_id"], "cloud alert")
                else:
                    self.latched_event = msg["event_id"]   # converge on the cloud's incident id
                if self.ack == P.ACK_DONE:
                    print("[down] status LED ON: ranger acknowledged (siren keeps going)")
            elif self.latched_event and msg.get("cleared_event_id") == self.latched_event:
                print("[down] ALL-CLEAR received: siren OFF, flag DOWN")
                self.latched_event = None
            self.hazard = P.EVACUATE if self.latched_event else msg.get("hazard")
        elif m.topic == self.t.cmd_test:
            print("[down] self-test: all outputs 3 s")
            self.pub(self.t.down_event, {"type": P.DOWN_TEST}, qos=1)

    def manual(self):
        self.events += 1
        eid = f"dn-{self.boot_id}-{self.events}"
        self.latch(eid, "manual button")
        self.pub(self.t.down_event, {"type": P.DOWN_MANUAL_ALARM, "event_id": eid}, qos=1)

    def loop(self):
        last_hb, wet_since, dry_since = 0.0, None, None
        while True:
            time.sleep(0.05)
            if not self.alive:
                continue
            now = time.time()
            wl3 = max(0.0, self.river.level("down", now) - 0.6)   # probe sits 0.6 cm above normal water
            wet = wl3 > 0.3
            if wet and not self.arrived:
                if self.latched_event:
                    lead = int((time.monotonic() - self.warning_mono) * 1000)
                    self.arrived = True
                    print(f"[down] surge ARRIVED, lead time {lead / 1000:.1f} s")
                    self.pub(self.t.down_event, {"type": P.DOWN_ARRIVAL, "event_id": self.latched_event,
                                                 "lead_time_ms": lead}, qos=1)
                else:
                    self.events += 1
                    eid = f"dn-{self.boot_id}-{self.events}"
                    self.latch(eid, "WL3 local trigger, no warning received!")
                    self.arrived = True
                    self.pub(self.t.down_event, {"type": P.DOWN_LOCAL_TRIGGER, "event_id": eid, "lead_time_ms": 0}, qos=1)
            if not wet:
                dry_since = dry_since or now
                if self.arrived and not self.latched_event and now - dry_since > 10:
                    self.arrived = False
            else:
                dry_since = None
            if now - last_hb >= 2:
                last_hb = now
                self.pub(self.t.down_heartbeat, {"uptime_s": 0, "rssi": -55, "wl3_cm": round(wl3, 2)})


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=1883)
    ap.add_argument("--ca", default="", help="CA certificate for TLS (port 8883)")
    ap.add_argument("--site", default="demo01")
    ap.add_argument("--up-user", default="upstream")
    ap.add_argument("--up-pass", default="")
    ap.add_argument("--down-user", default="downstream")
    ap.add_argument("--down-pass", default="")
    ap.add_argument("--travel", type=float, default=10.0, help="seconds for the surge to reach the picnic area")
    ap.add_argument("--auto", action="store_true", help="run a scripted demo instead of reading commands")
    args = ap.parse_args()

    river = River(args.travel)
    up, down = Upstream(args, river), Downstream(args, river)
    up.start()
    down.start()
    threading.Thread(target=up.loop, daemon=True).start()
    threading.Thread(target=down.loop, daemon=True).start()
    print("simulator running. commands: s=surge r=rain w=slow rise u=kill/revive upstream "
          "d=kill/revive downstream m=manual alarm q=quit")

    if args.auto:
        script = [(20, "r"), (25, "w"), (60, "r"), (90, "s"), (200, "u"), (215, "u")]
        t0 = time.time()
        for at, cmd in script:
            time.sleep(max(0, at - (time.time() - t0)))
            print(f"[auto] {cmd}")
            handle(cmd, river, up, down)
        while True:
            time.sleep(1)

    for line in sys.stdin:
        cmd = line.strip().lower()
        if cmd == "q":
            break
        handle(cmd, river, up, down)


def handle(cmd, river, up, down):
    if cmd == "s":
        river.surges.append(time.time())
    elif cmd == "r":
        river.rain = not river.rain
        print(f"rain {'ON' if river.rain else 'OFF'}")
    elif cmd == "w":
        river.slow_rise_until = time.time() + 8
    elif cmd == "u":
        up.kill() if up.alive else up.revive()
        print(f"upstream {'alive' if up.alive else 'KILLED (power cut)'}")
    elif cmd == "d":
        down.kill() if down.alive else down.revive()
        print(f"downstream {'alive' if down.alive else 'KILLED (power cut)'}")
    elif cmd == "m":
        down.manual()


if __name__ == "__main__":
    main()
