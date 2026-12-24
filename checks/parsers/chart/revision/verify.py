"""Independent branch oracle and optional replay of three pinned judge methods."""
import argparse
import ast
from collections import Counter
from decimal import Decimal, DecimalException, InvalidOperation
from fractions import Fraction
import hashlib
import json
import logging
from pathlib import Path
import re
from typing import Any, Optional, cast

HERE = Path(__file__).resolve().parent
PINS = {
    "base": ("chart-base.txt", "b4ab22ed7a197460a27e72bbf875503f8c1957c6e70decf9bb8e7ed52deabf2b"),
    "earlier": ("chart-pr.txt", "aecadd0dfe60cc99816cc3616e875986e5b3f00807f20b48d08722326c21f325"),
    "revised": ("chart_verifier.py", "3a816998982ef3a3f975c00804300d7a22e520dae4f241cb7fd5c0c27d955ea8"),
    "tests": ("test_chart_verifier.py", "a8d978bba924ae47d6e84db78e489a2cfbd5e5a7ab85a51be52237c20705738b"),
}
REVISIONS = ("base", "earlier", "revised")
MALFORMED = ("_10", "10_", "1__0", "1_.0", "1._0", "1_e1", "1e_1", "1e+_1")
VALID = (("1_000", "1000"), ("1.2_5e1", "12.5"))
OUTCOMES = ("full", "zero", "fallback")


def check(ok, note):
    if not ok:
        raise ValueError(note)


def both(group, variant, plain):
    yield group, variant, plain, None
    yield group, plain, variant, None


def cases():
    for n in range(10, 100):
        x = str(n)
        for v in ("_" + x, x + "_", x[0] + "__" + x[1]):
            yield from both("original_540", v, x)
    for v in MALFORMED:
        yield from both("author_malformed", v, "10")
    for a, b in VALID:
        yield "author_valid", a, b, None
    for a, b, q in [
        ("10", "10", None), ("10.0", "10", None), ("98", "100", None),
        ("97", "100", None), ("2023", "2024", "Year?"), ("2023", "2024", None),
        ("1_000", "1000", None), ("2+8", "10", None),
        ("group_10", "10", None), ("NaN", "10", None),
    ]:
        yield "original_controls", a, b, q

    # Insert one or two underscores at every boundary, including the ends.
    # Compare to an equal number and to twice the value, in both directions.
    for literal, value in (("12.50", "12.5"), ("-37.25", "-37.25"),
                           ("+12.50e+02", "1250"), ("-32.50E-02", "-0.325")):
        check(Fraction(literal) == Fraction(value), "extension magnitude")
        double = str(Decimal(value) * 2)
        for i in range(len(literal) + 1):
            for separator in ("_", "__"):
                variant = literal[:i] + separator + literal[i:]
                legal = separator == "_" and 0 < i < len(literal) and literal[i-1:i+1].isdigit()
                kind = "extension_valid" if legal else "extension_malformed"
                yield from both(kind, variant, value)
                yield from both(kind, variant, double)
    # The exact-string shortcut precedes numeric parsing, even for malformed text.
    yield "exact_malformed", "1__0", "1__0", None


def expected(a, b, q, revision):
    if a == b:
        return "full"
    if revision == "base":
        return "fallback"  # SymPy 1.13.1 strict conversion rejects strings here.
    # Grammar for these ASCII fixtures only. The oracle uses exact rational
    # arithmetic and does not run the upstream Decimal parser or lookarounds.
    digits = r"[0-9]+(?:_[0-9]+)*"
    pattern = rf"[+-]?{digits}(?:\.{digits})?(?:[eE][+-]?{digits})?"
    if revision == "earlier":
        a, b = a.replace("_", ""), b.replace("_", "")
    if not all(re.fullmatch(pattern, s) for s in (a, b)):
        return "fallback"
    x, y = (Fraction(s.replace("_", "")) for s in (a, b))
    if q is not None and all(1000 <= abs(z) <= 3000 and z.denominator == 1 for z in (x, y)):
        return "full" if x == y else "zero"
    return "full" if 40 * abs(x-y) < abs(y) + Fraction(1, 10**6) else "zero"


def source(folder, rev):
    name, digest = PINS[rev]
    raw = (folder / name).read_bytes()
    check(hashlib.sha256(raw).hexdigest() == digest, f"Unexpected source bytes in {name}")
    return ast.parse(raw)


def check_author_tests(folder):
    # Read parameters and literal assertions without importing upstream pytest.
    functions = {n.name: n for n in source(folder, "tests").body if isinstance(n, ast.FunctionDef)}
    malformed = functions["test_chart_malformed_digit_separators_use_fallback"]
    valid = functions["test_chart_digit_separators_between_digits"]
    check(tuple(ast.literal_eval(malformed.decorator_list[0].args[1])) == MALFORMED, "malformed inputs")
    for fn, pairs, value in ((malformed, (("value", "10"), ("10", "value")), 0.5),
                             (valid, VALID, 1.0)):
        seen = []
        for node in fn.body:
            if isinstance(node, ast.Assert):
                expr = node.test
                check(isinstance(expr.ops[0], ast.Eq) and expr.left.func.attr == "judge"
                      and ast.literal_eval(expr.comparators[0]) == value, "author expectation")
                seen.append(tuple(a.id if isinstance(a, ast.Name) else ast.literal_eval(a)
                                  for a in expr.left.args))
        check(tuple(seen) == pairs, "author argument order")


class Probe:
    min_reward = 0.0
    sympy_tolerance = 0.025
    enable_llm_judge_fallback = True

    def _llm_judge_fallback(self, *args):
        self.calls.append(args)
        return "fallback"


def load(folder):
    import sympy
    check(sympy.__version__ == "1.13.1", "Use sympy==1.13.1 for the original baseline")
    check_author_tests(folder)
    judges = {}
    for rev in REVISIONS:
        cls, = [n for n in source(folder, rev).body
                if isinstance(n, ast.ClassDef) and n.name == "ChartVerifier"]
        method, = [n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "judge"]
        scope = dict(Any=Any, Optional=Optional, cast=cast, Decimal=Decimal, re=re,
                     DecimalException=DecimalException, InvalidOperation=InvalidOperation,
                     _logger=logging.getLogger("chart_replay"))
        exec(compile(ast.Module([method], []), rev, "exec"), scope)
        judges[rev] = scope["judge"]
    return judges


def observe(fn, a, b, q):
    obj = Probe()
    obj.calls = []
    result = fn(obj, a, b, question=q)
    check(obj.calls == ([(a, b, q, None)] if result == "fallback" else []), "fallback arguments")
    return {1.0: "full", 0.0: "zero", "fallback": "fallback"}[result]


def study(folder):
    judges = load(folder) if folder else None
    data = list(cases())
    digest = hashlib.sha256()
    groups = {}
    unique = set()
    for group, a, b, q in data:
        unique.add((a, b, q))
        record = groups.setdefault(group, {rev: Counter(dict.fromkeys(OUTCOMES, 0)) for rev in REVISIONS})
        outcomes = []
        for rev in REVISIONS:
            oracle = expected(a, b, q, rev)
            got = observe(judges[rev], a, b, q) if judges else oracle
            check(got == oracle, (group, rev, a, b, q, got, oracle))
            record[rev][got] += 1
            outcomes.append(got)
        digest.update((json.dumps([group, a, b, q, *outcomes], separators=(",", ":")) + "\n").encode())
    return dict(revisions=list(REVISIONS), cases=len(data), unique_inputs=len(unique),
                ordered_sha256=digest.hexdigest(), groups=groups)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--sources", type=Path, help="folder with four pinned files for native replay")
    cli.add_argument("--save", type=Path, help="new output path, native replay only")
    args = cli.parse_args()
    result = study(args.sources)
    if args.save:
        check(args.sources is not None, "Saving requires native replay")
        with args.save.open("x", encoding="utf8", newline="\n") as f:
            f.write(json.dumps(result, indent=2) + "\n")
    else:
        check(result == json.loads((HERE / "result.json").read_bytes()), "Result differs from saved replay")
    print("Native replay" if args.sources else "Offline oracle", result["cases"], "cases,",
          result["unique_inputs"], "unique inputs,", result["ordered_sha256"])


if __name__ == "__main__":
    main()
