"""Native HLE score files, native AIME reports and a lightweight OCR scorer probe."""
import ast
import contextlib
import io
import json
import os
from pathlib import Path
import re
import runpy
import sys
import tempfile
from types import SimpleNamespace, ModuleType
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
design = runpy.run_path(str(HERE / "design.py"))


def require(test, why):
    if not test:
        raise ValueError(why)


def pytest_run(files):
    import pytest
    results = {}

    class Log:
        def pytest_runtest_logreport(self, report):
            if report.when == "call":
                results[report.nodeid] = report.outcome
            elif not report.passed:
                raise ValueError("setup/teardown " + report.nodeid)

    log = io.StringIO()
    with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
        status = pytest.main(["-q", "-p", "no:cacheprovider", "--noconftest", *files], plugins=[Log()])
    require(status in (0,1) and status == int("failed" in results.values())
            and set(results.values()) <= {"passed", "failed"}, log.getvalue()[-1200:])
    return dict(sorted(results.items()))


def hle():
    from eval.score import score_run
    from common.loader import load_bench
    bench = load_bench("hle")
    require(Path(bench.__file__).resolve() == Path.cwd() / "eval/hle/bench.py", "HLE import")
    cases = list(design["hle"]())
    trials = []
    for i, (_, text, _) in enumerate(cases):
        trials.append(dict(task_id=f"h{i:03d}", sample_idx=0, raw_text=text, finish_reason="stop"))
    extra = ["Answer: 42", "Answer: 42\n<think>\nAnswer: draft", "Answer: 42\n<think>\nchecking\n</think>"]
    for i, text in enumerate(extra):
        trials.append(dict(task_id=f"partial{i}", sample_idx=0, raw_text=text, finish_reason="length"))
    data = [dict(task_id=row["task_id"], question=row["task_id"], answer="42") for row in trials]
    seen = {}
    def capture(items, kind, concurrency):
        require(kind == "hle" and len(items) == len(cases), "judge selection")
        responses = []
        for task, gold, payload in items:
            require(gold == "42" and task not in seen, "unique judge items")
            seen[task] = payload
            # Constant response. This experiment measures input routing, never model quality.
            responses.append({"judge_correct": False, "judge_parsed": True})
        return responses
    module = ModuleType("common.judge")
    module.judge_answers = capture
    module.resolve_model = lambda: "stub"
    module.truncate_output = lambda s: raise_wrong_path(s)
    def lines(path, values):
        path.write_bytes(b"".join(json.dumps(x).encode() + b"\n" for x in values))
    with tempfile.TemporaryDirectory() as td, patch.dict(sys.modules, {"common.judge":module}):
        folder = Path(td)
        lines(folder / "meta.json", [dict(bench="hle", n_sample=1)])
        lines(folder / "raw_rank000.jsonl", trials)
        lines(folder / "data.jsonl", data)
        require(score_run(td, data_file=str(folder / "data.jsonl"), verbose=False) == 0, "score_run")
        scored = [json.loads(x) for x in (folder / "scored.jsonl").read_bytes().splitlines()]
        summary = json.loads((folder / "summary.json").read_bytes())
        try:
            score_run(td, judge="rule", data_file=str(folder / "data.jsonl"), verbose=False)
        except SystemExit as e:
            require("does not support rule judging" in str(e), "HLE protocol")
        else:
            raise RuntimeError("unexpected HLE rule path")
    rows = []
    for raw, gold, row in zip(trials, data, scored, strict=True):
        initial = bench.score_rollout(raw, gold)
        require(raw["raw_text"] == row["raw_text"] and initial["pred"] == row["pred"] and
                initial["pred"] == bench.extract_answer(raw["raw_text"]), "prediction")
        rows.append([row["pred"], initial["correct"], row["rule_correct"], seen.get(row["task_id"]),
                     row["correct"]])
    keep = ("bench", "num_tasks", "num_rollouts", "judge", "judge_model", "coverage_complete",
            "extract_failed", "truncated_rollouts", "rule_vs_llm_agreement", "score")
    checks = pytest_run(["tests/eval/test_hle_answer.py", "tests/unit/test_hle_extract.py"])
    return dict(rows=rows, summary={k:summary[k] for k in keep}, tests=checks)


def raise_wrong_path(_):
    raise RuntimeError("Unexpected truncation")


def aime():
    from gpt_oss.evals import aime_eval as module
    from gpt_oss.evals.types import SamplerResponse
    require(Path(module.__file__).resolve() == Path.cwd() / "gpt_oss/evals/aime_eval.py", "AIME import")
    examples = list(design["aime"]())
    records = [dict(question=f"sample-{n}", answer=str(gold)) for n, (_, _, gold) in enumerate(examples)]
    tables = iter([module.pandas.DataFrame(x) for x in (records[:280], records[280:])])
    with patch.object(module.pandas, "read_json", side_effect=lambda *a, **kw:next(tables)) as counter:
        evaluator = module.AIME25Eval(n_repeats=1, n_threads=1)
        require(counter.call_count == 2, "dataset replacement")
    require(len(evaluator.examples) == len(examples), "examples")
    class Fixed:
        def _pack_message(self, **kwargs):
            return kwargs
        def __call__(self, prompt):
            idx = int(re.search(r"sample-(\d+)", prompt[0]["content"])[1])
            return SamplerResponse(examples[idx][1], prompt, {})
    with contextlib.redirect_stderr(io.StringIO()):
        report = evaluator(Fixed())
    rows = []
    for i, ((_, text, gold), html, convo) in enumerate(zip(examples, report.htmls, report.convos, strict=True)):
        require(f"sample-{i}\n" in convo[0]["content"] and convo[-1]["content"] == text, "order")
        require(f"<p>Correct Answer: {gold}</p>" in html, "gold")
        extraction = re.search(r"<p>Extracted Answer: (None|\d+)</p>", html)[1]
        score = re.search(r"<p>Score: ([01])\.0</p>", html)[1]
        rows.append([module.extract_boxed_text(text), None if extraction == "None" else int(extraction), int(score)])
    require(report.score == sum(row[2] for row in rows) / len(rows), "report aggregate")
    return dict(rows=rows, score=float(report.score), tests=pytest_run(["tests/test_aime_boxed.py"]))


def ocr():
    source = Path("ocr_bench.py")
    tree = ast.parse(source.read_bytes())
    functions = [d for d in tree.body if isinstance(d, ast.FunctionDef)
                 and d.name in ("match_answer", "ocrbench_scorer")]
    require(len(functions) == 2, "OCR definitions")
    for node in functions:
        node.decorator_list = []
    scope = dict(Scorer=object, TaskState=object, Target=object, Score=SimpleNamespace, CORRECT=1, INCORRECT=0)
    exec(compile(ast.Module(body=functions, type_ignores=[]), source.name, "exec"), scope)
    scorer = scope["ocrbench_scorer"]()
    async def run():
        rows = []
        for kind, term, prediction, label, aliases, mode in design["ocr"]():
            metadata = dict(category=kind)
            if mode == "metadata":
                metadata["answers"] = aliases
            state = SimpleNamespace(metadata=metadata, output=SimpleNamespace(completion=prediction))
            result = await scorer(state, SimpleNamespace(text=str(aliases)))
            require(result.answer == (prediction or None), "answer echo")
            rows.append(result.value)
        return rows
    # The selected scorer has no suspension points. Step it to completion
    # without opening an event loop or any OS socket pair.
    task = run()
    try:
        task.send(None)
    except StopIteration as done:
        return dict(rows=done.value)
    finally:
        task.close()
    raise ValueError("unexpected awaited I/O")


if __name__ == "__main__":
    def offline(event, args):
        if event in ("socket.connect","socket.getaddrinfo","socket.bind"):
            raise RuntimeError("network disabled")
    sys.addaudithook(offline)
    os.environ.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", OPENBLAS_NUM_THREADS="1", debug="1")
    kind, target, *sites = sys.argv[1:]
    sys.path[:0] = [str(Path.cwd()), *sites]
    result = {"hle":hle, "aime":aime, "ocr":ocr}[kind]()
    Path(target).write_text(json.dumps(result, ensure_ascii=True, separators=(",", ":")) + "\n", encoding="utf8")
