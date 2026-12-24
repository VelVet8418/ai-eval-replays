"""Replay selected upstream AST nodes only. Run with python -I -B replay.py SOURCES."""
import argparse
import ast
import csv
import hashlib
import json
import random
import re
import sys
from multiprocessing.pool import ThreadPool
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent
EXPECTED = json.loads((ROOT / "sources.json").read_bytes())
FILES = Path(sys.argv[1])


def load(name):
    source = (FILES / name).read_bytes()
    if hashlib.sha256(source).hexdigest() != EXPECTED[name]["sha256"]:
        raise ValueError(name)
    return ast.parse(source, filename=name).body


def install(nodes, env, opt):
    tree = ast.fix_missing_locations(ast.Module(body=nodes, type_ignores=[]))
    exec(compile(tree, "<pinned excerpts>", "exec", optimize=opt), env)


def build(profile, opt):
    cli = "293" if profile in ("293", "pair") else "base"
    core = "295" if profile in ("295", "pair") else "base"
    env = dict(random=random, re=re, argparse=argparse, ThreadPool=ThreadPool,
               Eval=object, EvalResult=object, SamplerBase=object, Any=object,
               Callable=object, SingleEvalResult=NS, extract_abcd=lambda _: "A",
               tqdm=lambda xs, **kw: xs, os=NS(getenv=lambda _: None))
    install([x for x in load(core + "-report.py")
             if getattr(x, "name", "") == "map_with_progress"], env, opt)
    env["report"] = NS(map_with_progress=env["map_with_progress"],
                       aggregate_results=len, HTML_JINJA="",
                       jinja_env=NS(from_string=lambda _: NS(render=lambda **kw: "")))
    for module in ("aime_eval", "gpqa_eval"):
        install([x for x in load(core + "-" + module + ".py")
                 if isinstance(x, (ast.Assign, ast.FunctionDef, ast.ClassDef))], env, opt)
    if cli == "293":
        install([x for x in load("293-cli_utils.py") if isinstance(x, ast.FunctionDef)], env, opt)
    main = next(x for x in load(cli + "-__main__.py") if getattr(x, "name", "") == "main")
    end = next(i for i, x in enumerate(main.body)
               if isinstance(x, ast.Assign) and x.targets[0].id == "args")
    factory = next(x for x in main.body if getattr(x, "name", "") == "get_evals")
    install(main.body[:end] + [factory], env, opt)
    return env


def measure(env, task, mode, n):
    reads, calls = [], []
    cls = "AIME25Eval" if task == "aime25" else "GPQAEval"
    raw = env[cls]
    params = {}

    class Row(dict):
        to_dict = dict.copy

    def rows(path, **kwargs):
        reads.append(1)
        if task == "aime25":
            offset = 0 if len(reads) == 1 else 3
            data = [dict(question=str(i + offset), answer=1) for i in range(3)]
        else:
            data = [{"Question": str(i) if i else "ESPRESSO spectrograph, please",
                     "Correct Answer": "yes",
                     **{f"Incorrect Answer {j}": str(j) for j in (1, 2, 3)}} for i in range(6)]
        return NS(iterrows=lambda: enumerate(Row(d) for d in data))

    def construct(**kw):
        params.update(kw)
        return raw(**kw)

    class Fake:
        def _pack_message(self, **kw):
            return kw

        def __call__(self, messages):
            calls.append(1)
            return NS(response_text="1", actual_queried_message_list=messages)

    env["pandas"] = NS(read_csv=rows, read_json=rows)
    env[cls] = construct
    status, selected = "ok", ""
    try:
        if mode in ("cli", "debug"):
            argv = ["--eval", task, "--n-threads", "1"]
            if mode == "debug":
                argv += ["--debug"]
            if n is not None:
                argv += ["--examples", str(n)]
            args = env["args"] = env["parser"].parse_args(argv)
            obj = env["get_evals"](args.eval, args.debug)
        else:
            obj = construct(num_examples=n, **({"n_repeats": 1} if mode == "direct1" else {}))
        selected = len(obj.examples)
        completed = obj(Fake())
        if completed != selected or completed != len(calls):
            raise RuntimeError("Inconsistent call count")
    except (AssertionError, ValueError) as exc:
        status = type(exc).__name__ + " " + str(exc)
    finally:
        env[cls] = raw
    return (params.get("num_examples"), params.get("n_repeats", 4 if task == "aime25" else 8),
            int(params.get("debug", False)), len(reads), selected, len(calls), status)


def main():
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow("profile optimize task mode input num_examples repeats fixed_debug reads selected calls status".split())
    for opt in (0, 1):
        for profile in ("base", "293", "295", "pair"):
            env = build(profile, opt)
            for task in ("aime25", "gpqa"):
                for mode in ("cli", "direct1", "debug", "defaults"):
                    for n in (None, 0, 2, -1, 6, 7):
                        out.writerow((profile, opt, task, mode, n, *measure(env, task, mode, n)))


if __name__ == "__main__":
    main()
