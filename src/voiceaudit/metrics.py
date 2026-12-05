from __future__ import annotations

import math
import platform
import sys
from collections import Counter, defaultdict
from typing import Dict, List

from .rules import EVALUATED, RULES


def _pct(sorted_vals: List[float], p: float) -> float:
    if not sorted_vals:
        return 0.0
    k = max(0, min(len(sorted_vals) - 1, math.ceil(p / 100 * len(sorted_vals)) - 1))
    return sorted_vals[k]


def summarize(pairs, ledger, wall_s: float, workers: int, judge: str) -> Dict:
    tp, fp, fn = Counter(), Counter(), Counter()
    tier_hit, tier_tot = Counter(), Counter()
    by_rule, sev_hist, lats = Counter(), Counter(), []
    flagged = 0
    labelled = any(lab for _, lab in pairs)
    for res, lab in pairs:
        pred = {v.rule_id for v in res.violations}
        truth = {r for r, _ in lab}
        by_rule.update(pred)
        sev_hist[res.severity] += 1
        flagged += res.status != "ok"
        lats.append(res.latency_us)
        for r in EVALUATED:
            tp[r] += r in pred and r in truth
            fp[r] += r in pred and r not in truth
            fn[r] += r not in pred and r in truth
        for r, tier in lab:
            tier_tot[tier] += 1
            tier_hit[tier] += r in pred
    lats.sort()
    rules = {}
    for r in EVALUATED:
        p = tp[r] / (tp[r] + fp[r]) if tp[r] + fp[r] else None
        rc = tp[r] / (tp[r] + fn[r]) if tp[r] + fn[r] else None
        f1 = 2 * p * rc / (p + rc) if p and rc else (0.0 if p is not None and rc is not None else None)
        rules[r] = {"name": RULES[r][0], "flagged_calls": by_rule[r], "tp": tp[r], "fp": fp[r], "fn": fn[r],
                    "precision": p, "recall": rc, "f1": f1}
    n = len(pairs)
    return {
        "calls_received": ledger.received, "calls_audited": ledger.audited,
        "duplicates_skipped": ledger.duplicates_skipped, "id_conflicts": ledger.id_conflicts,
        "flagged_calls": flagged, "has_ground_truth": labelled, "judge": judge,
        "by_rule": rules if labelled else {r: {"name": RULES[r][0], "flagged_calls": by_rule[r]} for r in EVALUATED},
        "recall_by_tier": {t: {"detected": tier_hit[t], "total": tier_tot[t],
                               "recall": tier_hit[t] / tier_tot[t]} for t in sorted(tier_tot)},
        "severity_histogram": {str(k): v for k, v in sorted(sev_hist.items())},
        "audit_latency_us": {"p50": _pct(lats, 50), "p90": _pct(lats, 90), "p99": _pct(lats, 99),
                             "max": lats[-1] if lats else 0.0, "mean": sum(lats) / n if n else 0.0},
        "wall_seconds": wall_s, "workers": workers,
        "throughput_calls_per_s": n / wall_s if wall_s else 0.0,
        "projected_seconds_for_100k": 100_000 * wall_s / n if n else 0.0,
        "env": {"python": sys.version.split()[0], "platform": platform.platform(), "cpus": workers},
    }
