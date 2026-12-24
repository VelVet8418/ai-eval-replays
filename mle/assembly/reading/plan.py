"""Generate 24 synthetic inputs, three contracts and two instruction variants."""
from hashlib import sha256
from itertools import product
import json

SYSTEM = "Work only from the synthetic data in this task. Give the requested single character."
MODEL = "glm-5.3-flash"
VARIANTS = ("plain", "checklist")
CONTRACTS = ("occurrence", "file", "unspecified")


def cases():
    """Select by digest within fixed strata. No model responses enter selection."""
    bins = {}
    for k in (1, 2):
        for letters in product("01-", repeat=9):
            rows = tuple(str(i % 2) + "".join(letters[3*i:3*i+3]) for i in range(3))
            if any(row.count("-") > 2 for row in rows) or len(set(rows)) < 3:
                continue
            if not 2 <= letters.count("-") <= 4:
                continue
            if any(all(v == "-" for v in col) for col in zip(*rows)):
                continue
            packed = sum("".join(col).replace("-", "")[:k].count("1") for col in zip(*rows))
            separate = sum(r.count("1") for r in rows[:k])
            early = any("-" in col[:-1] and any(x != "-" for x in col[col.index("-")+1:]) for col in zip(*rows))
            if not early:
                continue
            digest = sha256(f"{k}|{'/'.join(rows)}".encode()).hexdigest()
            bins.setdefault((k, packed != separate), []).append((digest, rows, packed, separate))
    for (k, diff), items in sorted(bins.items()):
        for _, rows, packed, separate in sorted(items)[:6]:
            yield k, rows, (str(packed), str(separate), "?" if diff else str(packed))


def jobs():
    tasks = []
    for i, (k, rows, correct) in enumerate(cases()):
        for rule, answer in zip(CONTRACTS, correct):
            for variant in VARIANTS:
                prompt = (
                    "Three files are already sorted. Each row is one file. Its four columns are tasks A,B,C,D. "
                    "1 means success, 0 means observed failure, - means no record. "
                    f"Count total successes over the first {k} positions PER TASK, then sum across tasks.\n"
                    "Occurrence rule: within each column remove missing entries, keeping all observed failures "
                    "and successes in order. Pad at the end with zeros to length three, then take the prefix.\n"
                    "File rule: replace each missing entry by zero in place, then take the prefix.\n"
                    "If the rule is unspecified, give the common total if both totals agree, otherwise give ?.\n"
                    f"Rule: {rule}. Rows:\n" + "\n".join(rows) + "\n")
                if variant == "checklist":
                    prompt += (
                        "Before answering, consider A,B,C,D separately. For each task record the first "
                        f"{k} symbols after each rule. Count ones in each prefix. Sum each rule's four counts. "
                        "Choose the requested rule or test for agreement if unspecified.\n")
                prompt += "Return only the one-digit total or ?, with no explanation."
                h = sha256((SYSTEM + "\n" + prompt).encode()).hexdigest()
                tasks.append(dict(case=i, contract=rule, variant=variant, expected=answer,
                                  digest=h, prompt=prompt))
    if len(tasks) != 144 or len({j["digest"] for j in tasks}) != 144:
        raise ValueError("Unexpected task set")
    return sorted(tasks, key=lambda j: j["digest"])


if __name__ == "__main__":
    print(json.dumps(jobs(), indent=2))
