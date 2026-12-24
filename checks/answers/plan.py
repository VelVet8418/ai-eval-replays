"""Fixed synthetic multiple-choice items and strictly controlled answer layouts."""
from hashlib import sha256
from itertools import permutations, product
import json

SYSTEM = "Follow the requested output format exactly. For these synthetic tables use only the given integer scores."
MODEL = "glm-5.3-flash"
NAMES = ("3D rendering", "F-test", "C++", "A-frame")
LETTERS = "ABCD"
FORMATS = {"bare": "Answer: Y", "plain": "Answer: Y.", "bold": "Answer: **Y**",
           "bold_period": "Answer: **Y**.", "ascii": "Answer: Y. NAME", "fullwidth": "Answer: Y． NAME"}


def layout(kind, picked, rejected, name):
    line = FORMATS[kind].replace("Y", picked).replace("NAME", name)
    return line if kind == "bare" else f"I ruled out ({rejected}).\n{line}"


def jobs():
    result = []
    for idx, (p, winner) in enumerate(product(permutations(range(4)), ("highest", "lowest"))):
        # Two tables per permutation, with different names at the winning extremes.
        points = (2, 11, 25, 36) if winner == "highest" else (8, 42, 29, 13)
        names = [NAMES[n] for n in p]
        scores = [points[n] for n in p]
        best, worst = (max, min) if winner == "highest" else (min, max)
        gold = LETTERS[scores.index(best(scores))]
        other = LETTERS[scores.index(worst(scores))]
        table = "\n".join(f"{l} | {name} | {score}" for l, name, score in zip(LETTERS, names, scores))
        for kind in FORMATS:
            a = f"Which option has the {winner} score?\nLetter | Name | Score\n{table}\n"
            opposite = "lowest" if winner == "highest" else "highest"
            inst = "Replace Y with the winning letter."
            if kind != "bare":
                inst += f" Replace X with the letter having the {opposite} score."
            if kind in ("ascii", "fullwidth"):
                inst += " Replace NAME with the winning name copied exactly."
                inst += (" Use the fullwidth period U+FF0E after Y." if kind == "fullwidth"
                         else " Use the ASCII period U+002E after Y.")
            prompt = a + inst + " Preserve punctuation, spaces and markup. Write only the following template with replacements.\n" + layout(kind, "Y", "X", "NAME")
            digest = sha256((SYSTEM + "\n" + prompt).encode()).hexdigest()
            result.append(dict(item=idx, kind=kind, gold=gold, other=other, names=names,
                               prompt=prompt, digest=digest))
    assert len(set(j["digest"] for j in result)) == len(result) == 288
    return sorted(result, key=lambda r: r["digest"])


def observe(j, output):
    """Accept exact templates only. Persist finite choice indices, never arbitrary text."""
    msg = output.strip().replace("\r\n", "\n")
    k = j["kind"]
    for picked in LETTERS:
        for rejected in (LETTERS if k != "bare" else "-"):
            for i, name in (enumerate(NAMES) if k in ("ascii", "fullwidth") else [(-1, "")]):
                if msg == layout(k, picked, rejected, name):
                    return [picked, rejected, i]
    return None


if __name__ == "__main__":
    for j in jobs():
        print(json.dumps(j, sort_keys=True))
