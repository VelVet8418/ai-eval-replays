"""Exercise the independent oracle, including altered records with valid JSON."""
from copy import deepcopy
from fractions import Fraction as F
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from records import canonical, read, require
from verify import evaluate, neighbours, verify
from replay import points


def controls():
    yield "environment", lambda d: d["env"].update(backend="gpu")
    yield "source identity", lambda d: d.update(revision="main")
    yield "fixed coverage", lambda d: d["fixed"].pop()
    yield "fixed coordinates", lambda d: d["fixed"][0].update(mode="jit")
    yield "fixed reference", lambda d: d["fixed"][0].update(expected=[1., .5, .5])
    yield "historical comparison", lambda d: d["fixed"][0].update(updated=[0., .5, .5])
    yield "native test list", lambda d: d["native"]["head"].pop("test_float16_high_rtol_positive_metric")
    yield "native failures", lambda d: d["native"]["updated"].update(test_float16_high_rtol_positive_metric="fail")
    yield "sweep coverage", lambda d: d["neighbours"].pop()
    yield "neighbour coordinates", lambda d: d["neighbours"][0].update(offset=0)
    yield "neighbour threshold", lambda d: d["neighbours"][0].update(relation="eq")
    yield "neighbour reference", lambda d: d["neighbours"][0].update(expected=[0., 1., 1.])
    yield "method coverage", lambda d: d["neighbours"][0]["initial"].pop("head")
    yield "first update", lambda d: d["neighbours"][0]["initial"].update(updated=[-1024., .5, .5])
    yield "final update", lambda d: d["neighbours"][0]["final"].update(updated=[-1032., .5, 1.])
    yield "JIT comparison", lambda d: d["neighbours"][0]["final"].update(updated=[-1024., .5, .5])

    def change_witness(d):
        for r in d["neighbours"]:
            if (r["dtype"], r["rtol"], r["a"], r["b"]) == ("bfloat16", "0.1", -3, -3.3125):
                r["final"]["updated"] = [-3.3125, 1., 1.]
    yield "witness observation", change_witness


def main():
    verify()
    original = read("Linux")
    n = 0
    for expected, alter in controls():
        run = deepcopy(original)
        alter(run)
        require(canonical(run) != canonical(original), "no edit")
        try:
            evaluate("Linux", run)
        except ValueError as exc:
            require(str(exc) == expected, (expected, str(exc)))
        else:
            raise RuntimeError("Accepted edit " + expected)
        n += 1
    # 1.0 has different spacings immediately above and below. Zero has symmetric neighbours.
    for dtype, p, emin in [("bfloat16", 8, -126), ("float16", 11, -14),
                            ("float32", 24, -126), ("float64", 53, -1022)]:
        plus = (1 - F(2) ** -p, F(1), 1 + F(2) ** (1 - p))
        tiny = F(2) ** (emin + 1 - p)
        require(neighbours(dtype, F(1)) == plus, "positive power of two")
        require(neighbours(dtype, F(-1)) == tuple(-x for x in reversed(plus)), "negative power of two")
        require(neighbours(dtype, tiny / 2) == (-tiny, F(0), tiny), "ties to zero")
        require(neighbours(dtype, -3 * tiny / 2)[1] == -2 * tiny, "negative subnormal tie")
    # Verify the live generator against the stored coordinates, including both dispatch modes.
    for row in original["neighbours"]:
        point, = points(row["dtype"], row["rtol"], row["a"], [row["offset"]])
        require(all(v == row[k] for k, v in point.items()), "generated points")
    print(f"{n} mutation cases rejected. Both generators agree on 1,344 coordinates.")


if __name__ == "__main__":
    main()
