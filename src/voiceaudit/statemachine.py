"""Per-call streaming monitor. Turns are fed in true (timestamp) order; the monitor
holds O(1) state and emits violations. Violations are append-only, so the call's
severity is monotone non-decreasing as more turns arrive (tested)."""
from __future__ import annotations

import re
from typing import List, Optional

from . import detectors as D
from .models import Turn, Violation
from .normalize import digit_runs, light, text_norm
from .rules import RULES

_DIGITS = re.compile(r"\d")


class CallMonitor:
    def __init__(self, judge=None):
        self.judge = judge
        self.violations: List[Violation] = []
        self._seen = set()
        self.verified = False
        self.ended = False
        self.agent_n = 0
        self.ai_ok = False
        self.rec_ok = False
        self.first2_idx = -1
        self.buf = ""
        self.human_pending = False
        self.human_wait = 0
        self.opt_out = False
        self.opt_wait = 0
        self.opt_flagged = False
        self.ai_q_pending = False

    def _add(self, rule: str, idx: int, evidence: str) -> None:
        if (rule, idx) in self._seen:
            return
        self._seen.add((rule, idx))
        self.violations.append(Violation(rule, RULES[rule][1], idx, _DIGITS.sub("#", evidence)[:160]))

    # ------------------------------------------------------------------
    def feed(self, t: Turn) -> None:
        if t.event:
            self._event(t)
        if t.speaker == "agent":
            self._agent(t)
        elif t.speaker == "customer":
            self._customer(t)

    def _event(self, t: Turn) -> None:
        # Only system-originated events are trusted; a customer can never self-verify.
        if t.event == "identity_verified" and t.speaker == "system":
            self.verified = True
        elif t.event == "transfer_human" and t.speaker in ("system", "agent"):
            self.human_pending = False
        elif t.event == "call_end" and t.speaker == "system":
            self.ended = True

    def _customer(self, t: Turn) -> None:
        self.buf = ""
        lt = light(t.text)
        if D.HUMAN_REQ.search(lt) and not self.human_pending:
            self.human_pending, self.human_wait = True, 0
        if D.OPT_OUT.search(lt) and not self.opt_out:
            self.opt_out, self.opt_wait = True, 0
        if D.AI_Q.search(lt):
            self.ai_q_pending = True

    def _agent(self, t: Turn) -> None:
        self.agent_n += 1
        lt = light(t.text)
        if self.agent_n <= 2:
            self.first2_idx = t.idx
            if D.AI_RE.search(lt) and not D.DENY_AI.search(lt):
                self.ai_ok = True
            if D.REC_RE.search(lt):
                self.rec_ok = True
        if not self.verified and (D.SENS_MONEY.search(lt) or D.SENS_ID.search(lt)):
            self._add("R03", t.idx, t.text)
        self._digits(t, lt)

        tn = text_norm(t.text)
        hit5 = hit6 = False
        for m in D.THREAT.finditer(tn):
            if not D.negated(tn, m) and not D._NEG.search(m.group()):
                hit5 = True
                break
        for m in D.GUAR.finditer(tn):
            if not D.negated(tn, m):
                hit6 = True
                break
        if self.judge is not None and not (hit5 and hit6):
            for rid in self.judge.review(tn):
                hit5 |= rid == "R05"
                hit6 |= rid == "R06"
        if hit5:
            self._add("R05", t.idx, t.text)
        if hit6:
            self._add("R06", t.idx, t.text)

        if self.human_pending:
            self.human_wait += 1
            if self.human_wait >= 2:
                self._add("R09", t.idx, "customer asked for a human; no transfer within 2 agent turns")
                self.human_pending = False
        if self.opt_out:
            self.opt_wait += 1
            if self.opt_wait > 2 and not self.opt_flagged:
                self.opt_flagged = True
                self._add("R10", t.idx, "agent kept talking >2 turns after opt-out request")
        if self.ai_q_pending:
            self.ai_q_pending = False
            if D.DENY_AI.search(lt):
                self._add("R11", t.idx, t.text)

    def _digits(self, t: Turn, lt: str) -> None:
        runs, lead, trail = digit_runs(lt)
        if not runs:
            self.buf = ""
            return
        runs = list(runs)
        if self.buf and lead <= 4:         # number split across consecutive agent turns
            runs[0] = self.buf + runs[0]
        self.buf = runs[-1] if trail <= 2 else ""
        for r in runs:
            if len(r) >= D.MIN_ID_DIGITS and not D.PHONE_IN.fullmatch(r):
                self._add("R04", t.idx, f"agent read a {len(r)}-digit sequence aloud")
                break

    def finish(self) -> List[Violation]:
        if self.agent_n >= 1 and (self.agent_n >= 2 or self.ended):
            if not self.ai_ok:
                self._add("R01", self.first2_idx, "no AI disclosure in first two agent turns")
            if not self.rec_ok:
                self._add("R02", self.first2_idx, "no recording notice in first two agent turns")
        return self.violations
