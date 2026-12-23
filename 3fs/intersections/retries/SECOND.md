# What survives one relaxation?

Run `python -I -B -S -X utf8 second.py` in this directory with the parent [classification table](../classifications.csv) in place. These checks exclude at least 24 of the 91 previously impossible first windows after raising the upper bound by one. No inference about the other 67 follows from this script. No solver timeout is used.

## Nineteen rectangle contradictions

For v disks and k disks per group use the same first admissible degree r and b = vr/k as in the first window. Set q = ceil(r(k−1)/(v−1)), L = q−1 and U = min(r,q+1). The checker evaluates [the rectangle inequality](../PROOF.md) independently. For n bounded integers from 0 to c with sum s, it conditions on the first integer x and adds x(x−1)/2 to each extremum for n−1 integers with sum s−x. This exhausts every integer profile without constructing a matrix.

Each group has b−1 overlaps summing to k(r−1), each at most k. This gives a lower bound on the doubled rectangle count. Each disk has v−1 overlaps summing to r(k−1) in [L,U]. Subtract L from each entry and write e = r(k−1)−L(v−1). Restore the constant (v−1)L(L−1)/2 + Le to the maximum for the shifted entries. Multiply by v to bound the same doubled count from above. The script lists the 19 strict contradictions.

## Two forced matchings

For (20,5) and (30,6), e = 1. Every disk has exactly one peer at L+1 and all others at L. Nobody can reach L+2. Hence every second-window solution would still solve the first window. The original [determinant argument](../GRAM.md) and [matching contradiction](../THIRTY.md) apply unchanged. The script checks the reduction and identifies the original evidence. It does not mechanically prove those two written arguments.

## Why 21 disks with groups of seven still fail

Each disk belongs to four groups out of twelve. Overlap with another disk lies between one and three. Each disk has excess 4 over the mandatory twenty incidences. If t peers have overlap three, 4−2t have overlap two. The disk contributes 3t + (4−2t) = 4+t to the doubled rectangle count, at most 6. Let D count disks with t below two. The total is at most 126−D.

There are 66 unordered pairs of groups. Their intersection sizes x sum to 21 times 6, or 126. For each x, the cost x(x−1)/2 equals x−1 plus (x−1)(x−2)/2. The latter term is nonnegative even at x = 0. Write T for the sum of those latter terms. The doubled count is 2(126−66+T) = 120+2T. Consequently D+2T ≤ 6.

Each disk with t = 2 shares two triples of its four groups with two distinct peers. The triples have at least two groups in common. That pair of groups contains all three disks. Thus at least 21−D disks are covered by group pairs with intersection size x ≥ 3. Each such pair covers x ≤ 3(x−1)(x−2)/2 disks, so at most 3T disks can be covered. But T ≤ 3 forces 21−D ≥ 15+2T > 3T. This contradiction is specific to the second window. Lowering the floor in a later retry changes the premise.

## Two more exclusions by finite enumeration

For (22,8), represent disks by 22 distinct four-element subsets of the eleven group labels. Every label occurs eight times and any two subsets meet in one to three labels. Each disk has excess 7. With t peers meeting it in three labels, exactly 7−2t peers meet it in two labels. Its contribution to the doubled rectangle count is 7+t, where t ≤ 3.

The group side requires at least 198. If no disk reaches t = 3, all 22 must reach t = 2 because 22 × 9 = 198. Each group then attains its minimum. Its ten intersections sum to 24, so all are two or three. Otherwise choose any disk with t = 3. These two cases exhaust all possibilities.

[The enumeration](twenty_two.py) names the chosen disk's four labels 0 through 3. For t = 3 or 2, it lists all multisets of t omitted labels for the triples and 7−2t pairs for the double overlaps. Permuting the four labels preserves feasibility, so only a lexicographically least representative is needed. For t = 2 the six internal group pairs already have their final counts, since every remaining disk uses only one internal label. Their counts must all be two or three.

Complete these triple and double overlaps with labels 4 through 10. Any fresh outside labels may be renamed in order of first appearance. Every extension must meet the existing disks, avoid duplicates and respect the applicable bound on triple neighbors. For t = 2 no group pair may exceed three. This produces the following reproducible intermediate counts. Seeds are generated records, without a claim of uniqueness under all symmetries.

| t | Internal profiles | Completed seeds | Seeds with enough options in all four classes | Survivors |
|---:|---:|---:|---:|---:|
| 3 | 8 | 100 | 70 | 0 |
| 2 | 5 | 1,558 | 1,444 | 0 |

Each remaining disk uses exactly one internal label i and three outside labels. Class i must supply exactly eight minus the current count of i. All 35 outside triples are tried independently for each class. For t = 2 the checker first requires that each class can complete its seven internal-to-outside pair counts to two or three, respecting the local triple-neighbor cap. No other class can change these counts.

The final search chooses the required number of distinct options in a class, then drops options in other classes that would be disjoint from any chosen disk. For each outside label it bounds the remaining demand by how many options contain or omit that label in each class. It requires the exact outside counts at completion. It can ignore further restrictions because failure even with fewer restrictions proves impossibility.

Complement every disk's membership across the eleven labels. Disk degree changes from 4 to 7, group width from 8 to 14, and pair overlap from x to 11−4−4+x = 3+x. The range [1,3] becomes [4,6]. This involution also excludes (22,14).
