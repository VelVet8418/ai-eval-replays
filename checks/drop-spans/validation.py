"""Round-trip DROP validation choices. Only answer fields enter the projection."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from rerun import check, conditions, download, load


def pack(value):
    return (
        json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
    ).encode()


def prepare(args):
    import io
    import pyarrow.parquet as pq

    spec = json.loads((HERE / "validation.json").read_bytes())
    if args.fetch:
        url = "https://huggingface.co/datasets/{repo}/resolve/{commit}/{path}".format(**spec)
        raw = download(url, spec["size"] + 1)
    else:
        raw = (args.sources / "drop-hf" / spec["path"]).read_bytes()
    check(len(raw) == spec["size"] and sha256(raw).hexdigest() == spec["sha256"], "validation file")
    table = pq.read_table(io.BytesIO(raw), columns=["answer", "validated_answers"])
    check(table.num_rows == spec["count"], "row count")
    minimal = [
        {k: {field: ans[field] for field in ("number", "spans", "date")} for k, ans in row.items()}
        for row in table.to_pylist()
    ]
    return pack(minimal)


def roll(rows):
    # Integers preserve exact sums of the two-decimal F1 scores.
    return {
        "n": len(rows),
        "em": sum(x for x, _ in rows),
        "sum_f1_x100": sum(y for _, y in rows) if rows[0][1] is not None else None,
        "perfect_f1": sum(y == 100 for _, y in rows) if rows[0][1] is not None else None,
        "sequence": sha256(pack(rows)).hexdigest(),
    }


def replay(raw, projected, site):
    def offline(event, args):
        if event in {"socket.connect", "socket.bind", "socket.getaddrinfo"}:
            raise RuntimeError("Network during scoring")

    sys.addaudithook(offline)
    if site:
        sys.path.insert(0, str(site.resolve()))
    import numpy, scipy

    check((numpy.__version__, scipy.__version__) == ("1.26.4", "1.14.1"), "package versions")
    data = json.loads(projected)
    check(len(data) == 9536, "split size")
    out = {"projection": sha256(projected).hexdigest(), "groups": {}, "cases": {}, "contrasts": {}}
    groups = []
    labels = ("base", "route", "both", "structured", "comma_space", "comma")
    table = {k: [] for k in labels}
    arms = [conditions(raw, a, b) for a, b in ((False, False), (True, False), (True, True))]

    def score(m, doc, reply):
        sample = m.drop_qa.metrics[0].compute_sample(
            doc=doc, model_response=m.ModelResponse(text=list(reply))
        )
        em = float(sample["em"])
        check(em in (0.0, 1.0), "exact")
        if "f1" not in sample:
            return [int(em), None]
        f1 = float(sample["f1"])
        scaled = round(f1 * 100)
        check(0 <= scaled <= 100 and scaled / 100 == f1, "F1")
        return [int(em), scaled]

    for record in data:
        line = {**record, "question": "", "passage": ""}
        docs = [m.drop_qa.prompt_function(line, "drop") for m in arms]
        ref = docs[0].choices[0]
        spans = docs[0].specific["golds_no_preprocessing"][0]
        check(
            ref == ", ".join(spans)
            and all(d.choices == docs[0].choices and d.specific == docs[0].specific for d in docs),
            "prompt agreement",
        )
        groups.append(
            (
                len(spans),
                any("," in s for s in spans),
                any(", " in s for s in spans),
                len(docs[0].choices) > 1,
            )
        )
        for label, m, doc in zip(labels[:3], arms, docs, strict=True):
            table[label].append(score(m, doc, [ref]))
        for label, texts in zip(
            labels[3:], (spans, ref.split(", "), [s.strip() for s in ref.split(",")]), strict=True
        ):
            table[label].append(score(arms[1], docs[1], texts))
    masks = {"all": list(range(len(groups)))}
    for n in sorted(set(g[0] for g in groups)):
        masks["n" + str(n)] = [i for i, g in enumerate(groups) if g[0] == n]
    for name, ok in (
        ("multiple", lambda g: g[0] > 1),
        ("internal_comma", lambda g: g[1]),
        ("internal_delimiter", lambda g: g[2]),
        ("multiple_refs", lambda g: g[3]),
    ):
        masks[name] = [i for i, g in enumerate(groups) if ok(g)]
    out["groups"] = {name: len(indices) for name, indices in masks.items()}
    for label, rows in table.items():
        out["cases"][label] = {
            name: roll([rows[i] for i in indices]) for name, indices in masks.items() if indices
        }
        scores = out["cases"][label]
        print(label, scores["all"], "multi", scores["multiple"]["em"], flush=True)
    for left, right in (
        ("base", "route"),
        ("route", "both"),
        ("route", "structured"),
        ("route", "comma_space"),
        ("route", "comma"),
    ):
        a, b = table[left], table[right]
        compare = {}
        for name, indices in masks.items():
            counts = Counter(str(a[i][0]) + str(b[i][0]) for i in indices)
            compare[name] = {key: counts[key] for key in ("00", "01", "10", "11")}
        out["contrasts"][left + "-" + right] = compare
    print(out["groups"], flush=True)
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    use = p.add_mutually_exclusive_group(required=True)
    use.add_argument("--sources", type=Path)
    use.add_argument("--fetch", action="store_true")
    p.add_argument(
        "--site", type=Path, help="location of NumPy, SciPy and (unless using a projection) PyArrow"
    )
    p.add_argument("--projection", type=Path, help="previously prepared answer-only input")
    p.add_argument("--prepare", type=Path, help="write a local answer-only input and exit")
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    if args.prepare and args.projection:
        p.error("choose one projection mode")
    if args.site:
        sys.path.insert(0, str(args.site.resolve()))
    rows = args.projection.read_bytes() if args.projection else prepare(args)
    if args.prepare:
        with args.prepare.open("xb") as f:
            f.write(rows)
        print("Projection SHA-256", sha256(rows).hexdigest())
    else:
        result = replay(load(args.sources), rows, args.site)
        if args.out:
            with args.out.open("xb") as f:
                f.write(pack(result))
        else:
            check(
                pack(result) == (HERE / "validation-results.json").read_bytes(),
                "recorded validation scores",
            )
            print("All validation results match.")
