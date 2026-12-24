"""Frozen balanced diagnostic of comparisons under two missing-row policies."""
from hashlib import sha256
from collections import Counter
import json

SYSTEM = "You compare two synthetic tables using only the specified rules. Follow the two-letter output contract exactly."
MODEL = "glm-5.3-flash"
MAX_TOKENS = 2304
VARIANTS = ("rows", "prefixes", "bits")
REPS = 8
DEV = 2


def digest(text):
    return sha256(text.encode("utf8")).hexdigest()


def sample(serial):
    # Deterministic pseudo-random construction. Selection uses no model answers.
    raw = bytes.fromhex(digest("two-policies-v1/" + str(serial)))
    return tuple("".join("-01"[v % 3] for v in raw[i:i+4]) for i in (0, 4, 8))


def can_use(rows, k):
    return (2 <= "".join(rows).count("-") <= 5 and len(set(rows)) == 3
            and max(sum(s != "-" for s in col) for col in zip(*rows)) >= k
            and all(set(col) != {"-"} for col in zip(*rows)))


def fields(rows, k):
    cols = tuple(map("".join, zip(*rows)))
    occurrence = tuple((col.replace("-", "") + "000")[:k] for col in cols)
    file = tuple(col.replace("-", "0")[:k] for col in cols)
    return cols, occurrence, file


def truth(a, b, k):
    def count(x):
        return sum(s.count("1") for s in x)
    return "".join("L" if count(x) > count(y) else "R" if count(x) < count(y) else "T"
                   for x, y in zip(fields(a,k)[1:], fields(b,k)[1:]))


def original_cases():
    bins = Counter()
    seen = set()
    prepared = set()
    for i in range(100000):
        k = i % 2 + 1
        a, b = sample(2*i), sample(2*i+1)
        if a == b or a in seen or b in seen or not can_use(a,k) or not can_use(b,k):
            continue
        answer = truth(a, b, k)
        key = (k, answer)
        if bins[key] == REPS:
            continue
        x, y = fields(a,k)[1:], fields(b,k)[1:]
        if x == y or (k, *sorted((x,y))) in prepared:
            continue
        prepared.add((k, *sorted((x,y))))
        split = "dev" if bins[key] < DEV else "holdout"
        bins[key] += 1
        seen.update((a,b))
        yield i, k, split, a, b
        if len(bins) == 18 and min(bins.values()) == REPS:
            return
    raise ValueError("Incomplete sample")


def cases():
    seen, prepared, bins = set(), set(), Counter()
    for _, k, _, a, b in original_cases():
        seen.update((a, b))
        prepared.add((k, *sorted((fields(a,k)[1:], fields(b,k)[1:]))))
    assert len(seen) == 288 and len(prepared) == 144
    for i in range(100000, 200000):
        k = i % 2 + 1
        a, b = sample(2*i), sample(2*i+1)
        if a == b or a in seen or b in seen or not can_use(a,k) or not can_use(b,k):
            continue
        key = (k, truth(a,b,k))
        if bins[key] == 6:
            continue
        x, y = fields(a,k)[1:], fields(b,k)[1:]
        identity = (k, *sorted((x,y)))
        if x == y or identity in prepared:
            continue
        prepared.add(identity)
        bins[key] += 1
        seen.update((a,b))
        yield i, k, "holdout", a, b
        if len(bins) == 18 and min(bins.values()) == 6:
            assert len(seen) == 504 and len(prepared) == 252
            return
    raise ValueError("Incomplete sample")


def question(a, b, k, kind):
    intro = (
        f"Left and Right each have 3 ordered files and 4 tasks (A B C D). "
        f"1=success, 0=observed failure, -=missing. For each task use its first {k} slots. "
        "A system's score is the total number of ones over all selected slots for all four tasks.\n"
        "Occurrence: within each task delete missing entries, keeping all 0 and 1 in order, "
        "then pad on the right with zeros before taking the prefix.\n"
        "File: replace each missing entry by 0 in place before taking the prefix.\n")
    if kind == "bits":
        intro = "Each bit string already contains all selected slots for one side and rule. Count its ones to get that score.\n"
        data = ""
        for name, side in (("Left",a),("Right",b)):
            for rule, col in zip(("Occurrence","File"), fields(side,k)[1:]):
                data += name + " " + rule + ": " + "".join(col) + "\n"
    elif kind in ("rows","checklist"):
        data = (f"Rows are files in order. Characters are tasks A B C D.\nLeft:\n" +
                "\n".join(a) + "\nRight:\n" + "\n".join(b) + "\n")
        if kind == "checklist":
            data += ("Consider the four tasks separately. For each rule count the ones in each task prefix, "
                     "add the four counts per system and compare the totals. Check ties explicitly.\n")
    elif kind == "columns":
        data = ("One line per system. Each space-separated string shows one task's three files in order. "
                "Tasks are A B C D.\nLeft: " + " ".join(fields(a,k)[0]) +
                "\nRight: " + " ".join(fields(b,k)[0]) + "\n")
    elif kind == "prefixes":
        data = ("Preprocessed data below ALREADY apply the two rules and take the prefixes. "
                "Each space-separated string is the selected slots for one task. Tasks are A B C D.\n")
        for name, side in (("Left",a),("Right",b)):
            for rule, col in zip(("Occurrence","File"), fields(side,k)[1:]):
                data += name + " " + rule + ": " + " ".join(col) + "\n"
    else:
        raise ValueError(kind)
    return (intro + data + "For each rule use L if Left scores higher, R if Right scores higher, T for a tie. "
            "Return exactly two uppercase letters with no separator. First Occurrence, then File. No explanation.")


def jobs():
    tasks = []
    for idx,k,split,a,b in cases():
        for swapped,(left,right) in enumerate(((a,b),(b,a))):
            for kind in VARIANTS:
                prompt = question(left,right,k,kind)
                tasks.append(dict(case=idx, k=k, split=split, swapped=swapped, kind=kind,
                    expected=truth(left,right,k), digest=digest(SYSTEM+"\n"+prompt), prompt=prompt))
    assert len(tasks) == len({x["digest"] for x in tasks}) == 648
    return sorted(tasks, key=lambda r: r["digest"])


def fingerprint():
    return digest(json.dumps(jobs(), sort_keys=True, separators=(",",":")))


if __name__ == "__main__":
    print(len(jobs()), fingerprint())
    print(Counter((t["split"], t["expected"]) for t in jobs()))
