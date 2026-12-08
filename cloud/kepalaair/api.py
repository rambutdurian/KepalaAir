"""KepalaAir Flask API + dashboard host.

    gunicorn -k gthread --threads 16 -w 1 -b 127.0.0.1:8000 kepalaair.api:app
    flask --app kepalaair.api run          (development)
    python -m kepalaair.api create-ranger <username>

Live data comes from MongoDB (written by the ingest service). The API never keeps
live state in worker memory. Ranger commands are authenticated HTTP POSTs (session
cookie + CSRF header) that the API forwards to MQTT; the ingest service re-checks
them, because it is the single owner of the alert state.
"""
from __future__ import annotations

import datetime as dt
import functools
import getpass
import json
import os
import secrets
import ssl
import sys
import time

from bson import ObjectId
from flask import Flask, Response, abort, jsonify, request, send_from_directory, session, stream_with_context
from werkzeug.security import check_password_hash, generate_password_hash

from . import protocol as P
from .config import settings
from .store import Store, now_ms

DASHBOARD_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "dashboard"))
UTC = dt.timezone.utc


def _iso(v):
    if isinstance(v, dt.datetime):
        if v.tzinfo is None:
            v = v.replace(tzinfo=UTC)
        return v.isoformat()
    if isinstance(v, ObjectId):
        return str(v)
    return v


def clean(doc):
    """Make a Mongo document JSON-safe."""
    if doc is None:
        return None
    if isinstance(doc, list):
        return [clean(d) for d in doc]
    if isinstance(doc, dict):
        return {k: clean(v) for k, v in doc.items()}
    return _iso(doc)


def default_publish(topic: str, payload: dict) -> None:
    import paho.mqtt.publish as publish
    tls = {"ca_certs": settings.mqtt_tls_ca, "tls_version": ssl.PROTOCOL_TLS_CLIENT} if settings.mqtt_tls_ca else None
    auth = {"username": settings.api_user, "password": settings.api_pass} if settings.api_pass else {"username": settings.api_user}
    publish.single(topic, json.dumps(payload), qos=1, hostname=settings.mqtt_host, port=settings.mqtt_port,
                   auth=auth, tls=tls, client_id=f"ka-api-{secrets.token_hex(3)}")


def create_app(store: Store | None = None, publish=default_publish, site: str = settings.site) -> Flask:
    app = Flask(__name__, static_folder=None)
    app.config.update(SECRET_KEY=settings.secret_key, SESSION_COOKIE_HTTPONLY=True,
                      SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_SECURE=settings.cookie_secure,
                      PERMANENT_SESSION_LIFETIME=dt.timedelta(hours=12))
    st = store or Store(settings.mongo_uri, settings.mongo_db)
    topics = P.Topics(site)
    app.extensions["ka_store"] = st

    # ---------------------------------------------------------------- auth helpers
    def login_required(fn):
        @functools.wraps(fn)
        def wrapper(*a, **kw):
            if not session.get("user"):
                abort(401)
            if request.method == "POST" and request.headers.get("X-CSRF-Token") != session.get("csrf"):
                abort(403)
            return fn(*a, **kw)
        return wrapper

    @app.errorhandler(401)
    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(409)
    def err(e):
        return jsonify(error=e.name, detail=getattr(e, "description", "")), e.code

    @app.post("/api/login")
    def login():
        body = request.get_json(silent=True) or {}
        user = st.rangers.find_one({"username": str(body.get("username", ""))})
        if not user or not check_password_hash(user["password_hash"], str(body.get("password", ""))):
            time.sleep(0.5)  # slow down guessing
            return jsonify(error="invalid username or password"), 401
        session.clear()
        session.permanent = True
        session["user"] = user["username"]
        session["name"] = user.get("name", user["username"])
        session["csrf"] = secrets.token_urlsafe(24)
        st.log_audit(site, "login", ranger=user["username"])
        return jsonify(user=session["user"], name=session["name"], csrf=session["csrf"])

    @app.post("/api/logout")
    def logout():
        session.clear()
        return jsonify(ok=True)

    @app.get("/api/me")
    def me():
        if not session.get("user"):
            return jsonify(user=None)
        return jsonify(user=session["user"], name=session.get("name"), csrf=session.get("csrf"))

    # ---------------------------------------------------------------- read endpoints (public)
    def live_snapshot():
        state = st.load_state(site) or {}
        health = {h["node"]: clean(h) for h in st.node_health.find({"site": site}, {"_id": 0})}
        last_up = st.readings.find_one({"site": site, "node": P.NODE_UP}, sort=[("ts", -1)])
        last_down = st.readings.find_one({"site": site, "node": P.NODE_DOWN}, sort=[("ts", -1)])
        inc = state.get("incident")
        return {
            "site": site,
            "alert": state.get("alert"),
            "clear_blockers": state.get("clear_blockers", []),
            "incident": clean(inc) if inc and not inc.get("resolved") else None,
            "baseline_cm": state.get("baseline_cm"),
            "state_updated_at": _iso(state.get("updated_at")),
            "health": health,
            "last_up": clean(last_up),
            "last_down": clean(last_down),
            "server_time": now_ms(),
        }

    @app.get("/api/health")
    def health():
        try:
            st.client.admin.command("ping")
            db_ok = True
        except Exception:
            db_ok = False
        state = st.load_state(site) or {}
        upd = state.get("updated_at")
        ingest_ok = bool(upd) and (dt.datetime.now(tz=UTC) - (upd if upd.tzinfo else upd.replace(tzinfo=UTC))).total_seconds() < 10
        return jsonify(api=True, db=db_ok, ingest=ingest_ok), 200 if db_ok else 503

    @app.get("/api/sites/<s>/live")
    def live(s):
        if s != site:
            abort(404)
        return jsonify(live_snapshot())

    @app.get("/api/sites/<s>/readings")
    def readings(s):
        if s != site:
            abort(404)
        node = request.args.get("node", P.NODE_UP)
        minutes = min(float(request.args.get("minutes", 5)), 24 * 60)
        since = dt.datetime.now(tz=UTC) - dt.timedelta(minutes=minutes)
        q = {"site": site, "node": node, "ts": {"$gte": since}}
        if "from" in request.args:
            q["ts"] = {"$gte": dt.datetime.fromisoformat(request.args["from"]),
                       "$lte": dt.datetime.fromisoformat(request.args.get("to", dt.datetime.now(tz=UTC).isoformat()))}
        total = st.readings.count_documents(q)
        stride = max(1, total // 1500)  # cap points sent to the browser
        docs = list(st.readings.find(q, {"_id": 0, "site": 0, "received_at": 0}).sort("ts", 1))[::stride]
        return jsonify(node=node, stride=stride, points=clean(docs))

    @app.get("/api/sites/<s>/alerts")
    def alerts(s):
        if s != site:
            abort(404)
        limit = min(int(request.args.get("limit", 20)), 200)
        docs = list(st.alerts.find({"site": site}).sort("t_start", -1).limit(limit))
        return jsonify(incidents=clean(docs))

    @app.get("/api/alerts/<event_id>")
    def alert_detail(event_id):
        inc = st.alerts.find_one({"_id": event_id})
        if not inc:
            abort(404)
        start = inc.get("t_start") or dt.datetime.now(tz=UTC)
        end = inc.get("t_clear") or (start + dt.timedelta(minutes=2))
        rng = {"$gte": start - dt.timedelta(seconds=20), "$lte": min(end, start + dt.timedelta(minutes=5))}
        up = list(st.readings.find({"site": site, "node": P.NODE_UP, "ts": rng}, {"_id": 0}).sort("ts", 1))
        down = list(st.readings.find({"site": site, "node": P.NODE_DOWN, "ts": rng}, {"_id": 0}).sort("ts", 1))
        return jsonify(incident=clean(inc), upstream=clean(up), downstream=clean(down))

    # ---------------------------------------------------------------- ranger commands
    def active_alert():
        return ((st.load_state(site) or {}).get("alert")) or {}

    @app.post("/api/alerts/<event_id>/ack")
    @login_required
    def ack(event_id):
        a = active_alert()
        if a.get("hazard") != P.EVACUATE or a.get("event_id") != event_id:
            abort(409, "this incident is not the active evacuation")
        publish(topics.ranger_ack, {"event_id": event_id, "ranger": session["user"], "ts": now_ms()})
        st.log_audit(site, "ack_request", ranger=session["user"], event_id=event_id)
        return jsonify(sent=True), 202

    @app.post("/api/alerts/<event_id>/clear")
    @login_required
    def clear(event_id):
        state = st.load_state(site) or {}
        a = state.get("alert") or {}
        if a.get("hazard") == P.EVACUATE:
            if a.get("event_id") != event_id:
                abort(409, "this incident is not the active evacuation")
            blockers = state.get("clear_blockers") or []
            if blockers:
                abort(409, "; ".join(blockers))
        elif a.get("hazard") != P.WATCH:
            abort(409, "nothing to clear")
        publish(topics.ranger_clear, {"event_id": event_id, "ranger": session["user"], "ts": now_ms()})
        st.log_audit(site, "clear_request", ranger=session["user"], event_id=event_id)
        return jsonify(sent=True), 202

    @app.post("/api/sites/<s>/test")
    @login_required
    def test_siren(s):
        if s != site:
            abort(404)
        if active_alert().get("hazard") == P.EVACUATE:
            abort(409, "cannot run a self-test during an evacuation")
        publish(topics.cmd_test, {"by": session["user"], "ts": now_ms()})
        st.log_audit(site, "test", ranger=session["user"])
        return jsonify(sent=True), 202

    # ---------------------------------------------------------------- server-sent events
    @app.get("/api/stream")
    def stream():
        max_seconds = float(request.args.get("max_seconds", 600))  # browser reconnects automatically

        @stream_with_context
        def gen():
            yield "retry: 2000\n\n"
            snap = live_snapshot()
            yield f"event: live\ndata: {json.dumps(snap)}\n\n"
            last_id = None
            newest = st.readings.find_one({"site": site}, sort=[("_id", -1)])
            if newest:
                last_id = newest["_id"]
            last_version = (snap.get("alert") or {}).get("version")
            last_state_at = snap.get("state_updated_at")
            started = last_ping = time.time()
            while time.time() - started < max_seconds:
                time.sleep(0.5)
                q = {"site": site} if last_id is None else {"site": site, "_id": {"$gt": last_id}}
                new = list(st.readings.find(q).sort("_id", 1).limit(100))
                if new:
                    last_id = new[-1]["_id"]
                    rows = [{k: v for k, v in d.items() if k not in ("_id", "site", "received_at")} for d in new]
                    yield f"event: readings\ndata: {json.dumps(clean(rows))}\n\n"
                state = st.load_state(site) or {}
                upd = _iso(state.get("updated_at"))
                if upd != last_state_at:
                    last_state_at = upd
                    snap = live_snapshot()
                    if (snap.get("alert") or {}).get("version") != last_version:
                        last_version = (snap.get("alert") or {}).get("version")
                    yield f"event: live\ndata: {json.dumps(snap)}\n\n"
                if time.time() - last_ping >= 15:
                    last_ping = time.time()
                    yield ": keep-alive\n\n"

        return Response(gen(), mimetype="text/event-stream",
                        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    # ---------------------------------------------------------------- dashboard files (dev only; nginx serves them in production)
    @app.get("/")
    def index():
        return send_from_directory(DASHBOARD_DIR, "index.html")

    @app.get("/<path:name>")
    def static_files(name):
        if name.startswith("api/"):
            abort(404)
        return send_from_directory(DASHBOARD_DIR, name)

    return app


def _create_ranger_cli(argv: list[str]) -> None:
    if len(argv) < 2:
        print("usage: python -m kepalaair.api create-ranger <username> [display name]")
        sys.exit(2)
    username = argv[1]
    name = " ".join(argv[2:]) or username
    pw = getpass.getpass(f"password for {username}: ")
    if len(pw) < 8:
        print("password must be at least 8 characters")
        sys.exit(1)
    st = Store(settings.mongo_uri, settings.mongo_db)
    st.ensure_indexes()
    st.rangers.update_one({"username": username},
                          {"$set": {"username": username, "name": name, "password_hash": generate_password_hash(pw)}},
                          upsert=True)
    print(f"ranger '{username}' saved")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "create-ranger":
        _create_ranger_cli(sys.argv[1:])
    else:
        print("run with gunicorn (see module docstring) or: python -m kepalaair.api create-ranger <username>")
else:
    # gunicorn entry point: `kepalaair.api:app`. Created lazily so importing for tests does not need MongoDB.
    def __getattr__(name):
        if name == "app":
            globals()["app"] = create_app()
            return globals()["app"]
        raise AttributeError(name)
