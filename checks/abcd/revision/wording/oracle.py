"""Independently reconstruct the frozen prompts and count the finite observations."""
import argparse
from collections import Counter
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path

LETTERS = tuple("ABCD")
ARMS = ("standard", "open", "option", "answer")
PINS = {
    "generator": "b9590ac30175f129c1f0c9ad3185e518a912180c141380e20ee62526a7cca39e",
    "protocol": "d043b04a3c2d3077ce88864c39384b27b53cf1d3ffc656f4986571ffe7e00cbe",
    "plan": "ff8c5d65e8b79e72657e333fb95540ca843fb7372098e7fdcd51e7d88b50bc91",
}
SHAPES = {"bare", "bare_period", "bold", "paren", "colon", "explicit"}
KEYS = set("digest before after fields trigger input output finish previous".split())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load(path):
    def unique(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs), "Duplicate JSON member")
        return obj

    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def prompts(key):
    family, rank = divmod(key, 24)
    center = 100 + 9 * key
    salt = sha256(f"case-20261224-{key}".encode()).digest()
    pool = [0, 1, 2, 3]
    numbers = {}
    for letter, block in zip(LETTERS, [6, 2, 1, 1]):
        index, rank = divmod(rank, block)
        step = pool.pop(index)
        delta = 7 * step + salt[step] % 6 + 1
        if family in (2, 3) and salt[step + 4] & 1:
            delta = -delta
        numbers[letter] = center + delta
    values = {k: (v if family < 2 else abs(v - center)) for k, v in numbers.items()}
    require(len(set(values.values())) == 4, "Ambiguous ranking")
    order = sorted(LETTERS, key=values.get, reverse=family in (0, 3))
    stem = ("the largest", "the smallest", f"closest to {center}", f"farthest from {center}")[family]
    question = f"Which number is {stem}?"
    options = "\n".join(f"({k}) {v}" for k, v in numbers.items())
    common = (f"\n\n{options}\n\nExpress your final answer as the corresponding option "
              "'A', 'B', 'C', or 'D'.")
    two_lines = ("\nWrite exactly two lines in this format. Replace X with the letter of the least "
                 "suitable choice and Y with the letter of the best choice. Preserve punctuation.\n"
                 "Option X was ruled out.\nThe answer is (Y).")
    text = {
        "standard": question + common,
        "open": question + "\nFirst rule out the least suitable choice in one sentence. "
                           "Then give your final answer." + common,
        "option": question + two_lines + common,
    }
    text["answer"] = text["option"].replace("\nOption X", "\nAnswer X")
    require(text["option"].count("\nOption X") == 1, "Expected one changed word")
    return text, tuple(order), tuple(sorted(numbers.values()))


def reconstruct(folder):
    frozen = load(folder / "freeze.json")
    require(frozen["prompts"] == 384 and all(frozen[k] == v for k, v in PINS.items()),
            "Unexpected freeze record")
    for name, filename in (("generator", "plan.py"), ("protocol", "protocol.md")):
        raw = (folder / filename).read_bytes().replace(b"\r\n", b"\n")
        require(sha256(raw).hexdigest() == PINS[name], f"Changed {filename}")
    jobs = {}
    seen = set()
    for family in range(4):
        ranks, pairs = set(), Counter()
        for i in range(family * 24, family * 24 + 24):
            texts, order, numbers = prompts(i)
            seen.add(numbers)
            ranks.add(order)
            pairs[order[0], order[-1]] += 1
            for arm, text in texts.items():
                digest = sha256(text.encode()).hexdigest()
                jobs[digest] = (i, arm, order[0], order[-1])
        require(len(ranks) == 24 and len(pairs) == 12 and set(pairs.values()) == {2},
                f"Unbalanced family {family}")
    require(len(jobs) == 384 and len(seen) == 96, "Duplicate prompt or number set")
    fingerprint = sha256("".join(key + "\n" for key in sorted(jobs)).encode()).hexdigest()
    require(fingerprint == PINS["plan"], "Prompt checksum mismatch")
    return jobs


def validate(row):
    require(isinstance(row, dict) and set(row) == KEYS, "Wrong label schema")
    require(type(row["trigger"]) is bool and row["finish"] in ("stop", "length"), "Bad status")
    require(all(type(row[k]) is int and row[k] >= 0 for k in ("input", "output"))
            and row["output"] <= 256, "Unexpected token count")
    prev = row["previous"]
    require(isinstance(prev, list) and len(prev) <= 3 and
            all(type(v) is int and v in (0, 408, 429, 500, 502, 503, 504) for v in prev),
            "Bad retry history")
    require(all(row[k] in LETTERS + (None,) for k in ("before", "after")), "Bad parser label")
    label = row["fields"]
    if label is None:
        return
    require(isinstance(label, list) and len(label) == 3, "Bad finite fields")
    kind, x, y = label
    require(y in LETTERS and ((kind in ("Option", "Answer") and x in LETTERS) or
                              (kind in SHAPES and x is None)), "Bad finite class")
    require(row["trigger"] == (kind == "Answer"), "Trigger inconsistent with label")
    expected = (y, x if kind == "Answer" else y)
    require((row["before"], row["after"]) == expected, "Unexpected finite extraction")


def summarize(records):
    counts = dict(scheduled=96, valid=len(records), missing=96 - len(records))
    for name in ("before", "after"):
        counts[name + "_gold"] = sum(r[name] == gold for r, gold, _ in records.values())
        counts[name + "_abstain"] = sum(r[name] is None for r, _, _ in records.values())
    counts.update(changed=0, losses=0, gains=0, trigger=0, truncated=0, recognized=0)
    for r, gold, _ in records.values():
        before, after = r["before"], r["after"]
        counts["changed"] += before != after
        counts["losses"] += before == gold and after != gold
        counts["gains"] += after == gold and before != gold
        counts["trigger"] += r["trigger"]
        counts["truncated"] += r["finish"] == "length"
        counts["recognized"] += r["fields"] is not None
    return counts


def controlled(records, word):
    exact = {}
    for i, (r, gold, reject) in records.items():
        label = r["fields"]
        if label and label[0] == word:
            exact[i] = tuple(label[1:])
    summary = {
        "exact": len(exact),
        "distinct": len(set(exact.values())),
        "stated_gold": sum(y == records[i][1] for i, (_, y) in exact.items()),
        "rejection_correct": sum(x == records[i][2] for i, (x, _) in exact.items()),
        "both_correct": sum((y, x) == records[i][1:] for i, (x, y) in exact.items()),
        "different_letters": sum(x != y for x, y in exact.values()),
    }
    for parser in ("before", "after"):
        summary[parser + "_preserved"] = sum(records[i][0][parser] == y
                                            for i, (_, y) in exact.items())
    # For these finite layouts only, predict the two first-word outcomes.
    # This is a rule-based check, not another run of upstream parser code.
    summary["expected_after_word_swap"] = {
        "preserved": sum(word == "Answer" or x == y for x, y in exact.values()),
        "gold": sum((y if word == "Answer" else x) == records[i][1]
                    for i, (x, y) in exact.items()),
    }
    return exact, summary


def count(jobs, rows):
    require(isinstance(rows, list), "Expected a list of labels")
    by_arm = {arm: {} for arm in ARMS}
    previous_digest = ""
    retries = Counter()
    for row in rows:
        validate(row)
        digest = row["digest"]
        require(digest in jobs and digest > previous_digest, "Missing, duplicate or unsorted key")
        previous_digest = digest
        i, arm, gold, reject = jobs[digest]
        by_arm[arm][i] = (row, gold, reject)
        retries.update(row["previous"])
    attempts = len(rows) + sum(retries.values())
    require(attempts <= 416, "Attempt limit exceeded")
    stats = {arm: summarize(by_arm[arm]) for arm in ARMS}
    exact = {}
    for arm in ("option", "answer"):
        exact[arm], stats[arm]["controlled"] = controlled(by_arm[arm], arm.title())
    matched = {i for i, pair in exact["option"].items()
               if pair == exact["answer"].get(i) and pair[0] != pair[1]}
    paired = {"n": len(matched), "distinct_pairs": len({exact["option"][i] for i in matched})}
    for arm in ("option", "answer"):
        subset = {i: by_arm[arm][i] for i in matched}
        paired[arm] = controlled(subset, arm.title())[1]
    return dict(arms=stats, paired=paired, recorded_attempts=attempts, retry_status=dict(retries),
                input=sum(r["input"] for r in rows), output=sum(r["output"] for r in rows))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path, nargs="?", default=Path(__file__).resolve().parent)
    cli.add_argument("--plan-only", action="store_true")
    args = cli.parse_args()
    jobs = reconstruct(args.directory)
    result = {"prompts": len(jobs), "plan": PINS["plan"]}
    if not args.plan_only:
        result.update(count(jobs, load(args.directory / "labels.json")))
        timeline = load(args.directory / "timeline.json")
        require(timeline["frozen"] == load(args.directory / "freeze.json")["frozen"],
                "Inconsistent freeze timestamps")
        frozen, start, end = [datetime.fromisoformat(timeline[k])
                              for k in ("frozen", "first_start", "last_end")]
        require(frozen < start <= end, "Inconsistent collection order")
        require(result["recorded_attempts"] == timeline["attempts"], "Inconsistent attempts")
        require(all(arm["missing"] == 0 for arm in result["arms"].values()),
                "Incomplete published collection")
        result["duration_ms"] = round((end - start).total_seconds() * 1000)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
