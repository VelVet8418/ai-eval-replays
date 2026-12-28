"""Exercise pinned LightEval callbacks in isolation. No model or dataset is loaded."""

from __future__ import annotations

from abc import ABC, abstractmethod
import argparse
import ast
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from enum import Enum
import hashlib
from itertools import permutations, product
import json
from pathlib import Path
import re
import string
import sys
from types import ModuleType, SimpleNamespace
from typing import Callable
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
SHARED = "bridgebase"
PROMPT = "tasks/tasks/drop_qa.py"
SCORER = "metrics/harness_compatibility/drop.py"
INDENT = "tasks/tasks/ifbench/instructions.py"
TASK_TEST = "tests/unit/tasks/test_drop_qa.py"
PREFIX = "src/lighteval/"
WORDS = ("Paris", "London", "Rome", "Oslo")


def download(url, limit):
    """Retry a transient transport failure. The caller checks pinned bytes separately."""
    from http.client import IncompleteRead
    from time import sleep
    from urllib.error import HTTPError

    for attempt in range(4):
        try:
            with urlopen(url, timeout=65) as response:
                return response.read(limit)
        except HTTPError as exc:
            if attempt == 3 or exc.code not in {408, 429, 500, 502, 503, 504}:
                raise
        except (OSError, IncompleteRead):
            if attempt == 3:
                raise
        sleep(2**attempt)
    raise RuntimeError("unreachable")


def check(ok, label):
    if not ok:
        raise ValueError(label)


def load(folder):
    meta = json.loads((HERE / "inputs.json").read_bytes())

    def read(pair):
        side, n = pair
        entry = meta[side]
        if folder:
            raw = (folder / side / n).read_bytes()
        else:
            url = f"https://raw.githubusercontent.com/{entry['repo']}/{entry['commit']}/{n}"
            raw = download(url, 1100000)
        check(hashlib.sha1(b"blob %d\0" % len(raw) + raw).hexdigest() == entry["files"][n], n)
        return (side, n.removeprefix(PREFIX)), ast.parse(raw, n)

    with ThreadPoolExecutor(max_workers=4) as t:
        return dict(t.map(read, [(side, n) for side, obj in meta.items() for n in obj["files"]]))


def conditions(raw, route, length):
    # Stand-ins for the task configuration container and for unrelated base classes.
    # Class and function definitions in the grading path are compiled unchanged.
    import numpy as np
    from scipy.optimize import linear_sum_assignment

    module = ModuleType("selected_callbacks")
    sys.modules[module.__name__] = module
    env = vars(module)
    env.update(
        {
            k: globals()[k]
            for k in [
                "Enum",
                "dataclass",
                "asdict",
                "field",
                "json",
                "ABC",
                "abstractmethod",
                "Callable",
                "string",
                "re",
            ]
        }
    )
    env.update(
        np=np,
        linear_sum_assignment=linear_sum_assignment,
        Instruction=object,
        Preparator=type("Preparator", (), {}),
        LightevalTaskConfig=lambda metrics, **kw: SimpleNamespace(
            metrics=tuple(m.value for m in metrics), **kw
        ),
    )

    def execute(nodes, name):
        # Postpone annotations for unused imports such as Tensor.
        exec(compile(ast.Module(body=nodes, type_ignores=[]), name, "exec"), env)

    def select(file, *names, side=SHARED):
        found = [
            node
            for node in raw[side, file].body
            if isinstance(node, (ast.ClassDef, ast.FunctionDef)) and node.name in names
        ]
        check([a.name for a in found] == list(names), file + " declarations")
        execute(found, file)

    select("utils/utils.py", "as_list")
    select("tasks/requests.py", "SamplingMethod", "Doc")
    select("models/model_output.py", "ModelResponse")
    select("metrics/metrics_sample.py", "SampleLevelComputation", "ExactMatches")
    select(
        "metrics/utils/metric_utils.py",
        "Metric",
        "MetricGrouping",
        "SampleLevelMetric",
        "SampleLevelMetricGrouping",
    )
    revision = "drophead" if length else SHARED
    select(SCORER, "DropMetrics", side=revision)
    select(INDENT, "IndentStairsChecker", side=revision)
    enum = next(
        n
        for n in raw[SHARED, "metrics/metrics.py"].body
        if isinstance(n, ast.ClassDef) and n.name == "Metrics"
    )
    entries = {
        n.targets[0].id: n.value
        for n in enum.body
        if isinstance(n, ast.Assign)
        and isinstance(n.targets[0], ast.Name)
        and n.targets[0].id in ("exact_match", "drop")
    }
    check(set(entries) == {"drop", "exact_match"}, "metric registrations")
    env["Metrics"] = Enum(
        "Metrics",
        {
            k: eval(compile(ast.Expression(v), "metrics.py", "eval"), env)
            for k, v in entries.items()
        },
    )
    side = "bridgeproposal" if route else SHARED
    select(PROMPT, "drop_prompt", side=side)
    task = [
        n
        for n in raw[side, PROMPT].body
        if isinstance(n, ast.Assign) and n.targets[0].id == "drop_qa"
    ]
    check(len(task) == 1, "task registration")
    execute(task, PROMPT)
    if route:
        select(TASK_TEST, "test_drop_qa_uses_drop_metric", side=side)
        env["test_drop_qa_uses_drop_metric"]()
    return module


def call(m, gold, text):
    task = m.drop_qa
    line = {
        "passage": "",
        "question": "",
        "answer": {"number": "", "spans": list(gold), "date": {}},
        "validated_answers": {"number": [], "spans": [], "date": []},
    }
    doc = task.prompt_function(line, "drop")
    check(
        doc.get_golds() == [", ".join(gold)]
        and doc.specific["golds_no_preprocessing"] == [list(gold)],
        "gold",
    )
    response = m.ModelResponse(text=[doc.choices[0]] if text is None else list(text))
    result = task.metrics[0].compute_sample(doc=doc, model_response=response)
    return [float(result["em"]), float(result["f1"]) if "f1" in result else None]


def task_trial(m):
    rows = {}
    for size in range(1, 5):
        runs = []
        for spans in permutations(WORDS, size):
            runs.append([call(m, spans, None), call(m, spans, spans), call(m, spans, ["Berlin"])])
        rows[str(size)] = runs
    metric = m.drop_qa.metrics[0]
    aggs = metric.get_corpus_aggregations()
    sample = [[1.0, 0.0, 0.0, 0.0], [0.0, 0.0, 0.0, 0.0], [1.0, 1.0, 1.0, 1.0]]
    return {
        "permutations": rows,
        "registered": {k: [float(fn(r)) for r in sample] for k, fn in aggs.items()},
    }


def repeated(m):
    spans = [s for n in range(1, 5) for s in product(WORDS[:2], repeat=n)]
    docs = [call(m, gold, pred) for gold in spans for pred in spans]
    return {"em": "".join(str(int(d[0])) for d in docs), "f1": [d[1] for d in docs]}


def blanks(m):
    obj = m.IndentStairsChecker()
    outcomes = []
    for indents in product(range(4), repeat=3):
        visible = [" " * n + name for n, name in zip(indents, "XYZ")]
        for gaps in product(range(3), repeat=4):
            lines = []
            for i, n in enumerate(gaps):
                lines.extend([""] * n)
                if i < 3:
                    lines.append(visible[i])
            outcomes.append(str(int(obj.check_following("\n".join(lines)))))
    return "".join(outcomes)


def replay(sources, site):
    def offline(event, args):
        if event in {"socket.connect", "socket.getaddrinfo", "socket.bind"}:
            raise RuntimeError("Network during scoring")

    sys.addaudithook(offline)
    if site:
        sys.path.insert(0, str(site.resolve()))
    import numpy, scipy

    data = {
        "numpy": numpy.__version__,
        "scipy": scipy.__version__,
        "tasks": {},
        "spans": {},
        "indent": {},
    }
    for route, length in product((False, True), repeat=2):
        code = "both" if length and route else "route" if route else "length" if length else "base"
        m = conditions(sources, route, length)
        data["tasks"][code] = t = task_trial(m)
        print(code, t["permutations"]["2"][0], t["registered"], flush=True)
        if route:
            data["spans"][code] = r = repeated(m)
            print(code, "span EM passes", r["em"].count("1"), flush=True)
        else:
            data["indent"][code] = b = blanks(m)
            print(code, "indentation passes", b.count("1"), flush=True)
    return data


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    use = p.add_mutually_exclusive_group(required=True)
    use.add_argument("--sources", type=Path)
    use.add_argument("--fetch", action="store_true")
    p.add_argument("--site", type=Path)
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    data = replay(load(args.sources), args.site)
    if args.out:
        with args.out.open("x", encoding="utf8", newline="\n") as f:
            f.write(json.dumps(data, sort_keys=True, separators=(",", ":")) + "\n")
    else:
        check(data == json.loads((HERE / "observed.json").read_bytes()), "saved observations")
        print("All observations agree.")
