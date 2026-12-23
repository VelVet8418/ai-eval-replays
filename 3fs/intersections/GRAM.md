# Four more impossible first windows

The rectangle check leaves 393 of the 465 initial EC windows undecided. The [additional offline check](gram.py) rules out four of those, including the 22-disk example in [the counting proof](PROOF.md). It leaves 389 undecided. This check is separate from the patch and solver measurements.

Let X be the v by b binary incidence matrix, with row sum r and column sum k. Its Gram matrix G = XXᵀ has diagonal r and constant row sum kr. For these first windows, the only permitted off-diagonal values are L and U = L+1. In each row exactly d = r(k−1) − L(v−1) peers attain U.

* If d is 0 or v−1, every pair has the same count c. Then G = (r−c)I + cJ, where J is all ones. Its eigenvalues are kr once and r−c another v−1 times.
* If d is 1 or v−2, each disk has exactly one exceptional peer. Symmetry pairs the disks in a perfect matching. With c the usual count and s the exceptional count minus c, G = (r−c)I + cJ + sP, where P swaps the matched disks. The all-ones vector gives kr. Among vectors orthogonal to it, those constant within each pair give r−c+s with multiplicity v/2−1. Those opposite within each pair give r−c−s with multiplicity v/2.

For square X, the determinant of G must equal the integer square det(X)². Multiplying the eigenvalues gives four contradictions. Each product contains an odd power of five.

| v | k = r | L to U | d | Forced determinant |
|---:|---:|---:|---:|---|
| 20 | 5 | 1 to 2 | 1 | 25 × 5⁹ × 3¹⁰ |
| 22 | 7 | 1 to 2 | 21 | 49 × 5²¹ |
| 22 | 15 | 9 to 10 | 21 | 225 × 5²¹ |
| 22 | 17 | 12 to 13 | 20 | 289 × 3¹⁰ × 5¹¹ |

Run `python -I -B -S gram.py` beside [initial.csv](initial.csv) after checking the recorded tables. Of the 393 windows, 99 have uniform counts and 29 have a matching. All 128 satisfy the necessary rank bound rank(G) ≤ b. The determinant test applies only when b = v. The other 265 windows are outside these two patterns. No feasibility, speed or production frequency follows from the remaining count.
