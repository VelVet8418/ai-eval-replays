"""Verify all recorded cases without importing, downloading or running upstream code."""
import csv
from hashlib import sha256
import io
from itertools import product
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROFILES = ("base", "293", "295", "pair")
TASKS = ("aime25", "gpqa")
MODES = ("cli", "direct1", "debug", "defaults")
COUNTS = (None, 0, 2, -1, 6, 7)
ASSERT = "AssertionError n_repeats only supported for num_examples = None"
NEG = "ValueError num_examples must be non-negative"
SIZE = "ValueError Sample larger than population or is negative"


def oracle(profile, opt, task, mode, count):
    """Derive expected budgets independently of the AST harness."""
    gp = task == "gpqa"
    revised = profile in ("293", "pair")
    guarded = profile in ("295", "pair")
    fixed = mode == "debug" and gp and (not revised or count is None)
    n = count
    if mode in ("cli", "debug") and (count is None or (revised and count == 0)):
        n = 5 if mode == "debug" else None
    repeats = 1
    if mode == "defaults":
        repeats = 8 if gp else 4
    if mode == "cli" and (not revised or n is None):
        repeats = 8
    reads = 1 if gp else 2
    status = "ok"
    if fixed:
        calls = 1
    elif guarded and n in (-1, 0):
        reads = calls = 0
        status = NEG if n == -1 else "ok"
    elif n in (None, 0):
        calls = 6 * repeats
    elif not opt and repeats > 1:
        status, calls = ASSERT, 0
    elif n < 0 or n > 6:
        status, calls = SIZE, 0
    else:
        calls = n * repeats
    return n, repeats, int(fixed), reads, calls if status == "ok" else None, calls, status


def expected(routes):
    if routes:
        yield "profile optimize task debug input reads per_model total_calls reports status".split()
        for key in product(PROFILES, (0, 1), TASKS, (0, 1), COUNTS[:3]):
            p, opt, task, debug, n = key
            _, _, _, reads, _, calls, state = oracle(p, opt, task, "debug" if debug else "cli", n)
            yield (*key, reads, calls, 6 * calls, 6 if state == "ok" else 0,
                   "ok" if state == "ok" else "repeat_assertion")
    else:
        yield "profile optimize task mode input num_examples repeats fixed_debug reads selected calls status".split()
        for key in product((0, 1), PROFILES, TASKS, MODES, COUNTS):
            opt, p, task, mode, n = key
            yield (p, opt, task, mode, n, *oracle(p, opt, task, mode, n))


def check(rows, routes):
    reference = [["" if v is None else str(v) for v in row] for row in expected(routes)]
    if len(rows) != len(reference):
        raise ValueError("unexpected row count")
    for line, (got, want) in enumerate(zip(rows, reference), 1):
        if got != want:
            raise ValueError(f"line {line}: expected {want}, got {got}")


def main():
    for name, digest in (
        ("results.csv", "17744f06985a9e560399138bdac66b414b7df83d4376f46484641ec1ae145aff"),
        ("routes.csv", "d170b42e4a2f8a165c9cd266812dff156d11491c2131321012257705a87579a4"),
    ):
        raw = (HERE / name).read_bytes().replace(b"\r\n", b"\n")
        rows = list(csv.reader(io.StringIO(raw.decode("utf8"))))
        routes = name == "routes.csv"
        check(rows, routes)
        if sha256(raw).hexdigest() != digest:
            raise ValueError(f"{name} digest changed")
        # Challenge the semantic checker independently of the hash.
        field = rows[0].index("total_calls" if routes else "calls")
        altered = rows[1].copy()
        altered[field] = str(int(altered[field]) - 1)
        bad = ([rows[0], altered, *rows[2:]], rows[:-1], [*rows[:-1], rows[1]])
        for mutated in bad:
            try:
                check(mutated, routes)
            except ValueError:
                continue
            raise RuntimeError("undetected mutation")
        print(name, len(rows)-1, "cases,", sum(int(r[field]) for r in rows[1:]),
              "fake calls, 3 mutations rejected")


if __name__ == "__main__":
    main()
