# 3FS sequential placement and process exit status

**[Can the next command run after a failed solve?](shell/)** In nine Linux checks the baseline reached a marker after both failures. The proposed exit code stopped the shell each time. A pre-existing matrix still had the same bytes after a timeout.

**[Explore 465 initial windows](https://velvet8418.github.io/ai-eval-replays/3fs/intersections/)** · [Explicit layouts and proofs](intersections/) cover every automatic EC window for 3 through 32 disks with width from 2 to v−1. A separate candidate cut real backend calls from 44 to 20 per host on a selected workload. It is outside #539.

[Earliest feasible windows](intersections/retries/) · [Five-disk groups at 123–131 nodes](scale/) · [Fitted model bounds](bounds/) · [Paired peer-count timings](traffic/) · [Compatibility with #539](compat/)

The newer studies supply layouts and examine the returned model or validation time. The submitted change still addresses only the terminal retry error.

**More evidence** · [Two solvers and 416 recorded CLI runs](grid/) cover every admissible width-two case on this small grid. [Avoiding unnecessary solver calls](precheck/) tests a separate local proposal on top of #539. Overlapping inputs count once in their respective studies.

[One-line change and two regression tests](relax.patch) · [Pinned input files](../patches.json)

When all placement windows fail, can a caller trust exit code zero to mean that a new incidence matrix exists? This small, paired regression study tests the real 3FS command line with synthetic erasure-coding inputs. It measures correctness, with no performance ranking or inference about production incident frequency.

## Recorded results

[Submitted change in 3FS #539](https://github.com/deepseek-ai/3FS/pull/539) · [Cross-platform digests](../replication.json)

The 32-row output from Linux matched [the Windows record](results.csv) byte for byte, including the two deadline probes. Both used CPython 3.12.4 and HiGHS 1.14.0. The placement tree at the [PR base](https://github.com/deepseek-ai/3FS/tree/721c286b1c0ae99b7d2540bf40e2f954514ea707/deploy/data_placement) matches the two earlier snapshots below. The two added regression tests failed against the original implementation. With the change, Linux passed all 93 placement tests. Windows passed 38 in the placement, automatic placement and CLI files. These suites overlap. No storage cluster was involved.

Across 14 structural cases, the original CLI exited zero without a new matrix in **five cases**. The patched CLI did so in **zero**. Both versions wrote valid matrices for all seven solvable cases and returned nonzero on both controls with retries disabled.

| Family | Pairs | Attempts in each run | Original exit / matrices | Patched exit / matrices |
|---|---:|---|---|---|
| Exhausted infeasible windows | 5 | I → I | 0 / 0 | 1 / 0 |
| Immediate solution | 5 | S | 0 / 1 | 0 / 1 |
| Success after relaxation | 2 | I → I → S | 0 / 1 | 0 / 1 |
| No retry | 2 | I | 1 / 0 | 1 / 0 |
| Separate deadline probes | 2 | T → T | 0 / 0 | 1 / 0 |

The two versions followed the same sequence of solver outcomes in all 16 pairs. The study ran **32 CLI processes** and checked **14 matrices**. Two deadline cases per version are excluded from the structural comparison. The size of each family was chosen for diagnostic coverage. The proportions do not estimate a failure rate.

Case 13 was initially labelled as a recovery control. For v = 4, k = 3 and r = 3, the four three-node subsets give exactly two co-occurrences per pair at the first window. The label was corrected to direct in both records and the runner. Inputs, traces, return codes and matrix measurements were unchanged.

[Per-invocation rows](results.csv) · [Paired counts](summary.json) · [Runner](benchmark.py) · [Record checker](verify.py)

## Design

Each configuration runs twice in separate Python processes, first the original CLI, then a one-line change. Every process writes to its own previously nonexistent output directory. A non-auto solver with automatic relaxation can advance to a window it never tries, return without a matrix and leave the process exit status at zero. The change re-raises the last failure while preserving the auto solver's existing early exit on infeasibility. This study covers the sequential non-auto path only.

The first 14 configurations have an eight-second **per-window** solver limit. Their expected outcomes follow from the inputs. Two additional deadline probes use limits of zero and one second per window. They are reported separately because host load and solver versions may affect their traces. Each case uses one seed, 1729, with one HiGHS thread, one placement window at a time and one benchmark process at a time. The runner caps common BLAS and OpenMP thread counts at one.

For **v** nodes, **k** nodes per group and **r** groups per node, each node has exactly **r(k−1)** peer incidences. The target count per pair is **q = ceil(r(k−1)/(v−1))**. A window **a:b** permits **max(0,q−a)** through **q+b** co-occurrences per pair. There are at most **2q** sequential attempts.

- **Exhaustion.** In case 1, each of five nodes occurs in two groups of size two. Two peer incidences cannot cover all four peers. The first two windows both require at least one co-occurrence with every peer. Widening only the upper bound cannot help. Four other inputs exercise the same obstruction.
- **Recovery.** In case 3, four nodes have degree four with group size two. Each node would need six peer incidences to meet the first two lower bounds, but has four. At window 1:1 a complete graph plus a repeated perfect matching works. Case 12 uses five nodes and degree six, where a complete graph plus a cycle works. These retries do not rely on hitting a time limit.
- **Controls.** Five inputs allow a solution on the first attempt. Two infeasible inputs disable automatic relaxation to test immediate error propagation.

Every fresh matrix is loaded inside the runner and checked independently for valid one-based node and group identifiers, exactly v × r incidences, degree r at each node, k members per group and all pairwise bounds at the successful window. Only output from the pinned subprocess is read. The CSV retains count and range information. No pickle files are distributed.

## Reproduce

Check the archived rows with Python 3.12 and the standard library from this folder.

```sh
python -B verify.py results.csv
```

The checker validates the case schedule, trace lengths, bounds, exit codes, exception types, matrix counts and reported ranges. It prints the JSON summary. Only a full solver rerun checks individual matrix entries.

Use a fresh Python 3.12 environment with the dependencies in the [upstream placement project](https://github.com/deepseek-ai/3FS/blob/758fbc42a3d6b78550af5bb85ad51e9e8cbf70e3/deploy/data_placement/pyproject.toml). Example with Git and pip in a disposable environment, from this folder:

```sh
git init upstream
git -C upstream fetch --depth=1 https://github.com/deepseek-ai/3FS.git 758fbc42a3d6b78550af5bb85ad51e9e8cbf70e3
git -C upstream rev-parse FETCH_HEAD:deploy/data_placement
python -m pip install highspy==1.14.0 pyomo==6.8.0 pulp==3.3.2 loguru==0.8.0 numpy==2.5.5 pandas==2.3.3 plotly==7.2.0 psutil==7.2.2
python -B benchmark.py upstream --out rerun.csv
python -B verify.py rerun.csv
```

The initial runs used Windows, CPython 3.12.4 and the versions above from an existing isolated dependency directory via the optional --deps argument. A fresh online dependency installation was not tested. The runner itself operates offline. It archives the exact placement tree **0e20ad811558908f07c62867901b14aaf7359780** from the supplied local Git repository. This tree is identical at [758fbc42](https://github.com/deepseek-ai/3FS/tree/758fbc42a3d6b78550af5bb85ad51e9e8cbf70e3/deploy/data_placement) and the earlier local source snapshot a17ef08a. The archived subtree excludes uncommitted edits. No upstream checkout or external patch file is required after fetching the Git objects.

The runner contains the original and replacement conditions for [the terminal failure branch](https://github.com/deepseek-ai/3FS/blob/758fbc42a3d6b78550af5bb85ad51e9e8cbf70e3/deploy/data_placement/src/model/data_placement.py#L225-L236). It verifies the SHA-256 of the source before and after substitution. The change is applied only to the temporary copy. [Upstream MIT notice](NOTICE-3FS.txt).

For a direct single-case comparison, run this command separately in each version of deploy/data_placement, using a new output directory on every invocation.

```sh
python -B -m src.model.data_placement -solver appsi_highs -type EC -v 5 -k 2 -r 2 -lb 0 -ub 0 -j 1 -par 1 -T 8 -seed 1729 -o fresh-output -relax
```

## Reading the records

Each row is one CLI invocation. The **trace** records I for infeasible, T for timeout without a usable result, S for a completed solve with a matrix and F for a time-limited feasible incumbent. The **bounds** column lists the relaxation values for each attempt. A blank pair range means no matrix was written. The **exception** field records only terminal exceptions seen in the CLI traceback. The original can log an error and still return zero. The **seconds_per_window** value is a solver option, not elapsed process time.

All inputs are constructed diagnostics. No production data, cluster, GPU, CBC run, parallel portfolio, prior output reuse or full upstream test suite is part of these counts. The proposed change leaves existing files alone. Callers should check process status before consuming a reused output directory. The two hosts agreed on the deadline probes. Other machines may differ.
