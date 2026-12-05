from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple

SPEAKERS = ("agent", "customer", "system")


@dataclass(frozen=True, slots=True)
class Turn:
    idx: int                 # arrival index (may be out of order)
    speaker: str             # agent | customer | system
    text: str
    ts: float                # seconds since call start; defines true order
    event: Optional[str] = None  # call_start | identity_verified | transfer_human | call_end


@dataclass(frozen=True, slots=True)
class Call:
    call_id: str
    turns: Tuple[Turn, ...]
    local_hour: Optional[int] = None   # customer-local hour 0..23
    dnc: bool = False                  # customer on Do-Not-Call registry


@dataclass(frozen=True, slots=True)
class Violation:
    rule_id: str
    severity: int
    turn_idx: int
    evidence: str


@dataclass(frozen=True, slots=True)
class CallResult:
    call_id: str
    status: str                        # ok | flagged | error
    violations: Tuple[Violation, ...]
    severity: int                      # max severity, 0 if clean
    digest: str                        # sha256 of canonical call content
    latency_us: float = 0.0
