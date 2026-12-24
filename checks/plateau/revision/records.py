"""Input pins and canonical comparison for the Optax follow-up."""
from pathlib import Path
import gzip
import hashlib
import json

HERE = Path(__file__).resolve().parent
PLATEAU = HERE.parent
REVISION = "b93a2528a55f33c4f22372d5071d9a203c3d0a36"
INPUTS = {
    "probe.py": "020971b7bf065d64488cd5c3f419c0e7410f6ccb1f8fc780821a5cd78488353c",
    "run.py": "e78557a61edd3e39e3f90a165b8a283a47cc253503e897c63892dbf947d1a09b",
    "base.txt": "7a9aa20ae0aa63bbae1aac93f7247cc75667d7be99fdf05e9790691fd2048f29",
    "head.txt": "512dd093be998859c4624d739068892946bddda483a457910b00452c7112b369",
    "windows.json": "bfd63a2cefa403c2a767b2e58be56c9d0e2cb590f45604a3418208b6f4708347",
    "requirements.txt": "6a2ffb5e8f09dc0f16b4601bd53c39af771e339a3da903218db36369b21c352b",
    "revision/plan.json": "f410b9653862b23d6215eefe1bc48a1c802869e5dda65ae34496f6c567bde08f",
}
SOURCES = {
    "_reduce_on_plateau.py": "a6a3eb0698d9af3bdb8af01a8acbe628e9e8bdac01455dd1636539c5edd0f1c3",
    "_reduce_on_plateau_test.py": "2817550f8bb06f42f4ee1b0f13fcc496de9b7a1880345fce03bd3ec6ab64412b",
}


def require(condition, where):
    if not condition:
        raise ValueError(where)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, separators=(",", ":"), sort_keys=True, allow_nan=False).encode()


def pinned(path, digest):
    data = path.read_bytes()
    require(sha(data) == digest, "Changed file " + path.name)
    return data


def inputs():
    raw = {k: pinned(PLATEAU / k, digest) for k, digest in INPUTS.items()}
    # The executed plan ended with an extra blank line. Restore it for the original digest.
    require(sha(raw["revision/plan.json"] + b"\n") ==
            "3d7105cb5dfc332832647b572d11effb37ad1fda422014ec0b09a197f681819b", "run plan")
    return json.loads(raw["revision/plan.json"]), json.loads(raw["windows.json"])["rows"]


def read(host):
    name = host.lower() + ".json.gz"
    return json.loads(gzip.decompress((HERE / name).read_bytes()))


def case_id(name):
    # unittest and absl use different module prefixes and parameter descriptions.
    return name.split()[0].split(".")[-1]


def native_summary(names, failed):
    cases = [case_id(name) for name in names]
    failures = [case_id(name) for name in failed]
    require(len(cases) == len(set(cases)) == 14, "native coverage")
    require(set(failures) <= set(cases) and len(set(failures)) == len(failures), "native cases")
    return {name: "fail" if name in failures else "pass" for name in sorted(cases)}
