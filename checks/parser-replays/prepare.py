"""Check Git object identities and assemble a small, disposable source tree."""
from hashlib import sha1, sha256
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
MANIFEST = json.loads((HERE / "sources.json").read_bytes())
JOBS = {"hle": ["base","line","head","both"], "aime":["base","head"], "ocr":["base","head"]}
BENCH = "eval/hle/bench.py"


def checked(root, study, version, name):
    info = MANIFEST[study][version]
    raw = (root / info["folder"] / name).read_bytes()
    digest = sha1(b"blob %d\0" % len(raw) + raw).hexdigest()
    if digest != info["files"][name]:
        raise ValueError(f"source mismatch in {study} {version} {name}")
    return raw


def assembly(root, study, version):
    sources = {n:checked(root, study, "base", n) for n in MANIFEST[study]["base"]["files"]}
    if study == "hle":
        name = BENCH
        original = sources[name]
        change = checked(root, study, "head", name)
        line = checked(root, study, "line", name)
        if version == "both":
            def selector(data):
                lines = [r for r in data.splitlines() if r.startswith(b"_ANSWER_LINE_RE = ")]
                if len(lines) != 1:
                    raise ValueError("expected one line pattern")
                return lines[0]
            if selector(original) != selector(change):
                raise ValueError("unexpected overlap")
            # Combine the #436 extraction window with #314's line pattern.
            merged = change.replace(selector(original), selector(line))
            if sha256(merged).hexdigest() != MANIFEST[study]["combined_sha256"]:
                raise ValueError("combined HLE file")
            sources[name] = merged
        elif version == "line":
            sources[name] = line
        elif version == "head":
            sources[name] = change
        for owner, path in [("head","tests/unit/test_hle_extract.py"), ("line","tests/eval/test_hle_answer.py")]:
            sources[path] = checked(root, study, owner, path)
    else:
        path = "gpt_oss/evals/aime_eval.py" if study == "aime" else "ocr_bench.py"
        sources[path] = checked(root, study, version, path)
        if study == "aime":
            path = "tests/test_aime_boxed.py"
            sources[path] = checked(root, study, "head", path)
    return sources
