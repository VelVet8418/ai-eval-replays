# What happens to fixed cells when a 3FS layout is relabeled?

[中文](README.zh-CN.md) · [Recorded rows and timings](results.json) · [Offline check](verify.py) · [Native driver](replay.py) · [3FS license](../../NOTICE-3FS.txt)

With both symmetry flags on, the returned heuristic model preserved the supplied disk and group IDs on **all 1,800 distinct labeled matrices** tested. Its first row and column stayed fixed. The values at those positions reflected the supplied layout, even when a freshly built search model would fix them differently.

This extends the [five-disk example](../../bounds/symmetry/REVIEW.md) to the [three changes applied together](../). We used the product formulation of EC, no external solver, and one layout for each of 465 parameter pairs. The evidence is about this combination and these inputs. A changed fixed value alone does not show an invalid placement.

## Four ways to number the same groups

The reference order puts the members of the first group first, and then puts groups containing the first disk first, preserving the order within each group of columns. The other three orders reverse disk IDs, group IDs, or both. The comparison covers all fixed cells in the first row and column, counting the corner once.

| Order | Cases with a changed fixed value | Changed cells out of 25,784 |
| --- | ---: | ---: |
| Reference | 0 / 465 | 0 |
| Disk IDs reversed | 465 / 465 | 9,685 |
| Group IDs reversed | 465 / 465 | 9,847 |
| Both reversed | 435 / 465 | 6,323 |

The 1,860 inputs contain 60 repetitions. In the 30 cases with group size one less than the disk count, reversing both axes reproduces the original matrix, and reversing either axis produces the same alternative. The other 435 cases have four distinct matrices each. The [offline checker](verify.py) reconstructs all four dense matrices from the two layout files. The native driver uses sparse membership dictionaries.

For each supplied layout the driver records the fresh model's fixed positions and values, validates the layout, checks membership and scores, and evaluates every active constraint. Each pass covers 271,769 active rows. None failed. The data retain one set of 465 records for each order as `[disks, group_size, active_rows, fixed_cells, changed_cells]`. The driver checked equality against that set at each subsequent worker count. It saved four sets and 16 timings. The 7,440 checks include repetitions.

Keep disk and group IDs when interpreting an existing layout. The [switch example](../../bounds/symmetry/REVIEW.md) shows how changing labels without their topology metadata can change a switch-cap check. This replay leaves the upstream code and #539 untouched.

## Time to check a batch of 465 layouts

| Worker limit | Median elapsed s | Observed range s | Mean cores | Median paired ratio |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 120.059 | 112.503–135.130 | 0.89 | 1.00× |
| 2 | 64.621 | 58.718–72.541 | 1.67 | 1.93× |
| 4 | 39.920 | 32.026–45.476 | 2.79 | 3.16× |
| 6 | 26.783 | 24.843–34.433 | 3.94 | 4.38× |

Each row summarizes four batches on shared Linux CPUs. Each batch uses the same 12 shards. The four orders used worker limits `1,2,6,4`, `2,4,1,6`, `4,6,2,1` and `6,1,4,2`. Each limit occurs once in each position. The measurements include child startup, imports, two model builds per case, validation, checks and process teardown. Applying the patches and writing the final record fall outside the clock.

For each order we divided the single-worker wall time by the wall time for that worker limit, then took the median. Mean cores equal total child CPU time divided by total wall time. The [record](results.json) gives nanoseconds of elapsed time and microseconds of child CPU time. Other jobs varied during the run. These numbers apply to scheduling this batch of independent checks. They cannot establish a speedup for solving one model, validating one layout, or recovering a cluster.

## Reproduce

In this directory, use Python 3.10+ for the offline checks.

~~~sh
python -I -B -S -X utf8 verify.py
python -I -B -S -X utf8 test_results.py
~~~

For the native run, use a trusted [3FS checkout at 721c286b](https://github.com/deepseek-ai/3FS/tree/721c286b1c0ae99b7d2540bf40e2f954514ea707/deploy/data_placement) and the [placement dependencies](../README.md). We used Linux, Python 3.12.4, Pyomo 6.8.0, one thread per numerical library, and a nice value of 18. Replace `BASE` with the checkout path. Choose a new output file. The driver builds a disposable copy and briefly runs up to six workers.

~~~sh
MALLOC_ARENA_MAX=2 nice -n 18 python -I -B -X utf8 replay.py BASE ../.. --output my-run.json
python -I -B -S -X utf8 verify.py --native my-run.json
~~~

Local output includes timestamps and host activity counters. The published record retains only the check results, script digest, shard count and workload timings. The offline checker recomputes the labeling and timing summaries. It cannot infer native execution or observed durations from the layouts alone.
