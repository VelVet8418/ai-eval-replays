# Explicit layouts for 374 first windows

[layouts.jsonl](layouts.jsonl) contains one complete grouping per line. Each record gives the disk count v, group width k and an array of groups. Disk labels start at zero. Each group is sorted and contains distinct disks. Groups are lexicographically sorted. Repeated groups count as separate slots.

Run the independent [checker](layouts.py) with Python 3.10 or later beside [initial.csv](initial.csv) and the archive.

~~~sh
python -I -B -S layouts.py
~~~

The checker reconstructs the entire grid of 465 windows. For each (v,k), it takes the smallest positive degree r with k dividing vr and r(k−1) ≥ v−1. Then b = vr/k, U = ceil(r(k−1)/(v−1)) and L = U−1. It checks those parameters against the CSV and verifies that the 374 archived keys are unique and belong to the 393 windows left open by the rectangle precheck.

Each disk receives one bit per group slot. Counting set bits verifies its degree. Counting set bits in the intersection of two masks verifies their overlap lies between L and U inclusive. The replay checks **14,637 group slots, 8,168 disk degrees and 95,490 unordered disk pairs**. The archive SHA-256 after normalizing CRLF to LF is included in the checker.

To inspect the 30-disk, width-five grouping, run this Python snippet in the same directory.

~~~python
import json
from pathlib import Path

with Path("layouts.jsonl").open(encoding="utf-8") as f:
    record = next(x for x in map(json.loads, f) if (x["v"], x["k"]) == (30, 5))
print(*record["groups"], sep="\n")
~~~

The records include direct combinatorial constructions, cyclic and multi-orbit developments, complements and results from group exchanges. Verification requires no search seeds, solver or server access. A certificate establishes existence for the stated binary incidence constraints only. It gives no runtime guarantee or production placement recommendation.

The output field open_without_layout counts 19 windows left open by the rectangle precheck and absent from this archive. Absence alone proves nothing. Their exclusions use separate arguments, including the [cycle test](CYCLES.md) and the [matching argument](THIRTY.md).

## Construct the 30-disk example without the archive

Use two layers of 15 disks. Translate these three seeds by the same offset in both layers. Add three residue classes inside the first layer. This gives 48 groups, degree eight, 390 pairs sharing one group and 45 sharing two. [classify.py](classify.py) compares the result with the archived grouping.

~~~python
seeds = [[0, 15, 16, 18, 22], [0, 1, 4, 24, 29], [0, 2, 7, 28, 19]]
groups = [sorted(15*(d//15) + (d+i)%15 for d in base)
          for base in seeds for i in range(15)]
groups.extend(list(range(i, 15, 3)) for i in range(3))
print(sorted(groups))
~~~

For all 374 cases the [native replay](native.py) maps the first group onto disk labels 1 through k. Keeping this group first and placing the remaining groups containing disk 1 ahead of the others also fixes the first r slots for disk 1. This satisfies the two symmetry options simultaneously. These relabellings preserve every peer count up to permutation.
