from __future__ import annotations

from typing import Any, Dict

from .models import Call, Turn


def call_to_dict(call: Call, labels=()) -> Dict[str, Any]:
    d = {"call_id": call.call_id, "local_hour": call.local_hour, "dnc": call.dnc,
         "turns": [{"idx": t.idx, "speaker": t.speaker, "text": t.text, "ts": t.ts, "event": t.event}
                   for t in call.turns]}
    if labels:
        d["labels"] = [list(x) for x in labels]
    return d


def call_from_dict(d: Any) -> Call:
    """Lenient: field validation is the auditor's job (so bad turns become R00, not crashes)."""
    if not isinstance(d, dict) or not isinstance(d.get("turns"), list):
        raise ValueError("record must be an object with a 'turns' list")
    turns = tuple(Turn(t.get("idx", k), t.get("speaker"), t.get("text"), t.get("ts"), t.get("event"))
                  if isinstance(t, dict) else None for k, t in enumerate(d["turns"]))
    return Call(d.get("call_id"), turns, d.get("local_hour"), d.get("dnc", False))
