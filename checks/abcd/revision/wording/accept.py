"""Offline browser acceptance checks. Playwright is used for QA only."""
from pathlib import Path
import argparse
import base64
from playwright.sync_api import sync_playwright

PAGE = Path(__file__).with_name("index.html").resolve().as_uri()
CHECK = r"""() => {
const check=(ok,why)=>{if(!ok)throw Error(why)};
const node=id=>document.getElementById(id);
const selector=node('item'), buttons=Array.from(document.querySelectorAll('td button'));
const fits=()=>document.documentElement.scrollWidth<=innerWidth &&
 [...document.querySelectorAll('.lines, .matrix, .question, .choice, .study, table, td button')]
 .every(n=>n.scrollWidth<=n.clientWidth+1 && n.getBoundingClientRect().right<=innerWidth+1);
check(fits(),'overflow '+innerWidth);
check(selector.options.length===55&&buttons.length===4,'controls');
check(node('lead').textContent.split('0/96').length===3,'scope');
const pairs=new Set(),items=new Set();
let correct=0,n=0;
for(let i=0;i<55;i++){
 selector.selectedIndex=i;
 selector.dispatchEvent(new Event('change'));
 const x=node('x').textContent,y=node('y').textContent;
 const q=node('q').textContent;
 const scores=Array.from(document.querySelectorAll('.choice strong'),a=>Number(a.textContent));
 const target=q.match(/(\d+)\?/);
 const metric=target?scores.map(v=>Math.abs(v-Number(target[1]))):scores;
 const increasing=/smallest|closest/.test(q);
 const best=increasing?Math.min(...metric):Math.max(...metric);
 const worst=increasing?Math.max(...metric):Math.min(...metric);
 check('ABCD'[metric.indexOf(best)]===y&&x!==y,'gold');
 correct+=Number('ABCD'[metric.indexOf(worst)]===x);
 pairs.add(x+y);
 items.add(node('number').textContent);
 for(let k=0;k<4;k++){
   buttons[k].click();
   const expected=k===3?x:y;
   check(node('line1').textContent===(k<2?'Option':'Answer'),'word');
   check(node('letter').textContent===expected&&document.querySelector('.picked').textContent===expected,'selected');
   check(node('version').textContent.includes(k%2?'07647b6':'21b8bef'),'version');
   check(buttons[k].textContent===(k===3?'0 / 55':'55 / 55'),'preservation');
   check(buttons[k].getAttribute('aria-pressed')==='true'&&document.querySelectorAll('[aria-pressed=true]').length===1,'focus');
   n++;
 }
 check(fits(),'question overflow '+innerWidth+' '+i);
}
check(items.size===55&&pairs.size===12&&correct===54,'subset');
node('next').click();check(selector.selectedIndex===0,'next');
node('back').click();check(selector.selectedIndex===54,'back');
node('next').click();
return n;
}"""


def run(p, engine, preview):
    browser = getattr(p, engine).launch(headless=True)
    try:
        context = browser.new_context(offline=engine != "webkit", viewport={"width": 1280, "height": 940})
        context.route("http://**/*", lambda route: route.abort())
        context.route("https://**/*", lambda route: route.abort())
        page = context.new_page()
        errors, external = [], []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: external.append(r.url) if not r.url.startswith("file:") else None)
        page.goto(PAGE)
        context.set_offline(True)
        if preview:
            page.set_viewport_size({"width": preview, "height": 925})
            if preview < 700:
                page.locator("#lang").click()
            print(base64.b64encode(page.screenshot(full_page=True)).decode())
            return
        n = 0
        for lang in ("en", "zh-CN"):
            if lang == "zh-CN":
                page.locator("#lang").click()
            if page.locator("html").get_attribute("lang") != lang:
                raise RuntimeError(lang)
            for width in (320, 390, 768, 820, 1280):
                page.set_viewport_size({"width": width, "height": 885})
                n += page.evaluate(CHECK)
        page.locator("td button").first.focus()
        page.keyboard.press("Enter")
        if page.locator("td button").first.get_attribute("aria-pressed") != "true":
            raise RuntimeError("Keyboard selection")
        if errors or external:
            raise RuntimeError((errors, external))
        print(engine, browser.version, n, "states checked, no page errors or external requests", flush=True)
    finally:
        browser.close()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--preview", type=int, help="print a base64 PNG at the given viewport width")
    args = cli.parse_args()
    with sync_playwright() as p:
        for engine in (["chromium"] if args.preview else ["chromium", "firefox", "webkit"]):
            run(p, engine, args.preview)
