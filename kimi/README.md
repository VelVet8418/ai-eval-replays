# Can a limited BEAM resume count old scores?

**Yes, in both directions.** With the same deterministic judge, the pinned BEAM driver included scores for superseded answers whenever the limit left replacements waiting. Among 26 paired schedules, the original mean was too high in nine and too low in nine relative to the current scores available at that point. The other eight had no deferred keys. The [candidate](kimi.patch) matched the current-only calculation throughout this grid. The largest discrepancy was 5/6 in either direction.

| Six answers, first limited resume | Original mean (n) | Candidate mean (n) | Both after finishing (n) |
| --- | ---: | ---: | ---: |
| Four perfect answers replaced by zeros, limit 1 | 0.8333 (6) | 0.6667 (3) | 0.3333 (6) |
| Four zeros replaced by perfect answers, limit 1 | 0.1667 (6) | 0.3333 (3) | 0.6667 (6) |
| All six perfect answers replaced by zeros, limit 1 | 0.8333 (6) | 0.0000 (1) | 0.0000 (6) |
| Balanced replacements, limit 2, separate control | 0.5000 (6) | 0.5000 (4) | 0.5000 (6) |

The limit controls new work. Cached current answers can make the summary larger than the limit. A partial mean can also differ from the final one even when all included scores are current. These synthetic schedules measure summary bookkeeping. They give no estimate of model quality or the frequency of stale scores in practice.

## Design and independent calculation

Each run uses six fixed keys. One chat has three question indices, each shared by two question types. Slots 0, 2 and 4 are information extraction and slots 1, 3 and 5 are knowledge update. One synthetic rubric item receives a fixed binary credit from the answer marker. The two versions process the same ordered answer log separately.

The initial pass scores all six answers. Append replacements for the final k slots with new completion IDs, where k is 1, 2, 4 or 6. Try every positive limit b from 1 through k in a fresh copy, then resume without a limit. Repeat the schedule with the direction of credit reversed. This gives 13 limits in each direction. These schedules share fixtures and are not independent model samples.

The comparison set contains the 6 − k unchanged keys and the first b replacements. In the falling case its mean is (6 − k)/(6 − k + b). The original counts k − b extra ones, yielding (6 − b)/6. The difference is b(k − b)/[6(6 − k + b)]. The rising case reverses the sign. The [standalone checker](verify.py) uses exact fractions and checks the direction, denominator, printed overall and per-type means, errors, writes and remaining work against the [recorded rows](runs.csv).

## Nine separate diagnostics

- **cancel** preserves the overall mean while hiding a per-type error. The base reports 0.6667 and 0.3333 over three keys each. Both current means are 0.5000 over two keys each.
- **same_credit** replaces four completion IDs while preserving credit. Both means are 1.0000, with six versus three included keys.
- **new_errors** defers a request failure and an empty answer. The candidate retains the input warning and excludes both from the partial counts. **old_errors** replaces an earlier failure and an empty answer. The old empty answer contributes a stale zero in the original summary.
- **retry** starts with two failed judge calls. After one retry, the deferred failure still contributes a zero to the original. **fresh_judge_error** confirms that a newly attempted judge failure counts as zero in both summaries and gets retried on the finishing pass.
- **cold** has no checkpoint. Both report the two scored answers. Only the base counts the two deferred answer problems in the partial summary. **cached** schedules no new work and keeps all six scores.
- **legacy** removes completion IDs from the initial score records before four replacements. Both versions trust these records and report 1.0000 even after an unrestricted resume. Fresh scoring would yield 0.3333. The change cannot detect stale answers when checkpoint identity is missing.

## Repeat offline

Supply the raw [beam_judge.py at 28399351](https://github.com/MoonshotAI/Kimi-Vendor-Verifier/blob/28399351e21dfb5ed94d509c7fb1874b1fea7d20/beam/beam_judge.py) and the adjacent [patch](kimi.patch). Use Python 3.10+ and Git from a writable directory.

~~~sh
python -I -B -S replay.py /path/to/beam_judge.py kimi.patch --check
python -I -B -S verify.py
~~~

Omit --check to print CSV. The replay checks SHA-256 of both inputs after LF normalization and applies only the driver hunk set in a temporary copy. The actual upstream run function reads and appends JSONL, selects work, calls its scoring routines and prints the summary. A local client supplies canned JSON or empty content. A wrapper records the included per-key scores before calling the original printer. The replay parses the printed fields, verifies every prior checkpoint prefix is intact during judging and compares both versions' writes, final reports and complete score logs. The legacy fixture explicitly edits its seed log before resuming.

Two runs on Windows with CPython 3.12.4 and two on Linux with CPython 3.10.12 reproduced the same 35 [rows](runs.csv). See [the recorded digests](../replication.json). Concurrency is one. A fixed positive progress interval avoids an unrelated zero-duration timing issue. No timing claims, remote calls, real model outputs, judge configuration changes or parallel scheduling tests are involved. The upstream code is supplied separately by the reader. [Moonshot AI MIT notice](NOTICE-Kimi.txt).

## Reading the CSV

Keep slot lists as text to preserve leading zeros. Each row is a paired schedule. Initial and current fields use 1 and 0 for credit, F for a failed request, E for an empty answer, J for a failed judge call on a credit-one answer and a dot for no initial answer. Written and resumed list slots appended in the two passes. A dash denotes no write or an omitted score. Calls count limited-pass client requests. Checkpoint rows count the final log including superseded records.

Base and new fields describe the first limited report. Final fields are shared because both versions agree after the unrestricted pass. Even and odd show the printed group mean and count separated by a slash. Fail, empty and judge count affected questions. Warning records the initial full-input failure warning.
