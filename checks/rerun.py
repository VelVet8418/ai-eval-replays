"""Replay a pinned GPT-OSS or DeepInfer comparison using files in a separate directory."""
import argparse
from hashlib import sha256
from http.client import HTTPException
import json
from pathlib import Path
import runpy
import subprocess
import sys
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
BEFORE = "21b8bef38186f51ac7b0abd66b205ea22fa71ad2"
AFTER = "07647b6e7265dfd69cb93f333440f75d15a616c9"
LIMIT = 1_000_000


STUDIES = {"gpt-oss": HERE / "abcd/revision", "deepinfer": HERE / "parsers/rounding"}


def sources(study):
    folder = STUDIES[study]
    revision = runpy.run_path(str(folder / "replay.py"))
    if study == "deepinfer":
        base = "cdd32f0ce5827ccdb817745d961d27c5353ec61e"
        head = "4e00dd970360598045b2b04e6b036fda41e64f7b"
        golden = "a79e564b4e479554bd0158d7c23c2cf15f686890"
        impl = "deepinfer/ve/processor/image_processor.py"
        for name, commit, path in [
            ("base", base, impl), ("head", head, impl),
            ("tests", head, "tests/ve/test_image_processor.py"),
            ("golden", golden, "tests/ve/test_image_layout_golden.py"),
        ]:
            url = f"https://raw.githubusercontent.com/deepseek-ai/DeepInfer/{commit}/{path}"
            yield name + ".txt", (url, revision["pins"][name])
        return
    shared = runpy.run_path(str(folder.parent / "replay.py"))
    for commit, tag, pins in [(BEFORE, revision["OLD"], shared["PINS"]),
                              (AFTER, revision["NEW"], revision["PINS"])]:
        if commit[:7] != tag:
            raise ValueError("Source revision disagrees with replay.py")
        paths = {"abcd_grader": "gpt_oss/evals/abcd_grader.py",
                 "tests": "tests/gpt_oss/evals/test_abcd_grader.py"}
        if commit == BEFORE:
            paths["gpqa_eval"] = "gpt_oss/evals/gpqa_eval.py"
        for label, path in paths.items():
            name = f"{tag}-{label}.txt"
            yield name, (f"https://raw.githubusercontent.com/openai/gpt-oss/{commit}/{path}", pins[name])


def check(name, data, digest):
    if len(data) > LIMIT or sha256(data).hexdigest() != digest:
        raise ValueError(f"SHA-256 mismatch for {name}. Check the source or use a fresh directory.")


def stage(folder, pins, fetch):
    if folder.is_symlink() or (folder.exists() and not folder.is_dir()):
        raise ValueError(f"Expected a regular directory at {folder}")
    missing = []
    for name, (_, digest) in pins.items():
        path = folder / name
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise ValueError(f"Expected a regular file at {path}")
        if path.exists():
            with path.open("rb") as stream:
                check(path, stream.read(LIMIT + 1), digest)
        else:
            missing.append(name)
    if missing and not fetch:
        raise ValueError(f"Missing {', '.join(missing)}. Supply these files or add --fetch.")
    pending = {}
    for name in missing:
        url, digest = pins[name]
        try:
            with urlopen(url, timeout=45) as response:
                if response.status != 200 or response.geturl() != url:
                    raise ValueError(f"Unexpected response for {url}")
                data = response.read(LIMIT + 1)
        except (OSError, HTTPException) as exc:
            raise ValueError(f"Cannot download {name} from {url} ({exc})") from exc
        check(name, data, digest)
        pending[name] = data
    if pending:
        folder.mkdir(parents=True, exist_ok=True)
        for name, data in pending.items():
            with (folder / name).open("xb") as stream:
                stream.write(data)
    print(f"SHA-256 verified for {len(pins)} sources ({len(pending)} downloaded).")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    if sys.version_info < (3, 11):
        cli.error(f"Python 3.11+ required, found {sys.version.split()[0]}. "
                  "Try py -3.12 on Windows or python3.12 on Linux.")
    cli.add_argument("study", choices=sorted(STUDIES))
    cli.add_argument("inputs", type=Path, help="a separate directory for the pinned source files")
    cli.add_argument("--fetch", action="store_true", help="download missing files from GitHub")
    args = cli.parse_args()
    try:
        folder = STUDIES[args.study]
        stage(args.inputs, dict(sources(args.study)), args.fetch)
        result = subprocess.run([sys.executable, "-I", "-B", "-S", "-X", "utf8",
                                 str(folder / "replay.py"), str(args.inputs), "--check"],
                                stdout=subprocess.PIPE, check=True, timeout=300)
        actual = json.loads(result.stdout)
        if actual != json.loads((folder / "results.json").read_bytes()):
            raise ValueError("Replay differs from results.json")
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        cli.error(str(exc))
    if args.study == "gpt-oss":
        before, after = (actual["parsers"][tag[:7]] for tag in (BEFORE, AFTER))
        _, _, old, new = actual["existing_replies"]["formats"]["bold_period"]
        print(f"GPT-OSS #319 matches results.json. Example {before['example']} -> {after['example']}. "
              f"Bold-period replies preserved {old} -> {new}.")
    else:
        report = actual["diagnostics"]
        print(f"DeepInfer #424 matches results.json. Grid differences {report['base_diff']} -> "
              f"{report['pr_diff']}. Layouts changed by the initial bounds: "
              f"{report['different_from_float_bound_policy']}.")


if __name__ == "__main__":
    main()
