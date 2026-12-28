"""Verify the published DROP counters, paired transitions and input fingerprints."""

from hashlib import sha256
import json
from pathlib import Path
from string import hexdigits

HERE = Path(__file__).resolve().parent
SOURCE = "85e43cb5c9e22e7f25e66cae07461ec80701dcc61c401d4719f290e72630022d"
PIN = "a940f42422fd7d43cb09191d6d73dea4f1a89800cd5d8204349ec24a4f2af7ff"
PROJECTION = "5225f0af5797b91b4e481c42c38ade73265104bb013255b8af380d3c6f92e81f"
SIZES = [8969, 361, 107, 69, 19, 8, 1, 2]
FIELDS = ["n", "em", "sum_f1_x100", "perfect_f1"]
ARMS = ["base", "route", "both", "structured", "comma_space", "comma"]
EXACT = [9536, 8977, 8977, 9536, 9515, 9489]
F1 = [None, 917470, 917470, 953600, 952575, 950833]
PERFECT = [None, 8979, 8979, 9536, 9515, 9489]


def check(ok, label):
    if not ok:
        raise ValueError(label)


def read():
    check(sha256((HERE / "validation.json").read_bytes()).hexdigest() == SOURCE, "input pin")
    check(
        json.loads((HERE / "validation-hosts.json").read_bytes()) == {"Windows": PIN, "Linux": PIN},
        "host pins",
    )
    raw = (HERE / "validation-results.json").read_bytes()
    check(sha256(raw).hexdigest() == PIN, "record pin")
    return json.loads(raw)


def partitions(table, fields):
    for key in fields:

        def value(group):
            return table[group][key]

        check(value("all") == value("n1") + value("multiple"), "one or multiple")
        check(value("multiple") == sum(value(f"n{i}") for i in range(2, 9)), "span totals")


def verify(rec):
    check(set(rec) == {"groups", "cases", "contrasts", "projection"}, "header")
    check(rec["projection"] == PROJECTION, "input projection")
    groups = {f"n{i}": v for i, v in enumerate(SIZES, 1)}
    groups.update(
        all=sum(SIZES),
        multiple=sum(SIZES[1:]),
        internal_comma=47,
        internal_delimiter=21,
        multiple_refs=3580,
    )
    check(rec["groups"] == groups and all(type(n) is int for n in rec["groups"].values()), "split")
    data = rec["cases"]
    check(set(data) == set(ARMS) and data["both"] == data["route"], "arms and length control")
    for arm, em, total, perfect in zip(ARMS, EXACT, F1, PERFECT, strict=True):
        table = data[arm]
        check(set(table) == set(groups), "coverage")
        for name, n in groups.items():
            r = table[name]
            check(
                set(r) == set(FIELDS) | {"sequence"} and type(r["n"]) is int and r["n"] == n,
                "record shape",
            )
            check(type(r["em"]) is int and 0 <= r["em"] <= n, "EM")
            check(
                isinstance(r["sequence"], str)
                and len(r["sequence"]) == 64
                and not set(r["sequence"]) - set(hexdigits[:16]),
                "fingerprint",
            )
            count, points = r["perfect_f1"], r["sum_f1_x100"]
            if arm == "base":
                check(count is None and points is None and r["em"] == n, "base")
            else:
                check(
                    type(count) is int
                    and type(points) is int
                    and 0 <= count <= n
                    and 100 * count <= points <= 100 * count + 99 * (n - count),
                    "F1",
                )
        partitions(table, FIELDS[:2] if arm == "base" else FIELDS)
        check([table["all"][k] for k in FIELDS] == [9536, em, total, perfect], "all samples")
    check(
        [data["route"][f"n{i}"]["em"] for i in range(1, 9)] == [8969, 7, 1, 0, 0, 0, 0, 0],
        "retained answers",
    )
    check(
        data["comma_space"]["internal_delimiter"]["em"] == 0
        and data["comma"]["internal_comma"]["em"] == 0,
        "internal delimiters",
    )
    contrasts = rec["contrasts"]
    check(
        set(contrasts)
        == {"base-route", "route-both", "route-structured", "route-comma_space", "route-comma"},
        "contrasts",
    )
    bins = ("00", "01", "10", "11")
    for name, table in contrasts.items():
        left, right = name.split("-")
        check(set(table) == set(groups), "contrast coverage")
        for group, n in groups.items():
            x = table[group]
            check(
                set(x) == set(bins)
                and all(type(v) is int and v >= 0 for v in x.values())
                and sum(x.values()) == n,
                "transition counts",
            )
            check(
                x["10"] + x["11"] == data[left][group]["em"]
                and x["01"] + x["11"] == data[right][group]["em"],
                "paired margins",
            )
        partitions(table, bins)
    for name, gained, lost in (
        ("base-route", 0, 559),
        ("route-both", 0, 0),
        ("route-structured", 559, 0),
        ("route-comma_space", 548, 10),
        ("route-comma", 535, 23),
    ):
        t = contrasts[name]["all"]
        check((t["01"], t["10"]) == (gained, lost), "paired changes")
    check(
        contrasts["route-comma_space"]["n1"]["10"] == 10
        and contrasts["route-comma"]["n1"]["10"] == 23,
        "single-span losses",
    )


def report():
    verify(read())
    print(
        "DROP         9536 first choices. 559 EM losses. Comma-space splitting recovers 548 and loses 10."
    )


if __name__ == "__main__":
    report()
