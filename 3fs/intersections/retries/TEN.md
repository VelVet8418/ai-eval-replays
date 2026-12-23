# Ten group labels, two impossible second windows

For (v,k) = (25,10) and (30,12), automatic EC gives b = 10 groups and degree r = 4. The second window requires overlaps from 1 through 3. Represent a disk by the four labels of its groups. We need v distinct four-subsets of ten labels, every two intersecting, with each label occurring k times. This section gives a finite check for these two sizes only.

## Reproduce

Use a POSIX shell, Python 3.10+ with assertions enabled and GCC or Clang with C++17. The byte comparison assumes LF endings for both CSVs. On Windows, normalize CRLF to LF before comparing. The Python generator has no data dependency. Compare the output with the [recorded branch counts](ten_counts.csv). The pipeline passes only small integers. Run the two programs together so that the search sees the complete graph list.

~~~sh
g++ -std=c++17 -O3 ten_search.cpp -o ten_search
python -I -B -S -X utf8 ten_graphs.py | ./ten_search > repeated.csv
cmp repeated.csv ten_counts.csv
~~~

On x86 with hardware popcount, adding `-mpopcnt` is optional. Check the exit status and the 69 data rows. The first branch is a separate positive control with v = 20 and k = 8. The search rebuilds that control and checks every degree, set size and intersection. It writes the twenty four-subset masks to standard error. The control tests this combinatorial problem at a smaller size. It makes no claim about which window would be selected automatically at that size.

## Fix the most frequent pair

Choose two labels a,b occurring together a maximum number m of times. Across all 45 pairs the total is 6v, so m ≥ 4. Removing a,b from their m common rows leaves m distinct edges of a simple graph on eight points. Let dᵢ be the degree of point i in this graph.

| Row type | Count | Contents on the other eight points |
|---|---:|---|
| Both labels | m | Edges |
| Only a | s = k−m | Distinct triples |
| Only b | s = k−m | Distinct triples |
| Neither | h = v−2k+m | Distinct four-point vertex covers of the edge graph |

Every row of the last type must meet every edge. These covers must intersect one another. Each triple must meet every selected cover. The two triple classes must intersect across classes. Within a class the distinguished label already gives an intersection.

[Graph generation](ten_graphs.py) adds one edge at a time. New nonisolated points can receive the next unused labels, because isolated points are interchangeable. A representative sorts nonisolated points by degree and takes the lexicographically least edge list over all orders within ties. Every graph on eight points can be obtained by adding an edge to some graph at the previous step. Relabeling the smaller graph and subsequently trying every edge therefore preserves at least one representative. For sizes 1 through 8 the numbers are 1, 2, 5, 11, 24, 56, 115 and 221.

**Why stop at eight?** If m ≥ 8, keep any eight common rows. At least v−2k+8 distinct covers of their edges must exist. For each i at least v−2k+8−k+dᵢ of those covers must omit i, using its degree in the eight-edge subgraph. Indeed at most k−dᵢ covers may contain i. None of the 221 graphs passes both tests at either size. This step uses no assumption that eight was the maximum.

For m below eight, write fᵢ for the number of selected covers containing i. We need

    k + dᵢ − 2m ≤ fᵢ ≤ k − dᵢ.

The upper bound follows from remaining degree. Each triple class can use i at most m−dᵢ times because its distinguished label already appears with i in dᵢ common rows. This gives the lower bound. For a subset S of the eight points, each triple class must spend at least

    max(0, 3s − sum over i outside S of (m − dᵢ))

incidences inside S. Deduct twice this quantity from the sum over S of k−dᵢ. If the h smallest cover intersections with S already exceed this budget, reject the graph. These necessary tests leave 68 branches.

## Fill the remaining rows

[The search](ten_search.cpp) branches on including or excluding the next cover. Inclusion removes every disjoint cover and triple. A point already at its upper bound forbids further covers containing it. A point needing all remaining covers forces those covers to contain it. Unattainable lower or upper counts end the branch.

For each complete cover selection, the two triple classes must together supply k−dᵢ−fᵢ occurrences of each point. Each pair of ordinary points has remaining capacity m less its edge indicator and its count among chosen covers. A saturated pair removes all triples using it. For each point, count the available triples containing it and those omitting it in each class, capped at the corresponding number of slots. Both remaining demands must fit. Choosing a triple removes disjoint triples from the other class. Each class is searched in increasing candidate order. Swapping the order of the two unfinished classes only changes which one branches next.

The final triple search need not enforce every original restriction on the distinguished pairs. Failure even after dropping restrictions excludes the original family. The positive control is checked directly against the original set conditions.

| v | m | Graphs | Completed covers | Triple searches | Successful branches |
|---:|---:|---:|---:|---:|---:|
| 25 | 4 | 10 | 7,482,055 | 94,936 | 0 |
| 25 | 5 | 15 | 366,401 | 35,829 | 0 |
| 25 | 6 | 7 | 643 | 0 | 0 |
| 30 | 4 | 7 | 178 | 45 | 0 |
| 30 | 5 | 17 | 1,595,689 | 4,162 | 0 |
| 30 | 6 | 10 | 11,158 | 13 | 0 |
| 30 | 7 | 2 | 1 | 0 | 0 |
| Total | | 68 | 9,456,125 | 134,985 | 0 |

The CSV encodes each edge by the sum of its two one-bit labels. The columns nodes and visits count recursive calls in the cover and triple searches, including failed calls. The covers column counts complete choices entering the final filters. The tests column counts those entering the triple search. Across negative branches there are 42,206,522 cover calls and 5,325,812 triple calls. These are search records, with no claim of uniqueness under symmetry. Neither elapsed time nor a failure to find a layout within a budget establishes impossibility.


## Independent reference

For a separate result on this set-system problem see Ferdinand Ihringer and Andrey Kupavskii, *Regular intersecting families*, arXiv:1709.10462v3, section 4.3. Their table lists a maximum size of 20 for regular intersecting families of 4-subsets of a 10-set. The two exclusions above check the sizes needed for these EC windows directly. The separate control attains size 20. The argument here does not claim to classify all such families.
