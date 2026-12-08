"""Unit tests for the cloud incident engine (pure logic, no MQTT/MongoDB)."""
from kepalaair import protocol as P
from kepalaair.hazard import Engine


def fresh(now=0):
    e = Engine(heartbeat_timeout_ms=6000, watch_quiet_ms=10_000, clear_calm_ms=5_000, clear_tolerance_cm=0.5)
    e.on_heartbeat(P.NODE_UP, now)
    e.on_heartbeat(P.NODE_DOWN, now)
    for i in range(20):  # learn a baseline of 1.0 cm
        e.on_up_telemetry({"level_cm": 1.0}, now + i)
    return e


def surge(e, now, event_id="up-a-1"):
    return e.on_surge({"event_id": event_id, "ts_detect": now, "rise_cms": 2.4, "confirm": "WL2"}, now)


def test_starts_normal_and_nodes_come_online():
    e = fresh()
    a = e.alert_payload()
    assert a["hazard"] == P.NORMAL and a["up_online"] and a["down_online"]
    assert a["ack"] == P.ACK_NONE


def test_surge_starts_evacuate_and_bumps_version():
    e = fresh()
    v0 = e.s.version
    assert surge(e, 1000)
    a = e.alert_payload()
    assert a["hazard"] == P.EVACUATE and a["event_id"] == "up-a-1" and a["ack"] == P.ACK_PENDING
    assert a["version"] == v0 + 1


def test_duplicate_surge_is_idempotent():
    e = fresh()
    surge(e, 1000)
    v = e.s.version
    assert not surge(e, 1100)               # QoS1 redelivery
    assert not surge(e, 1200, "up-a-2")     # follow-up surge joins the same incident
    assert e.s.version == v and e.s.incident.event_id == "up-a-1"


def test_stale_surge_is_ignored():
    e = fresh(100_000)
    assert not e.on_surge({"event_id": "old", "ts_detect": 10_000, "ts_synced": True}, 100_000)
    assert e.s.hazard == P.NORMAL


def test_ack_never_clears_and_must_match_event():
    e = fresh()
    surge(e, 1000)
    ok, _ = e.request_ack("wrong", "ranger1", 2000)
    assert not ok
    ok, _ = e.request_ack("up-a-1", "ranger1", 2000)
    assert ok
    a = e.alert_payload()
    assert a["hazard"] == P.EVACUATE and a["ack"] == P.ACK_DONE and a["acked_by"] == "ranger1"


def test_clear_rejected_until_calm_and_online():
    e = fresh()
    surge(e, 1000)
    e.on_up_telemetry({"level_cm": 4.0}, 1500)          # water high
    ok, why = e.request_clear("up-a-1", "r", 2000)
    assert not ok and "baseline" in why
    e.on_up_telemetry({"level_cm": 1.2}, 3000)          # back near baseline (tol 0.5)
    ok, why = e.request_clear("up-a-1", "r", 4000)
    assert not ok and "calm" in why                       # only 1 s calm, need 5 s
    e.on_heartbeat(P.NODE_UP, 8000); e.on_heartbeat(P.NODE_DOWN, 8000)
    ok, why = e.request_clear("up-a-1", "r", 8500)
    assert ok, why
    a = e.alert_payload()
    assert a["hazard"] == P.NORMAL and a["cleared_event_id"] == "up-a-1" and a["event_id"] is None
    assert e.finished and e.finished[0].resolved


def test_clear_rejected_when_node_offline():
    e = fresh()
    surge(e, 1000)
    e.on_up_telemetry({"level_cm": 1.0}, 1100)
    e.on_heartbeat(P.NODE_UP, 9000)
    e.tick(9000)                                          # downstream silent for 9 s -> offline
    assert not e.s.online[P.NODE_DOWN]
    ok, why = e.request_clear("up-a-1", "r", 9000)
    assert not ok and "downstream node offline" in why


def test_offline_does_not_cancel_evacuate():
    e = fresh()
    surge(e, 1000)
    assert e.tick(20_000)
    a = e.alert_payload()
    assert a["hazard"] == P.EVACUATE and not a["up_online"] and not a["down_online"]


def test_last_will_marks_offline_and_heartbeat_restores():
    e = fresh()
    assert e.on_status(P.NODE_UP, False, 100)
    assert not e.alert_payload()["up_online"]
    assert e.on_heartbeat(P.NODE_UP, 200)
    assert e.alert_payload()["up_online"]


def test_watch_from_upstream_then_expires():
    e = fresh()
    assert e.on_up_telemetry({"level_cm": 1.5, "local_state": P.WATCH}, 1000)
    assert e.s.hazard == P.WATCH
    e.on_up_telemetry({"level_cm": 1.0, "local_state": P.NORMAL}, 2000)
    assert e.s.hazard == P.WATCH
    e.on_heartbeat(P.NODE_DOWN, 12_000)
    assert e.on_up_telemetry({"level_cm": 1.0, "local_state": P.NORMAL}, 12_500)
    assert e.s.hazard == P.NORMAL


def test_local_trigger_starts_incident_with_zero_lead_time():
    e = fresh()
    assert e.on_down_event({"type": P.DOWN_LOCAL_TRIGGER, "event_id": "dn-b-1", "ts": 5000, "lead_time_ms": 0}, 5000)
    inc = e.s.incident
    assert e.s.hazard == P.EVACUATE and inc.event_id == "dn-b-1" and inc.lead_time_ms == 0


def test_lead_time_and_latency_recorded():
    e = fresh()
    surge(e, 10_000)
    e.on_down_event({"type": P.DOWN_WARNING_ACTIVE, "event_id": "up-a-1", "ts": 10_180, "ts_synced": True}, 10_200)
    e.on_down_event({"type": P.DOWN_ARRIVAL, "event_id": "up-a-1", "ts": 21_000, "lead_time_ms": 10_820}, 21_050)
    inc = e.s.incident
    assert inc.latency_ms == 180 and inc.lead_time_ms == 10_820


def test_replayed_telemetry_does_not_change_state():
    e = fresh()
    assert not e.on_up_telemetry({"level_cm": 9.0, "local_state": P.WATCH, "replay": True}, 1000)
    assert e.s.hazard == P.NORMAL


def test_snapshot_restore_keeps_active_incident():
    e = fresh()
    surge(e, 1000)
    e.request_ack("up-a-1", "r", 1500)
    e2 = Engine.restore(e.snapshot())
    a = e2.alert_payload()
    assert a["hazard"] == P.EVACUATE and a["event_id"] == "up-a-1" and a["ack"] == P.ACK_DONE
    assert a["version"] == e.s.version
    assert not a["up_online"]  # unknown until the node speaks again
