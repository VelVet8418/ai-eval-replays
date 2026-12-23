"""Check the 22-disk root profiles and the last 29-disk counting step."""
from collections import Counter
from itertools import combinations, combinations_with_replacement, permutations, product
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
LABELS = tuple(range(4))
PAIRS = tuple(combinations(LABELS, 2))


def root_profiles():
    """Compare direct labelled multisets with orbits of the retained roots."""
    profiles = runpy.run_path(str(HERE / "twenty_two.py"))["profiles"]

    def admissible(rows, t):
        # The root itself accounts for one occurrence of each internal pair.
        return t == 3 or all(sum(set(pair) <= set(row) for row in rows) in (1, 2)
                             for pair in PAIRS)

    def rename(rows, order):
        return tuple(sorted(tuple(sorted(order[i] for i in row)) for row in rows))

    counts = {}
    for t in (2, 3):
        direct = set()
        for triples in combinations_with_replacement(combinations(LABELS, 3), t):
            for pairs in combinations_with_replacement(PAIRS, 7 - 2*t):
                rows = triples + pairs
                if admissible(rows, t):
                    direct.add(rename(rows, LABELS))
        covered = set()
        representatives = 0
        for masks in profiles(t):
            assert all(0 < x < 16 for x in masks)
            rows = [tuple(i for i in LABELS if x & (1 << i)) for x in masks]
            if not admissible(rows, t):
                continue
            orbit = {rename(rows, p) for p in permutations(LABELS)}
            assert covered.isdisjoint(orbit)
            covered.update(orbit)
            representatives += 1
        assert covered == direct
        counts[t] = [representatives, len(covered)]
    assert counts == {2: [5, 64], 3: [8, 120]}
    return counts


def weights(period):
    """Reconstruct the column weights directly on four edges and seven triangles."""
    # A shift coprime to a cycle length fixes only constant words on that cycle.
    edge_weights = (0, 1, 2) if period == 2 else (0, 2)
    triangle_weights = (0, 3) if period == 2 else (0, 1, 2, 3)
    for edges in combinations_with_replacement(edge_weights, 4):
        for triangles in combinations_with_replacement(triangle_weights, 7):
            if sum(edges) + sum(triangles) != 6:
                continue
            lag_one = 2*edges.count(2) + sum(w*(w-1)//2 for w in triangles)
            if lag_one == (3 if period == 2 else 2):
                yield edges + triangles


def last_shape():
    """Use the period and overlap identities in DOUBLE.md as hypotheses."""
    patterns = runpy.run_path(str(HERE / "double.py"))["patterns"]
    shape = (2,)*4 + (3,)*7
    options = {m: set(weights(m)) for m in (2, 3)}
    for m in options:
        assert options[m] and options[m] == set(patterns(shape, m, 6, 1))
    assert options[2] == {(0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 3)}
    # Every period-three column on a double edge contains both endpoints,
    # no other double edge, and at most one row of each triangle.
    touching = [w for w in options[3] if any(w[:4])]
    assert touching == [(0, 0, 0, 2, 0, 0, 0, 1, 1, 1, 1)]

    two_columns = 2*shape.count(2)
    edge_overlap = 1 + 2
    cross_total = 2*3*1
    # For one triangle count its period-two columns by the unique edge omitted.
    # Each edge has exactly edge_overlap period-three columns containing it.
    possible = Counter()
    for omitted in product(range(two_columns + 1), repeat=4):
        hits = sum(omitted)
        if hits > two_columns:
            continue
        required = []
        for skip in omitted:
            a = hits - skip
            choices = [b for b in range(edge_overlap + 1) if 3*a + 2*b == cross_total]
            if not choices:
                break
            required.append(choices[0])
        else:
            possible[hits] += 1
            if hits == 0:
                assert required == [edge_overlap]*4
    assert possible == {0: 1, 2: 4}
    # Each period-two column hits exactly one triangle. Even ignoring all
    # consistency between triangles, the total number of hits must be eight.
    untouched = {hits.count(0) for hits in product(possible, repeat=7)
                 if sum(hits) == two_columns}
    assert untouched == {3}
    # Every untouched triangle meets all the distinct edge-containing columns.
    # Any two therefore exceed the cross total permitted by their nine row pairs.
    forced = shape.count(2)*edge_overlap
    permitted = 3*3*1
    assert min(untouched) >= 2 and forced > permitted
    return dict(hits=sorted(possible), untouched=sorted(untouched),
                forced=forced, permitted=permitted)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    print(json.dumps(dict(roots=root_profiles(), final_shape=last_shape()), sort_keys=True))
