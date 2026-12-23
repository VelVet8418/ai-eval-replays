# Keep 3FS heuristic bounds in sync with the returned Pyomo model

[简体中文](README.zh-CN.md) · [Candidate and tests](bounds.patch) · [Results](checks.json) · [3FS notice](../NOTICE-3FS.txt)

**`validate_incidence` can return an instance that passes `check_solution` but violates its own Pyomo constraints.** With eight disks and groups of four, disks 1 and 4 share three groups. The heuristic correctly increases the allowed maximum to three. The Pyomo row still says two.

This is an independent proposal against [3FS commit 721c286](https://github.com/deepseek-ai/3FS/tree/721c286b1c0ae99b7d2540bf40e2f954514ea707/deploy/data_placement). It has not been submitted upstream. It changes how an existing heuristic assignment is represented after validation. It does not change the search or establish that a saved placement was invalid.

## Two small reproductions

Run from `deploy/data_placement` with the project's Python dependencies. Neither example starts an external solver.

```python
from src.model.data_placement import DataPlacementModel as Model

groups = [(1,2,3,4), (1,4,5,7), (1,4,6,8),
          (2,5,6,7), (2,3,5,8), (3,6,7,8)]
inc = {(d,j): True for j,g in enumerate(groups, 1) for d in g}
m = Model("EC", 8, 4)
x = m.validate_incidence(inc, "fixture")
print(m.check_solution(x), x.peer_recovery_traffic_upper_bound_eqn[1,4].ub)

m = Model("EC", 5, 3, num_targets_per_disk=3, relax_lb=0)
x = m.solve("auto", threads=1, timelimit=1)
print(m.check_solution(x), x.peer_recovery_traffic_lower_bound_eqn[1,3].lb)
```

| Path | Traffic (ordered total, min, max) on both trees | Original row | Patched row |
|---|---|---|---|
| Supplied layout, default EC parameters, r = 3, six groups | (72, 1, 3) | upper 2 | upper 3 |
| Automatic cyclic solver, **explicit** r = 3 and initial lower relaxation 0 | (30, 1, 2) | lower 2 | lower 1 |

The second example has five pairs occurring once and five occurring twice. Five lower rows fail on the original tree. This separate example exercises `solve("auto")` directly. The grid below supplies placements to `validate_incidence`.

## Why a row can go stale

The model builds numeric bounds into a Pyomo `ConcreteModel`. Fitting a heuristic result can then change `relax_lb` and `relax_ub` on the Python object. The checker uses the new settings. Existing rows keep the old numbers. The candidate updates those rows in place, reuses their traffic expressions and also checks a cached cyclic instance when a window is restored without further widening.

A balanced incomplete block design (BIBD) can switch between an equality and an upper bound. The candidate adds or removes the separate lower component as appropriate, respects disabled lower bounds and leaves the quadratic objective path without peer-bound rows.

## What the counts mean

One EC layout per (v, k) for 3 ≤ v ≤ 32 and 2 ≤ k < v. The default degree r is the first integer from 1 through 99 with k dividing vr and r(k−1) ≥ v−1. The initial relaxations are (1, 0). The fixtures combine [374 first-window layouts](../intersections/layouts.jsonl) with [91 later layouts](../intersections/retries/later.jsonl). This deliberately covers difficult cases. The fraction affected is specific to these fixtures.

| Per formulation, per host | Original | Candidate |
|---|---:|---:|
| Layouts with a violated row | 91 / 465 | 0 / 465 |
| Below lower bound | 2,328 | 0 |
| Above upper bound | 3,446 | 0 |
| Violating unordered disk pairs across layouts | 5,774 / 122,760 | 0 / 122,760 |

61 layouts violated only the upper bound and 30 violated both sides. The same 5,774 violations recur with product and linearized expressions and on both hosts. Count them once. The replay evaluates 271,769 active rows for products and 15,163,667 for linearization per tree and host. It preserves the seeded incidence and checks 25,784 fixed cells per formulation. The [raw grid](grid.json) stores each row as [v, k, product results, linearized results]. The field order is in [checks.json](checks.json).

**Separate label issue.** The grid reorders each fixture before seeding so its first row and column agree with the symmetry settings. It verifies that prepared ordering. With both symmetry flags and an unmodified five-disk cyclic candidate, 5 of 9 fixed values differ from their initial values. Heuristic seeding preserves the candidate's labels. Relabeling disks without updating switch metadata can violate a topology cap. [Probe and scope](symmetry/REVIEW.md). This candidate leaves labels untouched.

## Verify or rerun

From this directory in a full checkout of this repository, run `python -I -B -S -X utf8 verify.py` with Python 3.10+ and assertions enabled. This checks saved hashes and reconstructs expected counts from memberships using the standard library. It does not execute Pyomo.

For a live replay, use a clean 3FS clone at the linked commit. Set `BASE` to its absolute root and `FIXED` to a new absolute worktree path. Use a POSIX shell here and activate the placement environment first. Recorded versions were Python 3.12.4, Pyomo 6.8.0, pytest 8.2.1 and HiGHS 1.14.0.

```sh
git -C "$BASE" worktree add --detach "$FIXED" 721c286b1c0ae99b7d2540bf40e2f954514ea707
git -C "$FIXED" apply --check "$PWD/bounds.patch"
git -C "$FIXED" apply "$PWD/bounds.patch"
(cd "$FIXED/deploy/data_placement" && python -m unittest discover -s tests -p test_heuristic_bounds.py)
python -B -X utf8 compare.py "$FIXED"
python -B -X utf8 symmetry/probe.py "$BASE"
```

[compare.py](compare.py) checks 60,380 active rows against fresh model bounds in 326 comparisons. These comprise 128 manual validations, 192 cached transitions, two automatic solves and four internal partial-use checks. For unused targets both public routes reject the four inputs before fitting. The internal checks give no new support for such layouts.

For the full grid use four new output files. Each part also repeats the small automatic example. These repetitions are excluded from the 465 cases.

```sh
for i in 0 1
do
  python -B -X utf8 replay.py "$BASE" base --parts 2 --part "$i" > "base-$i.json"
  python -B -X utf8 replay.py "$FIXED" fixed --parts 2 --part "$i" > "fixed-$i.json"
done
python -c 'import json,pathlib; load=lambda p:json.loads(pathlib.Path(p).read_bytes()); assert [load(f"{a}-{i}.json") for i in (0,1) for a in ("base","fixed")] == load("grid.json"); print("grid OK")'
```

The six new unittest methods produced 20 failures counting subtests on the original source with the test file copied over. They passed on the candidate. From each tree's `deploy/data_placement`, `python -m pytest -q tests` passed 91 tests on the clean Linux baseline and 97 with the patch. Windows excluded `tests/test_blocksdesign_r.py` on both runs and passed 90 and 96 respectively. Use the upstream suite prerequisites for that step. No cluster or performance claims follow from these checks.
