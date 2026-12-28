"""Create an offline page after reconciling every record using only the Python standard library."""
import argparse
from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent


def render():
    checks = runpy.run_path(str(HERE / "verify.py"))
    source = (HERE / "observations.json").read_bytes()
    data = json.loads(source)
    checks["verify"](data)
    if source != checks["canonical"](data) + b"\n":
        raise ValueError("Use canonical JSON plus a newline")
    payload = source.decode().rstrip("\n").replace("<", "\\u003c").replace(">", "\\u003e")
    if json.loads(payload) != data:
        raise ValueError("Invalid embedded data")
    text = lambda name: (HERE / name).read_text("utf8")
    page = text("template.html")
    js = text("labels.js") + "\n" + text("replay.js")
    style = text("style.css") + "\n" + text("responsive.css")
    for token, content in (
        ("PAGE_SCRIPT_HASH", b64encode(sha256(js.encode()).digest()).decode()),
        ("PAGE_STYLE_HASH", b64encode(sha256(style.encode()).digest()).decode()),
        ("PAGE_STYLE", style), ("PAGE_DATA_HASH", sha256(source).hexdigest()),
        ("PAGE_DATA", payload), ("PAGE_JS", js)
    ):
        if page.count(token) != 1:
            raise ValueError("Missing or repeated insertion point " + token)
        page = page.replace(token, content)
    return page.encode("utf8")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    out = render()
    target = HERE / "index.html"
    if cli.parse_args().check:
        if target.read_bytes() != out:
            raise SystemExit("index.html differs from the checked inputs")
    else:
        target.write_bytes(out)
    print("Offline replay", len(out), "bytes", sha256(out).hexdigest())
