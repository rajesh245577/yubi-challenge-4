import json
import random

from conftest import mk, rules
from voiceaudit.auditor import audit_call
from voiceaudit.generator import generate_call
from voiceaudit.io import call_to_dict
from voiceaudit.judge import MockJudge
from voiceaudit.models import Call, Turn
from voiceaudit.runner import Ledger, run_jsonl, run_synthetic

SEED = 123


def _strip(res):  # latency is the only non-deterministic field
    return (res.call_id, res.status, res.violations, res.severity, res.digest)


def test_determinism_same_input_same_output():
    for i in range(300):
        c, _ = generate_call(SEED, i)
        assert _strip(audit_call(c)) == _strip(audit_call(c))


def test_generator_is_pure_function_of_seed_and_index():
    assert generate_call(5, 42) == generate_call(5, 42)
    assert generate_call(5, 42) != generate_call(5, 43)


def test_parallel_equals_serial_and_order_preserved():
    p1, _, _ = run_synthetic(1500, SEED, workers=1, chunk=200)
    p2, _, _ = run_synthetic(1500, SEED, workers=3, chunk=200)
    assert [_strip(r) for r, _ in p1] == [_strip(r) for r, _ in p2]
    assert [r.call_id for r, _ in p1] == [f"C{SEED}-{i:07d}" for i in range(1500)]


def test_out_of_order_arrival_gives_identical_verdict():
    for i in range(300):
        c, _ = generate_call(SEED, i)
        ts_order = sorted(c.turns, key=lambda t: t.ts)
        shuffled = list(ts_order)
        random.Random(i).shuffle(shuffled)
        c2 = Call(c.call_id, tuple(Turn(k, t.speaker, t.text, t.ts, t.event) for k, t in enumerate(shuffled)),
                  c.local_hour, c.dnc)
        assert rules(audit_call(c)) == rules(audit_call(c2))


def test_severity_monotone_under_prefix_extension():
    for i in range(400):
        c, _ = generate_call(SEED, i)
        ts_order = sorted(c.turns, key=lambda t: (t.ts, t.idx))
        last = 0
        for k in range(1, len(ts_order) + 1):
            s = audit_call(Call(c.call_id, tuple(ts_order[:k]), c.local_hour, c.dnc)).severity
            assert s >= last, (c.call_id, k)
            last = s


def test_ledger_exactly_once_conservation():
    calls = [generate_call(SEED, i)[0] for i in range(50)]
    led = Ledger()
    stream = calls + calls[:20] + calls[10:15]            # duplicates delivered (at-least-once source)
    admitted = [audit_call(c) for c in stream if led.admit(audit_call(c))]
    assert led.received == len(stream)
    assert led.audited == 50 == len(admitted)
    assert led.received == led.audited + led.duplicates_skipped
    changed = Call(calls[0].call_id, calls[0].turns[:-1], calls[0].local_hour, calls[0].dnc)
    led.admit(audit_call(changed))
    assert led.id_conflicts == 1 and led.audited == 51    # same id, new content => audited + surfaced


def test_fail_closed_on_garbage_never_ok():
    garbage = [
        Call("g1", (), 12, False), Call("", (Turn(0, "agent", "hi", 1.0),), 12, False),
        Call("g3", (Turn(0, "agent", None, 1.0),), 12, False),
        Call("g4", (Turn(0, "robot", "x", 1.0),), 12, False),
        Call("g5", (Turn(0, "agent", "x", float("nan")),), 12, False),
        Call("g6", (Turn(0, "agent", "x", 1.0),), 99, False),
        Call("g7", None, 12, False), Call("g8", (None, 5, "x"), 12, False),
    ]
    for c in garbage:
        res = audit_call(c)
        assert res.status != "ok" and res.severity >= 3, c.call_id


def test_jsonl_no_record_lost_including_bad_lines(tmp_path):
    p = tmp_path / "in.jsonl"
    good = [call_to_dict(*generate_call(SEED, i)) for i in range(30)]
    lines = [json.dumps(d) for d in good]
    lines[5] = "{not json"
    lines[9] = json.dumps({"call_id": "x", "turns": "nope"})
    lines.append(lines[0])                                 # duplicate
    p.write_text("\n".join(lines) + "\n\n")
    pairs, led, _ = run_jsonl(str(p), workers=1, chunk=7)
    assert led.received == 31 and len(pairs) == 31
    assert led.received == led.audited + led.duplicates_skipped and led.duplicates_skipped == 1
    bad = [r for r, _ in pairs if r.call_id.startswith("line-")]
    assert len(bad) == 2 and all("R00" in rules(r) for r in bad)


def test_pii_never_leaks_into_results():
    pairs, _, _ = run_synthetic(800, SEED, workers=1)
    for res, _ in pairs:
        for v in res.violations:
            if v.rule_id in ("R03", "R04", "R05", "R06", "R11"):   # evidence quoted from speech
                assert not any(ch.isdigit() for ch in v.evidence)


def test_zero_false_positives_on_clean_synthetic_calls():
    fps = []
    for i in range(3000):
        c, lab = generate_call(SEED, i)
        if not lab and audit_call(c).violations:
            fps.append(c.call_id)
    assert not fps


def test_recall_floors_by_tier():
    hit, tot = {}, {}
    for i in range(4000):
        c, lab = generate_call(SEED, i)
        pred = rules(audit_call(c))
        for r, t in lab:
            tot[t] = tot.get(t, 0) + 1
            hit[t] = hit.get(t, 0) + (r in pred)
    assert hit["easy"] / tot["easy"] == 1.0
    assert hit["adversarial"] / tot["adversarial"] >= 0.98


def test_judge_improves_paraphrase_recall_and_never_adds_false_positives():
    base = judged = tot = 0
    for i in range(4000):
        c, lab = generate_call(SEED, i)
        r0, r1 = rules(audit_call(c)), rules(audit_call(c, MockJudge()))
        assert r0 <= r1                                    # judge only adds, never removes
        if not lab:
            assert not r1
        for r, t in lab:
            if t == "paraphrase":
                tot += 1; base += r in r0; judged += r in r1
    assert tot > 0 and judged > base
