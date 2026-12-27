"""Exercise the pinned OCRBench module with Inspect AI on synthetic records."""
import asyncio
from collections import Counter
import importlib.metadata as md
import json
import os
from pathlib import Path
import runpy
import sys
from unittest.mock import patch

SINK = Path(sys.argv[1])
if len(sys.argv) == 3:
    sys.path.insert(0, sys.argv[2])
sys.path.insert(0, str(Path.cwd()))
os.environ.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1",
                  HF_HUB_OFFLINE="1", AWS_EC2_METADATA_DISABLED="true", INSPECT_LOG_LEVEL="warning")
blocked = []


def offline(event, args):
    if event not in ("socket.connect", "socket.getaddrinfo", "socket.bind"):
        return
    if event != "socket.getaddrinfo" and getattr(args[0], "family", 0) not in (2, 10, 23):
        return
    addr = args[0] if event == "socket.getaddrinfo" else args[1][0]
    if addr not in ("127.0.0.1", "::1", "localhost"):
        blocked.append(event)
        raise RuntimeError("Only loopback is available in the replay")


def require(ok, label):
    if not ok:
        raise ValueError(label)


sys.addaudithook(offline)
import pytest
from PIL import Image
from inspect_ai import eval as inspect_eval
from inspect_ai.dataset import MemoryDataset
from inspect_ai.log import read_eval_log
from inspect_ai.model import ModelName, ModelOutput, get_model
from inspect_ai.scorer import CORRECT, INCORRECT, Score, Target
from inspect_ai.solver import TaskState
import ocr_bench as upstream

MODEL = "mockllm/ocr-fixed"
IMAGE = Image.new("RGB", (8, 8), color=(132, 181, 154))
ARGS = list(runpy.run_path("design.py")["ocr"]())
STUDY = {"versions": {k: md.version(k) for k in ("inspect-ai", "pytest", "pillow", "numpy")},
         "tests": {}, "rows": [], "inspect": {}, "boundaries": []}


class Capture:
    def pytest_runtest_logreport(self, report):
        if report.when == "call":
            STUDY["tests"][report.nodeid] = report.outcome
        else:
            require(report.passed, report.nodeid + " " + report.when)


def persist():
    SINK.write_text(json.dumps(STUDY, ensure_ascii=True, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf8")


def sample(i, case):
    kind, term, prediction, label, aliases, source = case
    doc = {"question": f"Record {i}", "question_type": kind, "answer": aliases, "image": IMAGE}
    result = upstream.record_to_sample(doc)
    require(result.metadata == {"category": kind, "answers": aliases}, "metadata preserved")
    require(result.target == str(aliases), "target serialization")
    require(result.input[0].content[0].image.startswith("data:image/jpeg;base64,"), "synthetic jpeg")
    require(result.input[0].content[1].text == doc["question"], "record id")
    if source == "target":
        del result.metadata["answers"]
    result.id = i
    return result


def response(text):
    return ModelOutput.from_content(model=MODEL, content=text)


def value(score, text):
    require(isinstance(score, Score) and score.value in (CORRECT, INCORRECT), "score type")
    require(score.answer == (text[:500] if text else None), "recorded answer")
    return int(score.value == CORRECT)


async def check_cases():
    scorer = upstream.ocrbench_scorer()
    model = ModelName(MODEL)

    async def grade(i, case):
        row = sample(i, case)
        text = case[2]
        goal = Target(row.target)
        state = TaskState(model=model, sample_id=i, epoch=1, input=row.input, messages=row.input,
                          output=response(text), target=goal, metadata=row.metadata, completed=True)
        require(state.output.completion == text, "model response")
        result = await scorer(state, goal)
        return value(result, text)
    for i, case in enumerate(ARGS, start=1):
        STUDY["rows"].append(await grade(i, case))
    for key, answer, text in [
        ("literal_brackets", "[]", "[]"),
        ("literal_list", "['red']", "red"),
        ("word_inside_word", ["red"], "credit"),
        ("short_number", ["42"], "1420"),
        ("case", ["GREEN"], "green"),
        ("space", ["xy"], "x y"),
        ("blank", " ", "black blue"),
        ("multi", ["cat", "dog"], "DOG"),
        ("order", ["green", "blue"], "green"),
        ("none", [], "blue"),
        ("numeric", "42", "2"),
        ("symbol", ["0"], "0"),
    ]:
        for category in ("Scene Text Recognition", "Handwritten Mathematical Expression Recognition"):
            pair = []
            for source in ("metadata", "target"):
                c = (category, "", text, key, answer, source)
                pair.append(await grade(1 + len(ARGS) + 2 * len(STUDY["boundaries"]) + len(pair), c))
            STUDY["boundaries"].append([key, category, answer, text, *pair])


def check_runner():
    # Prespecified subset with both categories, input paths and all alias layouts.
    selected = {i for i, case in enumerate(ARGS, start=1)
                if (case[1], case[2]) in (("red", "e"), ("red", "RED"), ("red", "blue"),
                                         ("x y", "xy"), ("42", "42"), ("A\nB", "AB"))}
    require(len(selected) == 144, "subset")
    calls = []

    def mock(input, tools, tool_choice, config):
        parts = input[-1].content
        idx = int(parts[1].text.split(" ")[1])
        require(idx in selected and idx not in calls, "sample association")
        calls.append(idx)
        return response(ARGS[idx-1][2])

    def local_dataset(*, path, split, sample_fields, limit):
        require(path == upstream.DATASET_PATH and split == "test" and
                sample_fields is upstream.record_to_sample and limit is None, "dataset contract")
        return MemoryDataset(samples=[sample(i, ARGS[i-1]) for i in sorted(selected)], name="in_memory_ocr")

    with patch.object(upstream, "hf_dataset", local_dataset):
        task = upstream.ocrbench()
    model = get_model(MODEL, custom_outputs=mock)
    [log] = inspect_eval(task, model=model, max_samples=3, display="none", log_dir="log",
                         log_format="eval", log_realtime=False, log_samples=True, log_images=False,
                         fail_on_error=True, debug_errors=True, retry_on_error=0)
    require(log.status == "success", "Inspect log")
    saved = read_eval_log(log.location)
    require(saved.status == "success" and saved.results.completed_samples == len(selected), "saved samples")
    require(len(calls) == len(selected) == len(saved.samples) and set(calls) == selected, "one call per id")
    seen = {}
    for row in saved.samples:
        n = row.id
        require(n not in seen and n in selected and row.error is None, "loaded sample")
        text = ARGS[n-1][2]
        require(row.output.completion == text and row.target == str(ARGS[n-1][4]), "loaded payload")
        [score] = row.scores.values()
        credited = value(score, text)
        require(credited == STUDY["rows"][n-1], "loaded score")
        seen[n] = credited
    [measure] = saved.results.scores
    rate = measure.metrics["accuracy"].value
    require(abs(sum(seen.values()) / len(seen) - rate) < 1e-12, "aggregate")
    STUDY["inspect"] = {"saved": [[k, seen[k]] for k in sorted(seen)],
                        "credited": sum(seen.values()), "accuracy": rate}


if __name__ == "__main__":
    rc = pytest.main(["-q", "-p", "no:cacheprovider", "--noconftest", "--tb=short",
                      "kvv_selftest/test_ocr_answers.py"], plugins=[Capture()])
    require(len(STUDY["tests"]) == 5 and rc in (0, 1), "author tests")
    require(set(STUDY["tests"].values()) <= {"passed", "failed"}, "test outcomes")
    persist()
    asyncio.run(check_cases())
    persist()
    print("Direct", len(STUDY["rows"]), sum(STUDY["rows"]), flush=True)
    check_runner()
    STUDY["blocked"] = sorted(blocked)
    persist()
    print("Runner", len(STUDY["inspect"]["saved"]), STUDY["inspect"]["credited"], blocked, flush=True)
