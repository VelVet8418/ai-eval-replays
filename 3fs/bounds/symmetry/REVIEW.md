# Heuristic labels and Pyomo symmetry pins

**Disposition.** Keep this separate from the fitted bounds change. The example shows a discrepancy between a new solver model's symmetry pins and a seeded heuristic instance. It gives no evidence of a bad placement or an upstream solver failure. Clarify the intended scope of the symmetry flags before proposing a change to the returned object. No production patch is included.

## Reproduce

Use the Python dependencies of [3FS data placement at 721c286](https://github.com/deepseek-ai/3FS/tree/721c286b1c0ae99b7d2540bf40e2f954514ea707/deploy/data_placement). Run `python -B -X utf8 probe.py PATH_TO_TREE` with a trusted clean checkout or its data placement directory. The probe checks the main model source hash, imports the remaining modules from that checkout and uses no external solver. [Saved output](result.json) lists each changed entry as [disk, group, initial value, seeded value].

Minimal Python example after importing `DataPlacementModel` from `src.model.data_placement`:

```python
m = DataPlacementModel("EC", 5, 3, num_targets_per_disk=3,
                       break_disk_symmetry=True, break_group_symmetry=True)
before = m.build_model(feasibility_model=True)
after = m.solve("auto", threads=1, timelimit=1)
assert before.disk_used_by_group[1, 1].fixed and before.disk_used_by_group[1, 1].value == 1
assert after.disk_used_by_group[1, 1].fixed and after.disk_used_by_group[1, 1].value == 0
assert m.check_solution(after) == (30, 1, 2)
```

## Observations

The CLI categorizes these flags under Pyomo model options and passes them to heuristic paths as well. The probe uses the real CLI parser and model constructor, then invokes the public automatic solver. For this symmetric EC case it chooses the deterministic cyclic construction. The default relaxation window is sufficient, so the result is independent of wider bounds.

| CLI option | Initial fixed cells | Changed fixed values | Returned membership count |
| --- | ---: | ---: | ---: |
| None | 0 | 0 | 15 |
| -symd | 5 | 2 | 15 |
| -symg | 5 | 4 | 15 |
| -sym | 9 | 5 | 15 |

Product and linearized models gave identical counts. With both switches, (1,1), (2,1) went from 1 to 0, while (1,4), (4,1), (5,1) went from 0 to 1. A fresh build still sets the original values. The tests exercise all eight combinations and repeat each automatic solve to confirm the same cached object and incidence. A second route via `validate_incidence` preserves the supplied dictionary and returns precisely its labels.

In `data_placement.py`, `build_model` fixes the first row and/or column to choose a representative for symmetric search. Both `validate_incidence` and `placement/strategies/cyclic.py::build_circulant_instance` then call `_seed_from_incidence`, which assigns every entry's value. Fixed status is retained, so each such cell is now fixed at the seeded value. There is no separate equality row for its former value. The checker compares peer traffic. Fresh solver models still get the original pins. Neither the no-op repeat nor a direct validation required an external backend.

## Consequences of changing labels

* A caller can supply disk and group IDs. Relabeling either dimension changes the returned incidence, saved ID pairs and potentially downstream references. A group permutation alone cannot place a particular set of k disks first unless that set already occurs. In the five-disk example, group 1 membership and disk 1 membership cannot both keep their original labels and satisfy the two initial pins.
* `tabu_sw.run` first sorts disks stably by switch. It validates that incidence, checks switch caps and saves the incidence together with switch ranges, assignment and new-to-old mapping. It ignores the returned Pyomo object. Renaming only inside the validator can therefore make the validated object differ from the saved data. Renaming only the saved incidence can break real topology constraints.
* The six-disk probe injects the search candidate and intercepts the output writer. It runs the real switch ordering, incidence validation, metadata generation and topology checks. Switches own {1,2}, {3,4}, {5,6} with a one-disk cap per group. Groups {1,3}, {2,5}, {4,6} are legal. Swapping labels 2 and 3 forces {1,2} into group 1. The peer histogram stays identical, but the original assignment now exceeds the cap by one. Remapping the switches removes that violation while invalidating the recorded contiguous ranges and identity map. This is a counterfactual, not a failure of current switch placement.
* The cyclic path reuses the same populated instance. In-place relabeling would change a caller's earlier result. Replacing that instance would alter identity and caching. Simply skipping writes to fixed cells can invalidate row or column counts and desynchronize the linearized auxiliaries. Unfixing cells changes what a caller can optimize on the returned instance.

## Suggested scope clarification

Possible wording for the solver guide if maintainers confirm the intended API:

> The symmetry options select a representative during Pyomo solver search. Heuristic validation preserves the candidate's disk and group IDs. In a populated heuristic instance, fixed cells on the first row or column hold the candidate's values. Build a fresh solver model to recover the original symmetry settings.

The experiment does not test arbitrary solver restarts, physical cluster behavior or all topology backends. The switch example controls its search result. All measurements concern this pinned source tree.
