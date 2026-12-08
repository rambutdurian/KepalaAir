"""Flask API tests using mongomock (no real MongoDB or MQTT needed)."""
import mongomock
import pytest
from werkzeug.security import generate_password_hash

from kepalaair import protocol as P
from kepalaair.api import create_app
from kepalaair.hazard import Engine
from kepalaair.store import Store


@pytest.fixture()
def env():
    store = Store(client=mongomock.MongoClient(tz_aware=True), db_name="test")
    store.ensure_indexes()
    store.rangers.insert_one({"username": "ranger1", "name": "Ranger One",
                              "password_hash": generate_password_hash("s3cret-pass")})
    sent = []
    app = create_app(store=store, publish=lambda t, p: sent.append((t, p)), site="demo01")
    app.config["TESTING"] = True
    return app.test_client(), store, sent


def set_engine_state(store, engine):
    store.save_state("demo01", engine.snapshot(), engine.alert_payload(), engine.clear_blockers(10_000))


def login(client):
    r = client.post("/api/login", json={"username": "ranger1", "password": "s3cret-pass"})
    assert r.status_code == 200
    return r.get_json()["csrf"]


def evacuating_engine():
    e = Engine()
    e.on_heartbeat(P.NODE_UP, 0)
    e.on_heartbeat(P.NODE_DOWN, 0)
    e.on_surge({"event_id": "up-x-1", "ts_detect": 0}, 0)
    return e


def test_login_rejects_bad_password(env):
    client, _, _ = env
    assert client.post("/api/login", json={"username": "ranger1", "password": "nope"}).status_code == 401


def test_ack_requires_login_and_csrf(env):
    client, store, sent = env
    set_engine_state(store, evacuating_engine())
    assert client.post("/api/alerts/up-x-1/ack").status_code == 401
    login(client)
    assert client.post("/api/alerts/up-x-1/ack").status_code == 403          # missing CSRF header
    assert not sent


def test_ack_publishes_to_mqtt(env):
    client, store, sent = env
    set_engine_state(store, evacuating_engine())
    csrf = login(client)
    r = client.post("/api/alerts/up-x-1/ack", headers={"X-CSRF-Token": csrf})
    assert r.status_code == 202
    assert sent[0][0] == "kepalaair/demo01/ranger/ack" and sent[0][1]["ranger"] == "ranger1"


def test_ack_wrong_event_conflict(env):
    client, store, sent = env
    set_engine_state(store, evacuating_engine())
    csrf = login(client)
    assert client.post("/api/alerts/other/ack", headers={"X-CSRF-Token": csrf}).status_code == 409
    assert not sent


def test_clear_blocked_until_calm(env):
    client, store, sent = env
    set_engine_state(store, evacuating_engine())   # no level data yet -> not calm
    csrf = login(client)
    r = client.post("/api/alerts/up-x-1/clear", headers={"X-CSRF-Token": csrf})
    assert r.status_code == 409 and "baseline" in r.get_json()["detail"]
    assert not sent


def test_live_and_readings(env):
    client, store, _ = env
    set_engine_state(store, evacuating_engine())
    store.insert_reading("demo01", P.NODE_UP, {"boot_id": "b", "seq": 1, "level_cm": 1.2, "rise_cms": 0.0})
    assert not store.insert_reading("demo01", P.NODE_UP, {"boot_id": "b", "seq": 1, "level_cm": 1.2})  # dedupe
    live = client.get("/api/sites/demo01/live").get_json()
    assert live["alert"]["hazard"] == P.EVACUATE and live["last_up"]["level_cm"] == 1.2
    pts = client.get("/api/sites/demo01/readings?minutes=5").get_json()["points"]
    assert len(pts) == 1


def test_stream_sends_initial_snapshot(env):
    client, store, _ = env
    set_engine_state(store, evacuating_engine())
    r = client.get("/api/stream?max_seconds=0")
    body = b"".join(r.response).decode()
    assert "event: live" in body and "EVACUATE" in body
