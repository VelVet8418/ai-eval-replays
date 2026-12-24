"""Offline browser checks. Run python -I -B accept.py [chromium firefox webkit]."""
import itertools
import gzip
import json
import sys
from pathlib import Path
from collections import Counter
from playwright.sync_api import sync_playwright

SITE = Path(__file__).resolve().with_name('index.html').as_uri()
ORDERS = list(itertools.permutations(range(3)))


def check_oracle(observed):
    totals = Counter()
    assert len(observed) == 4096
    for cells, six in zip(itertools.product((-1, 0, 3, 4), repeat=6), observed):
        assert len(six) == 6
        ids = [32 * r + i % 3 if r >= 0 else -1 for i, r in enumerate(cells)]
        for k, order in enumerate(ORDERS):
            actual = [ids[j] for j in order] + ids[3:]
            # Model ignored items by replacing their encoded key with the first key.
            def original(group_size):
                first = actual[0] // group_size
                return len({(i // 3 * 100 + v // group_size) if v >= 0 else first
                            for i, v in enumerate(actual)})
            y = len({(i // 3, v // 32) for i, v in enumerate(actual) if v >= 0})
            d = len({i // 3 for i, v in enumerate(actual) if v >= 0})
            values = [original(256), d, original(32), y]
            assert six[k] == actual + values, (actual, values, six[k])
            for i, v in enumerate(values):
                totals[i] += int(v != y)
            totals['cancel'] += int(values[0] == y and d != y and values[2] != y)
        for i in range(4):
            totals['unstable'+str(i)] += int(len({v[6+i] for v in six}) > 1)
    assert [totals[j] for j in range(4)] == [20040, 21672, 6144, 0]
    assert [totals['unstable'+str(i)] for i in range(4)] == [2304, 0, 2304, 0]
    assert totals['cancel'] == 2952


def test(engine, browser):
    page = browser.new_page(viewport={'width': 1250, 'height': 900})
    page.set_default_timeout(12000)
    errors = []
    page.on('pageerror', lambda err: errors.append(str(err)))
    page.on('request', lambda req: errors.append(req.url) if req.url.startswith(('http:', 'https:')) else None)
    page.route('**/*', lambda r: r.continue_() if r.request.url.startswith('file:') else r.abort())
    page.goto(SITE)
    assert page.locator('html').get_attribute('lang') == 'en'

    def vals():
        return page.locator('.metric b').evaluate_all('els=>els.map(e=>Number(e.innerText))')

    def ids():
        return page.locator('.cell').evaluate_all('els=>els.map(e=>Number(e.dataset.expert))')

    assert ids() == [-1, 1, 98, 0, 1, 2] and vals() == [3, 2, 4, 3]
    page.locator('#swap').press('Enter')
    assert ids() == [1, -1, 98, 0, 1, 2] and vals() == [2, 2, 3, 3]
    page.locator('#swap').press('Space')
    assert vals() == [3, 2, 4, 3]
    matrix = ids()
    for k, perm in enumerate(ORDERS):
        page.click('#order'+str(k))
        assert ids() == [matrix[i] for i in perm] + matrix[3:]
        assert page.locator('.keys [aria-pressed=true]').count() == 1
    for i in range(6):
        before = ids()
        selections = set()
        for _ in range(4):
            page.click('#cell'+str(i))
            selections.add(ids()[i])
        assert ids() == before and len(selections) == 4 and -1 in selections
    for width in (320, 375, 768, 821, 1250):
        page.set_viewport_size({'width': width, 'height': 760})
        for lang in ('zh', 'en'):
            old = ids()
            page.click('#'+lang)
            assert ids() == old
            assert page.locator('html').get_attribute('lang').split('-')[0] == lang
            for n in range(5):
                page.click('#preset'+str(n))
                assert page.locator('.presets [aria-pressed=true]').count() == 1
                assert page.evaluate('''() => document.documentElement.scrollWidth <= innerWidth &&
                  [...document.querySelectorAll("button,.metric,.lab>section,main,nav")]
                  .every(e=>e.scrollWidth <= e.clientWidth+1)'''), (width, lang, n)
                assert vals()[-1] == int(page.inner_text('#reference'))
                if n == 3:
                    assert vals() == [1, 0, 1, 0]
            page.click('#preset0')
            page.click('#swap')
            assert vals() == [2, 2, 3, 3]
    # Batch 24,576 comparisons in one browser call. Use the same functions as render().
    records = page.evaluate('''() => Array.from({length:4096},(_,n)=>{
      const input=Array.from({length:6},(_,j)=>[-1,0,3,4][(n>>(10-j*2))&3]);
      return Array.from({length:6},(_,k)=>{
        const a=arrange(input,k);return [...a,...count(a).values];
      });
    })''')
    check_oracle(records)
    with gzip.open(Path(__file__).with_name("observations.jsonl.gz"),"rb") as log:
        for index, six in enumerate(records):
            for k, display in enumerate(six):
                saved = json.loads(log.readline())
                assert saved[:2] == [index, list(ORDERS[k])]
                assert saved[2]+saved[3]+saved[5:] == display
                assert saved[4] == display[-1]
        assert not log.read(1)
    for h in page.locator('a[href]').evaluate_all('xx=>xx.map(x=>x.getAttribute("href"))'):
        if not h.startswith(("https://","#")):
            assert (Path(__file__).parent/h).is_file(),h
    assert not errors, errors
    print(engine, 'OK: 24,576 arrangements, 5 presets, both languages, 5 widths, swaps and cells, no HTTP')
    page.close()


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Keep assertions enabled')
    with sync_playwright() as playwright:
        for engine in sys.argv[1:] or ['chromium']:
            browser = getattr(playwright, engine).launch()
            try:
                test(engine, browser)
            finally:
                browser.close()
