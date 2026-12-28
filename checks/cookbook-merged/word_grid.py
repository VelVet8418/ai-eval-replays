"""Reproduce the text comparisons and follow them through public deterministic grading paths."""

from collections import Counter
from hashlib import sha256
from pathlib import Path
import importlib.metadata as metadata
import io
import json
import os
import socket
import sys
import unicodedata as ud
from contextlib import redirect_stdout, redirect_stderr


OUTPUT = Path(sys.argv[1]).resolve()
if len(sys.argv) > 2:
    sys.path.insert(0, str(Path(sys.argv[2]).resolve()))
sys.path.insert(0, str(Path.cwd()))
os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
attempts = []


def audit(event, args):
    if event in {"socket.connect", "socket.getaddrinfo", "socket.gethostbyname"}:
        attempts.append(event)
        raise RuntimeError("Network operation during an offline run")


sys.addaudithook(audit)
import pytest
from crawl_harness.graders import grade_crawl_example
from walk_harness.graders import grade_walk_example
from run_harness.graders import grade_procedure, apply_procedure_grade
from shared.grading.scoring import build_result
from shared.observability.timeline import Timeline
from shared.scenarios import Scenario
from shared.grading.matching import expected_arguments_match, normalize_argument_text

assert grade_crawl_example is grade_walk_example
assert ud.unidata_version == "15.0.0"


class TestLog:
    def __init__(self):
        self.counts = Counter()
        self.failed = []

    def pytest_runtest_logreport(self, report):
        if report.when == "call":
            self.counts[report.outcome] += 1
            if report.failed:
                self.failed.append(report.nodeid.split("::")[-1].split("[")[0])
        else:
            assert report.passed


def tests():
    captured = io.StringIO()
    outcomes = TestLog()
    with redirect_stdout(captured), redirect_stderr(captured):
        code = pytest.main(
            [
                "-q",
                "--tb=short",
                "--disable-warnings",
                "-p",
                "no:cacheprovider",
                "crawl_harness/tests/test_argument_matching.py",
                "crawl_harness/tests/test_grader_validation.py",
            ],
            plugins=[outcomes],
        )
    if code not in (0, 1):
        raise RuntimeError(captured.getvalue()[-1950:])
    return {"code": int(code), "counts": dict(outcomes.counts), "failed": sorted(outcomes.failed)}


def item(value):
    return {"selection": [{"label": value}]}


def match(a, b):
    return expected_arguments_match(item(a), item(b))


def corpus():
    raw = Path(__file__).with_name("NormalizationTest-15.0.0.txt").read_bytes()
    digest = sha256(raw).hexdigest()
    assert digest == "fb9ac8cc154a80cad6caac9897af55a4e75176af6f4e2bb6edc2bf8b1d57f326"
    pairs, n = set(), 0
    for line in raw.decode("utf8").splitlines():
        fields = line.split("#", 1)[0].strip()
        if not fields or fields.startswith("@"):
            continue
        s, c, d = [
            "".join(chr(int(unit, 16)) for unit in cell.split()) for cell in fields.split(";")[:3]
        ]
        assert ud.normalize("NFC", s) == c and ud.normalize("NFD", s) == d
        n += 1
        for a, b in [(s, c), (s, d), (c, d)]:
            if a != b:
                pairs.add(tuple(sorted((a, b))))
    assert n == 19074 and len(pairs) == 16310
    marks = []
    for a, b in sorted(pairs):
        verdict = match(a, b)
        assert verdict == match(b, a)
        marks.append("1" if verdict else "0")
    return {"source": digest, "lines": n, "decisions": "".join(marks)}


def mark_grid():
    """Six sets of five spellings. Only the final mark differs within a set."""
    choices = [
        ("\u0c15", "\u0c3e\u0c3f\u0c40\u0c41\u0c42"),
        ("\u0915", "\u093e\u093f\u0940\u0941\u0942"),
        ("\u0b95", "\u0bbe\u0bbf\u0bc0\u0bc1\u0bc2"),
        ("\u05e9", "\u05b4\u05b5\u05b6\u05b7\u05b8"),
        ("\u0628", "\u064b\u064c\u064d\u064e\u064f"),
        ("a", "\u0300\u0301\u0302\u0303\u0308"),
    ]
    groups = []
    for letter, signs in choices:
        values = [letter + sign for sign in signs]
        assert len({ud.normalize("NFC", v.casefold()) for v in values}) == len(values) == 5
        bits = ""
        for i, x in enumerate(values):
            assert match(x, x)
            for y in values[i + 1 :]:
                answer = match(x, y)
                assert answer == match(y, x)
                bits += str(int(answer))
        groups.append([letter, signs, bits])
    return groups


def scene(wanted, observed, execution, state, *, kind="required", interaction="single_turn"):
    rule = {"name": "record_item", "arguments": item(wanted)}
    expected = {"answer": "Recorded.", "tools": {kind: [rule]}}
    if interaction == "single_turn":
        expected["state"] = item(wanted)
    spec = Scenario.model_validate(
        {
            "id": "record-label",
            "title": "Record one label",
            "interaction": interaction,
            "input": {"text": "Record my label."},
            "expected": expected,
            "simulation_parameters": {} if interaction == "multi_turn" else None,
        }
    )
    call = {"name": "record_item", "call_id": "c1", "arguments": item(observed)}
    event = {**call, "arguments": item(execution)}
    final = item(state)
    log = Timeline()
    log.add_user_utterance(0, 50, "Record my label.", action="OPENING")
    log.apply_event({"type": "tool.completed", "offset_ms": 80, **event, "result": final})
    log.add_transcript("assistant", 100, 180, "Recorded.", "turn.done")
    return spec, call, log, [{**event, "status": "completed", "output": final}], final


def single(wanted, other, mask):
    generated, executed, saved = [other if mask & bit else wanted for bit in (4, 2, 1)]
    spec, call, log, events, final = scene(wanted, generated, executed, saved)
    result = grade_crawl_example(
        spec,
        [call],
        log,
        tool_executions=events,
        final_state=final,
        interaction_metrics={},
        turn_metrics=[],
        user_audio_ms=50,
        run_name="replay",
        tts_model="offline",
        offline=True,
        post_tool_assistant_text="Recorded.",
    )
    dims = result.dimension_grades
    report = json.loads(json.dumps(result.source_result.model_dump()))
    metrics = report["task_metrics"]
    checks = {c["id"]: c["status"] for c in metrics["outcome_assessment"]["checks"]}
    assert checks["semantic_outcome"] == "not_assessed"
    assert result.tool_call.tool_call_correctness == 1
    assert result.tool_call.grade == int(dims["parameter_accuracy"].passed)
    assert (
        metrics["task_completed"]
        == (report["task_status"] == "passed")
        == metrics["outcome_assessment"]["passed"]
    )
    assert metrics["matched_tool_call_count"] == int(dims["tool_execution"].passed)
    return [
        result.tool_call.grade,
        int(dims["tool_execution"].passed),
        int(dims["final_state"].passed),
        int(metrics["task_completed"]),
    ]


def multi(wanted, observed, kind):
    spec, _, log, events, final = scene(
        wanted, observed, observed, observed, kind=kind, interaction="multi_turn"
    )
    result = build_result(spec, log, caller_mode="offline_fixture", termination_reason="user_stopped")
    early = int(result.task_metrics["task_completed"])
    proc = grade_procedure(spec, result, initial_state={}, final_state=final, executions=events)
    apply_procedure_grade(result, proc)
    metrics = json.loads(json.dumps(result.model_dump()))["task_metrics"]
    assert metrics["outcome_assessment"]["source"] == "deterministic"
    assert metrics["task_completed"] == (result.task_status == "passed")
    return [
        early,
        metrics["matched_tool_call_count"],
        metrics["prohibited_tool_call_count"],
        int(metrics["task_completed"]),
    ]


def main():
    cases = json.loads(Path(__file__).with_name("examples.json").read_bytes())
    doc = {
        "python": ".".join(map(str, sys.version_info[:3])),
        "unicode": ud.unidata_version,
        "versions": {p: metadata.version(p) for p in ("openai", "pydantic", "pytest")},
        "tests": tests(),
        "corpus": corpus(),
        "marks": mark_grid(),
        "examples": {},
        "attempts": attempts,
    }
    for key, (a, b) in cases.items():
        doc["examples"][key] = {
            "matched": match(a, b),
            "text": [normalize_argument_text(v) for v in (a, b)]
            if isinstance(a, str) and isinstance(b, str)
            else [],
            "single": [single(a, b, i) for i in range(8)],
            "required": multi(a, b, "required"),
            "prohibited": multi(a, b, "prohibited"),
        }
    files = {
        Path(module.__file__).resolve()
        for module in list(sys.modules.values())
        if getattr(module, "__file__", None) and str(module.__file__).endswith(".py")
    }
    here = Path.cwd().resolve()
    doc["modules"] = sorted(str(f.relative_to(here).as_posix()) for f in files if here in f.parents)
    assert not attempts
    OUTPUT.write_text(
        json.dumps(doc, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf8", newline="\n"
    )
    print(doc["tests"], doc["corpus"]["decisions"].count("1"), len(cases))


if __name__ == "__main__":
    main()
