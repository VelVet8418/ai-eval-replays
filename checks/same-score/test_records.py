"""Negative controls for the standard-library replay.

Each change is checked individually without relying on a file-level checksum.
"""
from pathlib import Path
from runpy import run_path

HERE = Path(__file__).resolve().parent
audit = run_path(str(HERE / "verify.py"))
verify = audit["verify"]


def changes(d):
    for case, run in d["cases"].items():
        for group in run["runs"]["base"]:
            for name in ("first", "cached", "fresh"):
                sample = group[name]
                yield sample, "calls", 12 - sample["calls"]
                yield sample, "saved", "sb_unused"
                yield sample, "csv", sample["csv"] + 1
        for profile in run["profiles"]:
            for row in profile["items"]:
                yield row, "right", not row["right"]
                yield row, "answer", row["answer"] + "?"
            for trace in profile["inference"]:
                yield trace, "finish", "length" if trace["finish"] == "stop" else "stop"
                yield trace["tokens"], 0, trace["tokens"][0] + 1
        yield run, "bank_sha", "a" * 64
        yield run["bank"][0], "gold", "10"
        yield run["bank"][0]["messages"][-1], "content", "What is 5 + 5?"
    for batch in d["experiments"]:
        for sig in batch["receipts"].values():
            yield sig["base"], "record_sha256", "f" * 64
        yield batch["runtime"], "threads", 7
    for direct in d["direct"]:
        for case in direct["sha"]:
            yield direct["sha"], case, "0" * 64
        for changeset in direct["differences"].values():
            for line in changeset:
                yield line, "text", line["text"] + "9"
    for group in d["windows"]["base"]["groups"]:
        for name in ("first", "cached", "fresh"):
            sample = group[name]
            yield sample, "calls", 12 - sample["calls"]
            yield sample, "saved", "sb_missing"
            yield sample, "csv", sample["csv"] + 1
    for profile in d["windows"]["base"]["items"]:
        for item in profile:
            yield item, "right", not item["right"]
    for group in d["fixed_replies"]["record"]["items"]:
        for name in ("first", "cached", "direct"):
            sample = group[name]
            yield sample, "saved", "sb_missing"
            yield sample, "reused", not sample["reused"]
            yield sample, "calls", 4 - sample["calls"]
            yield sample, "csv", sample["csv"] + 1
            for item in sample["items"]:
                yield item, "right", not item["right"]
    yield d, "revision", "0" * 40
    yield d, "tokenizer", "1" * 64
    for model in d["models"]:
        yield model, 1, "2" * 40
        yield model, 2, "3" * 64
    yield d, "windows", {}


def main():
    data = audit["load"]()
    verify(data)
    total = 0
    for parent, field, changed in changes(data):
        original = parent[field]
        if changed == original:
            raise ValueError("A negative control made no change")
        parent[field] = changed
        try:
            verify(data)
        except ValueError:
            total += 1
        else:
            raise ValueError(f"Accepted altered observation {total + 1} in {field}")
        finally:
            parent[field] = original
    verify(data)
    print("Rejected", total, "individually modified observations")


if __name__ == "__main__":
    main()
