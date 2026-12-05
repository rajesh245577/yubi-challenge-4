# Problem 4 – AI Voice Agent Safety & Invariant Verification
**Candidate Name:** Rajesh A
**Institution & Roll Identifier:** College of Engineering Guindy & 2023103046
**GitHub Repository Link:** https://github.com/rajesh245577/yubi-challenge-4
**Target Commit Hash:** fda4f9795f35d5241c2b36c495933800cb042876

## 1. Problem Definition
Autonomous voice agents place ~100,000 calls/day. We need an auditor that continuously checks every call against policy and safety invariants (disclosure, identity verification, PII handling, coercion, mis-selling, consent/opt-out, escalation) with no call dropped or double-counted, reproducible verdicts, and honest measurement of what it misses.

## 2. Solution Approach
1. Calls (JSONL transcripts plus system events) enter a parallel pipeline.
2. Each call yields exactly one `CallResult`: violations with rule, severity, turn and PII-redacted evidence.
3. Output: `report.json` (per-rule precision/recall/F1, recall per evasion tier, latency percentiles) and `flagged_calls.jsonl` for human review.

Trade-offs: deterministic rules first (auditable, microsecond cost, reproducible; recall limited to known patterns) with an optional pluggable semantic judge (better paraphrase recall; costly, non-deterministic, so it can only *add* findings). Fail-closed: anything unparseable is flagged, never "ok".

## 3. User Interface
CLI summary table plus JSON reports; no GUI (reviewers consume JSONL/JSON).

## 4. System Architecture & Technical Approach
Each call is a timestamp-ordered event stream folded by an O(1)-state machine (`CallMonitor`). Violations are append-only, so call severity is monotone in transcript prefix. Verification is a trusted *system* event: a customer saying "I'm verified" cannot unlock disclosure.
Evasion handling: NFKC, zero-width stripping, homoglyph folding, leetspeak reversal, letter-spacing collapse (`g-u-a-r-a-n-t-e-e-d`), spelled-out digits, and card numbers stitched across consecutive agent turns. Negation windows (3 words, same clause) stop "we cannot guarantee returns" from firing while "…but we guarantee 12%" still does. E.164 Indian mobiles are exempt from R04.
Python stdlib only: `re` with bounded quantifiers (no catastrophic backtracking), LRU-cached normalisation (transcript phrases repeat), `multiprocessing.Pool.imap` (ordered), sha256 digests for idempotency.

## 5. Invariants, Concurrency & Edge Conditions
Guaranteed and tested:
- **Exactly-once:** `received == audited + duplicates_skipped`; same id with new content is audited and surfaced as a conflict.
- **Determinism:** same input gives same verdict; 1 worker equals 3 workers, in order.
- **Order-insensitive:** shuffled arrival gives identical verdicts.
- **Monotone severity** under prefix extension (400 calls, every prefix).
- **Fail-closed:** empty, NaN-timestamp, unknown-speaker, null-text, bad JSON and bad-hour records are never "ok".
- **No PII in output:** digits redacted from quoted evidence.
- **Judge never removes findings** and adds no false positives on clean calls.
Edge cases: spoofed verification (including events from the customer), negation traps, decoy helpline numbers, split card numbers, customer turns resetting digit buffers, 2-turn opt-out grace, denial-of-AI phrasing.

## 6. Empirical Benchmarks
Environment: Python 3.12, 1 vCPU container, stdlib only. Data: 100,000 seeded synthetic calls (≈4% injection rate per rule, 3 evasion tiers, hard negatives, 5% shuffled arrival).
- Throughput: ~9,900 calls/s, i.e. **100k calls in 10.1 s** on one core. Per-call audit latency p50 60 µs, p99 119 µs.
- Precision 1.000 on all 11 rules (0 false positives).
- Recall: easy 1.000, adversarial 1.000, **paraphrase 0.000** rules-only, **0.68** with the mock judge.
- Caveat: the generator and detectors share an author, so adversarial recall is optimistic; the paraphrase tier shows real behaviour on unseen phrasing. Evidence of generalisation requires real transcripts.

## 7. Trade-Offs & Scalability Limits
100k calls/day is ~1.2 calls/s, so CPU is not the limit; at 10× the bottlenecks are: (a) in-memory dedupe ledger growth, so move to a keyed idempotency store (Redis/Postgres unique key on `call_id+digest`); (b) a real LLM judge (latency, cost, rate limits), so sample, batch and only judge calls with ambiguous signals; (c) single-host file ingest, so shard by `call_id` hash across a queue (Kafka/SQS) with the stateless workers unchanged. Regex lexicons trade recall for auditability; the remedy is a labelled real-transcript set and a trained classifier behind the same `Judge` interface.

## 8. AI Assistance Audit Log
Tools: Claude (Anthropic) generated the initial scaffold, rules and tests; I reviewed and ran everything. [EDIT to reflect your real usage.]
Flawed AI logic found: the first cross-turn digit stitching only joined turns whose first token was a digit. A split card number such as "...and it ends with 1234" (leading words) escaped, so adversarial R04 recall was 0.78. Diagnosis: the per-rule miss report showed all misses were the `split` variant. Fix: `digit_runs` now returns leading/trailing non-digit counts, and stitching allows ≤4 leading and ≤2 trailing words; recall went to 1.000 and a regression test was added. A second catch: a naive 12-digit rule flags "+91 98765 43210" helplines, so E.164 mobiles are now exempt.
