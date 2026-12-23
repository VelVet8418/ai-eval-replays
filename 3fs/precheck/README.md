# Can a placement window be rejected before calling the solver?

On Windows and Linux, each replay of 20 paired sequential EC runs found that a peer-count check avoided **24 of 36 backend calls**. Each of the 12 successful pairs still produced a valid matrix. All 12 matched as unordered multisets of disk pairs on each host. Other valid matrices are possible.

[Local candidate and tests](precheck.patch) · [Windows runs](windows.csv) · [Linux runs](linux.csv) · [Pinned source digests](source.json) · [3FS notice](../NOTICE-3FS.txt)

The baseline includes the terminal-error fix submitted in [3FS #539](https://github.com/deepseek-ai/3FS/pull/539) at commit 484f321937d1bb0f50d278e30967e8fb473f1c4f. The precheck here is a separate local experiment. It is outside that PR.

| Backend and variant | Windows attempted | Backend calls | Infeasible | Timeout | Optimal | Matrices |
|---|---:|---:|---:|---:|---:|---:|
| CBC baseline | 18 | 18 | 0 | 12 | 6 | 6 |
| CBC candidate | 18 | 6 | 12 | 0 | 6 | 6 |
| HiGHS baseline | 18 | 18 | 7 | 5 | 6 | 6 |
| HiGHS candidate | 18 | 6 | 12 | 0 | 6 | 6 |

The following table uses the same cases on Linux.

| Backend and variant | Linux attempted | Backend calls | Infeasible | Timeout | Optimal | Matrices |
|---|---:|---:|---:|---:|---:|---:|
| CBC baseline | 18 | 18 | 4 | 8 | 6 | 6 |
| CBC candidate | 18 | 6 | 12 | 0 | 6 | 6 |
| HiGHS baseline | 18 | 18 | 12 | 0 | 6 | 6 |
| HiGHS candidate | 18 | 6 | 12 | 0 | 6 | 6 |

On Linux, eight baseline windows timed out and 16 were classified as infeasible. On Windows the candidate classified all 24 impossible windows arithmetically, including seven previously classified as infeasible by HiGHS. The other 17 had timed out. These counts describe a deliberately selected synthetic workload. They do not estimate production failure rates or a speedup.

## The necessary condition

With all targets allocated, each disk belongs to r groups of k distinct disks. Each such group contributes k−1 peer incidences. Summing shared-group counts over the other v−1 disks must therefore give exactly r(k−1). Linearized shared-group indicators agree with binary incidence products at integer solutions. Let L be the hard lower bound actually imposed on every pair, max(0, ceil(r(k−1)/(v−1)) − relax_lb). If (v−1)L > r(k−1), no integer solution exists. Equality must be allowed. Widening only the upper bound leaves this contradiction intact.

For six disks, width two and degree four, a floor of one requires five incidences per disk but only four exist. A floor of zero allows the complete graph minus a perfect matching. For four disks and degree four, the first two windows require six incidences. The third lowers the floor to one, allowing the complete graph plus a matching.

A pass makes no feasibility guarantee. With v=8, k=4, r=2 and four groups, lower relaxation one and upper relaxation zero admit counts between zero and one. Eight disks choose among only six pairs of groups. Some two disks must share at least two groups.

## Scope and behavior

The guard runs after building the model and before backend dispatch. It checks the actual active floor component. The pinned builder omits that component for unused targets, a removed lower bound, a quadratic objective or an active balanced design. The change additionally excludes every bibd_only request, CR, non-integer dimensions or relaxation inputs, and solvers other than resolved cbc or appsi_highs. CLI default CBC resolves to the same name. The linear gap objective retains the floor. A rejected window clears the optimality flag and raises InfeasibleModel. The sequential loop still advances the usual window and time budget and can still recover. In the parallel path an exhausted portfolio can still raise SolverTimeout. There is no backend log for a skipped call. An earlier output directory can contain stale artifacts.

## Replay offline

For the two standard-library checks, use Python 3.10+ from this directory.

~~~sh
python -I -B -S verify.py windows.csv
python -I -B -S verify.py linux.csv
python -I -B -S enumerate.py
~~~

Enumeration covers 3 to 6 disks, all widths from 2 through v, degrees 1 through v with k dividing vr, lower relaxations −1 through 3, and upper relaxations 0 through 2. It enumerates multisets of groups, allowing repeats and keeping disk labels. Across 44 shapes and 120,610 layouts it found no feasible witness in any of the 186 rejected windows. The remaining 474 windows each had a witness, including 78 equality cases. This finite check complements the counting proof.

For live solver runs, supply a **local** source directory containing deploy/data_placement or that subdirectory itself. Git must be installed for patch application. No Git metadata or network access is required. The script copies only hash-checked files into a temporary directory. It accepts the #539 head, or the [parent placement tree](https://github.com/deepseek-ai/3FS/tree/721c286b1c0ae99b7d2540bf40e2f954514ea707/deploy/data_placement) and restores the one-line #539 change in the temporary model. In both cases the LF-normalized model SHA-256 must be 2c5ba28151b0263f6e6f4c632818276cd2f20115cb3df5f9a90ac8c6fa41ab1b.

~~~sh
python -B replay.py /path/to/deploy/data_placement --tests
python -B replay.py /path/to/deploy/data_placement --out fresh.csv
python -I -B -S verify.py fresh.csv
~~~

Use a fresh output filename. Optional --deps points to an installed package directory. Optional --tmp sets the parent of a disposable working directory. Use an ASCII path for CBC on Windows. Recorded on Windows and Linux with CPython 3.12.4, Pyomo 6.8.0, highspy 1.14.0, PuLP 3.3.2 with bundled CBC, NumPy 2.5.5, pandas 2.3.3, Plotly 7.2.0, loguru 0.8.0, psutil 7.2.2 and pytest 8.2.1.

The test command applies the same new tests to both implementations and requires seven specific failures on the baseline. With the #539 tests included, 48 other cases passed on the baseline and all 55 passed on the candidate. The older tree lacks two #539 tests, so its corresponding counts were 46 and 53. Both layouts were tested on Windows. Linux reproduced the 7 failures and 55 passing tests with #539. Its full placement suite passed all 110 tests with the candidate, including the 17 additions. These overlapping suites are not additive. The regression suite keeps actual model construction and substitutes a sentinel only for backend dispatch.

## Measurement details

The paired run uses real DataPlacementModel.run, serialization and visualization in fresh output directories, with one solver thread, sequential relaxation, width two, a two-second solver setting per window and seed 1729 for HiGHS. It uses six disks with degrees 3 and 4 and initial lower relaxation 0 or 1, plus the four-disk recovery case. Each version runs twice per solver and case. Adjacent variants swap order on the second round. Both implementations share one Python process and common dependencies. The proxy records each real solver.solve call and forwards arguments unchanged.

Each row records lower:upper windows, per-window outcomes and call counts, the terminal exception or ok, matrix count, and sorted edges. Duplicate edges are retained. The replay checks fresh incidence entries. The verifier checks all disk degrees and pair bounds, call patterns and terminal outcomes. It allows different valid assignments and solver-dependent timeout versus infeasibility on impossible baseline windows. A timeout on a feasible control fails validation and leaves the CSV for inspection.

Window_s uses the original run trace, backend_s lists only actual solve calls in order, and run_s includes output work but excludes module imports. All are elapsed seconds. The three timings overlap. Windows trace ticks can round short windows to zero. Four baseline CBC calls exceeded 30 seconds despite a two-second solver setting. The pinned wrapper permits an additional 30 seconds before its subprocess backstop, with further overhead possible. These observations establish neither a cause for each timeout nor a latency guarantee.
