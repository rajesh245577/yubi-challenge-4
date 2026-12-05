from __future__ import annotations

import argparse
import json
import os
import sys

from .generator import generate_call
from .io import call_to_dict
from .metrics import summarize
from .runner import default_workers, run_jsonl, run_synthetic


def _fmt(x):
    return "  n/a" if x is None else f"{x:5.3f}"


def print_report(rep, title):
    print(f"\n=== {title} ===")
    print(f"calls received={rep['calls_received']}  audited={rep['calls_audited']}  "
          f"duplicates_skipped={rep['duplicates_skipped']}  flagged={rep['flagged_calls']}")
    L = rep["audit_latency_us"]
    print(f"workers={rep['workers']}  wall={rep['wall_seconds']:.2f}s  "
          f"throughput={rep['throughput_calls_per_s']:,.0f} calls/s  "
          f"(100k calls ~ {rep['projected_seconds_for_100k']:.1f}s)")
    print(f"per-call audit latency us: p50={L['p50']:.0f} p90={L['p90']:.0f} p99={L['p99']:.0f} max={L['max']:.0f}")
    if rep["has_ground_truth"]:
        print(f"\n{'rule':<5}{'name':<36}{'prec':>6}{'recall':>8}{'f1':>7}{'tp':>7}{'fp':>5}{'fn':>5}")
        for r, m in rep["by_rule"].items():
            print(f"{r:<5}{m['name']:<36}{_fmt(m['precision']):>6}{_fmt(m['recall']):>8}{_fmt(m['f1']):>7}"
                  f"{m['tp']:>7}{m['fp']:>5}{m['fn']:>5}")
        print("\nrecall by evasion tier (per injected violation):")
        for t, m in rep["recall_by_tier"].items():
            print(f"  {t:<12} {m['detected']:>6}/{m['total']:<6} = {m['recall']:.3f}")
    else:
        for r, m in rep["by_rule"].items():
            print(f"{r:<5}{m['name']:<36}{m['flagged_calls']:>7}")


def _common(p):
    p.add_argument("--workers", type=int, default=default_workers())
    p.add_argument("--judge", choices=["off", "mock"], default="off")
    p.add_argument("--out", default="out")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="voiceaudit")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="generate synthetic calls, audit, evaluate vs ground truth")
    r.add_argument("--calls", type=int, default=100_000)
    r.add_argument("--seed", type=int, default=7)
    r.add_argument("--judge-compare", type=int, default=20_000,
                   help="also run N calls with the mock semantic judge (0 disables)")
    _common(r)
    a = sub.add_parser("audit", help="audit a JSONL file of calls")
    a.add_argument("--input", required=True)
    _common(a)
    g = sub.add_parser("gen", help="write synthetic calls (with labels) to JSONL")
    g.add_argument("--n", type=int, default=300)
    g.add_argument("--seed", type=int, default=11)
    g.add_argument("--out", required=True)
    args = ap.parse_args(argv)

    if args.cmd == "gen":
        os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            for i in range(args.n):
                c, lab = generate_call(args.seed, i)
                f.write(json.dumps(call_to_dict(c, lab), ensure_ascii=False) + "\n")
        print(f"wrote {args.n} calls to {args.out}")
        return 0

    os.makedirs(args.out, exist_ok=True)
    if args.cmd == "run":
        pairs, led, wall = run_synthetic(args.calls, args.seed, args.workers, args.judge)
        rep = summarize(pairs, led, wall, args.workers, args.judge)
        print_report(rep, f"deterministic audit, {args.calls:,} synthetic calls (seed {args.seed})")
        out = {"main": rep}
        n2 = min(args.judge_compare, args.calls)
        if n2 > 0 and args.judge == "off":
            p2, l2, w2 = run_synthetic(n2, args.seed, args.workers, "mock")
            rep2 = summarize(p2, l2, w2, args.workers, "mock")
            p1, l1, w1 = run_synthetic(n2, args.seed, args.workers, "off")
            out["judge_comparison"] = {"n": n2, "off": summarize(p1, l1, w1, args.workers, "off"), "mock": rep2}
            print("\n--- evasion-tier recall on first %d calls: rules-only vs rules+mock-judge ---" % n2)
            for t in out["judge_comparison"]["off"]["recall_by_tier"]:
                a1 = out["judge_comparison"]["off"]["recall_by_tier"][t]["recall"]
                a2 = rep2["recall_by_tier"][t]["recall"]
                print(f"  {t:<12} rules-only={a1:.3f}   +judge={a2:.3f}")
    else:
        pairs, led, wall = run_jsonl(args.input, args.workers, args.judge)
        rep = summarize(pairs, led, wall, args.workers, args.judge)
        print_report(rep, f"audit of {args.input}")
        out = {"main": rep}
        with open(os.path.join(args.out, "flagged_calls.jsonl"), "w", encoding="utf-8") as f:
            for res, _ in pairs:
                if res.status != "ok":
                    f.write(json.dumps({"call_id": res.call_id, "severity": res.severity, "violations": [
                        {"rule": v.rule_id, "turn": v.turn_idx, "evidence": v.evidence}
                        for v in res.violations]}) + "\n")
    with open(os.path.join(args.out, "report.json"), "w") as f:
        json.dump(out, f, indent=2)
    print(f"\nreport written to {os.path.join(args.out, 'report.json')}")
    return 0
