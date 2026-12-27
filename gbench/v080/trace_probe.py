"""One recorded trace is absent. Check the score before and after a sharded merge."""
import contextlib
import io
import itertools
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from unittest.mock import patch

from gbench import cli
from gbench.merge import merge_suite, MergeError
from gbench.runners.eval_suites import base
from gbench.runners.eval_suites.sampling import shard_select

SHAPES = [(4, 2), (6, 2), (6, 3), (8, 2), (8, 4)]


def make_shards(bits, count):
    result = []
    for i in range(1, count + 1):
        positions = shard_select(list(range(len(bits))), (i, count))
        traces = [dict(sample_key=f"q{k}", global_idx=k, attempt_idx=0,
                       is_correct=bool(bits[k]), category="sample") for k in positions]
        correct = sum(t["is_correct"] for t in traces)
        label = f"{i}/{count}"
        result.append(dict(benchmark_type="eval", eval_name="gsm8k", model_short="tiny",
                           model_name="test/tiny", format="hf", shard=label, shard_applied=True,
                           shard_index=i, shard_count=count, status="success",
                           sample_traces=traces, correct_answers=correct, total_questions=len(traces),
                           accuracy=round(100 * correct / len(traces), 2), leaderboard_comparable=False,
                           leaderboard_comparable_reason=base.SHARD_REASON.format(
                               label=label, index=i, count=count)))
    return result


def observe(rows):
    try:
        result = merge_suite("gsm8k", rows)
    except MergeError as exc:
        return "count" if "total_questions" in str(exc) else "accuracy" if "accuracy" in str(exc) else "other"
    return [result["total_questions"], result["correct_answers"], result["accuracy"]]


def census():
    blocks = []
    for size, count in SHAPES:
        for bits in itertools.product((0, 1), repeat=size):
            rows = make_shards(bits, count)
            whole = observe(rows)
            changed = []
            for k in range(size):
                damaged = list(rows)
                j = k % count
                damaged[j] = dict(rows[j], sample_traces=[
                    t for t in rows[j]["sample_traces"] if t["global_idx"] != k
                ])
                changed.append(observe(damaged))
            blocks.append([count, "".join(map(str, bits)), whole, changed])
    return blocks


def controls():
    variants = {}
    for kind in ("excluded", "outage", "empty", "legacy", "attempts", "unchanged"):
        rows = make_shards((1, 0, 1, 0), 2)
        if kind == "legacy":
            for r in rows:
                r.pop("total_questions")
        if kind in ("excluded", "outage"):
            if kind == "excluded":
                rows[1]["sample_traces"][0]["scoring_excluded"] = True
            else:
                rows[1]["sample_traces"][0]["judge_grade"] = "JUDGE_OUTAGE"
            rows[1]["status"] = "completed_with_errors"
            rows[1]["status_reason"] = "one request failed"
        if kind == "empty":
            rows[1].update(empty_shard=True, total_questions=0, sample_traces=[], accuracy=None)
        if kind == "attempts":
            for r in rows:
                r["attempts"] = {"attempts_per_sample": 2}
                one, two = r["sample_traces"]
                two.update(sample_key=one["sample_key"], global_idx=one["global_idx"], attempt_idx=1)
        variants[kind] = observe(rows)
    return variants


class Recorder:
    def __init__(self, path):
        self.results_dir = self.base_dir = path

    def save_result(self, path, data):
        from gbench.utils.log_manager import write_redacted_json
        write_redacted_json(path, data)


def live_runner(wd):
    """Use the built-in JSONL runner and scorer, a deterministic transport, no model service."""
    from gbench.core.config import BenchmarkConfig
    from gbench.core.models import ModelConfig, ModelFormat
    from gbench.core.scaffold import Pillar, build_condition
    from gbench.runners import evals
    data = wd / "sample.jsonl"
    data.write_text("".join(json.dumps({"question": f"item {i}?", "answer": 200 + i,
                                        "eval_type": "numeric"}) + "\n" for i in range(4)), encoding="utf-8")
    calls = []

    async def reply(**kw):
        prompt = kw["messages"][-1]["content"]
        i = int(re.search(r"item (\d+)", prompt)[1])
        calls.append(i)
        return base.Reply(str(200 + i if i % 2 == 0 else 0), None, "stop", completion_tokens=2)

    def generate(name, spec):
        out = wd / name
        out.mkdir()
        if spec:
            os.environ["GBENCH_SHARD"] = spec
        else:
            os.environ.pop("GBENCH_SHARD", None)
        model = ModelConfig(name="lab/tiny", short_name="tiny", hf_model_id="lab/tiny")
        cfg = BenchmarkConfig(eval_custom_jsonl=data, tokenizer="t", remote_endpoint="http://127.0.0.1:8000/v1")
        cfg.log_manager = Recorder(out)
        [result] = evals.EvalsBenchmarkRunner(cfg).run(model, ModelFormat.REMOTE)
        cond = build_condition(Pillar.EVALS, model, ModelFormat.REMOTE, config=cfg)
        (out / "metadata.json").write_text(json.dumps({"conditions": [cond.to_dict()]}), encoding="utf-8")
        [file] = out.glob("eval_*.json")
        obj = json.loads(file.read_bytes())
        assert obj["accuracy"] == result["accuracy"]
        return file, obj

    with patch.dict(os.environ, {}), patch.object(evals, "_server_max_model_len", return_value=32768), \
            patch.object(evals, "_resolve_remote_model_id", return_value="lab/tiny"), \
            patch.object(base, "_send_single_request", reply):
        full_file, full = generate("full", None)
        a, left = generate("left", "1/2")
        b, right = generate("right", "2/2")
    assert len(calls) == 8 and sorted(calls) == sorted(list(range(4)) * 2)
    assert full["accuracy"] == 50 and left["accuracy"] == 100 and right["accuracy"] == 0
    result = dict(full=full["accuracy"], shards=[left["accuracy"],right["accuracy"]],
                  simulated_replies=len(calls), cli=[])
    for defect, reverse, dry in itertools.product(("none", "lose_right", "lose_left"), (False,True), (False,True)):
        for path, r, key in [(a, left, "lose_left"), (b, right, "lose_right")]:
            x = dict(r)
            if key == defect:
                x["sample_traces"] = x["sample_traces"][:-1]
            path.write_text(json.dumps(x), encoding="utf-8")
        dest = wd / ("out" + str(len(result["cli"])))
        ins = [str(a.parent), str(b.parent)]
        args = ["--merge", *(ins[::-1] if reverse else ins), "--results-dir", str(dest)]
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            code = cli.main(args + (["--dry-run"] if dry else []))
        files = list(dest.rglob("eval_*.json"))
        assert len(files) <= 1
        got = json.loads(files[0].read_bytes()) if files else {}
        result["cli"].append(dict(omit=defect, reversed=reverse, dry_run=dry, exit=code,
                                  created=dest.exists(), results=len(files), accuracy=got.get("accuracy"),
                                  total=got.get("total_questions"), comparable=got.get("leaderboard_comparable")))
    return result


def main():
    out = Path(sys.argv[1])
    with tempfile.TemporaryDirectory() as td:
        result = {"runner":live_runner(Path(td)), "controls":controls(), "cases":census()}
    out.write_text(json.dumps(result, separators=(",", ":")) + "\n", encoding="utf-8")
    print("runner", result["runner"])
    print("controls", result["controls"])
    rows = result["cases"]
    print("complete",len(rows),"damaged",sum(len(x[-1]) for x in rows),
          "accepted",sum(isinstance(r, list) for x in rows for r in x[-1]),
          "changed",sum(isinstance(r, list) and r[2] != x[2][2] for x in rows for r in x[-1]))


if __name__ == "__main__":
    main()
