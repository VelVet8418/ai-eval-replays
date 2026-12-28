"""Exercise validate_output() against 1,088 small on-disk summary/CSV pairs."""

import csv
import io
import itertools
import json
from contextlib import redirect_stdout
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

from shared.scripts.validate_eval_output import main as cli, validate_output

LAYOUTS = [("crawl", ("01", "1", "NA", "null")), ("walk", ("01", "1", "NA", "null"))]
LAYOUTS += [
    ("run", ids)
    for ids in (("01", "1", "NA", "null"), ("01", "1", "1", "1"), ("NA", "1", "NA", "1"), ("01",) * 4)
]


def inputs(harness, ids, flags):
    summary = dict(
        run_name="toy",
        input_audio_format="pcm16",
        output_audio_format="pcm16",
        chunk_ms=20,
        sample_rate_hz=24000,
        real_time=False,
        data_csv="data.csv",
    )
    if harness != "run":
        summary.update(
            model="toy", voice="alloy", system_prompt_file="prompt.txt", tools_file="tools.json"
        )
        if harness == "crawl":
            summary.update(tts_model="toy")
        else:
            summary.update(output_sample_rate_hz=24000)
    rows = []
    for i, (key, flag) in enumerate(zip(ids, flags, strict=True)):
        row = dict(
            user_text="a",
            assistant_text="b",
            tool_calls="[]",
            event_log_path="",
            status="failed" if flag else "ok",
        )
        if harness == "run":
            row.update(
                simulation_id=key,
                assistant_model="a",
                simulator_model="b",
                turn_index=1 + ids[:i].count(key),
                tool_outputs="[]",
                user_audio_path="",
                assistant_audio_path="",
            )
        else:
            row["example_id"] = key
            row["audio_path" if harness == "walk" else "input_audio_path"] = ""
        rows.append(row)
    return summary, rows


def trial(harness, folder, field, use_cli):
    output = io.StringIO()
    try:
        if use_cli:
            with (
                patch.object(
                    sys,
                    "argv",
                    ["validate_eval_output.py", "--harness", harness, "--run-dir", str(folder)],
                ),
                redirect_stdout(output),
            ):
                cli()
            assert output.getvalue().startswith("Validated " + harness + " output")
        else:
            validate_output(harness, folder)
    except ValueError as exc:
        if field == "match" or f"`{field}`" not in str(exc) or "results.csv" not in str(exc):
            raise
        return "disagreement"
    return "accepted"


def experiment(folder):
    cases = []
    for layout, (harness, ids) in enumerate(LAYOUTS):
        for flags in itertools.product([0, 1], repeat=4):
            summary, rows = inputs(harness, ids, flags)
            with (folder / "results.csv").open("w", newline="", encoding="utf8") as f:
                writer = csv.DictWriter(f, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            for legacy in [False, True] if harness == "run" else [False]:
                if harness == "run":
                    counts = dict(
                        total_rows=4,
                        failed_simulations=len(
                            {r["simulation_id"] for r in rows if r["status"] == "failed"}
                        ),
                    )
                    if not legacy:
                        counts["total_simulations"] = len(set(ids))
                else:
                    counts = dict(total_examples=4, failed_examples=sum(flags))
                for strings, field in itertools.product([False, True], ["match", *counts]):
                    sent = counts.copy()
                    if field != "match":
                        x = sent[field]
                        sent[field] = x - 1 if field.startswith("failed") and x else x + 1
                    if strings:
                        sent = {k: str(v) for k, v in sent.items()}
                    (folder / "summary.json").write_text(
                        json.dumps({**summary, **sent}), encoding="utf8"
                    )
                    via_cli = flags == (0, 1, 1, 0) and not strings and not legacy
                    status = trial(harness, folder, field, via_cli)
                    cases.append(
                        [layout, "".join(map(str, flags)), legacy, strings, field, sent, status, via_cli]
                    )
    return cases


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        data = experiment(Path(tmp))
    Path(sys.argv[1]).write_text(json.dumps(data, separators=(",", ":")) + "\n", encoding="utf8")
    print(len(data), sum(r[-2] == "disagreement" for r in data), sum(r[-1] for r in data))
