# A fixed placement and the cost of linearization

The author of [3FS issue 95](https://github.com/deepseek-ai/3FS/issues/95) reported 127 nodes, a replication factor of five and a long HiGHS run. The issue gives approximate matrix statistics and omits the exact command, degree, flags and checkout. We use the same node count and width in a fully assigned feasibility model with both peer bounds active, no fixed variables and no BIBD restriction. All counts below refer to constraint bodies before export and presolve. A writer may encode a constant objective separately. We do not claim to have identified that specific solve.

## Count the equations

With v = 127, k = 5 and r = 35, the number of groups is b = vr/k = 889. Put N = vb = 112,903, P = v(v−1)/2 = 8,001 and A = Pb = 7,112,889.

| Quantity | Product formulation | Linearized formulation |
|---|---:|---:|
| Variables | N = 112,903 | N + A = 7,225,792 |
| Constraint rows | v + b + 2P = 17,018 | v + b + 2P + 3A = 21,355,685 |
| Linear terms in constraint bodies | 2N = 225,806 | 2N + 9A = 64,241,807 |
| Quadratic terms in constraint bodies | 2A = 14,225,778 | 0 |

Each membership cell appears once in its disk equation and once in its group equation. Each pair has both an upper and a lower row. In the linearized model, the same auxiliary y occurs in both peer rows, and the three product inequalities have respectively three, two and two nonzero coefficients. Thus there are nine linear terms per auxiliary across those five rows. At binary endpoints x and z the bounds x + z ≤ y + 1, y ≤ x, y ≤ z, 0 ≤ y ≤ 1 force y = xz. The legacy model declares y binary. The vnext snapshot uses a continuous variable in [0,1].

## Check a supplied assignment directly

Run the standard-library [scalar check](linear.py) from this directory with Python 3.10 or newer. An optional receipt can be supplied with a top-level runs array from the five product-model checks.

~~~sh
python -I -B -S -X utf8 linear.py
~~~

The program rotates the seven binary columns in [basis.json](basis.json), checks all 889 distinct groups and every disk degree, and visits 7,112,889 pair/group cells. It evaluates each set of three inequalities at the forced product. Exactly 8,890 auxiliary cells equal one. It separately counts undirected cyclic distances in the seven seeds. Each of the 63 distances occurs once except 2, 5, 18, 22, 34, 38 and 45, which occur twice. Every expanded pair count agrees with its distance. This computation uses no solver and does not build a 21-million-row Pyomo object.

Each disk must share 35 × 4 = 140 incidences with just 126 other disks. Thus no fully assigned layout of these dimensions can have raw overlap at most one. The total unordered overlap is 8,890 over 8,001 pairs. The sum of positive excesses above one must be at least 889. Our placement reaches this lower bound with 889 pairs of overlap two and 7,112 of overlap one. The excess bound does not imply a lower bound of 889 on the number of violating pairs for other placements.

The legacy CR first window enforces an unscaled upper bound of one but its solution checker divides pair counts by four. On this supplied assignment the checker accepts a range of 0.25 to 0.5, even though 889 upper rows fail. Raising the raw upper bound to two removes all violations. For vnext CR, degree 35 is explicit. Its automatic degree selection requires r ≥ 126 and vr divisible by five, with no eligible r in 1 through 99. On vnext the raw pair bound and the reported pair counts agree for this assignment. A static incidence check says nothing about deployed chain ordering, recovery throughput, solve time or optimal settings in a cluster.

## Small native controls for the formulas

With the same source paths and Python dependencies as [native.py](native.py), run [sizes.py](sizes.py) once per pinned checkout. The program uses Pyomo's standard representation to inspect every active constraint, with each coefficient counted in its own row.

~~~sh
python -I -B -X utf8 sizes.py "$LEGACY" legacy
python -I -B -X utf8 sizes.py "$VNEXT" vnext
~~~

For each version there are 55 shapes with 3 ≤ v ≤ 12 and 2 ≤ k < v. Both CR and EC use the same explicit degree, the smallest positive r with vr divisible by k and r(k−1) ≥ v−1. Both formulations were instantiated, giving 440 models across the two versions. All per-model counts matched. In a Windows run with Pyomo 6.8.0, each version gave these totals.

| Formulation | Models | Rows | Binary variables | Continuous variables | Linear terms | Quadratic terms |
|---|---:|---:|---:|---:|---:|---:|
| Legacy products | 110 | 10,952 | 13,406 | 0 | 26,812 | 122,668 |
| Legacy linearized | 110 | 194,954 | 74,740 | 0 | 578,818 | 0 |
| vnext products | 110 | 10,952 | 13,406 | 0 | 26,812 | 122,668 |
| vnext linearized | 110 | 194,954 | 13,406 | 61,334 | 578,818 | 0 |
