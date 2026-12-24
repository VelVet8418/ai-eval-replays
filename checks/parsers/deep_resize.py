"""Validate the geometry only in DeepInfer #424. No images or model are loaded."""
import argparse
import ast
from collections import Counter
from hashlib import sha256
from fractions import Fraction
import json
import math
from pathlib import Path
from typing import NamedTuple

PINS = {
    "cdd32f0ce5827ccdb817745d961d27c5353ec61e": "0145a693f28af945821635e09b05f5279c2978e6d123be57e760ad02bbd22c09",
    "4e00dd970360598045b2b04e6b036fda41e64f7b": "79c09cdeef3008e62558eb673105eda6cc0e1e137d7770be830820d3f8cb09f1",
}
PARTS = ["ImageLayout", "expanded_image_token_len", "_layout_from_pixels",
         "solve_resize_ratio", "safe_resize", "compute_image_layout"]
CASES = [(1888, 2166, 4096), (3042, 1083, 4096), (3041, 1083, 4096),
         (3043, 1083, 4096), (1769, 957, 2048), (120, 190, 6)]


def check(condition, message):
    if not condition:
        raise ValueError(message)


def load(path, pin):
    data = path.read_bytes()
    check(sha256(data).hexdigest() == pin, "Unexpected source hash")
    tree = ast.parse(data)
    body = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name in PARTS]
    check([n.name for n in body] == PARTS, "Unexpected source structure")
    namespace = {"NamedTuple": NamedTuple, "math": math}
    exec(compile(ast.Module(body=body, type_ignores=[]), "<reviewed geometry>", "exec"), namespace)
    return namespace["compute_image_layout"]


def floor_bounds(w, h, budget):
    """The inequalities also certify that neither integer root is one unit low."""
    x = (math.isqrt(1 + 4 * (budget * w // h)) - 1) // 2
    y = (math.isqrt(h*h + 4*budget*w*h) - h) // (2*w)
    check(x*(x+1)*h <= budget*w < (x+1)*(x+2)*h, "Width floor failed")
    check(y*(y*w+h) <= budget*h < (y+1)*((y+1)*w+h), "Height floor failed")
    return x, y


def geometry(a, b, d):
    return a, b, ((a+d-1)//d + 1) * ((b+d-1)//d) + 2


def target(w, h, budget, p, d, exact=True):
    original = geometry((w+p-1)//p, (h+p-1)//p, d)
    if original[2] <= budget + 2:
        return original
    if exact:
        x, y = floor_bounds(w, h, budget)
    else:
        r = h / w
        xf = math.sqrt(budget/r + 0.25) - 0.5
        x, y = math.floor(xf), math.floor(xf*r)
    if x == 0:
        return geometry(d, (budget//2)*d, d)
    if y == 0:
        return geometry((budget-1)*d, d, d)
    scale = min(Fraction(x*d, w), Fraction(y*d, h))
    return geometry(max(1, int(w*scale)), max(1, int(h*scale)), d)


def boundaries(cap, p, d):
    """Generate reduced ratios giving an integer root before either floor."""
    b = cap - 2
    result = set()
    for i in range(1, b):
        for r in (Fraction(b, i*(i+1)), Fraction(i*i, b-i)):
            if r < Fraction(1, 8) or r > 8:
                continue
            w, h = r.denominator, r.numerator
            for s in range(1, 8192 // max(w, h) + 1):
                if geometry((w*s+p-1)//p, (h*s+p-1)//p, d)[2] > cap:
                    result.add((w*s, h*s, cap))
                    break
    return result


def outputs(functions, w, h, cap, p, d):
    def extract(m):
        layout = m(w, h, p, d, cap)
        return (layout.n_vit_w, layout.n_vit_h, layout.num_tokens)
    a, b = [extract(m) for m in functions]
    exact = target(w, h, cap-2, p, d)
    fixed_float = target(w, h, cap-2, p, d, exact=False)
    check(b == fixed_float, "Head differs from rational floor after float bounds")
    check(0 < min(b) and b[2] <= cap and 0 < min(exact) and exact[2] <= cap, "Invalid budget")
    return a, b, exact


def count(functions, cases, p, d):
    summary = Counter()
    for w, h, cap in sorted(cases):
        a, b, exact = outputs(functions, w, h, cap, p, d)
        summary.update(n=1, base_differs=int(a != exact), head_differs=int(b != exact),
                       base_zero=int(min(a) == 0), corrected=int(a != exact and b == exact),
                       introduced=int(a == exact and b != exact),
                       changed=int(a != b), head_differs_tokens=int(b[2] != exact[2]))
    return dict(summary)


def run(functions):
    p, d = 14, 2
    tests = {}
    for cap in (1024, 2048, 4096):
        core = boundaries(cap, p, d)
        side = {(w+t,h+u,c) for w,h,c in core for t,u in ((-1,0),(1,0),(0,-1),(0,1))} - core
        grid = {(w,h,cap) for w in range(64,8193,64) for h in range(64,8193,64)}
        tests[str(cap)] = {name: count(functions, cases, p, d)
                           for name, cases in [("root",core), ("neighbors",side), ("grid",grid)]}
    witnesses = []
    for w,h,cap in CASES:
        ratio = h/w
        x = math.sqrt((cap-2)/ratio + 0.25) - 0.5
        ds = 1 if cap == 6 else d
        a,b,exact = outputs(functions,w,h,cap,p,ds)
        witnesses.append(dict(width=w,height=h,cap=cap,downsample=ds,
                              float_limits=[x,x*ratio], exact_floors=floor_bounds(w,h,cap-2),
                              base=a,head=b,integer_reference=exact))
    return dict(revisions=list(PINS),patch_size=p,downsample=d,tests=tests,examples=witnesses)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("head", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = run([load(path,pin) for path,pin in zip((args.base, args.head), PINS.values())])
    if args.check:
        old = json.loads(Path(__file__).with_name("deep_resize.json").read_bytes())
        check(json.loads(json.dumps(result)) == old, "Result changed")
    print(json.dumps(result, indent=2, sort_keys=True))
