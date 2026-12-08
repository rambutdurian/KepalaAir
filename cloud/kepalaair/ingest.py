"""KepalaAir ingest + alert service.

    python -m kepalaair.ingest            (run from the cloud/ folder)

* subscribes to kepalaair/<site>/#
* feeds every message to the incident Engine (hazard.py)
* publishes the authoritative, retained, versioned `alert` topic on every change
* writes readings / health / incidents / engine state to MongoDB on a separate
  writer thread, so a slow database never delays an alert
"""
from __future__ import annotations

import json
import logging
import queue
import signal
import ssl
import threading
import time

import paho.mqtt.client as mqtt

from . import protocol as P
from .config import settings
from .hazard import Engine
from .store import Store, now_ms

log = logging.getLogger("kepalaair.ingest")


class IngestService:
    def __init__(self, store: Store, site: str = settings.site):
        self.site = site
        self.t = P.Topics(site)
        self.store = store
        self.lock = threading.Lock()
        self.db_q: "queue.Queue[tuple]" = queue.Queue(maxsize=10000)
        self.stop = threading.Event()
        engine_kw = dict(heartbeat_timeout_ms=settings.heartbeat_timeout_ms,
                         watch_quiet_ms=settings.watch_quiet_ms,
                         clear_calm_ms=settings.clear_calm_ms,
                         clear_tolerance_cm=settings.clear_tolerance_cm)
        snap = store.load_state(site)
        self.engine = Engine.restore(snap, **engine_kw) if snap else Engine(**engine_kw)
        if snap:
            log.info("restored engine state: hazard=%s version=%s", self.engine.s.hazard, self.engine.s.version)

        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"ka-ingest-{site}",
                                  clean_session=False)
        self.client.username_pw_set(settings.ingest_user, settings.ingest_pass or None)
        if settings.mqtt_tls_ca:
            self.client.tls_set(ca_certs=settings.mqtt_tls_ca, tls_version=ssl.PROTOCOL_TLS_CLIENT)
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
        self.client.reconnect_delay_set(1, 10)

    # ------------------------------------------------------------------ MQTT
    def _on_connect(self, client, userdata, flags, reason_code, properties):
        log.info("MQTT connected: %s", reason_code)
        client.subscribe(self.t.all, qos=1)
        with self.lock:
            self._publish_alert()  # make sure the retained alert reflects our (restored) state

    def _on_message(self, client, userdata, m: mqtt.MQTTMessage):
        if m.topic == self.t.alert:
            return  # our own output
        try:
            msg = json.loads(m.payload.decode("utf-8")) if m.payload else {}
        except (ValueError, UnicodeDecodeError):
            log.warning("bad JSON on %s", m.topic)
            return
        now = now_ms()
        with self.lock:
            changed = self.handle(m.topic, msg, now)
            if changed:
                self._publish_alert()

    def handle(self, topic: str, msg: dict, now: int) -> bool:
        """Route one message. Separated from MQTT so tests can call it directly."""
        e, t, q = self.engine, self.t, self.db_q
        if topic == t.up_telemetry:
            q.put(("reading", P.NODE_UP, msg))
            return e.on_up_telemetry(msg, now)
        if topic == t.up_surge:
            q.put(("audit", "surge", msg))
            return e.on_surge(msg, now)
        if topic == t.up_heartbeat:
            q.put(("health", P.NODE_UP, msg))
            return e.on_heartbeat(P.NODE_UP, now)
        if topic == t.down_heartbeat:
            q.put(("health", P.NODE_DOWN, msg))
            if "wl3_cm" in msg:
                q.put(("reading", P.NODE_DOWN, msg))
            return e.on_heartbeat(P.NODE_DOWN, now)
        if topic in (t.up_status, t.down_status):
            node = P.NODE_UP if topic == t.up_status else P.NODE_DOWN
            online = msg.get("state") != "offline"
            q.put(("health", node, {"status": msg}))
            return e.on_status(node, online, now)
        if topic == t.down_event:
            q.put(("audit", "down_event", msg))
            return e.on_down_event(msg, now)
        if topic == t.ranger_ack:
            ok, why = e.request_ack(str(msg.get("event_id")), str(msg.get("ranger", "?")), now)
            q.put(("audit", "ack", {**msg, "ok": ok, "result": why}))
            return ok
        if topic == t.ranger_clear:
            ok, why = e.request_clear(str(msg.get("event_id")), str(msg.get("ranger", "?")), now)
            q.put(("audit", "clear", {**msg, "ok": ok, "result": why}))
            return ok
        return False

    def _publish_alert(self) -> None:
        payload = self.engine.alert_payload()
        self.client.publish(self.t.alert, json.dumps(payload), qos=1, retain=True)
        log.info("alert v%s hazard=%s up=%s down=%s reason=%s", payload["version"], payload["hazard"],
                 payload["up_online"], payload["down_online"], payload["reason"])
        self._queue_state()

    def _queue_state(self) -> None:
        e = self.engine
        inc = e.s.incident
        self.db_q.put(("state", e.snapshot(), e.alert_payload(), e.clear_blockers(now_ms())))
        if inc is not None:
            self.db_q.put(("incident", inc))
        for done in e.finished:
            self.db_q.put(("incident", done))
        e.finished.clear()

    # ------------------------------------------------------------------ threads
    def _ticker(self) -> None:
        last_state_write = 0
        while not self.stop.wait(1.0):
            with self.lock:
                now = now_ms()
                if self.engine.tick(now):
                    self._publish_alert()
                elif now - last_state_write >= 1000:
                    self._queue_state()  # keeps clear_blockers / incident timings fresh for the API
                last_state_write = now

    def _writer(self) -> None:
        s = self.store
        while not self.stop.is_set() or not self.db_q.empty():
            try:
                item = self.db_q.get(timeout=0.5)
            except queue.Empty:
                continue
            try:
                kind = item[0]
                if kind == "reading":
                    s.insert_reading(self.site, item[1], item[2])
                elif kind == "health":
                    s.update_health(self.site, item[1], item[2])
                elif kind == "state":
                    s.save_state(self.site, item[1], item[2], item[3])
                elif kind == "incident":
                    s.upsert_incident(self.site, item[1])
                elif kind == "audit":
                    s.log_audit(self.site, item[1], payload=item[2])
            except Exception:  # keep the writer alive whatever happens
                log.exception("database write failed for %s", item[0])

    def run(self) -> None:
        self.store.ensure_indexes()
        threading.Thread(target=self._writer, name="db-writer", daemon=True).start()
        threading.Thread(target=self._ticker, name="ticker", daemon=True).start()
        self.client.connect_async(settings.mqtt_host, settings.mqtt_port, keepalive=10)
        self.client.loop_start()
        log.info("ingest running for site %s (broker %s:%s)", self.site, settings.mqtt_host, settings.mqtt_port)
        while not self.stop.is_set():
            time.sleep(0.5)
        self.client.loop_stop()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    svc = IngestService(Store(settings.mongo_uri, settings.mongo_db))
    signal.signal(signal.SIGTERM, lambda *_: svc.stop.set())
    try:
        svc.run()
    except KeyboardInterrupt:
        svc.stop.set()


if __name__ == "__main__":
    main()
