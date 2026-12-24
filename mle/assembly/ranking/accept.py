"""Exercise the local ranking explorer without network access using Playwright."""
import argparse
from collections import Counter
import csv
from itertools import combinations, permutations, product
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
ORDERS = ["".join(p) for p in permutations("123")]
KEYS = ["strict_flip", "tie_split", "tie_created", "strict_stable", "tie_stable"]
SIZES = (320, 375, 480, 768, 801, 950, 1024, 1440)
if not __debug__:
    raise RuntimeError("Assertions are required")


def oracle(patterns, result):
    """Expand histograms into per-task strings and count positive ranks by position."""
    rows = list(csv.DictReader(patterns.read_text("ascii").splitlines()))
    saved = json.loads(result.read_bytes())["by_k"]
    points = {}
    metrics = list(dict.fromkeys(row["metric"] for row in rows))
    groups = sorted({row["group"] for row in rows})
    for row in rows:
        tasks = [key[1:] for key, n in row.items() if key.startswith("p") for _ in range(int(n))]
        assert len(tasks) == 75
        for order in ORDERS:
            oriented = ["".join(col[int(i)-1] for i in order) for col in tasks]
            for k in (1, 2, 3):
                points[row["group"], row["metric"], k, order] = (
                    sum(v.replace("-", "")[:k].count("1") for v in oriented),
                    sum(v[:k].count("1") for v in oriented))
    grid = []
    for k in (1, 2, 3):
        stats = saved[str(k)]["reports"]
        for mode in ("path", "shared", "independent"):
            totals = Counter()
            flips = []
            for m in metrics:
                metric = Counter()
                for a, b in combinations(groups, 2):
                    for p, q in product(ORDERS, repeat=2):
                        if mode == "path" and (p, q) != ("123", "123"):
                            continue
                        if mode == "shared" and p != q:
                            continue
                        x, y = points[a, m, k, p]
                        u, v = points[b, m, k, q]
                        if x == u:
                            label = 4 if y == v else 1
                        elif y == v:
                            label = 2
                        else:
                            label = 3 if (x > u) == (y > v) else 0
                        metric[KEYS[label]] += 1
                        if label == 0:
                            flips.append([m, a, b, p, q, x, y, u, v])
                        if mode == "independent":
                            grid.append([k, m, a, b, p, q, x, y, u, v, label])
                assert metric == Counter(stats[mode]["by_metric"][m])
                totals.update(metric)
            assert totals == Counter(stats[mode]["outcomes"])
            assert sum(totals.values()) == stats[mode]["comparisons"]
            assert flips == stats[mode]["flips"]
    assert len(grid) == 15876
    return grid, [{key: item["outcomes"] for key, item in saved[str(k)]["reports"].items()}
                  for k in (1, 2, 3)]


def exercise(engine, browser, oracle_rows, expected, screenshots):
    errors = []
    page = browser.new_page(viewport={"width": 1440, "height": 960}, service_workers="block")
    page.set_default_timeout(6500)
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.on("request", lambda r: errors.append(r.url) if r.url.startswith(("http:", "https:")) else None)
    page.route("**/*", lambda r: r.continue_() if r.request.url.startswith("file:") else r.abort())
    page.goto((ROOT / "index.html").as_uri())
    assert not errors, errors
    assert page.evaluate("data.outcomes") == expected
    actual = page.evaluate("""() => [1,2,3].flatMap(k=>Array.from(cases(k),
        s=>[k,s.metric,s.left,s.right,s.p,s.q,...compare(s)]))""")
    assert actual == oracle_rows, "routing matrix or score mismatch"

    def displayed():
        return page.locator(".plot strong").all_text_contents()

    def check_layout():
        bad = page.evaluate("""() => [...document.querySelectorAll(
          'html,body,main,section,nav,button,label,.tag,.side,.stamp,.tools,.gridkey,table,td,th')]
          .filter(e => e.scrollWidth > e.clientWidth + 1 || e.getBoundingClientRect().right > innerWidth+1)
          .map(e=>[e.id||e.className||e.tagName,e.clientWidth,e.scrollWidth])""")
        assert not bad, (engine, page.viewport_size, bad)
        assert page.evaluate("""() => [...document.querySelectorAll('.stamp,.wires')].every(e=>{
          const box=e.getBoundingClientRect(), plot=document.querySelector('.plot').getBoundingClientRect();
          return box.y>=plot.y-1 && box.bottom<=plot.bottom+1 && box.bottom<=document.querySelector('#story').getBoundingClientRect().y+1;
        })"""), (engine, page.viewport_size, "plot overflow")
        assert page.locator(".matrix button").count() == 36
        assert page.locator(".matrix [aria-pressed=true]").count() == 1

    assert page.locator("html").get_attribute("lang") == "en"
    assert displayed() == ["49", "47", "46", "47"]
    assert page.locator(".matrix .strict_flip").count() == 8
    assert page.locator("#verdict").get_attribute("data-kind") == KEYS[0]
    for w in SIZES:
        page.set_viewport_size({"width": w, "height": 900})
        for lang in ("en", "zh"):
            page.locator("#"+lang).click()
            assert page.locator("html").get_attribute("lang").startswith(lang)
            for key, target in (("methods", "README.md"), ("saved", "result.json"),
                                ("audit", "verify.py"), ("reader", "reading/README.md"),
                                ("fresh", "reading/confirmation/index.html")):
                link = page.locator("#" + key)
                assert link.is_visible() and link.get_attribute("href") == target
                assert (ROOT / target).is_file() and link.evaluate("e => e.tabIndex >= 0")
                link.focus()
                assert link.evaluate("e => document.activeElement === e")
            assert displayed() == ["49", "47", "46", "47"]
            check_layout()
            if screenshots and engine == "chromium" and w in (320, 375, 1440):
                page.evaluate("window.scrollTo(0,0)")
                page.screenshot(path=str(screenshots / f"{lang}-{w}.png"), full_page=True)
            for name, key in (("split", 1), ("tie", 2)):
                page.locator("#"+name).click()
                assert page.locator("#verdict").get_attribute("data-kind") == KEYS[key]
                check_layout()
            page.locator("#reset").click()
    page.locator("#en").click()
    page.locator("#path").press("Enter")
    assert page.locator("#p").is_disabled() and page.locator("#q").is_disabled()
    assert displayed() == ["49", "47", "49", "47"]
    page.locator("#shared").press("Space")
    page.select_option("#p", "213")
    assert page.input_value("#q") == "213" and page.locator("#q").is_disabled()
    assert displayed() == ["49", "51", "46", "51"]
    page.locator("#independent").click()
    page.select_option("#q", "123")
    assert displayed() == ["49", "47", "46", "47"]
    page.locator("#k3").click()
    assert page.locator(".matrix .strict_flip,.matrix .tie_created,.matrix .tie_split").count() == 0
    page.locator("#k2").click()
    page.select_option("#metric", "submission_exists")
    page.select_option("#right", "E07")
    page.select_option("#left", "E06")
    assert page.locator("#right option[value=E06]").evaluate("e=>e.disabled")
    page.locator(".tile[data-p='123'][data-q='123']").click()
    assert page.locator("#verdict").get_attribute("data-kind") == "tie_split"
    assert page.locator("#p").input_value() == page.locator("#q").input_value() == "123"
    page.locator("#reset").click()
    flips = set()
    for _ in range(8):
        page.locator("#flip").click()
        assert page.locator("#verdict").get_attribute("data-kind") == "strict_flip"
        flips.add((page.input_value("#p"), page.input_value("#q")))
    assert len(flips) == 8 and displayed() == ["49", "47", "46", "47"]
    assert not errors, errors
    page.close()
    print(engine, "OK. 15,876 cells, nine summaries, eight reversals, both languages,",
          len(SIZES), "widths, no HTTP requests.", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--patterns", type=Path, default=ROOT.parent / "patterns.csv")
    p.add_argument("--result", type=Path, default=ROOT / "result.json")
    p.add_argument("--screenshots", type=Path)
    p.add_argument("engines", nargs="*", default=["chromium", "firefox", "webkit"])
    a = p.parse_args()
    rows, summary = oracle(a.patterns, a.result)
    if a.screenshots:
        a.screenshots.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        for engine in a.engines:
            browser = getattr(pw, engine).launch()
            try:
                exercise(engine, browser, rows, summary, a.screenshots)
            finally:
                browser.close()


if __name__ == "__main__":
    main()
