"""Synthetic inputs for three independent checks. No downloads or model calls."""
from itertools import product


def hle():
    layouts = {
        "plain": "{answer}",
        "leading": "<think>\nAnswer: draft\n</think>\n{answer}",
        "leading-two": "<think>\nAnswer: draft\n</think>\n<think>\nnotes\n</think>\n{answer}",
        "only-thought": "<think>\n{answer}\n</think>\nNo response.",
        "open-only": "<think>\n{answer}",
        "open-after": "{answer}\n<think>\nAnswer: draft",
        "closed-after": "{answer}\n<think>\nAnswer: draft\n</think>",
        "open-note": "{answer}\n<think>\nchecking",
        "closed-note": "{answer}\n<think>\nchecking\n</think>",
        "between": "<think>\nnotes\n</think>\n{answer}\n<think>\nchecking\n</think>\nDone.",
        "second-answer": "Answer: first\n<think>\nAnswer: draft\n</think>\n{answer}",
        "revised": "{answer}\n<think>\nAnswer: draft\n</think>\nAnswer: revised",
    }
    for layout, label, answer, confidence, eol in product(
        layouts, ("Answer:", "**aNsWeR** ："), ("42", "**$42$**", "7", ""),
        (False, True), ("\n", "\r\n"),
    ):
        line = label + " " + answer + ("\nConfidence: 90%" if confidence else "")
        body = layouts[layout].format(answer=line).replace("\n", eol)
        want = None if layout in ("only-thought", "open-only") or not answer else "7" if answer == "7" else "42"
        if layout == "revised":
            want = "revised"
        yield layout, body, want


def aime():
    for gold in (0, 1, 7, 12, 42, 99, 234, 999):
        for command, padded, alternate in product(("boxed","framebox"), (False,True), (False,True)):
            value = f"{gold:03d}" if padded else str(gold)
            for label, content in [
                ("valid", value), ("other", str(gold + 1)), ("comma", "1," + value),
                ("draft", "wrong, " + value), ("list", "5,8," + value),
                ("trailing", value + ","), ("fraction", "3." + value),
                ("underscores", value[:-1] + "_" + value[-1] if len(value) > 1 else "_"+value),
            ]:
                inner = f"  {content}  " if alternate else content
                previous = r"\boxed{505} " if alternate else ""
                yield label, previous + "\\" + command + "{" + inner + "}", gold
        for label, text in [
            ("fallback", "Unboxed 3, then " + str(gold)),
            ("empty", "Working: " + str(gold) + r" \boxed{}"),
            ("nested", r"\boxed{{" + str(gold) + "}}"),
            ("blank", r"\boxed{" + str(gold) + r"} then \framebox{ }"),
            ("no-number", "No answer."),
            ("plain-comma", "wrong," + str(gold)),
        ]:
            yield label, text, gold


def ocr():
    for kind, term, prediction in product(
        ("Scene Text Recognition", "Handwritten Mathematical Expression Recognition"),
        ("red", "x y", "A\nB", "42", "red apple"),
        ("red", "RED", "e", "blue", "x\ny", "xy", "a b", "AB", "4", "42", "", "a red apple"),
    ):
        for label, aliases in [
            ("scalar", term), ("single", [term]), ("leading", ["", term]),
            ("trailing", [term, " \n "]), ("blanks", ["", " \n"]), ("empty", []),
        ]:
            for source in ("metadata", "target"):
                yield kind, term, prediction, label, aliases, source
