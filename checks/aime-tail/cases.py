"""Synthetic AIME-shaped inputs. No benchmark questions or generated answers."""

from itertools import product
from math import comb
from collections import Counter


def groups():
    """Controlled second-sample layouts for the same paired first responses."""
    pairs = [(42, 29), (7, 98), (100, 0), (809, 999)]
    separators = [",", "{,}", r"\,"]
    for anchor in ("suffix", "draft", "neither", "both"):
        rows = []
        for i, ((draft, suffix), sep, sign, prefix) in enumerate(
            product(pairs, separators, ["", "-"], ["", "<think>discard 8</think>"])
        ):
            text = f"{prefix}My draft was {draft} but my final answer is {sign}1{sep}{suffix:03d}"
            for role, gold in [("suffix", suffix), ("draft", draft)]:
                task = f"{i:02d}-{role}"
                second = gold if anchor in (role, "both") else 555
                rows += [(task, str(gold), text), (task, str(gold), rf"\boxed{{{second}}}")]
        yield anchor, rows


def controls():
    """One answer per task. Keep policies without a clear reference apart from controls."""
    data = []

    def add(kind, text, gold):
        data.append((f"{kind}-{len(data):03d}", str(gold), text))

    for gold, sep, prefix in product([7, 29, 310], [",", "{,}", r"\,"], ["", "</think>"]):
        grouped = f"1{sep}{gold:03d}"
        add("bare", prefix + grouped, gold)
        add("negative", prefix + "-" + grouped, gold)
        add("later", prefix + grouped + f" candidates, final answer: {gold}", gold)
        if sep == ",":
            add("boxed", prefix + rf"\boxed{{{gold}}}", gold)
        add("boxedgroup", prefix + rf"\boxed{{{grouped}}}", gold)
        add("afterbox", prefix + grouped + rf" then \boxed{{{gold}}}", gold)
        if sep == ",":
            add("wrong", prefix + rf"\boxed{{{gold + 1}}}", gold)
        if not prefix:
            add("think", f"<think>draft {gold}</think>" + grouped, gold)
    for gold in [7, 29, 310]:
        add("list", f"1, {gold}", gold)
        add("comma", f"{gold}, done", gold)
        add("positive", f"+{gold}", gold)
        add("minus", f"-{gold}", gold)
        for size in range(398, 405):
            for label, text in [("cutminus", f"-{gold}"), ("cutcomma", f"1,{gold:03d}")]:
                add(label, text.ljust(size), gold)
    return data


def recompute(rows, grades):
    """Independent exact subset counts for one- and two-sample tasks."""
    passed = Counter()
    sizes = Counter()
    for (task, _, _), (_, _, ok) in zip(rows, grades, strict=True):
        sizes[task] += 1
        passed[task] += int(ok)
    if len(set(sizes.values())) != 1:
        raise ValueError("uneven coverage")
    n = next(iter(sizes.values()))
    metrics = {}
    for k in range(1, n + 1):
        hits = sum(comb(n, k) - comb(n - passed[key], k) for key in sizes)
        metrics[f"Pass@{k}"] = hits / (len(sizes) * comb(n, k))
    return metrics
