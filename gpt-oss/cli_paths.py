"""Verify the saved GPT-OSS eval CLI comparison or regenerate it using local pinned files."""
import argparse
import contextlib
from datetime import datetime
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import sys
import tempfile
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
DATA = HERE / "cli_paths.json"
PINS = {
    "types": "8c7161765cd2a6bd426db2ce493c337da3eafe50d2efacc02a318b16afacfadb",
    "report": "50522c2b2eeabfee743c561020487cc0428ff2407547165e7061668acb7cbd64",
    "abcd_grader": "48795d8051f103a97a89a6dd7b50069c1de89245b22a3812784c5af38cf613ad",
    "basic_eval": "0a1d419575edc2d679de47369b8ce9a6a6ab2ec47f323d83a983762dfba1a287",
    "aime_eval": "d396a16ec7e2dc834a4e7d8086a08d48f788733af203ca3fac67a0c5f393768b",
    "gpqa_eval": "8bb7e2115903f8f1d8b9f23def6c19816b8c073c5ac5d8b8dd928f2ede3fe06c",
    "healthbench_eval": "a87a8b96a31f99265a837f2c48266cbd99c123225eb84a7b705ad36831c17cf5",
    "__main__": "b5d36aa75d7e090ce7b3112278bb8e2d104948de31d5e37eeaf1de58b9bd837d",
}
HEADS = {
    "base": "277020131d524f06bed5f66b694a92ed7f6e5224",
    "258": "42c35813d48ecd82be3ef9f1bf4142c707e60628",
    "353": "fdef6ff977810e33b263dc6ac866c4f6e5daec45",
}
EXTRA = {
    "258": {
        "summary": "864ab295f183455d0e8204c842bcea15756a243e3136a662d618af0b33c99efd",
        "__main__": "3c1ab8e9563bfb7fd4367e21c8fa018e04703daa78b7bebbc7a52e6501fbc538",
    },
    "353": {"__main__": "be9506667f2ad78c85d8ddb21c6e7869a4557d8eda12ba2561fcceeb6c16d6e7"},
}
NAMES = ("basic", "gpqa", "aime25", "healthbench", "healthbench_hard", "healthbench_consensus")
HARD = NAMES[3:5]
CASES = {
    "separate": (NAMES, ("zero", "one")),
    "boundary": (HARD, ("alpha", "hard_alpha")),
    "boundary-reverse": (HARD, ("hard_alpha", "alpha")),
    "slash": (("basic",), ("org/model", "org__model")),
    "slash-reverse": (("basic",), ("org__model", "org/model")),
}
POSITIVE = {"one", "hard_alpha", "org__model"}
STAMP = "20260101_000000"


def source(root, name, expected):
    path = root / "gpt_oss/evals" / (name + ".py")
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    assert sha256(raw).hexdigest() == expected, path
    return raw


def frame(row):
    class Row(dict):
        def to_dict(self):
            return dict(self)
    return SimpleNamespace(iterrows=lambda: iter([(0, Row(row))]))


def blob(path, mode):
    assert mode == "rb"
    row = dict(prompt=[dict(role="user", content="Say hi")], prompt_id="sample", example_tags=[],
               rubrics=[dict(criterion="Says hi", points=1, tags=[])])
    return io.BytesIO(json.dumps(row).encode())


class Frozen:
    @staticmethod
    def now():
        return datetime(2026, 1, 1)


def load_modules(base, override, key):
    # Execute only explicitly pinned modules. No sampler or dataset client is imported.
    pkg = "synthetic_evals"
    modules = {}
    stubs = {
        "blobfile": SimpleNamespace(BlobFile=blob),
        "pandas": SimpleNamespace(
            read_json=lambda path, lines: frame({"question": "1 + 2", "answer": "3"}),
            read_csv=lambda path: frame({"Question": "ESPRESSO spectrograph, please",
                                         "Correct Answer": "yes",
                                         **{"Incorrect Answer " + str(i): str(i) for i in range(1, 4)}})),
    }

    class Sampler:
        def __init__(self, **kwargs):
            self.grade = "system_message" in kwargs
            self.positive = kwargs["model"] in POSITIVE

        def _pack_message(self, role, content):
            return dict(role=role, content=content)

        def __call__(self, messages):
            prompt = messages[0]["content"]
            reply = ""
            if self.grade:
                reply = json.dumps(dict(criteria_met="assistant: hi" in prompt, explanation="fixture"))
            elif self.positive:
                if prompt.startswith("ESPRESSO"):
                    reply = re.search(r"\(([A-D])\) yes", prompt)[1]
                else:
                    reply = "3" if "1 + 2" in prompt else "hi"
            return modules["types"].SamplerResponse(reply, messages, {})

    stubs[pkg + ".chat_completions_sampler"] = SimpleNamespace(
        ChatCompletionsSampler=Sampler, OPENAI_SYSTEM_MESSAGE_API="offline")
    stubs[pkg + ".responses_sampler"] = SimpleNamespace(ResponsesSampler=Sampler)
    package = ModuleType(pkg)
    package.__path__ = []
    with patch.dict(sys.modules, {pkg: package, **stubs}):
        pins = {k: v for k, v in PINS.items() if k != "__main__"}
        pins.update(EXTRA.get(key, {"__main__": PINS["__main__"]}))
        for name, pin in pins.items():
            raw = source(override if name in EXTRA.get(key, {}) else base, name, pin)
            module = ModuleType(pkg + "." + name)
            modules[name] = sys.modules[module.__name__] = module
            setattr(package, name, module)
            module.__package__ = pkg
            exec(compile(raw, name + ".py", "exec", dont_inherit=True), module.__dict__)
    return modules


def visible(html):
    head, separator, examples = html.partition("<h1>Examples</h1>")
    assert separator
    scores = re.findall(r"<td><b>Score</b></td>\s*<td>([^<>]*)</td>", head)
    assert len(scores) <= 1
    return float(scores[0]) if scores else None


def run_one(modules, names, models, capture):
    import numpy as np
    cli, report = modules["__main__"], modules["report"]
    flags = ["evals", "--model=" + ",".join(models), "--eval=" + ",".join(names),
             "--reasoning-effort=low", "--n-threads=1", "--debug", "--examples=1"]
    before = []
    writes = []
    saved = []
    summary = modules.get("summary", cli)
    original = report.aggregate_results

    def collect(samples, *args, **kwargs):
        assert not args and not kwargs
        if any(sample.convo[0]["content"] == "hi" for sample in samples):
            assert len(samples) == 1
            capture.append(samples[0])
        return original(samples)

    def capture_report(result):
        expected = float(models[len(before) // len(names)] in POSITIVE)
        assert result.score == expected and result.metrics, (names, expected, result.score)
        html = render(result)
        assert visible(html) == expected and all(h in html for h in result.htmls)
        before.append(expected)
        return html

    render = report.make_report

    def redirect(filename, mode="r"):
        assert filename.startswith("/tmp/") and Path(filename).name == filename[5:]
        if mode == "w":
            writes.append(filename[5:])
        return (folder / filename[5:]).open(mode, encoding="utf8")

    with tempfile.TemporaryDirectory() as directory, contextlib.ExitStack() as stack:
        folder = Path(directory)
        stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        stack.enter_context(contextlib.redirect_stderr(io.StringIO()))
        stack.enter_context(patch.object(sys, "argv", flags))
        stack.enter_context(patch.object(cli, "open", redirect, create=True))
        if summary is not cli:
            stack.enter_context(patch.object(summary, "open", redirect, create=True))
        stack.enter_context(patch.object(cli, "datetime", Frozen))
        stack.enter_context(patch.object(report, "aggregate_results", collect))
        stack.enter_context(patch.object(report, "make_report", capture_report))
        np.random.seed(0)
        merged = cli.main()
        assert len(writes) == len(before)*3 == len(names)*len(models)*3
        for i, model in enumerate(models):
            for j, name in enumerate(names):
                p = (i*len(names) + j)*3
                html, short, full = writes[p:p+3]
                stem = html[:-5]
                assert (html, short, full) == (stem+".html", stem+".json", stem+"_allresults.json")
                doc = json.loads((folder / full).read_bytes())
                score = doc["score"]
                assert doc["metrics"] and score is not None
                assert json.loads((folder / short).read_bytes()) == dict(doc["metrics"], score=score)
                rendered = (folder / html).read_text(encoding="utf8")
                assert visible(rendered) == score and all(item in rendered for item in doc["htmls"])
                saved.append(dict(eval=name, model=model, file=short, rendered=before[p//3], final_score=score))
        assert len(list(folder.iterdir())) == len(set(writes))
    return dict(saved=saved, merged=merged)


def profiles(modules, samples):
    report = modules["report"]
    assert [s.score for s in samples] == [0.0, 1.0]
    results = []
    for sample in samples:
        for label, kwargs in (
            ("default", {}), ("mean", dict(default_stats=("mean",))),
            ("counts", dict(default_stats=("n_samples",))),
            ("score-only", dict(default_stats=(), name2stats={"score": ("mean",)})),
        ):
            result = report.aggregate_results([sample], **kwargs)
            html = report.make_report(result)
            assert sample.html in html
            results.append(dict(sample=sample.score, mode=label, score=result.score,
                                metrics=result.metrics, visible=visible(html)))
    return results


def rebuild(roots):
    # Load native extensions before temporarily installing the synthetic package.
    from importlib import import_module
    for name in ("jinja2", "numpy", "tqdm"):
        import_module(name)
    all_runs = {}
    for key, root in zip(HEADS, roots, strict=True):
        modules = load_modules(roots[0], root, key)
        records = {}
        for name, (evals, models) in CASES.items():
            samples = []
            records[name] = run_one(modules, evals, models, samples)
            if key == "base" and name == "separate":
                samples_report = profiles(modules, samples)
        all_runs[key] = records
    return dict(revisions=HEADS, runs=all_runs, profiles=samples_report)


def verify(record):
    assert record["revisions"] == HEADS and set(record["runs"]) == set(HEADS)
    for key, jobs in record["runs"].items():
        assert set(jobs) == set(CASES)
        for case, (names, models) in CASES.items():
            saved, merged = jobs[case]["saved"], jobs[case]["merged"]
            expected = [(name, model) for model in models for name in names]
            assert [(row["eval"], row["model"]) for row in saved] == expected
            paths, identifiers = {}, {}
            for row in saved:
                label, model = row["eval"], row["model"]
                model_key = model.replace("/", "__") + "-low"
                stem = f"{label}_{model_key}_temp1.0_{STAMP}"
                if key == "353" and stem in paths:
                    stem += "_2"
                assert row["file"] == stem + "_DEBUG.json" and row["rendered"] == float(model in POSITIVE)
                paths[stem] = row["rendered"]
                identity = (label, model_key) if key == "258" else tuple(stem.split("_", 1))
                identifiers[identity] = stem
            for row in saved:
                assert row["final_score"] == paths[row["file"].removesuffix("_DEBUG.json")]
            assert merged == [dict(eval_name=a, model_name=b, metric=paths[k])
                              for (a, b), k in identifiers.items()]
            wrong = sum(item["rendered"] != item["final_score"] for item in saved)
            sizes = len(paths), len(merged), wrong
            if case == "separate":
                assert sizes == (12, 12, 0)
                correct = sum(m["eval_name"] == r["eval"] for m, r in zip(merged, saved, strict=True))
                assert correct == (12 if key == "258" else 8)
            elif case.startswith("boundary"):
                assert sizes == {"base": (3, 3, 1), "258": (3, 4, 1), "353": (4, 4, 0)}[key]
                if key == "258":
                    mismatch = [(r["eval"], r["model"]) for r, m in zip(saved, merged, strict=True)
                                if r["rendered"] != m["metric"]]
                    assert mismatch == [(("healthbench_hard", "alpha") if case == "boundary"
                                         else ("healthbench", "hard_alpha"))]
            else:
                assert sizes == ((2, 2, 0) if key == "353" else (1, 1, 1))
    expected_profiles = []
    for score in (0.0, 1.0):
        for mode, top, other, shown in (
            ("default", score, {"chars": 2*score, "chars:std": 0, "score:std": 0}, score),
            ("mean", score, {"chars": 2*score}, score),
            ("counts", None, {"chars:n_samples": 1, "score:n_samples": 1}, 0.0),
            ("score-only", score, {}, None),
        ):
            expected_profiles.append(dict(sample=score, mode=mode, score=top, metrics=other, visible=shown))
    assert record["profiles"] == expected_profiles
    print("3 variants x 5 batches, 24 evaluations per variant. 72 renders and 8 reaggregations.")
    print("Separate eval names correct: 8/12, 12/12, 8/12. Boundary paths: 3/4, 3/4, 4/4.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", nargs=3, type=Path, metavar=("BASE", "PR258", "PR353"))
    args = parser.parse_args()
    saved = json.loads(DATA.read_bytes())
    verify(saved)
    if args.sources:
        actual = rebuild(args.sources)
        assert actual == saved
        print("Pinned CLI replays matched all saved records.")
