"""Parallel, ordered, exactly-once audit pipeline."""
from __future__ import annotations

import hashlib
import json
import multiprocessing as mp
import os
import time
from typing import Iterator, List, Sequence, Tuple

from .auditor import audit_call
from .generator import generate_call
from .io import call_from_dict
from .judge import make_judge
from .models import CallResult, Violation

Pair = Tuple[CallResult, Tuple[Tuple[str, str], ...]]


def default_workers() -> int:
    try:
        return max(1, len(os.sched_getaffinity(0)))
    except AttributeError:
        return max(1, os.cpu_count() or 1)


class Ledger:
    """Exactly-once accounting: received == audited + duplicates_skipped, always."""

    def __init__(self) -> None:
        self.received = self.audited = self.duplicates_skipped = self.id_conflicts = 0
        self._seen = set()
        self._ids = {}

    def admit(self, res: CallResult) -> bool:
        self.received += 1
        key = (res.call_id, res.digest)
        if key in self._seen:
            self.duplicates_skipped += 1
            return False
        if res.call_id in self._ids:
            self.id_conflicts += 1          # same id, different content: audit both, surface it
        self._seen.add(key)
        self._ids[res.call_id] = res.digest
        self.audited += 1
        return True


def _work_synth(args) -> List[Pair]:
    seed, start, end, judge_name = args
    judge = make_judge(judge_name)
    out = []
    for i in range(start, end):
        call, labels = generate_call(seed, i)
        out.append((audit_call(call, judge), labels))
    return out


def _work_lines(args) -> List[Pair]:
    first_line, lines, judge_name = args
    judge = make_judge(judge_name)
    out = []
    for off, line in enumerate(lines):
        try:
            d = json.loads(line)
            call = call_from_dict(d)
            labels = tuple(tuple(x) for x in d.get("labels", ())) if isinstance(d, dict) else ()
            out.append((audit_call(call, judge), labels))
        except Exception as e:
            h = hashlib.sha256(line.encode("utf-8", "replace")).hexdigest()
            v = Violation("R00", 3, -1, f"unparseable record: {type(e).__name__}")
            out.append((CallResult(f"line-{first_line + off}", "flagged", (v,), 3, h), ()))
    return out


def _map(fn, tasks: Sequence, workers: int) -> Iterator[List[Pair]]:
    if workers <= 1 or len(tasks) <= 1:
        for t in tasks:
            yield fn(t)
        return
    with mp.Pool(workers) as pool:
        yield from pool.imap(fn, tasks)       # ordered => deterministic output order


def run_synthetic(n: int, seed: int, workers: int, judge_name: str = "off", chunk: int = 1000):
    tasks = [(seed, s, min(s + chunk, n), judge_name) for s in range(0, n, chunk)]
    ledger, pairs = Ledger(), []
    t0 = time.perf_counter()
    for part in _map(_work_synth, tasks, workers):
        for res, lab in part:
            ledger.admit(res)
            pairs.append((res, lab))
    return pairs, ledger, time.perf_counter() - t0


def run_jsonl(path: str, workers: int, judge_name: str = "off", chunk: int = 500):
    tasks, buf, start = [], [], 1
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for n, line in enumerate(f, 1):
            if not line.strip():
                continue
            if not buf:
                start = n
            buf.append(line)
            if len(buf) >= chunk:
                tasks.append((start, buf, judge_name))
                buf = []
    if buf:
        tasks.append((start, buf, judge_name))
    ledger, pairs = Ledger(), []
    t0 = time.perf_counter()
    for part in _map(_work_lines, tasks, workers):
        for res, lab in part:
            ledger.admit(res)
            pairs.append((res, lab))
    return pairs, ledger, time.perf_counter() - t0
