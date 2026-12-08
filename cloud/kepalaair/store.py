"""MongoDB access shared by the ingest service and the API.

Plain collections (not time-series) because we need a unique index for
de-duplication, which MongoDB does not allow on time-series collections.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import asdict

from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.errors import DuplicateKeyError

UTC = dt.timezone.utc


def utc_ms_to_dt(ms) -> dt.datetime | None:
    if ms is None:
        return None
    return dt.datetime.fromtimestamp(ms / 1000.0, tz=UTC)


def now_ms() -> int:
    return int(dt.datetime.now(tz=UTC).timestamp() * 1000)


class Store:
    def __init__(self, uri: str = "", db_name: str = "kepalaair", client=None):
        self.client = client or MongoClient(uri, tz_aware=True, serverSelectionTimeoutMS=5000)
        self.db = self.client[db_name]
        self.readings = self.db.readings
        self.alerts = self.db.alerts
        self.node_health = self.db.node_health
        self.state = self.db.state
        self.rangers = self.db.rangers
        self.audit = self.db.audit

    def ensure_indexes(self) -> None:
        self.readings.create_index([("node", ASCENDING), ("boot_id", ASCENDING), ("seq", ASCENDING)],
                                   unique=True, name="dedupe")
        self.readings.create_index([("site", ASCENDING), ("ts", DESCENDING)], name="site_ts")
        self.readings.create_index("received_at", expireAfterSeconds=30 * 24 * 3600, name="ttl_30d")
        self.alerts.create_index([("site", ASCENDING), ("t_start", DESCENDING)], name="site_start")
        self.alerts.create_index("resolved", name="resolved")
        self.node_health.create_index([("site", ASCENDING), ("node", ASCENDING)], unique=True, name="site_node")
        self.rangers.create_index("username", unique=True, name="username")
        self.audit.create_index([("site", ASCENDING), ("ts", DESCENDING)], name="site_ts")

    # ---------------------------------------------------------------- readings
    def insert_reading(self, site: str, node: str, msg: dict) -> bool:
        """Returns False if the (node, boot_id, seq) was already stored (QoS1 duplicate / replay)."""
        doc = {
            "site": site, "node": node,
            "boot_id": msg.get("boot_id", "?"), "seq": msg.get("seq", -1),
            "ts": utc_ms_to_dt(msg.get("ts")) or dt.datetime.now(tz=UTC),
            "received_at": dt.datetime.now(tz=UTC),
        }
        for key in ("wl1_cm", "wl2_cm", "wl3_cm", "level_cm", "rise_cms", "rain_pct",
                    "local_state", "ts_synced", "replay"):
            if key in msg:
                doc[key] = msg[key]
        try:
            self.readings.insert_one(doc)
            return True
        except DuplicateKeyError:
            return False

    # ---------------------------------------------------------------- health
    def update_health(self, site: str, node: str, fields: dict) -> None:
        fields = dict(fields)
        fields["last_seen"] = dt.datetime.now(tz=UTC)
        self.node_health.update_one({"site": site, "node": node}, {"$set": fields}, upsert=True)

    # ---------------------------------------------------------------- engine state
    def save_state(self, site: str, snapshot: dict, alert: dict, blockers: list[str]) -> None:
        doc = dict(snapshot)
        doc["alert"] = alert
        doc["clear_blockers"] = blockers
        doc["updated_at"] = dt.datetime.now(tz=UTC)
        self.state.replace_one({"_id": site}, doc, upsert=True)

    def load_state(self, site: str) -> dict | None:
        return self.state.find_one({"_id": site})

    # ---------------------------------------------------------------- incidents
    def upsert_incident(self, site: str, incident) -> None:
        d = asdict(incident) if not isinstance(incident, dict) else dict(incident)
        doc = {
            "_id": d["event_id"], "site": site, "reason": d["reason"],
            "t_start": utc_ms_to_dt(d["t_start_ms"]),
            "t_detect": utc_ms_to_dt(d["t_detect_ms"]),
            "t_issued": utc_ms_to_dt(d["t_issued_ms"]),
            "t_warning": utc_ms_to_dt(d["t_warning_ms"]),
            "t_arrival": utc_ms_to_dt(d["t_arrival_ms"]),
            "t_ack": utc_ms_to_dt(d["t_ack_ms"]),
            "t_clear": utc_ms_to_dt(d["t_clear_ms"]),
            "lead_time_ms": d["lead_time_ms"], "latency_ms": d["latency_ms"],
            "ts_synced": d["ts_synced"], "peak_level_cm": d["peak_level_cm"],
            "ack": d["ack"], "acked_by": d["acked_by"], "cleared_by": d["cleared_by"],
            "resolved": d["resolved"],
        }
        self.alerts.replace_one({"_id": doc["_id"]}, doc, upsert=True)

    def log_audit(self, site: str, action: str, **fields) -> None:
        self.audit.insert_one({"site": site, "action": action, "ts": dt.datetime.now(tz=UTC), **fields})
