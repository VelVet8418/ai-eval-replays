"""Check that the graph representatives in TEN.md cover all labelled graphs."""
from collections import Counter
from itertools import permutations, product
from math import comb, factorial
from pathlib import Path
import runpy


def fingerprint(graph):
    """Return an isomorphism invariant and the number of distinct labellings."""
    vertices = range(8)
    degree = Counter(i for edge in graph for i in edge)
    # Include isolated points. Map degree classes to consecutive blocks from
    # lowest degree to highest. Within each class try every possible order.
    cells = [tuple(i for i in vertices if degree[i] == d) for d in range(8)]
    codes = Counter()
    for parts in product(*(permutations(c) for c in cells if c)):
        order = sum(parts, ())
        # Encode the full symmetric adjacency matrix as one 64-bit integer.
        ids = {v: i for i, v in enumerate(order)}
        code = sum((1 << (8*ids[u] + ids[v])) + (1 << (8*ids[v] + ids[u]))
                   for u, v in graph)
        codes[code] += 1
    # Every ordering yielding the same labelled graph differs by an automorphism.
    assert len(set(codes.values())) == 1
    automorphisms = codes[min(codes)]
    assert factorial(8) % automorphisms == 0
    return min(codes), factorial(8) // automorphisms


def check():
    source = Path(__file__).with_name("ten_graphs.py")
    graphs = runpy.run_path(str(source))["graphs"]
    counts = {}
    for m, layer in graphs():
        seen = set()
        labelled = 0
        for graph in layer:
            assert len(graph) == len(set(graph)) == m
            assert all(0 <= i < j < 8 for i, j in graph)
            key, size = fingerprint(graph)
            assert key not in seen
            seen.add(key)
            labelled += size
        assert labelled == comb(28, m)
        counts[m] = len(seen), labelled
        print(m, len(seen), labelled, flush=True)
    assert set(counts) == set(range(4, 9))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    check()
