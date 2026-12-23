"""Offline paired replay of the pinned BEAM driver and printed summaries."""
import argparse
import asyncio
from contextlib import redirect_stdout
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from types import ModuleType, SimpleNamespace as NS
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
TARGET = "beam/beam_judge.py"
SOURCE = "c807c11a1d13a8f6ed6d00be782f432d1007157562aea1c1cd3de9e896c84eca"
PATCH = "ec927dda36c3b6bac914424dfd8ea20a72a51cf6fddc6822618564169b88d17c"
TYPES = ("information_extraction", "knowledge_update")


def pinned(path, expected):
    data = path.read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(data).hexdigest() == expected, path
    return data


def build(root, source, diff):
    old = pinned(source, SOURCE)
    change = pinned(diff, PATCH)
    path = root / TARGET
    path.parent.mkdir()
    path.write_bytes(old)
    subprocess.run(["git", "-c", "core.autocrlf=false", "apply", "--no-index", "--include=" + TARGET, "-"],
                   cwd=root, input=change, env=dict(os.environ, GIT_CEILING_DIRECTORIES=str(root)), check=True)
    new = path.read_bytes()
    assert hashlib.sha1(f"blob {len(new)}\0".encode() + new).hexdigest().startswith("8793608")
    modules = []
    for data in (old, new):
        mod = ModuleType("beam_offline")
        with patch.dict(sys.modules, {"openai": NS(AsyncOpenAI=None)}):
            exec(compile(data, TARGET, "exec"), mod.__dict__)
        modules.append(mod)
    return modules


def plans():
    for before, after in (("1", "0"), ("0", "1")):
        for k in (1, 2, 4, 6):
            for cap in range(1, k + 1):
                yield "fall" if before == "1" else "rise", before*6, before*(6-k)+after*k, cap
    yield "cancel", "101010", "100101", 2
    yield "same_credit", "111111", "111111", 1
    yield "new_errors", "111111", "110FE1", 1
    yield "old_errors", "11FE11", "110111", 1
    yield "retry", "111JJ1", "111111", 1
    yield "fresh_judge_error", "000000", "00J111", 1
    yield "cold", "......", "10FE01", 2
    yield "cached", "101010", "101010", 1
    yield "legacy", "111111", "110000", 1


def answer(i, token, version):
    return dict(chat_id=1, question_type=TYPES[i%2], question_index=i//2,
                question="synthetic", rubric=["one criterion"],
                response="" if token in "FE" else f"[[fixture-{i}-{int(token in '1J')}]]",
                error="synthetic request failure" if token == "F" else None,
                completion_id=f"{version}-{i}")


def append(path, records):
    with path.open("a", encoding="utf8") as f:
        for row in records:
            f.write(json.dumps(row) + "\n")


def slot(row):
    return row["question_index"] * 2 + TYPES.index(row["question_type"])


def read(path):
    return [json.loads(line) for line in path.read_bytes().splitlines()] if path.exists() else []


async def run(mod, root, cap, faults):
    source, out = root/"answers", root/"scores"
    args = NS(answers=str(source), output=str(out), limit=cap, concurrency=1, fail_on_errors=False,
              judge_base_url="offline", judge_model="fixed", judge_api_key="", max_retries=1,
              timeout=1, judge_temperature=0, judge_reasoning_effort="", judge_max_tokens=10)
    calls, observed = [], {}
    async def reply(**kwargs):
        i, credit = re.search(r"\[\[fixture-(\d)-([01])\]\]", kwargs["messages"][0]["content"]).groups()
        calls.append(int(i))
        content = "" if int(i) in faults else json.dumps({"score": int(credit)})
        return NS(choices=[NS(message=NS(content=content))])

    def capture(rows, scores):
        values = ["-"] * 6
        for row in rows:
            rec = scores.get(mod.row_key(row))
            if rec is not None:
                assert rec["score"] in (0, 1)
                values[slot(row)] = str(int(rec["score"]))
        observed["scores"] = "".join(values)
        original(rows, scores)

    original = mod.print_summary
    stream = io.StringIO()
    clock = NS(time=iter((1.0, 2.0)).__next__)
    fake = NS(chat=NS(completions=NS(create=reply)))
    initial = out.read_bytes() if out.exists() else b""
    with redirect_stdout(stream), patch.object(mod, "time", clock), patch.object(mod, "AsyncOpenAI", lambda **kw: fake), patch.object(mod, "print_summary", capture):
        await mod.run(args)
    assert out.read_bytes().startswith(initial)
    delta = [json.loads(line) for line in out.read_bytes()[len(initial):].splitlines()]
    report = stream.getvalue()
    observed["n"] = int(re.search(r"BEAM summary \(n=(\d+)\)", report)[1])
    observed["mean"] = re.search(r"overall: ([0-9.]+)", report)[1]
    for qt, col in zip(TYPES, ("even", "odd")):
        m = re.search(qt + r": ([0-9.]+) \(n=(\d+)\)", report)
        observed[col] = f"{m[1]}/{m[2]}" if m else ""
    observed["fail"], observed["empty"] = map(int, re.search(r"(\d+) failed requests \(scored 0\), (\d+) empty", report).groups())
    observed["judge"] = int(re.search(r"judge failed: (\d+) questions", report)[1])
    observed["warning"] = int("answers are failed requests" in report)
    assert int(re.search(r"to judge: (\d+)", report)[1]) == len(delta)
    return observed, delta, calls


async def exercise(mod, root, name, old, new, cap):
    root.mkdir()
    answers, scores = root/"answers", root/"scores"
    if old != "......":
        append(answers, [answer(i, t, "old") for i,t in enumerate(old)])
        _, seed, _ = await run(mod, root, 0, {i for i,t in enumerate(old) if t=="J"})
        assert [slot(r) for r in seed] == list(range(6))
        assert [r["score"] for r in seed] == [int(t=="1") for t in old]
        assert [r["judge_errors"] for r in seed] == [int(t=="J") for t in old]
        if name=="legacy":
            for r in seed:
                del r["completion_id"]
            scores.write_text("".join(json.dumps(r)+"\n" for r in seed), encoding="utf8")
    replaced = [i for i in range(6) if (old[i]!=new[i] and old[i]!="J") or (name=="same_credit" and i>=2)]
    append(answers, [answer(i, new[i], "new") for i in replaced])
    first, delta, calls = await run(mod, root, cap, {i for i,t in enumerate(new) if t=="J"})
    final, rest, _ = await run(mod, root, 0, set())
    for r in delta + rest:
        i=slot(r)
        assert r["completion_id"] == ("new" if i in replaced else "old")+f"-{i}"
        assert r["score"] == int(new[i]=="1" or (new[i]=="J" and not r["judge_errors"]))
    return first, final, delta, rest, calls, read(scores)


def slots(records):
    return "".join(str(slot(r)) for r in records) or "-"


async def replay(root, modules):
    rows=[]
    for index, (name, old, new, cap) in enumerate(plans()):
        a,b = [await exercise(m, root/f"{index}-{v}", name, old, new, cap) for v,m in enumerate(modules)]
        assert a[1:] == b[1:]
        first, final, delta, rest, calls, log = a
        row = dict(case=name, initial=old, current=new, limit=cap, written=slots(delta),
                   calls=len(calls), resumed=slots(rest), checkpoint_rows=len(log))
        for prefix, obs in (("base",first), ("new",b[0]), ("final",final)):
            row.update({prefix+"_"+k:v for k,v in obs.items()})
        rows.append(row)
    return rows


def main():
    if not __debug__:
        raise SystemExit("Enable assertions")
    parser=argparse.ArgumentParser()
    parser.add_argument("source",type=Path)
    parser.add_argument("patch",type=Path)
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    with tempfile.TemporaryDirectory(dir=".") as folder:
        root=Path(folder).resolve()
        rows=asyncio.run(replay(root, build(root,args.source,args.patch)))
    buf=io.StringIO()
    writer=csv.DictWriter(buf,fieldnames=rows[0],lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    if args.check:
        assert buf.getvalue()==(HERE/"runs.csv").read_text(encoding="utf8")
        print("Matched",len(rows),"paired schedules")
    else:
        sys.stdout.buffer.write(buf.getvalue().encode("utf8"))


if __name__ == "__main__":
    main()
