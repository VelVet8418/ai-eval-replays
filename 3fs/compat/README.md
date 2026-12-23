# Do the three placement changes work together?

[中文](README.zh-CN.md) · [Test results](checks.json) · [Source and Git objects](source.json) · [3FS license](../NOTICE-3FS.txt)

Only [#539](https://github.com/deepseek-ai/3FS/pull/539) was submitted to 3FS. This test combines the [terminal retry fix](../relax.patch) with two independent local changes, [updating fitted constraints](../bounds/) and [counting peers](../traffic/). The latter two are not part of that PR. The combination excludes experimental prechecks.

Each platform started with the same 55 files under `deploy/data_placement` at [721c286b](https://github.com/deepseek-ai/3FS/tree/721c286b1c0ae99b7d2540bf40e2f954514ea707/deploy/data_placement). For each permutation a fresh temporary copy received three `git apply --check` calls and three real applications. The six orders produced the same 57 Git file objects. In the two orders starting with the terminal fix, the intermediate 55 objects also matched [the PR head](https://github.com/deepseek-ai/3FS/tree/484f321937d1bb0f50d278e30967e8fb473f1c4f/deploy/data_placement). The three changes affect five paths. Two modify different methods of the same file.

| Per platform | Linux | Windows |
|---|---:|---:|
| Orders with matching final contents | 6/6 | 6/6 |
| Pytest cases passed on the combined tree | 102 | 101 |
| Auto or validation checks, including six cache reuses | 10 | 10 |
| Active rows inspected in these small checks | 1,484 | 1,484 |
| Layouts matching the bounds-only results | 465/465 | 465/465 |
| Active grid constraints across two formulations | 15,435,436 | 15,435,436 |

We ran the suite and the grid once per platform after checking that all orders agree. Windows excludes `tests/test_blocksdesign_r.py`. The [small checks](probe.py) also count exactly one read per cell on a direct traffic call, 296 reads across ten calls. For each [grid case](../bounds/grid.json) we compare the membership, scores, relaxation settings, fitted bounds, active rows, variables, fixed positions and violations. The 271,769 product rows and 15,163,667 linearized rows showed zero violations. These are checks of supplied assignments after relabeling for symmetry. They do not address the [separate labeling issue](../bounds/symmetry/REVIEW.md) or establish performance for a combined production installation.

## Reproduce

From this directory in the full lab, `python -I -B -S -X utf8 verify.py` checks the receipts and recomputes totals. For actual applications and reruns, use Git and a clean checkout at the linked base. Replace `BASE` with its absolute path. The first command needs only the standard library and Git. The rest need the 3FS placement test environment. Python 3.12.4, Pyomo 6.8.0, pytest 8.2.1 and HiGHS 1.14.0 were used.

~~~sh
python -I -B -S -X utf8 replay.py BASE orders
python -B -X utf8 replay.py BASE tests
python -B -X utf8 replay.py BASE grid0
python -B -X utf8 replay.py BASE grid1
~~~

The two shards handle alternating layouts, 233 and 232. The first line of the archived `probe.py` names an earlier independent driver, `combine.py`. Here `replay.py BASE tests` invokes the same probe directly. Each command prints a single JSON record and removes its temporary working copies. No branch or checkout is changed.
