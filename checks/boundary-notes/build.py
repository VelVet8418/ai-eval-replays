"""Assemble the standalone page or compare it to a clean rebuild."""
import argparse
from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parent


def read(name):
    return (ROOT / name).read_text(encoding="utf8")


def build():
    measurements = read("measurements.json")
    verify = runpy.run_path(str(ROOT / "verify.py"))["verify"]
    verify(json.loads(measurements))
    if "<" in measurements or "</script" in measurements.lower():
        raise ValueError("unexpected markup in data")
    code = "\n".join(read(k + ".js") for k in
                     ["engine", "coast", "dots", "solar", "arrow", "dates"])
    code = code.replace("DATA_DIGEST", sha256(measurements.encode()).hexdigest())
    integrity = b64encode(sha256(code.encode()).digest()).decode()
    style = read("atlas.css") + "\n" + read("instruments.css")
    template = read("shell.html")
    for key, value in (("FULL_SCRIPT", code), ("FULL_STYLE", style),
                       ("ALL_DATA", measurements), ("SIGNED_CODE", integrity)):
        if template.count(key) != 1:
            raise ValueError(key)
        template = template.replace(key, value)
    return template.encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args()
    page = ROOT / "index.html"
    raw = build()
    if options.check:
        if raw != page.read_bytes():
            raise SystemExit("Offline page differs from the clean rebuild.")
        print("Boundary Notes matches a clean rebuild.")
    else:
        page.write_bytes(raw)
        print("Wrote index.html.")
