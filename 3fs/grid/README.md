# Does retry exhaustion also disappear with the default solver?

Yes. On both Windows and Linux, **7 of 52 settings per solver** returned success without a matrix on the original CLI. [#539](https://github.com/deepseek-ai/3FS/pull/539) made all seven return a failure. **36 of 52** settings produced a valid matrix per version, including two that needed a third attempt. Nine more already returned failure with automatic relaxation off.

[Linux CSV](linux.csv) · [Windows CSV](windows.csv) · [Offline audit](audit.py) · [Real CLI runner](sweep.py) · [Related 16 pairs](../README.md) · [Separate solver precheck experiment](../precheck/)

## Settings and outcomes

Use EC groups of width two. For v = 3 through 6 disks, run every degree r = 1 through v where vr is even. This gives 13 shapes. Cross the shapes with the lower relaxation (zero or default one) and automatic retries (off or on). Both solvers and both versions see these same **52** settings. Repeated settings across platforms, backends and the earlier case series are not new independent cases.

| Per backend and platform | Settings | First window works | Third window works | Both report failure | Only the patch reports failure |
|---|---:|---:|---:|---:|---:|
| Lower relaxation 0, retries off | 13 | 4 | 0 | 9 | 0 |
| Lower relaxation 0, retries on | 13 | 4 | 2 | 0 | 7 |
| Default 1, retries off | 13 | 13 | 0 | 0 | 0 |
| Default 1, retries on | 13 | 13 | 0 | 0 | 0 |

Across both files there are 416 process invocations, 504 attempted windows and 288 fresh valid matrices. Ten of the 144 matrix-producing rows on one host have a different edge multiset from the corresponding row on the other. The audit accepts alternative solutions and checks bounds, labels, multiplicities and every degree. Both hosts agree on all exit codes, sequences of bounds and output presence.

## Independent check

With width two a placement is a loop-free multigraph. The requested count per pair is q = ceil(r/(v−1)). Each disk has r incidences, so a required minimum L = max(0,q−lb) on every pair is impossible if (v−1)L exceeds r. This proves impossibility of the failed windows in this grid independently of solver output. For the remaining windows the audit constructs its own witness. Start with floor(r/(v−1)) copies of the complete graph and add a regular graph of the residual degree. Use neighbors at successive circular distances and, for odd residual degree, the diametrically opposite matching. The parity filter guarantees even v in that case. The checker verifies the witness before accepting the reported trace.

A trace uses I for a reported infeasible window, T for a timeout, W for the separate wall-clock backstop, S for a completed solve and F for a time-limited feasible incumbent. **A timeout alone says nothing about feasibility.** With one solver and one version there are 63 windows, including 27 that the counting argument rules out. On Linux CBC classified 18 as infeasible and timed out on nine. On Windows CBC recorded nine infeasible windows, two timeouts and 16 backstop events. HiGHS returned infeasible on all 27 on each host. The terminal exception can therefore differ. The candidate propagates the last observed failure when retries run out.

## Repeat

Check both files offline with Python 3.10+ and the standard library.

~~~sh
python -I -B -S audit.py linux.csv windows.csv
~~~

For a real rerun, use the local Git objects and isolated dependencies from the [placement setup](../README.md). Run from a writable ASCII-only directory, pointing SCRIPT and REPO at this folder and your 3FS Git repository. The source comes from placement tree 0e20ad811558908f07c62867901b14aaf7359780, identical at the #539 base 721c286b and the earlier pinned revision. The runner applies the one-line implementation change in a disposable archive and checks both source digests. It does not import or modify the working tree.

~~~sh
python -I -B -S "$SCRIPT/sweep.py" "$REPO" --jobs 2 --out fresh.csv
python -I -B -S "$SCRIPT/audit.py" "$SCRIPT/linux.csv" fresh.csv
~~~

Use a fresh output filename. The CLI children use the invoking environment's interpreter with installed dependencies. An optional --deps directory can supply those dependencies. Run with --smoke for only the first eight rows. A partial file is unsuitable for the full audit. Each invocation uses a fresh destination, one thread, sequential windows, seed 1729 and solver setting -T 12, with 225 seconds allowed for the entire child process. CBC uses the CLI default, omitting -solver. HiGHS uses -solver appsi_highs. The default lower relaxation omits -lb. Solver and first-window values are read back from the CLI. Two jobs can run independently. Only the subprocess's own newly produced matrices are read. The CSV stores plain disk pairs.

Both hosts ran CPython 3.12.4, Pyomo 6.8.0, PuLP 3.3.2 with its bundled CBC and highspy 1.14.0. On Windows, an earlier run under a non-ASCII path stopped when the wrapper could not decode solver output. The completed record retains the first 64 captured rows and supplies the remaining 144 from an ASCII path with byte-checked dependencies. The parser was extended to keep wall-clock backstop events distinct. Interrupted attempts are excluded. These synthetic cases test exit semantics, with no production storage, parallel-window portfolio or performance claim.
