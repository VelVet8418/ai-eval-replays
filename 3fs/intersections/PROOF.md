# Can two disks share too many pairs of groups?

For eight disks and groups of four, the pinned EC parameter search picks three groups per disk. Its first window requires each disk pair to share one or two groups. The peer-count test permits that range. **Counting rectangles proves the window impossible.** Widening the upper bound to three admits a verified layout.

[Independent checker](rectangles.py) · [Small enumeration](small.csv) · [Initial windows](initial.csv) · [Witnesses and limits](certificates.json)

## Counting proof

Let the binary incidence matrix have v disks, b group slots, row sum r and column sum k, with vr = bk. Write C(x) = x(x−1)/2. Each disk's shared-group counts across its v−1 peers sum to S = r(k−1). With hard integer bounds L and U, reject if S lies outside [(v−1)L, (v−1)U]. The lower endpoint gives the existing floor check.

Count rectangles of four ones, choosing two disks and two group slots. Count each rectangle twice on each side.

* **From the groups.** Fix a group. Its overlaps with the other b−1 groups sum to k(r−1). Moving one unit from a larger overlap to a smaller one reduces the sum of C(overlap) whenever the gap exceeds one. Write h,t = divmod(k(r−1), b−1). The minimum contribution is A = (b−1)C(h) + th.
* **From the disks.** Fix a disk. Start all v−1 peer counts at L. Concentrating the remaining units up to U maximizes the sum of C(count), since each next increment costs the current count. Write w,z = divmod(S−(v−1)L, U−L), or set both to zero when U = L. The maximum is M = (v−1−w)C(L) + wC(U) + Lz + C(z). The last two terms allow one partly filled peer.

Thus **reject only when bA > vM** after the endpoint checks. The comparison takes a constant number of integer operations. An open window still needs a solution.

| v, k, r | b | L to U | bA | vM | Evidence |
| --- | ---: | ---: | ---: | ---: | --- |
| 8, 4, 2 | 4 | 0 to 1 | 4 | 0 | Impossible even with floor zero |
| 8, 4, 3 | 6 | 1 to 2 | 18 | 16 | Impossible at the automatic degree |
| 10, 5, 3 | 6 | 1 to 2 | 30 | 30 | Feasible at equality |
| 22, 7, 7 | 22 | 1 to 2 | 462 | 462 | Impossible by a separate argument |

In the last row, every pair must attain two because S = 21 × 2. For the square incidence matrix X this forces XXᵀ = 5I + 2J, where J is all ones. Its determinant is 49 × 5²¹, which cannot be the square of an integer determinant. This counterexample limits the test.

## Source boundaries

The [pinned constructor](https://github.com/deepseek-ai/3FS/blob/484f321937d1bb0f50d278e30967e8fb473f1c4f/deploy/data_placement/src/model/data_placement.py#L45-L174) uses the first degree from 1 through 99 satisfying divisibility and S ≥ v−1 when EC uses default min_r, no explicit degree and no BIBD request. This search resets b. An explicit degree can instead leave unused targets.

Use the [built constraints](https://github.com/deepseek-ai/3FS/blob/484f321937d1bb0f50d278e30967e8fb473f1c4f/deploy/data_placement/src/model/data_placement.py#L412-L556) for each current window. With both hard bounds active, use the builder's q = ceil(S/(v−1)), L = max(0,q−lb), U = min(r,q+ub). The linearized shared indicators equal binary products at integer solutions. The linear gap objective retains both bounds. Limit a first integration to explicit CBC or HiGHS dispatch after resolution, EC, full allocation, integer parameters, b ≥ 2 and 2 ≤ k < v. Skip missing or inactive bounds, quadratic mode, BIBD requests, CR and heuristic paths. Keep the existing solver retry schedule.

Two examples show why the scope matters. For (8,4,3), dropping the floor admits a layout with cap two. Explicit b = 5 instead of six permits degrees below three and omits the floor. The supplied five-group witness satisfies the cap, yet substituting exact degree three and floor one would falsely reject it.

## Recheck

Run locally with Python 3.10+ and the standard library.

~~~sh
python -I -B -S rectangles.py --check
~~~

The independent search covers 3 ≤ v ≤ 10, 2 ≤ k < v and 1 ≤ r ≤ v with integral b ≤ 6. It enumerates sorted disk membership masks with repetitions. Permuting group labels puts one disk in slots 0 through r−1, the smallest mask. Sorting disks then leaves that mask first. Pruning uses only remaining column capacity. These 7,273 representatives need not be unique up to all permutations. Every retained witness is checked again as explicit groups with zero-based disk labels.

Across 32 shapes and both relaxations independently in {0,1,2}, the floor rejects 81 of 288 windows and rectangles reject five more. The other 202 have witnesses. Distinct windows can impose identical bounds. Separately, varying v from 3 through 32 and k from 2 through v−1 gives 465 automatic-degree initial windows with lb = 1 and ub = 0. The floor rejects none, rectangles reject 72 and 393 remain open. These selected shapes give no workload rate or speed estimate. No solver is used here.
