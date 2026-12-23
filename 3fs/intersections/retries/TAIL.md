# Checking the root profiles and the final triangle count

Run from this directory with Python 3.10 or later and assertions enabled. Both commands use the standard library and local files only.

~~~sh
python -I -B -S -X utf8 tail_check.py
python -I -B -S -X utf8 orbit_check.py
~~~

The first command checks two steps of the second-window exclusions. The second is an optional check of graph coverage for the ten-group search. Neither command runs a solver or the C++ search.

## 22 disks and 11 group labels

[The root argument](SECOND.md) gives two cases. Choose a disk with the largest number `t` of neighbors sharing three of its four labels. Either `t=3`, or `t=2` and every pair of group labels occurs together on two or three disks. These premises use the rectangle bound.

[The checker](tail_check.py) directly generates all multisets of `t` triples and `7−2t` pairs on four labels. For `t=2`, each of the six internal pairs must occur once or twice in this multiset. The root supplies one more occurrence, and all later disks share only one label with it. For `t=3` no such filter applies.

Separately, the checker reads the representatives produced by [twenty_two.py](twenty_two.py), applies the same admissibility rule and expands each representative under all 24 permutations of the four labels. It requires that the resulting sets are disjoint and that their union equals the directly generated set.

| t | Representatives | Labelled profiles |
|---:|---:|---:|
| 2 | 5 | 64 |
| 3 | 8 | 120 |

These are the two entries of `roots` in the JSON output. This check ends before assigning the seven outside labels. [SECOND.md](SECOND.md) explains how the remaining search and the complement apply to the two widths.

## 29 disks and the last double-edge shape

[The period argument and preceding eliminations](DOUBLE.md) leave four double edges and seven triangles. They imply eight columns of period two and 21 of period three. Each column has weight six. Its circular correlation at lag one is three for period two and two for period three. These are inputs to the check.

The checker rebuilds the allowed weights independently of the segment search in [double.py](double.py) and compares the two sets. A period-two column is constant on each triangle. A period-three column is constant on each double edge. At lag one, a full edge contributes two, all other edges contribute zero and a triangle of weight `w` contributes `w(w−1)/2`. Two consequences determine the count.

- A period-two column contains one whole triangle and one endpoint from each of three double edges.
- A period-three column containing a double edge contains no other double edge and meets four triangles in one row each.

Fix a triangle. For every period-two column meeting it, record which of the four edges it omits. The script enumerates all four omission counts with total at most eight. For each edge, let `a` count period-two columns meeting both that edge and the triangle, and `b` count period-three columns doing so. The six cross pairs of rows each have overlap one, giving `3a+2b=6`. The two endpoints of the edge have overlap three, so precisely three period-three columns contain this edge and `0 ≤ b ≤ 3`.

The only possible numbers of period-two columns hitting a triangle are **zero and two**. Each of the eight columns hits exactly one triangle, so exactly three of the seven triangles receive no such column. For each untouched triangle, every edge requires `b=3`. Thus all twelve distinct edge-containing columns meet every untouched triangle. Two untouched triangles must have at least twelve cross incidences, whereas their nine pairs of rows allow only nine. The JSON reports `forced=12` and `permitted=9`.

The script checks these finite counts under the stated identities. The spectral argument, the connection between row overlaps and the shape, and the meaning of the counts still rely on the written proof.

## Optional graph coverage for ten group labels

[orbit_check.py](orbit_check.py) takes the layers from [ten_graphs.py](ten_graphs.py) before cover filtering. It includes isolated vertices, arranges vertices in ascending degree order and tries every order within each degree class. The minimum encoded symmetric adjacency matrix is invariant under relabelling. Repeated minima across different representatives would indicate duplicate isomorphism classes.

For a fixed representative every ordering giving the same matrix differs from any other such ordering by an automorphism. Conversely, every automorphism preserves degree classes and gives such an ordering. If the minimum occurs `s` times, the representative therefore accounts for `8!/s` distinct labelled graphs. The program checks that these disjoint counts sum to the number of ways to choose `m` edges from 28.

| Edges | Representatives | Labelled graphs |
|---:|---:|---:|
| 4 | 11 | 20,475 |
| 5 | 24 | 98,280 |
| 6 | 56 | 376,740 |
| 7 | 115 | 1,184,040 |
| 8 | 221 | 3,108,105 |

This verifies the coverage of the input layers. [TEN.md](TEN.md) supplies the reason eight edges suffice, the cover filters and instructions for running the separate C++ enumeration. The external paper cited there is background only. Neither Python check uses its results.
