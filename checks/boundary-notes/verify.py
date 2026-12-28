"""Check the recorded evidence for six interactive cases. Standard library only."""
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from itertools import product
from pathlib import Path
import json
import math

ROOT = Path(__file__).resolve().parent


def require(ok, why):
    if not ok:
        raise ValueError(why)


def clocks(data):
    """Determine dates by enumerating all 61 admissible minutes."""
    source_rows = {}
    total = Counter()
    pairs = set()
    for item in data["examples"]:
        site, field = item["station"], item["field"]
        require((site, field) not in pairs, "duplicate clock example")
        pairs.add((site, field))
        require(item["series"] == ("cwind" if field == "GTIME" else "supl"), "series")
        stamp = datetime.fromisoformat(item["report"])
        candidates = [stamp - timedelta(minutes=k) for k in range(61)]
        match = [x for x in candidates if x.strftime("%H%M") == item["clock"]]
        require(len(match) == 1, "clock not in the reporting hour")
        expected = match[0]
        require(expected.isoformat(timespec="minutes") == item["new"], "wrong event date")
        require((expected + timedelta(days=1)).isoformat(timespec="minutes") == item["old"],
                "old event should be one day later")
        require((stamp - expected) == timedelta(minutes=item["lag"]), "elapsed time")
        require(0 < item["wrong"] <= item["valid"] <= item["rows"], "field count")
        require(1 <= item["row"] <= item["rows"], "row index")
        group = "archive" if site in {"41008", "PVGF1"} else "stations"
        require(source_rows.setdefault((group, site), item["rows"]) == item["rows"],
                "inconsistent station row count")
        for key in ("wrong", "valid"):
            total[group, key] += item[key]
        total[group, "missing"] += item["rows"] - item["valid"]
    require(pairs == {(s, "GTIME") for s in ("41008", "PILM4", "AMAA2")} |
            set(product(("PVGF1", "41004", "46059"), ("PTIME", "WTIME"))), "station coverage")
    for (group, _), n in source_rows.items():
        total[group, "rows"] += n
    for group, wrong, nrows in (("archive", 103, 57), ("stations", 283, 211)):
        section = data["totals"][group]
        require(wrong == section["wrong"] and nrows == section["mismatch_rows"],
                "distinct rows and time fields")
        for key in ("rows", "valid", "missing", "wrong"):
            require(section[key] == total[group, key], "inconsistent clock totals")
    require(sum(source_rows.values()) == 43415, "observation count")
    require(data["totals"]["grid"]["rows"] == 33000, "separate synthetic sample")
    return 2 * len(pairs)


def ueb(data):
    """Rebuild both encodings for this finite alphabet, including the micro-sign control."""
    letters = "αβγδεζηθικλμνξοπρστυφχψω"
    cells = dict(zip(letters, "⠁⠃⠛⠙⠑⠵⠱⠹⠊⠅⠇⠍⠝⠭⠕⠏⠗⠎⠞⠥⠋⠯⠽⠺", strict=True))
    endings = {"ε": "ance", "ν": "sion", "σ": "less", "τ": "ount", "δ": "ound"}
    latin = dict(zip("abcdefghijklmnopqrstuvwxyz", "⠁⠃⠉⠙⠑⠋⠛⠓⠊⠚⠅⠇⠍⠝⠕⠏⠟⠗⠎⠞⠥⠧⠺⠭⠽⠵", strict=True))
    require(data["version"] == "3.40.0", "Liblouis version")
    for grade in ("g1", "g2"):
        rows = []
        for a, b in product(letters, endings):
            first = "⠨" + cells[a]
            word = endings[b]
            prefix = "µ" if a == "μ" else a
            pure = first + "⠨" + cells[b]
            if grade == "g1":
                mixed = first + "".join(latin[x] for x in word)
                text1, text2 = prefix + b, prefix + word
            else:
                mixed = pure
                text1 = text2 = prefix + (b if a == "μ" else word)
            rows.append([a + b, a + word, pure, text1, mixed, text2])
        require(rows == data[grade], "unexpected UEB cells or decoded text")
    return 240


def solar(data):
    """Recompute energy from four-decimal AC readings and check missing intervals."""
    coords = [[24.71, 46.68, 612], [35.0, -110.0, 1500], [-33.86, 151.2, 50]]
    require([r["coords"] for r in data["sites"]] == coords, "sites")
    for site in data["sites"]:
        traces = site["traces"]
        times = [datetime.fromisoformat(x) for x in traces["utc"]]
        require(len(times) == 72 and len(traces["daylight"]) == len(traces["poa"]) == 72,
                "input series length")
        require(all(x == times[0] + timedelta(hours=i) and x.year == site["year"] and
                    x.tzinfo == timezone.utc for i, x in enumerate(times)), "time grid")
        require(traces["daylight"][24] and traces["poa"][24] > 0, "dropped daytime input")
        require(site["hours"] == (date(site["year"] + 1, 1, 1) -
                                  date(site["year"], 1, 1)).days * 24, "annual hours")
        base = traces["cases"]["complete"]
        for mode in ("complete", "missing", "unconditionally_zeroed"):
            case = traces["cases"][mode]
            for var in ("t", "ac"):
                values = case[var]
                require(len(values) == 72 and values[:24] == base[var][:24], "pre-gap hours")
                for i, x in enumerate(values):
                    gap = var == "t" and mode == "missing" and i >= 24
                    require((x is None) if gap else type(x) is int, "invalid trace or mask")
            if mode == "missing":
                require(case["ac"][24:] == [0] * 48, "numeric AC after the gap")
            # Each AC value is stored in units of 0.0001 W. Allow rounding in both records.
            energy = sum(case["ac"]) / 10000000
            require(math.isclose(energy, site["energy"][mode], abs_tol=4.2e-6, rel_tol=0),
                    "72-hour yield")
    return 3 * 3 * 72


def arrow(data):
    cases = data["cases"]
    require(len(cases) == 20, "round trips")
    sweep = set()
    digests = {}
    extra = set()
    for x in cases:
        version, n = x["pyarrow"], x["n"]
        require(x["files"] == (7 if x["partitioned"] else 1), "file count")
        require(digests.setdefault(n, x["input_digest"]) == x["input_digest"], "input changed")
        mismatched = (n - 5368 if x["partitioned"] and version in {"19.0.1", "23.0.0"}
                      else 0)
        require(x["mismatch_by_id"] == mismatched, "recorded row count")
        if x["group"] == 0:
            require(x["partitioned"], "unpartitioned main case")
            sweep.add((version, x["python"], x["numpy"], n))
        else:
            require(n == 11000 and x["group"] == 2048, "separate row-group experiment")
            extra.add((version, x["partitioned"]))
    expected = set()
    for py, np, versions in [("3.10.12", "1.26.4", ["10.0.1", "11.0.0", "14.0.2", "19.0.1"]),
                             ("3.12.4", "2.2.6", ["19.0.1", "23.0.0", "24.0.0", "26.0.1"])]:
        expected.update(product(versions, [py], [np], [10000, 11000]))
    require(sweep == expected and extra == set(product(["19.0.1", "24.0.0"], [False, True])),
            "version coverage")
    paired = set()
    for x in data["paired"]:
        version, chunks, group = x["pyarrow"], x["chunks"], x["group"]
        paired.add((version, chunks, group))
        require(x["per_file"] == (23 if group == 64 else chunks), "groups per partition")
        require(x["wrong"] == (4632 if version == "19.0.1" and chunks == 1 else 0),
                "paired read results")
    require(len(data["paired"]) == 8 and paired ==
            set(product(["19.0.1", "24.0.0"], [1, 157], [0, 64])), "layout coverage")
    return len(sweep) + len(paired)


def calendar(data):
    changes = data["examples"]
    totals = data["overview"]
    locales = Counter()
    unique = set()
    inputs = set()
    for lang, form, expected, text, before in changes:
        d = date.fromisoformat(expected)
        require(d.year == 2024 and datetime.fromisoformat(before).date() != d, "date change")
        require(form in {"medium", "long", "full"} and text.strip(), "formatted text")
        unique.add((lang, form, expected))
        inputs.add((lang, text))
        locales[lang] += 1
    require(len(unique) == len(changes) == totals["changed"] == 485, "changed outcomes")
    require(len(inputs) == totals["changed_unique"] == 333, "distinct locale/text inputs")
    require(totals["n"] == totals["nlangs"] * 366 * 3 == 225090, "generated inputs")
    require(totals["old"] == 200012 and totals["new"] == 200497 and
            totals["new"] - totals["old"] == len(changes) and not totals["regressions"],
            "correct-result counts")
    require(set(locales) == set(data["counts"]) and len(locales) == 8, "affected IDs")
    for k, x in data["counts"].items():
        require(x["n"] == 1098 and locales[k] == x["gain"] == x["new"] - x["old"],
                "per-language gain")
    return len(unique)


def nemeth(data):
    """Check each added point 5 against the factor boundary in these expressions."""
    starts = {"|α| ‖x‖": [4], "|a| |b|": [3], "‖x‖ ‖y‖": [5], "‖x‖ |b|": [5],
              "|a| |b| |c|": [3, 6]}
    expected = set(starts) | {"|a| · |b|", "|a| + |b|", "‖x‖", "(a)(b)", "|a|² |b|"}
    require(len(data["examples"]) == 10 and
            {x for x, _, _ in data["examples"]} == expected, "expressions")
    for name, before, after in data["examples"]:
        require(bool(before) and all(0x2800 <= ord(c) <= 0x283f for c in before), "six dots")
        result = before
        for i in reversed(starts.get(name, [])):
            require(before[i - 1:i + 1] == "⠳⠳", "adjacent bars")
            result = result[:i] + "⠐" + result[i:]
        require(result == after, "indicator position")
    return len(expected)


REPLAY = {"coast": clocks, "louis": ueb, "solar": solar, "arrow": arrow,
          "dates": calendar, "nemeth": nemeth}


def verify(data):
    require(set(data) == set(REPLAY), "unexpected sections")
    return [check(data[name]) for name, check in REPLAY.items()]


if __name__ == "__main__":
    counts = verify(json.loads((ROOT / "measurements.json").read_bytes()))
    require(counts == [18, 240, 648, 24, 485, 10], "state counts")
    print("1425 selectable states across six studies. Recorded checks passed.")
