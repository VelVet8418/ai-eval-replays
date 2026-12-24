"""Additional check of the unmodified main() body with six default model/effort pairs."""
import csv
from datetime import datetime
import io
import json
from pathlib import Path
import sys
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parent))
from replay import build, install, load


def route(profile, opt, task, debug, count):
    env = build(profile, opt)
    models = []
    files = {}
    reads = []

    class Row(dict):
        to_dict = dict.copy

    def read(path, **kw):
        reads.append(1)
        if task == "gpqa":
            data = [{"Question": str(i) if i else "ESPRESSO spectrograph, please",
                     "Correct Answer": "yes",
                     **{f"Incorrect Answer {j}": str(j) for j in (1, 2, 3)}} for i in range(6)]
        else:
            data = [dict(question=f"{len(reads)}-{i}", answer=1) for i in range(3)]
        return NS(iterrows=lambda: enumerate(Row(d) for d in data))

    class Fake:
        def __init__(self, **kw):
            self.calls = 0
            models.append(self)

        def _pack_message(self, **kw):
            return kw

        def __call__(self, messages):
            self.calls += 1
            return NS(response_text="1", actual_queried_message_list=messages)

    class Buffer(io.StringIO):
        def close(self):
            files[self.key] = self.getvalue()
            super().close()

    def memory_open(path, mode):
        buf = Buffer(files[path] if mode == "r+" else "")
        buf.key = path
        return buf

    def aggregate(results):
        return NS(metrics={}, score=None, convos=[], metadata=[], htmls=[])

    env["report"].aggregate_results = aggregate
    env["report"].make_report = lambda _: ""
    env.update(pandas=NS(read_json=read, read_csv=read), print=lambda *a: None,
               ResponsesSampler=Fake, ChatCompletionsSampler=Fake, json=json,
               OPENAI_SYSTEM_MESSAGE_API="", datetime=datetime, open=memory_open)
    prefix = "293" if profile in ("293", "pair") else "base"
    install([x for x in load(prefix + "-__main__.py") if getattr(x, "name", "") == "main"], env, opt)
    argv = sys.argv
    sys.argv = ["offline", "--eval", task, "--n-threads", "1"]
    if debug:
        sys.argv.append("--debug")
    if count is not None:
        sys.argv += ["--examples", str(count)]
    try:
        result = env["main"]()
        status = "ok"
    except AssertionError as exc:
        if str(exc) != "n_repeats only supported for num_examples = None":
            raise
        result = []
        status = "repeat_assertion"
    finally:
        sys.argv = argv
    # Two default models x three reasoning efforts, plus an unused fake grader.
    if len(models) != 7 or models[-1].calls or len(set(m.calls for m in models[:-1])) != 1:
        raise RuntimeError("Unexpected model routing")
    return len(reads), models[0].calls, sum(m.calls for m in models), len(result), status


if __name__ == "__main__":
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow("profile optimize task debug input reads per_model total_calls reports status".split())
    for profile in ("base", "293", "295", "pair"):
        for opt in (0, 1):
            for task in ("aime25", "gpqa"):
                for debug in (0, 1):
                    for count in (None, 0, 2):
                        key = (profile, opt, task, debug, count)
                        out.writerow((*key, *route(*key)))
