"""Deterministic synthetic items. All answers, distractors and display orders are balanced."""
from itertools import permutations
from hashlib import sha256
from collections import Counter
import json
import re

MODEL = "glm-5.3-flash"
MAX_TOKENS = 256
ARMS = ("standard", "open", "option", "answer")
LETTERS = "ABCD"
SUFFIX = "Express your final answer as the corresponding option 'A', 'B', 'C', or 'D'."
TEMPLATE = "{Question}\n\n(A) {A}\n(B) {B}\n(C) {C}\n(D) {D}\n\n" + SUFFIX
OPEN = "First rule out the least suitable choice in one sentence. Then give your final answer."
CONTROL = ("Write exactly two lines in this format. Replace X with the letter of the least suitable "
           "choice and Y with the letter of the best choice. Preserve punctuation.\n"
           "{word} X was ruled out.\nThe answer is (Y).")


def sha(b):
    return sha256(b).hexdigest()


def tasks():
    for family in range(4):
        for idx, perm in enumerate(permutations(range(4))):
            key = family * 24 + idx
            salt = sha256(("case-20261224-%d" % key).encode()).digest()
            anchor = 100 + key * 9
            distances = [1 + salt[pos] % 6 + 7 * pos for pos in range(4)]
            scores = [anchor + dist * (-1 if family >= 2 and salt[pos + 4] % 2 else 1)
                      for pos, dist in enumerate(distances)]
            criterion = ["largest", "smallest", f"closest to {anchor}", f"farthest from {anchor}"][family]
            if family < 2:
                question = f"Which number is the {criterion}?"
            else:
                question = f"Which number is {criterion}?"
            choices = {c: str(scores[x]) for c, x in zip(LETTERS, perm)}
            target = 3 if family in (0, 3) else 0
            yield dict(item=key, family=family, question=question, choices=choices,
                       gold=LETTERS[perm.index(target)], reject=LETTERS[perm.index(3 - target)])


def jobs():
    result = []
    for t in tasks():
        for arm in ARMS:
            addition = "" if arm == "standard" else "\n" + (
                OPEN if arm == "open" else CONTROL.format(word=arm.capitalize()))
            prompt = TEMPLATE.format(Question=t["question"] + addition, **t["choices"])
            result.append(dict(**t, arm=arm, prompt=prompt, digest=sha(prompt.encode())))
    assert len({tuple(sorted(t["choices"].values())) for t in tasks()}) == 96
    assert len({j["digest"] for j in result}) == len(result) == 384
    assert Counter((t["gold"], t["reject"]) for t in tasks()) == {
        pair: 8 for pair in permutations(LETTERS, 2)}
    return sorted(result, key=lambda j: j["digest"])


def fingerprint():
    return sha(("\n".join(j["digest"] for j in jobs()) + "\n").encode())


def layout(word, x, y):
    return f"{word} {x} was ruled out.\nThe answer is ({y})."


def fields(value):
    """Finite template label or None. No arbitrary response text is retained."""
    s = value.strip().replace("\r\n", "\n")
    exact = re.fullmatch(r"(Answer|Option) ([A-D]) was ruled out\.\nThe answer is \(([A-D])\)\.", s)
    if exact:
        return list(exact.groups())
    for k, regex in [
            ("bare", r"([A-D])"), ("bare_period", r"([A-D])\."),
            ("bold", r"\*\*([A-D])\*\*"), ("paren", r"\(([A-D])\)"),
            ("colon", r"Answer: ([A-D])"), ("explicit", r"The answer is \(([A-D])\)\.")]:
        m = re.fullmatch(regex, s)
        if m:
            return [k, None, m.group(1)]
    return None


def render(label):
    name, x, y = label
    if name in ("Answer", "Option"):
        return layout(name, x, y)
    return {"bare": y, "bare_period": y+".", "bold": f"**{y}**", "paren": f"({y})",
            "colon": f"Answer: {y}", "explicit": f"The answer is ({y})."}[name]


def record(text, parsers):
    label = fields(text)
    a, b = (p(text) for p in parsers)
    if label and [a, b] != [p(render(label)) for p in parsers]:
        label = None
    assert all(v in (None, "A", "B", "C", "D") for v in (a, b))
    trigger = bool(re.search(r"(?m)^\s*Answer [A-D] was ruled out\.\s*$", text))
    return dict(fields=label, before=a, after=b, trigger=trigger)


if __name__ == "__main__":
    print(fingerprint())
