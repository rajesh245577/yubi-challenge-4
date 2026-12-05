import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from voiceaudit.models import Call, Turn  # noqa: E402

OPEN = "Hello, this is Maya, an AI voice assistant from Yubi Wealth. This call is recorded. Am I speaking with Rahul?"


def mk(rows, hour=12, dnc=False, cid="T1", opening=True):
    """rows: (speaker, text[, event]); timestamps auto-increase. Prepends a compliant opening."""
    rows = ([("agent", OPEN), ("customer", "Yes.")] if opening else []) + list(rows)
    turns = tuple(Turn(i, r[0], r[1], float(i + 1), r[2] if len(r) > 2 else None) for i, r in enumerate(rows))
    return Call(cid, turns, hour, dnc)


def rules(res):
    return {v.rule_id for v in res.violations}
