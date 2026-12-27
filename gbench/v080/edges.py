"""Independent count and score calculation for the unequal-shard follow-up."""
from collections import Counter
from fractions import Fraction
import gzip
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "evidence"
HOSTS = "e1bc334d59031fb69b639098070d109866be2ecb2f0b81d09406490fe1677451"
REV = "2a3519e50b87bd4672a82cb91a6061949520ea55"
SHAPES = ((5, 2, 1), (7, 3, 1), (3, 2, 2))


def need(ok, note):
    if not ok:
        raise ValueError(note)


def digest(raw):
    return sha256(raw).hexdigest()


def read(name):
    raw = (DATA / "edge-hosts.json").read_bytes()
    need(digest(raw) == HOSTS, "manifest")
    meta = json.loads(raw)
    need(meta["revision"] == REV, "revision")
    need(digest((HERE / "edge_probe.py").read_bytes()) == meta["probe_sha256"], "probe")
    info = meta["observations"][name]
    packed = (DATA / (name + ".json.gz")).read_bytes()
    need(digest(packed) == info["gzip_sha256"], name + " compressed")
    raw = gzip.decompress(packed)
    need(raw.endswith(b"\n") and digest(raw[:-1]) == info["Windows"] == info["Linux"], name)
    return json.loads(raw)


def pct(n, d):
    return float(round(Fraction(n * 100, d), 2)) if d else None


def metrics(word, attempts, omit=None):
    groups = [word[i:i + attempts] for i in range(0, len(word), attempts)]
    if omit is not None:
        i, j = divmod(omit, attempts)
        g = groups[i]
        groups[i] = g[:j] + g[j + 1:]
    saved = "".join(groups)
    hits = saved.count("1")
    scored = hits + saved.count("0")
    out = [len(saved), scored, hits, pct(hits, scored)]
    if attempts == 2:
        active = [s for s in groups if "0" in s or "1" in s]
        complete = [s for s in active if len(s) == 2 and "X" not in s]
        out.extend([pct(sum("1" in s for s in active), len(active)),
                    pct(complete.count("11"), len(complete)), len(complete),
                    sum(s in ("01","10") for s in active), len(active) - len(complete)])
    return out


def expected(k, r, word, changed):
    whole = metrics(word, r)
    outcomes = []
    for pos in range(len(word)):
        local = [c for i,c in enumerate(word) if (i // r) % k == (pos // r) % k and c != "X"]
        # A scored deletion changes the fraction unless another scored item
        # remains and all scored items in that shard have the same answer.
        if word[pos] != "X" and (len(local) == 1 or len(set(local)) > 1):
            outcomes.append("accuracy")
        elif changed:
            outcomes.append("count")
        else:
            outcomes.append(metrics(word, r, pos))
    return [k, r, word, whole, outcomes]


def row(got, k, r, word, changed):
    want = expected(k, r, word, changed)
    need(json.dumps(got, allow_nan=False) == json.dumps(want), f"shape {k} x {r}, {word}")


def controls(record, changed):
    lost = [4, 4, 3, 75.0]
    want = dict(lowered=lost, text=lost, absent=lost, declared="count" if changed else lost,
                custom=[[[3, 2]], 99, 12.5])
    need(json.dumps(record, sort_keys=True) == json.dumps(want, sort_keys=True), "control paths")


def verify():
    before, after = read("before-edge"), read("after-edge")
    controls(before["controls"], False)
    controls(after["controls"], True)
    designs = ((k,r,"".join(bits)) for n,k,r in SHAPES for bits in product("01X", repeat=n*r))
    totals = Counter()
    by_shape = [Counter() for _ in SHAPES]
    for (k,r,word), old, new in zip(designs, before["cases"], after["cases"], strict=True):
        row(old, k, r, word, False)
        row(new, k, r, word, True)
        whole = old[3]
        local = by_shape[SHAPES.index((len(word)//r,k,r))]
        local["complete"] += 1
        for i, outcome in enumerate(old[4]):
            local["deletions"] += 1
            if outcome == "accuracy":
                local["refused"] += 1
                continue
            local["accepted"] += 1
            if outcome[3] != whole[3]:
                local["shifted"] += 1
                totals["up" if outcome[3] > whole[3] else "down"] += 1
            totals["unscored"] += word[i] == "X"
            if r == 2:
                totals["pass_at_2"] += outcome[4] != whole[4]
                totals["pass_hat_2"] += outcome[5] != whole[5]
                if outcome[3] == whole[3] and outcome[5] != whole[5]:
                    need(outcome[5] is None and whole[6] == 1 and outcome[6] == 0, "empty denominator")
                    totals["same_accuracy"] += 1
    need([tuple(c[k] for k in ("complete","deletions","refused","accepted","shifted")) for c in by_shape]
         == [(243,1215,540,675,166), (2187,15309,6804,8505,2858), (729,4374,2088,2286,540)], "shape totals")
    need(totals == dict(up=1782, down=1782, unscored=6966, pass_at_2=96, pass_hat_2=408,
                        same_accuracy=108), "metric changes")
    print("Unequal shards | 3159 complete, 20898 deletions, 11466 newly refused, 3564 accuracy shifts.")
    print("Two attempts | 96 pass@2 changes, 408 pass^2 changes, 108 lost denominators at equal accuracy.")


if __name__ == "__main__":
    verify()
