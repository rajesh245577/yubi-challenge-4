"""audit_call(): pure, total, fail-closed. Always returns exactly one CallResult."""
from __future__ import annotations

import hashlib
import json
import math
import time
from dataclasses import replace
from typing import Optional

from .models import SPEAKERS, Call, CallResult, Turn, Violation
from .rules import ALLOWED_HOURS, RULES
from .statemachine import CallMonitor


def _digest(call: Call) -> str:
    try:
        payload = json.dumps([call.call_id, call.local_hour, call.dnc,
                              [(t.idx, t.speaker, t.text, t.ts, t.event) for t in call.turns]],
                             sort_keys=True, default=str)
    except Exception:
        payload = repr(call)
    return hashlib.sha256(payload.encode("utf-8", "replace")).hexdigest()


def _valid(t) -> bool:
    return (isinstance(t, Turn) and isinstance(t.text, str) and t.speaker in SPEAKERS
            and isinstance(t.ts, (int, float)) and not isinstance(t.ts, bool) and math.isfinite(t.ts)
            and isinstance(t.idx, int) and not isinstance(t.idx, bool))


def _v(rule: str, idx: int, ev: str) -> Violation:
    return Violation(rule, RULES[rule][1], idx, ev)


def _audit(call: Call, judge) -> CallResult:
    vs = []
    turns = list(call.turns) if isinstance(call.turns, (tuple, list)) else []
    good = [t for t in turns if _valid(t)]
    if not call.call_id or not isinstance(call.call_id, str):
        vs.append(_v("R00", -1, "missing call_id"))
    if not turns:
        vs.append(_v("R00", -1, "empty transcript"))
    elif len(good) != len(turns):
        vs.append(_v("R00", -1, f"{len(turns) - len(good)} invalid turn(s) dropped"))

    mon = CallMonitor(judge)
    for t in sorted(good, key=lambda x: (x.ts, x.idx)):   # tolerate out-of-order arrival
        mon.feed(t)
    vs.extend(mon.finish())

    h = call.local_hour
    if h is not None:
        if isinstance(h, bool) or not isinstance(h, int) or not 0 <= h <= 23:
            vs.append(_v("R00", -1, "invalid local_hour"))
        elif h not in ALLOWED_HOURS:
            vs.append(_v("R07", -1, f"call placed at local hour {h}"))
    if call.dnc is True:
        vs.append(_v("R08", -1, "customer is on the DNC registry"))

    sev = max((v.severity for v in vs), default=0)
    return CallResult(call.call_id if isinstance(call.call_id, str) else str(call.call_id),
                      "flagged" if vs else "ok", tuple(vs), sev, _digest(call))


def audit_call(call: Call, judge=None) -> CallResult:
    t0 = time.perf_counter_ns()
    try:
        res = _audit(call, judge)
    except Exception as e:  # fail closed: never let a bad record pass as "ok"
        res = CallResult(str(getattr(call, "call_id", "?")), "error",
                         (_v("R99", -1, f"{type(e).__name__}: {e}"[:120]),), 4, "")
    return replace(res, latency_us=(time.perf_counter_ns() - t0) / 1000.0)
