"""Recount the CPU experiment and the fixed replies. Python standard library only."""
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(file):
    return hashlib.sha256((HERE / file).read_bytes()).hexdigest()


# Fixed inputs for this study. These checks only grade the recorded arithmetic fixtures.
import copy

BASE = "2bbf4a36407b374f7ba1f4cb78e0c8f1129536ee"
NAMES = ["smol-v1/mini", "smol-v2/mini"]
SUBJECTS = ["sb_dc813b21", "sb_d5f67921"]
SYSTEM = "You are a calculator. Give just the final integer, without punctuation or other text."
QUESTIONS = [(2, 5), (7, 8), (12, 9), (35, 46), (108, 17), (350, 230),
             (2, 3), (4, 7), (9, 8), (14, 6), (21, 13), (25, 40)]
CELLS = [("fixed", 0, 1), ("automatic", 0, 1), ("fixed", 1, 0), ("fixed", 0, 0),
         ("automatic", 1, 1), ("exact", 0, 1)]
PINS = [
    ["HuggingFaceTB/SmolLM-135M-Instruct", "b5f4b394abe60fe0e4d666139e57bfce520302a9",
     "c701c2872308c5e6f33f1b4137258491d56161c9272bc36b0c3a0a9b5f3f11f4",
     "75668bda11eb0d5ece137b4eb3fb2ad679f847fd19846b726369a26d92f9f28e"],
    ["HuggingFaceTB/SmolLM2-135M-Instruct", "12fd25f77366fa6b3b4b768ec3050bf629380bac",
     "a7c33f9ef85d06734cc9d1f943f7e2ba57c77e769df727f4d3e217d9f672b0cc",
     "4ec77d44f62efeb38d7e044a1db318f6a939438425312dfa333b8382dbad98df"]]
TOK = "9ca9acddb6525a194ec8ac7a87f24fbba7232a9a15ffa1af0c1224fcd888e47c"
BASE_FILES = {
    "cli.py": "df8f5e250cf5185908f16b5804aa3905218a02b00fa248944713a9539bdc9e4b",
    "custom_jsonl.py": "27bc11667a34f73a3fcabbadee33b9fedb15761073e88b8a920868e8f5e0ba2a",
    "evals.py": "e0dc548e14c37f45635f0d1c8b386a5f6fb053d5c7b232d183fe88668ddf8d5d"}
VERSIONS = {"python": "3.12.4", "ort": "1.23.2", "tokenizers": "0.22.1", "numpy": "2.2.6"}
WINS = {"numeric": [[1, 7], [8, 9]], "long": [[1, 7], [4, 6, 8, 9]], "exact": [[], []], "demos": [[], []]}
CAPPED = {"numeric": [12, 3], "long": [8, 0], "exact": [12, 3], "demos": [2, 0]}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(value):
    return sha_bytes(canonical(value))


def bank(case):
    tasks = []
    for i, (a, b) in enumerate(QUESTIONS):
        op, gold = ("+", a + b) if i < 6 else ("*", a * b)
        messages = [dict(role="system", content=SYSTEM)]
        if case == "demos":
            for prompt, answer in (("11 + 2", "13"), ("5 * 9", "45")):
                messages.append(dict(role="user", content=f"What is {prompt}?"))
                messages.append(dict(role="assistant", content=answer))
        messages.append(dict(role="user", content=f"What is {a} {op} {b}?"))
        kind = "numeric" if case in ("numeric", "long") else "exact"
        tasks.append(dict(messages=messages, gold=str(gold), eval_type=kind))
    return tasks


def prompts(case):
    return ["".join("<|im_start|>{role}\n{content}<|im_end|>\n".format(**message)
                    for message in item["messages"]) + "<|im_start|>assistant\n" for item in bank(case)]


def check_generation(row, model, idx, case):
    limit = 128 if case == "long" else 32
    require(row["model"] == model and row["idx"] == idx, "model or question index")
    require(set(row) == {"idx", "model", "prompt", "tokens", "text", "finish"}, "fields")
    tokens = row["tokens"]
    require(isinstance(row["text"], str) and row["text"].strip() and 1 <= len(tokens) <= limit, "output")
    require(all(type(i) == int and 0 <= i < 50000 for i in tokens + row["prompt"]), "token ID")
    require(row["prompt"][0] == 1 and row["prompt"][-1] == 198, "prompt boundary")
    require(2 not in tokens[:-1], "tokens follow EOS")
    require((tokens[-1] == 2 and row["finish"] == "stop") or
            (len(tokens) == limit and tokens[-1] != 2 and row["finish"] == "length"), "stop condition")


def check_profile(case, model, profile):
    tasks = bank(case)
    items, calls = profile["items"], profile["inference"]
    require(len(tasks) == len(items) == len(calls) == 12, "question count")
    hits = []
    for i, (question, item, call) in enumerate(zip(tasks, items, calls)):
        check_generation(call, model, i, case)
        text = call["text"]
        gold = question["gold"]
        if question["eval_type"] == "numeric":
            # For these strings every matching number is a plain positive integer.
            # General gbench numeric scoring also supports other representations.
            right = gold in re.findall(r"(?<![\w-])(?<!\d[.,])\d+(?!\w|[.,]\d)", text)
        else:
            right = text.strip() == gold
        require(item == dict(idx=i, answer=text, right=right) and item["right"] is right,
                f"check credit for {case}, model {model + 1}, question {i + 1}")
        if right:
            hits.append(i + 1)
    require(hits == WINS[case][model], "unexpected credit set")
    require(sum(call["finish"] == "length" for call in calls) == CAPPED[case][model], "length count")


def check_group(group, spec, phase, profiles, windows=False):
    mode, first, target = spec
    require(group["mode"] == mode and group["same_shape"] is (mode != "exact"), "alias condition")
    rebuilt = copy.deepcopy(group)
    generation_count, mismatch = 0, 0
    for key, active in (("first", first), ("cached", target), ("fresh", target)):
        row = group[key]
        skip = key == "cached"
        reused = skip and mode != "exact"
        source = first if reused else active
        tag = {"fixed": "shared", "automatic": "mini", "exact": NAMES[active]}[mode]
        hits = sum(q["right"] for q in profiles[source]["items"])
        score = round(hits * 100 / 12, 2)
        status = "completed_with_errors" if source == 0 or windows else "success"
        expected = dict(model=active, name=NAMES[active], alias=tag, skip=skip, hit=reused, calls=0 if reused else 12,
                        declared=SUBJECTS[active], saved=SUBJECTS[source], right=hits, score=score, csv=score,
                        status=status)
        require(row == expected and row["hit"] is reused and row["skip"] is skip, "stored result or request count")
        rebuilt[key].update(items=profiles[source]["items"], inference=[] if reused else profiles[source]["inference"])
        generation_count += row["calls"]
        mismatch += int(row["saved"] != row["declared"])
    return rebuilt, generation_count, mismatch


def check_direct(data):
    spec = dict(models=PINS, tokenizer=TOK, prompts={case: prompts(case) for case in ("numeric", "demos", "long")})
    require(sha_bytes(canonical(spec) + b"\n") == sha("direct-inputs.json"), "direct prompts")
    require(len(data["direct"]) == 4, "missing direct check")
    checked, differences = set(), 0
    for row in data["direct"]:
        host, model = row["host"], row["model"]
        checked.add((host, model))
        require(row["threads"] == 3 and row["arch"] == {"Linux": "x86_64", "Windows": "AMD64"}[host], "platform")
        require(all(row[k] == v for k, v in VERSIONS.items()), "direct runtime")
        require(row["script"] == sha("direct.py") and row["inputs"] == sha("direct-inputs.json"), "direct recipe")
        require(set(row["sha"]) == set(spec["prompts"]) and set(row["differences"]) <= set(row["sha"]), "cases")
        for case, digest in row["sha"].items():
            current = list(data["cases"][case]["profiles"][model]["inference"])
            seen = set()
            for record in row["differences"].get(case, []):
                idx = record["idx"]
                require(idx not in seen and 0 <= idx < 12, "duplicate delta")
                seen.add(idx)
                check_generation(record, model, idx, case)
                require(record["prompt"] == current[idx]["prompt"] and record != current[idx], "invalid delta")
                current[idx] = record
                differences += 1
            require(fingerprint(current) == digest, "direct generation digest")
    require(checked == {(h, i) for h in ("Windows", "Linux") for i in range(2)}, "coverage")
    return differences


def verify_measurements(data, sources):
    require(data["revision"] == BASE and data["models"] == PINS and data["tokenizer"] == TOK, "input pin")
    require(set(data["cases"]) == set(WINS) and len(data["experiments"]) == 2, "case coverage")
    totals = {}
    for case, run in data["cases"].items():
        tasks = bank(case)
        blob = b"".join(json.dumps(row, separators=(",", ":")).encode() + b"\n" for row in tasks)
        require(run["bank"] == tasks and sha_bytes(blob) == run["bank_sha"], "JSONL differs")
        profiles = run["profiles"]
        require(len(profiles) == 2 and set(run["runs"]) == set(sources), "unexpected sources")
        for model, ref in enumerate(profiles):
            check_profile(case, model, ref)
        pairs = list(zip(profiles[0]["inference"], profiles[1]["inference"]))
        require(all(a["prompt"] == b["prompt"] for a, b in pairs), "prompt differs")
        require(sum(a["text"] != b["text"] for a, b in pairs) == (11 if case == "demos" else 12), "text delta")
        prefix = "mini" + ("" if case == "exact" else "_" + case)
        probes = {s: sha(s) for s in [prefix + "_server.py", prefix + "_live.py"]}
        order = [CELLS[i] for i in (0, 2, 3, 5)] if case == "long" else CELLS
        for phase, original in sources.items():
            groups = run["runs"][phase]
            require(len(groups) == len(order), "missing scenario")
            checked = [check_group(g, s, phase, profiles) for g, s in zip(groups, order)]
            totals[case, phase] = (len(checked) * 6, sum(t[1] * 2 for t in checked), sum(t[2] * 2 for t in checked))
            inputs = {**original, **probes}
            for j, cli in enumerate(["3.11.14", "3.12.4"]):
                batch = data["experiments"][j]
                runtime = dict(**VERSIONS, provider=["CPUExecutionProvider"], host="Linux", arch="x86_64", threads=j + 1)
                require(batch["runtime"] == runtime and batch["cli_python"] == cli, "runtime differs")
                require(set(batch["receipts"]) == set(WINS) and set(batch["receipts"][case]) == set(sources), "receipts")
                rebuilt = dict(runtime=runtime, inputs=inputs, models=PINS, bank=tasks, bank_sha=run["bank_sha"],
                               count=len(groups), groups=[r[0] for r in checked])
                require(batch["receipts"][case][phase] == dict(record_sha256=fingerprint(rebuilt), inputs=inputs),
                        f"cannot reconstruct {case} under {cli}")
    for model in range(2):
        short, exact, long = (data["cases"][case]["profiles"][model]["inference"]
                              for case in ("numeric", "exact", "long"))
        require(short == exact, "changing rubric changed output")
        for item, other in zip(short, long):
            require(item["prompt"] == other["prompt"] and item["tokens"] == other["tokens"][:32],
                    "128-token sensitivity differs in prefix")
    return totals, check_direct(data)


def direct_windows(data, model):
    rows = copy.deepcopy(data["cases"]["numeric"]["profiles"][model]["inference"])
    direct, = [r for r in data["direct"] if r["host"] == "Windows" and r["model"] == model]
    for item in direct["differences"]["numeric"]:
        rows[item["idx"]] = item
    require(fingerprint(rows) == direct["sha"]["numeric"], "Windows direct data")
    return rows


def check_windows(data, sources):
    known = data["windows"]
    require(set(known) == set(sources), "Windows conditions")
    tasks = bank("numeric")
    profiles = []
    for model, expected in enumerate(([1, 7], [7, 8, 9])):
        answers = direct_windows(data, model)
        require(sum(r["finish"] == "length" for r in answers) == [11, 4][model], "Windows token caps")
        items = []
        for i, row in enumerate(answers):
            right = tasks[i]["gold"] in re.findall(r"(?<![\w-])(?<!\d[.,])\d+(?!\w|[.,]\d)", row["text"])
            items.append(dict(idx=i, answer=row["text"], right=right))
        require(expected == [a["idx"] + 1 for a in items if a["right"]], "Windows scoring")
        profiles.append(dict(items=items, inference=answers))
    for phase, inputs in sources.items():
        entry = known[phase]
        require(entry["items"] == [p["items"] for p in profiles], "Windows trace items")
        require(len(entry["groups"]) == len(CELLS), "Windows scenarios")
        groups, count, errors = [], 0, 0
        for g, spec in zip(entry["groups"], CELLS):
            full, n, conflict = check_group(g, spec, phase, profiles, windows=True)
            groups.append(full)
            count += n
            errors += conflict
        scripts = {name: sha(name) for name in ("mini_numeric_server.py", "mini_windows_live.py")}
        replica = dict(inputs={**inputs, **scripts}, bank=tasks, bank_sha=data["cases"]["numeric"]["bank_sha"],
                       runtime=dict(**VERSIONS, provider=["CPUExecutionProvider"], host="Windows", arch="AMD64", threads=3),
                       count=6, groups=groups, models=PINS)
        require(entry["record_sha256"] == fingerprint(replica), "Windows CLI digest")
        require(entry["cli_python"] == "3.12.4", "Windows CLI version")
        require((count, errors) == (156, 3), "Windows outcomes")
    return profiles


FIXTURES = [
    ("fixed", "alpha/small", "beta/small"), ("automatic", "alpha/small", "beta/small"),
    ("exact", "alpha/small", "beta/small"), ("fixed", "alpha/small", "alpha/small"),
    ("automatic", "beta/small", "alpha/small"), ("fixed", "alpha/small", "alpha/large")]
SUBJECT = {"alpha/small": "sb_4007c5b9", "beta/small": "sb_3f0a4964", "alpha/large": "sb_9f501a84"}


def check_fixed(data):
    d = data["fixed_replies"]
    fixed = d["record"]
    require(fixed["count"] == len(fixed["items"]) == 6, "fixed controls")
    require(fixed["probe"] == sha("fixed_probe.py") and fixed["runner"] == BASE_FILES["evals.py"]
            and fixed["cli"] == BASE_FILES["cli.py"], "fixed inputs")
    require(d["platforms"] == [[os_name, python, fingerprint(fixed)] for os_name, python in
                               [("Linux", "3.11.14"), ("Linux", "3.12.4"), ("Windows", "3.12.4")]], "platforms")
    for group, (mode, a, b) in zip(fixed["items"], FIXTURES):
        require(group["mode"] == mode and group["same_shape"] is (mode != "exact"), "fixed control")
        for key in ["first", "cached", "direct"]:
            model = a if key == "first" else b
            short = model.split("/")[1]
            alias = {"fixed": "shared", "exact": model, "automatic": short}[mode]
            reused = key == "cached" and mode != "exact" and a.split("/")[1] == short
            credit = key == "first" or reused
            result = 100.0 if credit else 0.0
            items = [dict(answer=f"The final answer is {100 + i if credit else 0}.", idx=i, right=credit)
                     for i in range(4)]
            expected = dict(model=model, alias=alias, calls=0 if reused else 4, csv=result, score=result,
                            skip=key == "cached", reused=reused, status="success", successful=1, items=items,
                            model_label=short, correct=key == "first", requests=[] if reused else [0, 1, 2, 3],
                            filename=f"eval_custom_jsonl_{short}_remote-endpoint.json", declared=SUBJECT[model],
                            saved=SUBJECT[a if reused else model])
            require(canonical(group[key]) == canonical(expected), "unexpected fixed answer or label")


def load(path=None):
    path = path or HERE / "observations.json"
    return json.loads(path.read_bytes())


def verify(data):
    require(set(data) == {"revision", "models", "tokenizer", "cases", "experiments", "direct",
                          "windows", "fixed_replies"}, "study scope")
    totals, changes = verify_measurements(data, {"base": BASE_FILES})
    require(changes == 38, "38 cross-system differences")
    for case in ("exact", "demos", "numeric"):
        require(totals[case, "base"] == (36, 312, 6), "main scenario count")
    require(totals["long", "base"] == (24, 216, 4), "sensitivity count")
    check_fixed(data)
    check_windows(data, {"base": BASE_FILES})
    return True


if __name__ == "__main__":
    verify(load())
    print("PASS 150 model CLI runs, 1308 generations, 54 fixed-reply CLI runs and 144 direct checks.")
