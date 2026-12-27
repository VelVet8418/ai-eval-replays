"""Exercise unequal shard sizes, unscored traces and a second attempt per question."""
from itertools import product
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

from gbench import merge
from gbench.runners.eval_suites.sampling import shard_select


def prepare(word, shards, repeat):
    questions = list(range(len(word) // repeat))
    groups = []
    for i in range(1, shards + 1):
        saved = []
        for q in shard_select(questions, (i, shards)):
            for attempt in range(repeat):
                answer = word[q * repeat + attempt]
                trace = dict(sample_key=f"s{q}", global_idx=q, attempt_idx=attempt,
                             category="synthetic", is_correct=answer == "1")
                if answer == "X":
                    trace["scoring_excluded"] = True
                saved.append(trace)
        scored = [t for t in saved if not t.get("scoring_excluded")]
        hit = sum(t["is_correct"] for t in scored)
        groups.append(dict(shard=f"{i}/{shards}", shard_index=i, shard_count=shards,
                           shard_applied=True, sample_traces=saved, total_questions=len(saved),
                           correct_answers=hit, accuracy=round(100 * hit / len(scored), 2) if scored else None,
                           status="success", effective_n=len(scored), attempts=dict(attempts_per_sample=repeat)))
    return groups


def observe(rows):
    try:
        result = merge.merge_suite("gsm8k", rows)
    except merge.MergeError as exc:
        if "total_questions" in str(exc):
            return "count"
        if "accuracy" in str(exc):
            return "accuracy"
        raise
    out = [result[n] for n in ("total_questions", "effective_n", "correct_answers", "accuracy")]
    item = result.get("attempts", {})
    if item.get("attempts_per_sample") == 2:
        out += [item[n] for n in ("pass_at_k", "pass_hat_k", "pass_hat_k_samples", "unstable_samples",
                                  "samples_with_fewer_scored_attempts")]
    return out


def drop(rows, pos, shards, repeat):
    who = pos // repeat % shards
    kept = [t for t in rows[who]["sample_traces"] if t["global_idx"] * repeat + t["attempt_idx"] != pos]
    assert len(kept) == rows[who]["total_questions"] - 1
    modified = rows.copy()
    modified[who] = dict(rows[who], sample_traces=kept)
    return modified


def matrix():
    for size, shards, repeat in [(5,2,1), (7,3,1), (3,2,2)]:
        for outcomes in product("01X", repeat=size * repeat):
            word = "".join(outcomes)
            rows = prepare(word, shards, repeat)
            complete = observe(rows)
            assert observe(rows[::-1]) == complete
            edits = [observe(drop(rows, i, shards, repeat)) for i in range(len(word))]
            yield [shards, repeat, word, complete, edits]


def controls():
    out = {}
    rows = drop(prepare("10101", 2, 1), 3, 2, 1)
    for name, count in [("declared", 2), ("lowered", 1), ("text", "2"), ("absent", None)]:
        inputs = [dict(row) for row in rows]
        if count is None:
            inputs[1].pop("total_questions")
        else:
            inputs[1]["total_questions"] = count
        out[name] = observe(inputs)
    calls = []
    def custom(results):
        calls.append([r["total_questions"] for r in results])
        return {"accuracy": 12.5, "sample_traces": [], "total_questions": 99}
    original = merge.importlib.import_module
    def resolver(name, *args, **kwargs):
        if name == "gbench.runners.eval_suites.synthetic_hook":
            return SimpleNamespace(merge_shards=custom)
        return original(name, *args, **kwargs)
    with patch.object(merge.importlib, "import_module", resolver):
        trial = merge.merge_suite("synthetic_hook", rows)
    out["custom"] = [calls, trial["total_questions"], trial["accuracy"]]
    return out


if __name__ == "__main__":
    result = {"controls":controls(), "cases":list(matrix())}
    Path(sys.argv[1]).write_text(json.dumps(result, separators=(",", ":")) + "\n", encoding="utf-8")
    print("Unequal shards", len(result["cases"]), result["controls"])
