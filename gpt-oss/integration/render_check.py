"""Optional cross-check using the neighboring native evaluator and report fixtures."""
import argparse
from pathlib import Path
from runpy import run_path
from unittest.mock import patch

# Import before the fixture loader temporarily replaces sys.modules entries.
import jinja2
import numpy
import tqdm


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    apply_reference = run_path(str(here / "replay.py"))["reference"]
    suite = run_path(str(here.parent / "cli_paths.py"))
    original = suite["source"]

    def transform(root, name, expected):
        raw = original(root, name, expected)
        return apply_reference(raw.decode()).encode() if name == "__main__" else raw

    load = suite["load_modules"]
    with patch.dict(load.__globals__, {"source": transform}):
        modules = load(args.base, args.base, "base")
    total = 0
    for names, models in suite["CASES"].values():
        run = suite["run_one"](modules, names, models, [])
        saved = run["saved"]
        assert len(saved) == len({r["file"] for r in saved}) == len(names) * len(models)
        assert all(r["final_score"] == r["rendered"] for r in saved)
        assert run["merged"] == [
            dict(eval_name=r["eval"], model_name=r["model"] + "-low", metric=r["rendered"])
            for r in saved
        ]
        total += len(saved)
    print(f"{total} results verified with native evaluator and report code")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    main()
