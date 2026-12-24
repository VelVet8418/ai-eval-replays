"""Run both offline samplers, comparing captured output after line-ending normalization."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
import urllib.request

HERE = Path(__file__).resolve().parent


def normalized(raw):
    return raw.replace(b"\r\n", b"\n")


def stage(folder, fetch):
    items = json.loads((HERE / "sources.json").read_bytes())
    if len(items) != 9:
        raise ValueError("Expected nine pinned inputs.")
    for name, row in items.items():
        if not re.fullmatch(r"(?:base|293|295)-[a-z_]+\.py", name):
            raise ValueError(name)
        path = folder / name
        url = row["url"]
        if not re.fullmatch(r"https://raw\.githubusercontent\.com/openai/gpt-oss/[0-9a-f]{40}/gpt_oss/evals/[a-z_/]+\.py", url):
            raise ValueError(name)
        if path.exists():
            raw = path.read_bytes()
        elif fetch:
            with urllib.request.urlopen(url, timeout=45) as response:
                raw = response.read(1_000_000)
            if sha256(raw).hexdigest() == row["sha256"]:
                folder.mkdir(parents=True, exist_ok=True)
                with path.open("xb") as stream:
                    stream.write(raw)
        else:
            raise FileNotFoundError(f"Missing {name}. Supply the inputs or use --fetch to download them.")
        if sha256(raw).hexdigest() != row["sha256"]:
            raise ValueError(f"Unexpected source bytes for {name}")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("--fetch", action="store_true", help="download missing source files from GitHub")
    args = parser.parse_args()
    folder = args.inputs.resolve()
    stage(folder, args.fetch)
    for script, output in (("replay.py", "results.csv"), ("routes.py", "routes.csv")):
        raw = subprocess.check_output([sys.executable, "-I", "-B", "-S", "-X", "utf8", script, str(folder)],
                                      cwd=HERE, timeout=240)
        if normalized(raw) != normalized((HERE / output).read_bytes()):
            raise ValueError(f"Replay differs from {output} after CRLF normalization.")
        print(output, len(raw.splitlines()) - 1, "rows match")
    subprocess.run([sys.executable, "-I", "-B", "-S", "-X", "utf8", "verify.py"], cwd=HERE, check=True)


if __name__ == "__main__":
    main()
