# When can 3FS skip an impossible placement window?

**Eight disks, groups of four.** The automatic EC degree is three, so there are six groups. Each pair of disks must occur together once or twice. Counting the same rectangles of four ones from the group side gives a lower bound of 18 and counting from the disk side gives an upper bound of 16, both doubled. The first window is impossible. Allowing a pair to meet three times on the next attempt admits a layout.

[Explore all 465 windows in English or Chinese](https://velvet8418.github.io/ai-eval-replays/3fs/intersections/) · [Save the offline page](index.html) · [Classification CSV](classifications.csv) · [Proof](PROOF.md) · [Candidate with tests](intersections.patch) · [3FS notice](../NOTICE-3FS.txt)

[Look up the earliest feasible window](retries/README.md) and [download one of 465 layouts](https://velvet8418.github.io/ai-eval-replays/3fs/intersections/retries/). The retry exports include an attempt number. Use the matching checker inside the retries folder.

[Verify a downloaded JSON file](FIRST_USE.md) with the v0.2.1 or later checker. The first screen in [initial.csv](initial.csv) leaves 393 windows open. The final CSV separates those into 374 layouts and 19 additional exclusions.

Three questions have different denominators. The patch avoids 24 backend calls per host in the selected runs. The rectangle inequality catches 72 of 91 impossible first windows on the automatic grid. The separate mathematical analysis accounts for the other 19. **Only the elementary bounds are in this candidate.** This experiment is outside [3FS #539](https://github.com/deepseek-ai/3FS/pull/539) and uses that PR's [head](https://github.com/deepseek-ai/3FS/tree/484f321937d1bb0f50d278e30967e8fb473f1c4f/deploy/data_placement) as its baseline. The earlier [degree-only experiment](../precheck/) used a different workload. Neither experiment includes the other's patch.

## Actual solver calls

Each host ran 32 pairs, with the original implementation and the candidate each attempting 44 windows. **Backend calls fell from 44 to 20 on each host.** All 20 successful pairs per host produced the same multiset of groups, including duplicates. All 80 emitted matrices across the two hosts and both variants passed degree, group-size and pair checks. Other assignments can also be correct.

| Host and solver | Baseline calls | Baseline infeasible / timeout / optimal | Candidate calls | Candidate arithmetic skips | Matched successful pairs |
|---|---:|---:|---:|---:|---:|
| Windows, CBC | 22 | 4 / 8 / 10 | 10 | 12 | 10 |
| Windows, HiGHS | 22 | 7 / 5 / 10 | 10 | 12 | 10 |
| Linux, CBC | 22 | 8 / 4 / 10 | 10 | 12 | 10 |
| Linux, HiGHS | 22 | 10 / 2 / 10 | 10 | 12 | 10 |

[Windows data](windows.csv) · [Linux data](linux.csv) · [Observed totals](summary.json) · [Independent comparison](audit.py)

The 128 invocations use the actual DataPlacementModel.run method. Eight configurations cover seven different (disk count, width, degree) triples, including (8,4,3) with and without retries. Each configuration runs twice with each solver, reversing adjacent variant order on the second pass. A proxy records and forwards the real solver.solve calls. Both symmetry fixes are on. One thread, sequential windows, a five-second solver setting per window and a fixed HiGHS seed of 1729 are used. Serialization and visualization run in fresh directories. These are model invocations, separate from the [CLI grid](../grid/).

A timeout belongs to a window. On Windows two of 13 baseline timeouts were followed by success. The other 11 were terminal, alongside one terminal infeasibility. On Linux all six baseline timeouts were terminal and six other runs ended infeasible. The candidate ended with 20 successes and 12 InfeasibleModel exceptions on each host. The input cases were chosen to stress rejection and recovery. They give no production frequency or wall-time speedup.

**Timing and incomplete runs.** Five Windows baseline CBC calls exceeded 30 seconds, with a maximum of 36.307 seconds. The wrapper gives CBC an additional 30 seconds before the subprocess backstop. The Linux maximum across both solvers was 5.350 seconds when rounded up to milliseconds. The CSV gives elapsed seconds per window, per backend call and per full invocation. Those intervals overlap. An earlier Windows batch stopped at invocation 42 after CBC returned code 1. Its first 41 rows are excluded. The underlying cause is unresolved. An earlier interrupted Linux attempt had no complete receipt. Only complete replacement batches enter the table.

## Where the guard runs

The patch constructs the original model, then checks integer totals and the [rectangle inequality](PROOF.md) before dispatch to resolved CBC or HiGHS. It needs full allocation, EC, two active hard bounds and integer parameters. It skips CR, partial allocation, BIBD requests, missing bounds, quadratic objectives, heuristic paths and other solvers. The linear gap objective retains both bounds. Rejection clears the optimality flag and raises the existing InfeasibleModel exception. The sequential retry schedule is unchanged.

A skipped backend produces no backend log and cannot expose a backend-specific failure on that window. Existing output from other runs can remain. These results cover the sequential path only. A missing layout or a timeout is never used as a proof of impossibility.

On each host, 14 focused regressions failed and 50 tests passed on the baseline. All 64 passed on the candidate. These tests construct real models but substitute sentinels at dispatch. The Linux placement suite including the new tests passed 119 cases. The focused and full suites overlap.

## Every automatic first window through 32 disks

For each 3 ≤ v ≤ 32 and 2 ≤ k < v choose the first degree r in 1 through 99 such that k divides vr and r(k−1) ≥ v−1. Use b = vr/k slots, exact row and column sums r and k, and bounds U = ceil(r(k−1)/(v−1)), L = U−1. The initial relaxations are (1,0). Repeated group slots are allowed. This is a binary EC incidence question with both hard bounds. It excludes separate switch constraints, later windows and explicit nondefault degrees.

| Mutually exclusive evidence | Cases | How to inspect it |
|---|---:|---|
| Verified grouping | 374 | [All layouts](layouts.jsonl) and [checker](LAYOUTS.md) |
| Rectangle contradiction | 72 | [Counting proof](PROOF.md) and [initial bounds](initial.csv) |
| Nonsquare Gram determinant | 4 | [Eigenvalue calculation](GRAM.md) |
| Zero-sum subspace modulo three | 2 | [29 disks, widths 8 and 21](MOD3.md) |
| One exceptional peer per disk | 1 | [30 disks, width 6](THIRTY.md) |
| Two exceptional peers per disk | 12 | [Cycle argument and finite enumeration](CYCLES.md) |

The 374 layouts contain 14,637 group slots. The [standard-library verifier](layouts.py) checks 8,168 disk degrees and 95,490 unordered disk pairs. The [full classification](classify.py) also recomputes the grid, verifies the arithmetic and finite cases accompanying the written proofs, requires disjoint evidence and checks that every key occurs exactly once. The proofs are human-readable mathematical arguments with executable checks. No novelty claim is intended.

We separately loaded the layouts into the pinned [native model](native.py). Both Windows and Linux matched all 465 constructor results. For each layout we relabelled the disks and group slots to satisfy both symmetry fixes, captured fixed values before assignment, seeded the feasibility model and evaluated its variables, constraints and original solution checker. We kept the initial window unchanged, bypassing the heuristic routine that can fit a wider window. Each host evaluated **14,127,796 active constraint instances** across the two formulations. This verifies supplied assignments without solving for them.

| Formulation per host | Assignments | Variables checked | Fixed cells checked | Constraints checked |
|---|---:|---:|---:|---:|
| Binary products | 374 | 362,107 | 22,431 | 213,785 |
| Linearized products | 374 | 4,928,849 | 22,431 | 13,914,011 |

[Native shard records](native.json) include six Linux and three Windows shards. Each shard visits every nth record starting at its zero-based part number. The offline audit derives all expected shard counts from the input sizes and checks the recorded source digests. A fresh native replay requires the local dependencies below.

## Independent checks and reruns

Run from this directory with Python 3.10+ and assertions enabled. The first commands need only the standard library. The classification check includes the Gram, cycle and layout checks. The last command verifies that the offline page was built from the current inputs.

~~~sh
python -I -B -S rectangles.py --check
python -I -B -S verify.py windows.csv
python -I -B -S verify.py linux.csv
python -I -B -S audit.py
python -I -B -S classify.py --check
python -I -B -S cross_rows.py
python -I -B -S build_lab.py --check
~~~

The [small exhaustive search](small.csv) covers 32 shapes and 7,273 representatives with repeats allowed. Among 288 windows the floor excludes 81, rectangles exclude five more and all 202 remaining windows have witnesses. No feasible window was excluded. Separately, the audit extracts the hash-pinned patch method, checks 14 guard scenarios and compares its decisions to an independent calculation on the 465 initial windows, 288 small windows and 6,950 stress inputs. These grids overlap. The classification and explorer can be regenerated with the explicit --write option to classify.py followed by build_lab.py without --check.

For actual model checks use a local checkout of the pinned #539 head, Git on PATH and the [source digests](../precheck/source.json). The native assignment test uses only the src files. The paired solver replay also accepts the pinned parent and restores the terminal-error fix in its temporary copy. The parent lacks two tests. Use a fresh output file and an ASCII temporary directory for CBC on Windows.

~~~sh
python -I -B native.py /path/to/3FS
python -B replay.py /path/to/3FS --tests
python -B replay.py /path/to/3FS --out fresh.csv
python -I -B -S verify.py fresh.csv
~~~

The paired replay supports --deps and --tmp. The general CSV verifier allows different valid assignments and solver-dependent timeouts on impossible baseline windows. The stricter archive audit compares the exact recorded observations. The native checker can split work with --parts N --part i for i from 0 through N−1. Versions used were CPython 3.12.4, Pyomo 6.8.0, highspy 1.14.0, PuLP 3.3.2 with bundled CBC, NumPy 2.5.5, pandas 2.3.3, Plotly 7.2.0, loguru 0.8.0, psutil 7.2.2 and pytest 8.2.1.

## 中文摘要

[打开交互页](https://velvet8418.github.io/ai-eval-replays/3fs/intersections/)可逐项查看 465 种首轮条件。374 种给出完整分组，72 种由补丁的矩形计数排除，其余 19 种另附证明。两个平台分别把全部 374 份分组代回 3FS 原始模型，逐项核对两种建模方式下的 14,127,796 条约束。手工证明仍需读者审阅，程序检查了输入、算术和有限枚举。

另选 8 个配置做真实求解。每个平台各 32 对，后端调用从 44 次降至 20 次，20 对成功结果的分组完全一致。首轮无解仍可放宽后重试。这些调用次数不能折算成生产加速比。此次候选补丁独立于已经提交的 #539，未向上游另行提交。
