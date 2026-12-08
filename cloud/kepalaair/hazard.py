"""Cloud incident engine: the authoritative hazard / connectivity / acknowledgement state.

Pure logic, no I/O: every method takes `now_ms` and returns whether the public
alert changed. ingest.py does the MQTT and MongoDB work around it, which keeps
this file fully unit-testable (tests/test_hazard.py).

Ownership (agreed in the design review):
  * upstream firmware  -> sensor filtering and surge detection (authoritative)
  * downstream firmware-> warning outputs, NVS latch, WL3 local trigger
  * this engine        -> incident lifecycle, connectivity watchdog,
                          acknowledgement and ALL-CLEAR validation
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Optional

from . import protocol as P

STALE_SURGE_MS = 30_000


@dataclass
class Incident:
    event_id: str
    reason: str
    t_start_ms: int
    t_detect_ms: Optional[int] = None      # upstream detection (UTC ms, from up/surge)
    t_issued_ms: Optional[int] = None      # when this engine raised EVACUATE
    t_warning_ms: Optional[int] = None     # downstream siren commanded on (UTC ms)
    t_arrival_ms: Optional[int] = None     # downstream WL3 wet (UTC ms)
    lead_time_ms: Optional[int] = None     # measured on downstream monotonic clock
    latency_ms: Optional[int] = None       # t_warning - t_detect (needs NTP on both)
    ts_synced: bool = True
    peak_level_cm: float = 0.0
    ack: str = P.ACK_PENDING
    acked_by: Optional[str] = None
    t_ack_ms: Optional[int] = None
    cleared_by: Optional[str] = None
    t_clear_ms: Optional[int] = None
    resolved: bool = False


@dataclass
class EngineState:
    hazard: str = P.NORMAL
    version: int = 0
    incident: Optional[Incident] = None
    cleared_event_id: Optional[str] = None
    last_seen_ms: dict = field(default_factory=lambda: {P.NODE_UP: 0, P.NODE_DOWN: 0})
    online: dict = field(default_factory=lambda: {P.NODE_UP: False, P.NODE_DOWN: False})
    level_cm: Optional[float] = None
    baseline_cm: Optional[float] = None
    calm_since_ms: Optional[int] = None
    watch_quiet_since_ms: Optional[int] = None
    reason: str = "startup"
    ts_issued_ms: int = 0


class Engine:
    def __init__(self, *, heartbeat_timeout_ms=6000, watch_quiet_ms=300_000,
                 clear_calm_ms=60_000, clear_tolerance_cm=0.5, baseline_alpha=0.02):
        self.s = EngineState()
        self.heartbeat_timeout_ms = heartbeat_timeout_ms
        self.watch_quiet_ms = watch_quiet_ms
        self.clear_calm_ms = clear_calm_ms
        self.clear_tolerance_cm = clear_tolerance_cm
        self.baseline_alpha = baseline_alpha
        self.finished: list[Incident] = []   # incidents resolved since last drain

    # ------------------------------------------------------------------ helpers
    def _bump(self, now_ms: int, reason: str) -> bool:
        self.s.version += 1
        self.s.reason = reason
        self.s.ts_issued_ms = now_ms
        return True

    def _start_incident(self, event_id: str, reason: str, now_ms: int) -> bool:
        inc = Incident(event_id=event_id, reason=reason, t_start_ms=now_ms, t_issued_ms=now_ms,
                       peak_level_cm=self.s.level_cm or 0.0)
        self.s.incident = inc
        self.s.hazard = P.EVACUATE
        self.s.cleared_event_id = None
        self.s.calm_since_ms = None
        return self._bump(now_ms, reason)

    def _seen(self, node: str, now_ms: int) -> bool:
        self.s.last_seen_ms[node] = now_ms
        if not self.s.online[node]:
            self.s.online[node] = True
            return self._bump(now_ms, f"{node} online")
        return False

    # ------------------------------------------------------------------ inputs
    def on_heartbeat(self, node: str, now_ms: int) -> bool:
        return self._seen(node, now_ms)

    def on_status(self, node: str, online: bool, now_ms: int) -> bool:
        """Retained status / Last-Will message."""
        if online:
            return self._seen(node, now_ms)
        if self.s.online[node]:
            self.s.online[node] = False
            return self._bump(now_ms, f"{node} offline (last will)")
        return False

    def on_up_telemetry(self, msg: dict, now_ms: int) -> bool:
        changed = self._seen(P.NODE_UP, now_ms)
        if msg.get("replay"):
            return changed  # buffered history: store it, never act on it
        level = float(msg.get("level_cm", 0.0))
        self.s.level_cm = level
        s = self.s

        # baseline follows the water slowly while things are calm
        if s.hazard == P.NORMAL:
            s.baseline_cm = level if s.baseline_cm is None else (
                (1 - self.baseline_alpha) * s.baseline_cm + self.baseline_alpha * level)
        # "calm" = back near baseline, used to validate ALL-CLEAR
        if s.baseline_cm is not None and level <= s.baseline_cm + self.clear_tolerance_cm:
            if s.calm_since_ms is None:
                s.calm_since_ms = now_ms
        else:
            s.calm_since_ms = None
        if s.incident and not s.incident.resolved:
            s.incident.peak_level_cm = max(s.incident.peak_level_cm, level)

        local = msg.get("local_state", P.NORMAL)
        if s.hazard == P.NORMAL and local == P.WATCH:
            s.hazard = P.WATCH
            s.watch_quiet_since_ms = None
            return self._bump(now_ms, msg.get("watch_reason", "upstream WATCH"))
        if s.hazard == P.WATCH:
            if local == P.WATCH:
                s.watch_quiet_since_ms = None
            else:
                if s.watch_quiet_since_ms is None:
                    s.watch_quiet_since_ms = now_ms
                elif now_ms - s.watch_quiet_since_ms >= self.watch_quiet_ms:
                    s.hazard = P.NORMAL
                    s.watch_quiet_since_ms = None
                    return self._bump(now_ms, "WATCH expired (quiet)")
        return changed

    def on_surge(self, msg: dict, now_ms: int) -> bool:
        self._seen(P.NODE_UP, now_ms)
        event_id = str(msg.get("event_id", f"up-{now_ms}"))
        s = self.s
        if s.hazard == P.EVACUATE and s.incident and not s.incident.resolved:
            if s.incident.t_detect_ms is None:
                s.incident.t_detect_ms = msg.get("ts_detect")
                self._update_latency()
            return False  # same incident: duplicate / follow-up surge
        if s.cleared_event_id == event_id:
            return False  # QoS1 redelivery of an already-cleared surge
        ts = msg.get("ts_detect")
        if msg.get("ts_synced", True) and isinstance(ts, (int, float)) and now_ms - ts > STALE_SURGE_MS:
            return False  # stale (e.g. delivered late after a reconnect): never start an alarm from old data
        changed = self._start_incident(event_id, f"fast rise {msg.get('rise_cms', '?')} cm/s "
                                                 f"(confirm {msg.get('confirm', '?')})", now_ms)
        s.incident.t_detect_ms = msg.get("ts_detect")
        return changed

    def on_down_event(self, msg: dict, now_ms: int) -> bool:
        changed = self._seen(P.NODE_DOWN, now_ms)
        etype = msg.get("type")
        event_id = msg.get("event_id")
        s = self.s
        if etype in (P.DOWN_LOCAL_TRIGGER, P.DOWN_MANUAL_ALARM):
            if not (s.hazard == P.EVACUATE and s.incident and not s.incident.resolved):
                why = "WL3 local high water" if etype == P.DOWN_LOCAL_TRIGGER else "manual alarm at picnic area"
                changed = self._start_incident(event_id or f"dn-{now_ms}", why, now_ms)
            inc = s.incident
            if etype == P.DOWN_LOCAL_TRIGGER and inc.t_arrival_ms is None:
                inc.t_arrival_ms = msg.get("ts")
                inc.lead_time_ms = msg.get("lead_time_ms", 0)
            return changed
        inc = s.incident
        if inc is None or inc.resolved:
            return changed
        if etype == P.DOWN_WARNING_ACTIVE and inc.t_warning_ms is None:
            inc.t_warning_ms = msg.get("ts")
            inc.ts_synced = inc.ts_synced and bool(msg.get("ts_synced", True))
            self._update_latency()
        elif etype == P.DOWN_ARRIVAL and inc.t_arrival_ms is None:
            inc.t_arrival_ms = msg.get("ts")
            inc.lead_time_ms = msg.get("lead_time_ms")
        return changed

    def _update_latency(self) -> None:
        inc = self.s.incident
        if inc and inc.t_detect_ms and inc.t_warning_ms and inc.ts_synced:
            inc.latency_ms = int(inc.t_warning_ms) - int(inc.t_detect_ms)

    # ------------------------------------------------------------------ ranger commands
    def request_ack(self, event_id: str, ranger: str, now_ms: int) -> tuple[bool, str]:
        inc = self.s.incident
        if inc is None or inc.resolved or self.s.hazard != P.EVACUATE:
            return False, "no active evacuation"
        if inc.event_id != event_id:
            return False, "event_id does not match the active incident"
        if inc.ack == P.ACK_DONE:
            return False, "already acknowledged"
        inc.ack, inc.acked_by, inc.t_ack_ms = P.ACK_DONE, ranger, now_ms
        self._bump(now_ms, f"acknowledged by {ranger}")
        return True, "acknowledged"

    def clear_blockers(self, now_ms: int) -> list[str]:
        s = self.s
        problems = []
        if not s.online[P.NODE_UP]:
            problems.append("upstream node offline")
        if not s.online[P.NODE_DOWN]:
            problems.append("downstream node offline")
        if s.calm_since_ms is None:
            problems.append("upstream level not back near baseline")
        elif now_ms - s.calm_since_ms < self.clear_calm_ms:
            left = (self.clear_calm_ms - (now_ms - s.calm_since_ms)) // 1000
            problems.append(f"level must stay calm {left} s longer")
        return problems

    def request_clear(self, event_id: str, ranger: str, now_ms: int) -> tuple[bool, str]:
        s = self.s
        inc = s.incident
        if s.hazard == P.WATCH and (inc is None or inc.resolved):
            s.hazard = P.NORMAL
            self._bump(now_ms, f"WATCH cleared by {ranger}")
            return True, "watch cleared"
        if inc is None or inc.resolved or s.hazard != P.EVACUATE:
            return False, "nothing to clear"
        if inc.event_id != event_id:
            return False, "event_id does not match the active incident"
        problems = self.clear_blockers(now_ms)
        if problems:
            return False, "; ".join(problems)
        inc.cleared_by, inc.t_clear_ms, inc.resolved = ranger, now_ms, True
        self.finished.append(inc)
        s.cleared_event_id = inc.event_id
        s.hazard = P.NORMAL
        self._bump(now_ms, f"ALL-CLEAR by {ranger}")
        return True, "cleared"

    # ------------------------------------------------------------------ time
    def tick(self, now_ms: int) -> bool:
        changed = False
        for node, seen in self.s.last_seen_ms.items():
            if self.s.online[node] and now_ms - seen > self.heartbeat_timeout_ms:
                self.s.online[node] = False
                changed = self._bump(now_ms, f"{node} offline (no heartbeat)")
        return changed

    # ------------------------------------------------------------------ outputs
    def alert_payload(self) -> dict:
        s = self.s
        inc = s.incident if s.incident and not s.incident.resolved else None
        return {
            "version": s.version,
            "hazard": s.hazard,
            "event_id": inc.event_id if inc else None,
            "reason": s.reason,
            "ts_issued": s.ts_issued_ms,
            "ack": inc.ack if inc else P.ACK_NONE,
            "acked_by": inc.acked_by if inc else None,
            "cleared_event_id": s.cleared_event_id,
            "up_online": s.online[P.NODE_UP],
            "down_online": s.online[P.NODE_DOWN],
        }

    def snapshot(self) -> dict:
        return asdict(self.s)

    @classmethod
    def restore(cls, snap: dict, **kwargs) -> "Engine":
        e = cls(**kwargs)
        snap = dict(snap)
        snap.pop("_id", None)
        snap.pop("updated_at", None)
        inc = snap.pop("incident", None)
        e.s = EngineState(**{k: v for k, v in snap.items() if k in EngineState.__dataclass_fields__})
        e.s.incident = Incident(**inc) if inc else None
        # after a restart we cannot know who is online until they speak again
        e.s.online = {P.NODE_UP: False, P.NODE_DOWN: False}
        return e
