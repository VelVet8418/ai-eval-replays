"""Enumerate candidate maximum-pair graphs. Pipe stdout to ten_search."""
from itertools import combinations, permutations, product


def canonical(graph):
    """Sort nonisolated vertices by degree, then minimize over ties."""
    degree = [sum(i in edge for edge in graph) for i in range(8)]
    cells = [tuple(i for i, d in enumerate(degree) if d == value)
             for value in sorted(set(degree), reverse=True) if value]
    best = None
    for parts in product(*(permutations(cell) for cell in cells)):
        index = {v: i for i, v in enumerate(sum(parts, ()))}
        code = tuple(sorted(tuple(sorted((index[u],index[v]))) for u,v in graph))
        if best is None or code < best:
            best = code
    return best


def graphs():
    previous = {()}
    for size, total in enumerate((1,2,5,11,24,56,115,221),1):
        raw = set()
        for graph in previous:
            used = 1 + max((v for edge in graph for v in edge), default=-1)
            for i,j in combinations(range(8),2):
                if (i,j) in graph:
                    continue
                if i > used or j > used + int(i == used):
                    continue
                raw.add(tuple(sorted(graph + ((i,j),))))
        previous = {canonical(g) for g in raw}
        assert len(previous) == total
        if size >= 4:
            yield size, sorted(previous)


def possible(n, edges):
    m, k = len(edges), 2*n//5
    h = n-2*k+m
    bits = [1 << i for i in range(8)]
    degree = [sum(bool(x & b) for x in edges) for b in bits]
    covers = [sum(q) for q in combinations(bits,4) if all(sum(q)&x for x in edges)]
    if len(covers) < h:
        return False
    # Valid even if the eight-edge graph is only part of a larger star.
    if any(sum(not x & b for x in covers) < h-k+d for b,d in zip(bits,degree)):
        return False
    if m == 8:
        return True
    for subset in range(1,255):
        maximum = sum(k-d for b,d in zip(bits,degree) if b & subset)
        outside = sum(m-d for b,d in zip(bits,degree) if not b & subset)
        maximum -= 2*max(0,3*(k-m)-outside)
        if sum(sorted((x & subset).bit_count() for x in covers)[:h]) > maximum:
            return False
    return True


def main():
    branches = [(20,(3,5,10,48))]
    for m, layer in graphs():
        for n in (25,30):
            for graph in layer:
                edges = tuple((1<<i)+(1<<j) for i,j in graph)
                if possible(n,edges):
                    assert m < 8
                    branches.append((n, edges))
    assert len(branches) == 69
    print(len(branches))
    for n,edges in branches:
        print(n,len(edges),*edges)


if __name__ == "__main__":
    main()
