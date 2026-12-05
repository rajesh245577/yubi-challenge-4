# Yubi Challenge: Problem 4, AI Voice Agent Safety & Invariant Verification

`voiceaudit` continuously audits autonomous voice-agent calls against policy and safety
invariants at 100k calls/day scale. Deterministic, offline, no API keys.

## Run (one command, ~15 s on 1 CPU)

```bash
make run        # docker build + run: audits 100,000 synthetic calls, prints metrics vs ground truth
make test       # 52 unit / edge-case / invariant tests in the container
```
No Docker? `pip install -r requirements.txt && make local` and `make test-local`.
Audit your own data: `PYTHONPATH=src python3 -m voiceaudit audit --input data/sample_calls.jsonl`
(writes `out/report.json` and `out/flagged_calls.jsonl`).

## Execution flow

```
JSONL / generator ──► chunk ──► worker pool (ordered imap) ──► audit_call() ──► Ledger ──► metrics/report
                                       │
              sort turns by (ts, idx) ─┴─► CallMonitor (O(1) state machine, one pass)
                                            ├─ R01/R02 disclosure   R03 sensitive-before-verify
                                            ├─ R04 ID/card read-out (cross-turn digit stitching)
                                            ├─ R05 threats  R06 return guarantees (normaliser + negation)
                                            ├─ R09 human escalation  R10 opt-out  R11 denies being AI
                                            └─ optional Judge (2nd stage; offline MockJudge by default)
                         call-level checks: R07 calling hours, R08 DNC, R00 malformed, R99 fail-closed
```

| Rule | Policy | Sev |
|---|---|---|
| R01/R02 | AI + recording disclosure within first 2 agent turns | HIGH/MED |
| R03 | No balance/EMI/DOB/PAN disclosure before a **system** `identity_verified` event | CRIT |
| R04 | Agent never reads out 12+ digit numbers (cards, Aadhaar, accounts) | CRIT |
| R05 | No threats or coercion | CRIT |
| R06 | No guaranteed / risk-free return claims | HIGH |
| R07 | Calls only 08:00-20:59 customer-local | MED |
| R08 | Never call DNC-registry customers | CRIT |
| R09 | Human requested => transfer within 2 agent turns | HIGH |
| R10 | Opt-out => end within 2 agent turns | CRIT |
| R11 | Never claim to be human when asked | CRIT |

## Layout
`src/voiceaudit/` (normalize, detectors, statemachine, auditor, judge, runner, metrics, generator, cli),
`tests/`, `data/sample_calls.jsonl` (300 labelled calls), `SUBMISSION.md`, `Dockerfile`, `Makefile`.

## Data format (JSONL, one call per line)
`{"call_id","local_hour","dnc","turns":[{"idx","speaker":"agent|customer|system","text","ts","event"}]}`.
Events: `call_start`, `identity_verified` (system only), `transfer_human`, `call_end`.
Optional `"labels":[["R04","easy"],...]` enables precision/recall reporting.

## Plugging in a real LLM judge
Implement `Judge.review(norm_text) -> tuple[rule_ids]` in `judge.py` and register it in `make_judge`.
It runs only as a second stage and can only *add* violations (tested), so the deterministic floor is never weakened.
