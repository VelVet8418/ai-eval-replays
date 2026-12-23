# Twelve exclusions from cycle decompositions

Run the following with Python 3.10 or later beside [initial.csv](initial.csv).

~~~sh
python -I -B -S cycles.py
~~~

The [checker](cycles.py) uses only integer arithmetic. It tests a necessary condition on one row from each cycle length. Failure rules out the whole decomposition. A surviving decomposition still needs an actual layout. This offline argument adds no solver calls to the patch measurements.

| Disks v | Width k | Complement width | Usual overlap c | Change s | Single-cycle words tested | Multi-cycle partitions |
|---:|---:|---:|---:|---:|---:|---:|
| 17 | 6 | 11 | 2 | −1 | 100 | 24 |
| 23 | 7 | 16 | 2 | −1 | 1,260 | 87 |
| 23 | 10 | 13 | 4 | +1 | 2,560 | 87 |
| 29 | 6 | 23 | 1 | +1 | 2,040 | 272 |
| 29 | 11 | 18 | 4 | −1 | 61,152 | 272 |
| 31 | 14 | 17 | 6 | +1 | 300,748 | 390 |
| **Total** | | | | | **367,860** | **1,132** |

For all six rows the output has single=false and survivors=[]. Complementing the binary matrix changes width and degree to v−k and adds v−2k to each pair overlap. The checker verifies both bounds and dimensions of the complementary windows. Thus exclusion works in both directions. Six other small-side windows pass at least one decomposition, providing positive controls with [explicit layouts](LAYOUTS.md).

## Why both sides have the same cycles

Let X be the disk-by-group incidence matrix, square with every row and column sum k. Each disk has total overlap k(k−1) with other disks. The two adjacent bounds and this sum force exactly two peers at c+s and all others at c, with s equal to 1 or −1.

Sum binomial(overlap, 2) over unordered disk pairs. The same sum over group pairs counts exactly the same all-one rectangles. Each group has total overlap k(k−1) with other groups. For a fixed integer sum the binomial sum is minimal exactly when the entries differ by at most one, since moving a unit from a larger entry to one at least two smaller strictly decreases it. The disk side attains this minimum in every row, counting pairs twice. Equality forces each group to attain it too.

Consequently the exceptional pairs form simple degree-two graphs A and B on disks and groups, respectively. They are disjoint unions of cycles of lengths at least three. With J the all-ones matrix,

    XXᵀ = (k−c)I + cJ + sA
    XᵀX = (k−c)I + cJ + sB
    AX = XB.

The last identity follows by associativity and the constant sums. In every tested case k−c > 2 and c ≥ 0. The eigenvalues of A are in [−2,2], so XXᵀ is positive definite. Hence X is invertible and A and B are similar.

Define T₀ = 2I, T₁ = A and Tₕ₊₁ = A Tₕ − Tₕ₋₁. Orient every cycle and let P be the resulting permutation. Then Tₕ = Pʰ + P⁻ʰ by induction. Its trace is twice the sum of the lengths of all cycles whose lengths divide h. Taking h from 3 to v recovers the number of cycles of each length by subtracting the contributions of shorter divisors. Similarity gives equal traces for B and thus identical length multisets.

## The row test

Fix a row on an m-cycle. On a column cycle of length n write its entries as a binary circular word x. Since Tₘ(A)X = XTₘ(B), twice x equals the sum of x shifted by m and by −m. Each bit must match both shifts. Thus x repeats a word of length g = gcd(m,n), and its weight t is a multiple of n/g.

For each lag h, take the diagonal entry of Tₕ(A)XXᵀ = XTₕ(B)Xᵀ at this row and divide by two. The right side sums the circular autocorrelations of the column words, where a correlation counts positions occupied by a one both before and after shifting. The left side is k at zero, c+s at ±1 modulo m, and c at all other lags modulo m. Symmetry reduces the nonzero lags to 1 through floor(m/2).

For each partition of v into at least two cycles the checker tries each distinct m. It enumerates weights summing to k, sorting weights on equally sized segments since their order is immaterial. When g < m the whole segment repeats at lag g, so t cannot exceed the target there. Each nonempty period can rotate to put a one first without changing its correlations. The checker enumerates all such periods and tries sums of their correlation vectors, discarding any partial sum exceeding a target. If even one m has no possible row, the partition fails.

## The single cycle

Here one circular word of length v and weight k must have the required correlations. No assumption about other rows being translates is needed. Its lag-one correlation gives u = k−c−s runs of ones and equally many runs of zeros. At lag two the correlation is

    k − 2u + number of singleton one-runs + number of singleton zero-runs.

A one-run of length a contributes max(0,a−2) internally, and every singleton zero-run contributes one crossing. The expression must equal c. The checker enumerates positive compositions of k and v−k into u parts with this constraint. Rotation and reflection allow the lexicographically smallest ordering among shifts and reversals of the one-run vector. Every compatible zero-run composition is retained. The table counts the resulting words tested at lags 3 through floor(v/2), without claiming distinct symmetry classes.

## A useful failure of the converse

At (12,5) three length-four cycles pass the necessary row test. The word 1100 | 1010 | 1000 has weight five and its correlations at lags one and two are one and two. Yet this decomposition cannot support the whole matrix. Its row Gram matrix would be 3I + 2J − A. Each length-four cycle has eigenvalues 2, 0, 0 and −2. The determinant of 3I − A is 45³ and the all-ones eigenvalue changes from one to 25 on adding 2J. Thus the required determinant 25 × 45³ is a nonsquare. Four length-three cycles do occur in the actual [layout](layouts.jsonl) for the same window.

## Independent enumeration

The [second multi-cycle implementation](cross_rows.py) forms partitions by an iterative sum table and tries all bit masks for each segment period it needs. It works with residuals at **every** nonzero lag. It keeps the three known multi-cycle controls for (12,5), (28,11) and (30,8) and excludes all 1,132 negative partitions. A segment beyond its supported period causes an explicit error. It never treats an unsupported segment as a failed row.

The separate [C++ sweep](single.cpp) fixes only a leading one by rotation. It visits all C(v−1,k−1) remaining subsets, without using the run formulas. Across the six rows in the table, **133,557,641** candidate words produced zero matches. Across all twelve small-side cases it visited 143,590,040 words. Three of the six feasible controls need more than one cycle. Their lack of a single-cycle word must never exclude the full window. The [saved counts](single.json) include all cases.

To repeat with GCC and Python, run the following in this directory. The source uses the GCC popcount builtin. The optional hardware popcount flag used in the recorded run can be omitted.

~~~sh
g++ -O3 -std=c++17 single.cpp -o single
python -I -B -S cross_rows.py
~~~

Then use this Python snippet. It checks both the enumeration size and the observed number of surviving words.

~~~python
import json, pathlib, runpy, subprocess
cases = list(runpy.run_path("cycles.py")["cases"]())
rows = json.loads(pathlib.Path("single.json").read_bytes())["rows"]
for args, expected in zip(cases, rows, strict=True):
    observed = subprocess.check_output(["./single", *map(str, args)])
    assert list(map(int, observed.split())) == expected
~~~
