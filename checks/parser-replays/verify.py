"""Recompute parser comparisons offline, including the transport stub and grade reports."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy

HERE = Path(__file__).resolve().parent
PIN = "6fcbf458dd2dcccb8de9eefe919e713510b22ee7895ba377bf52c4ed0d144d85"


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def canonical(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False).encode()


def equal(got, want, reason):
    check(canonical(got) == canonical(want), reason)


def records():
    raw = (HERE / "hosts.json").read_bytes()
    check(sha256(raw).hexdigest() == PIN, "host manifest")
    manifest = json.loads(raw)
    for f, digest in manifest["files"].items():
        check(sha256((HERE / f).read_bytes()).hexdigest() == digest, f)
    found = {}
    for key, hashes in manifest["digests"].items():
        data = (HERE / (key + ".json")).read_bytes()
        found[key] = json.loads(data)
        check(data == canonical(found[key]) + b"\n", "noncanonical " + key)
        check(hashes == dict.fromkeys(("Windows", "Linux"), sha256(data[:-1]).hexdigest()), key)
    return found


def test_counts(doc, required):
    check(set(doc["tests"].values()) <= {"passed", "failed"}, "unexpected pytest status")
    groups = Counter((node.split("::")[0], outcome) for node,outcome in doc["tests"].items())
    check(groups == required, "pytest groups")


def hle(which, rec, inputs):
    window = which in ("head", "both")
    local_line = which in ("line", "both")
    one, two = "tests/eval/test_hle_answer.py", "tests/unit/test_hle_extract.py"
    test_counts(rec, Counter({(one,"passed"):23 if local_line else 15, (one,"failed"):0 if local_line else 8,
                              (two,"passed"):8 if window else 3, (two,"failed"):0 if window else 5}))
    predictions = []
    diffs = Counter()
    for i, ((shape, text, expected), row) in enumerate(zip(inputs, rec["rows"][:384], strict=True)):
        # The generated texts have one line for each tag, label or field.
        # An empty last answer can pick up the first subsequent nonempty line
        # under the original cross-line rule. No production regex is imported.
        lines = text.splitlines()
        closed = [j for j,s in enumerate(lines) if s == "</think>"]
        boundary = (closed[-1] + 1) if closed else 0
        payload = text.rsplit("</think>", 1)[-1].strip()
        if window:
            lines = lines[boundary:]
            if "<think>" in lines:
                lines = lines[:lines.index("<think>")]
        pos = [j for j,s in enumerate(lines) if s.startswith(("Answer:", "**aNsWeR** ："))]
        value = None
        if pos:
            n = pos[-1]
            value = lines[n].replace("：", ":").split(":", 1)[1].strip()
            if not value and not local_line and n + 1 < len(lines):
                value = lines[n+1]
            value = value.strip("*$ ") or None
        equal(row, [value, value == "42", value == "42", payload, False], f"HLE {which} {shape} {i}")
        predictions.append(value)
        if value != expected:
            diffs[shape] += 1
    partial = ["42", "42" if window else "draft", None if window else "42"]
    equal(rec["rows"][384:], [[p, p=="42", False, None, False] for p in partial], "length controls")
    predictions.extend(partial)
    check(sum(diffs.values()) == dict(base=164, line=112, head=96, both=72)[which], "outside-tag reading")
    if which == "both":
        check(diffs == {"closed-after":24,"closed-note":24,"between":24}, "remaining cases")
    equal(rec["summary"], dict(bench="hle", judge="llm", judge_model="stub", coverage_complete=True,
          num_tasks=387, num_rollouts=387, truncated_rollouts=3, extract_failed=predictions.count(None)/387,
          rule_vs_llm_agreement=(387-predictions[:384].count("42"))/387, score=0.0), "HLE summary")


def aime(which, rec, inputs):
    head = which == "head"
    test_counts(rec, Counter({("tests/test_aime_boxed.py","passed"):7 if head else 4,
                              ("tests/test_aime_boxed.py","failed"):0 if head else 3}))
    correct = 0
    for i, ((kind, response, gold), row) in enumerate(zip(inputs, rec["rows"], strict=True)):
        if kind in ("fallback", "plain-comma", "empty"):
            raw = str(gold)
        elif kind == "no-number":
            raw = ""
        else:
            raw = response.rsplit("\\",1)[-1].split("{",1)[1].split("}",1)[0]
            if not head:
                raw = raw.rsplit(",",1)[-1]
            raw = raw.strip()
        parsed = int(raw.replace("_","")) if re.fullmatch(r"\d+(?:_\d+)?", raw) else None
        equal(row, [raw, parsed, int(parsed == gold)], f"AIME {kind} {i}")
        correct += parsed == gold
    check(correct == (140 if head else 332) and rec["score"] == correct / len(inputs), "AIME grade")


def ocr(which, rec, inputs):
    def match(kind, answer, message):
        def normal(text):
            return (text.strip().replace(" ","").replace("\n","") if kind.startswith("Handwritten")
                    else text.strip().lower().replace("\n"," "))
        return normal(answer) in normal(message)
    for i, ((kind, term, reply, tag, choices, source), got) in enumerate(zip(inputs, rec["rows"], strict=True)):
        expected = tag not in ("blanks", "empty") and match(kind, term, reply)
        if which == "base":
            if tag in ("leading", "trailing", "blanks"):
                expected = True
            if source == "metadata" and tag == "scalar":
                expected = any(match(kind, char, reply) for char in term)
        equal(got, int(expected), f"OCR {tag} {i}")


def verify():
    doc = records()
    design = runpy.run_path(str(HERE / "design.py"))
    items = {k:list(design[k]()) for k in ("hle","aime","ocr")}
    check([len(v) for v in items.values()] == [384,560,1440], "case counts")
    for key, data in doc.items():
        study, arm = key.split("-")
        {"hle":hle, "aime":aime, "ocr":ocr}[study](arm, data, items[study])
    check(len({t for _,t,_ in items["hle"]}) == 376, "HLE unique strings")
    check(len({frozenset(v["tests"]) for k,v in doc.items() if k.startswith("hle-")}) == 1, "HLE tests")
    check(doc["aime-base"]["tests"].keys() == doc["aime-head"]["tests"].keys(), "AIME tests")
    a, b = (doc["aime-" + arm]["rows"] for arm in ("base","head"))
    diff = [(kind,t,g) for (kind,t,g),x,y in zip(items["aime"],a,b,strict=True) if x[2] != y[2]]
    check(Counter(k for k,_,_ in diff) == {"comma":64, "draft":64, "list":64}
          and len({(t,g) for _,t,g in diff}) == 168 and len({(t,g) for _,t,g in items["aime"]}) == 472
          and sum(x[0] != y[0] for x,y in zip(a,b,strict=True)) == 256, "AIME pair counts")
    pairs = Counter(zip(doc["ocr-base"]["rows"],doc["ocr-head"]["rows"],strict=True))
    check(pairs == {(1,0):735,(0,0):593,(1,1):112}, "OCR score movements")
    print("DeepInfer | 31 combined tests, 384 completed inputs, 3 length controls, 72 interpretation differences.")
    print("GPT-OSS | 560 rows, 192 scores changed, 168 distinct changed response and gold pairs.")
    print("OCRBench | 1440 scorer cases with lightweight objects, 735 changed decisions.")


if __name__ == "__main__":
    verify()
