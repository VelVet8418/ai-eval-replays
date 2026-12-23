# Independent audit of the second-window exclusions

**Conclusion.** I found no invalid exclusion for (21,7), (22,8) or its complement (22,14). The checks below use finite enumeration and counting. I did not use absence of a solver result as evidence.

Run from this folder. The JavaScript program has no data or code dependency on the original implementation.

~~~sh
python -I -B -S cross.py
node cross.js
~~~

## 21 disks

For a disk whose two peers each share three of its four group labels, those shared triples contain at least two common labels. This remains true if the triples coincide. The disk and both peers therefore lie in one group intersection of size at least three.

The independent dynamic program over 66 group pairs maximizes the sum of the sizes of intersections of size at least three. Each intersection has size 0 through 7, and the total is 126. Against this upper bound, direct enumeration of counts of disks with zero, one or two triple neighbors gives the following minimum number of disks requiring coverage.

| Undoubled rectangles | Maximum coverage counting repetitions | Required distinct disks |
|---:|---:|---:|
| 60 | 0 | 15 |
| 61 | 3 | 17 |
| 62 | 6 | 19 |
| 63 | 9 | 21 |

All cases fail. The cost T in [the proof](SECOND.md) includes multiplicities and disjoint groups, as required for the bound.

## 22 disks

The selection of a root with maximal triple degree is justified. If degree three never occurs, the doubled rectangle lower bound 198 forces every disk to attain degree two, and every group pair then meets in two or three disks. No cap of three on group intersections is assumed for the degree-three branch. Interior label pairs reach their final counts once all double and triple neighbors of the root have been assigned. The other rows meet the root exactly once.

The independent JavaScript program constructs ordered tuples of all interior choices, then deduplicates their orbits by hashing the minimum over 24 relabelings. It sorts all seven exterior incidence signatures in nonincreasing lexicographic order, updated one row at a time. Any full seed can be put into this order by one permutation of its exterior labels. Each prefix of a sorted list of completed column signatures is sorted. This differs from the original first-appearance convention, so intermediate counts can differ.

| Root triple degree | Raw ordered profiles after applicable interior filter | Orbits | Seeds | All class pools large enough | Each class individually completable | Joint completions |
|---:|---:|---:|---:|---:|---:|---:|
| 3 | 384 | 8 | 100 | 70 | 40 | 0 |
| 2 | 600 | 5 | 1,168 | 1,066 | 0 | 0 |

The independent search enumerates every feasible choice of the needed number of rows within one class, checking the triple-neighbor cap against the seed and that class. For degree two it also requires the final cross-intersections for that class's interior label. Only rows from that class can affect these intersections. Each family records how often each exterior label appears, its set of exterior triples and a mask of disjoint triples. Families in different classes can coexist only when their masks do not conflict. Joining compatible whole families with exact exterior totals gives no completion, even while omitting some global restrictions. There is no estimated exterior-demand pruning in this search.

The original exterior-demand bounds are also safe. If a class must choose n options and a label is absent from h options and present in g, it contributes between max(0,n−h) and min(n,g). Adding these necessary bounds across classes cannot discard a valid configuration. The small-instance differential check compared the original routine with Cartesian enumeration for 2,167 positive and 6,230 negative instances. It exercised disjoint triples, absent labels, varying pool sizes and perturbed demands. It complements the fixed-parameter search.

The main enumerator sorts all pair masks numerically before symmetry reduction. The Python cross-check also tries the earlier generation order and confirms the same five degree-two profiles survive the interior filter.
