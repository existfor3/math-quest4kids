"""Isolated Preview 00 mobile browser smoke test; use only with the trial build."""
import argparse
import asyncio
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from playwright.async_api import async_playwright, expect

ROOT = Path(__file__).resolve().parents[1]


async def main(args):
    errors, bad_assets, checks, layouts = [], set(), [], {}
    args.output.mkdir(parents=True, exist_ok=True)
    requests = set()
    allowed_hosts = {urlsplit(args.url).hostname, "fonts.googleapis.com", "fonts.gstatic.com"}

    async with async_playwright() as p:
        browser = await p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = await browser.new_page(viewport={"width": 390, "height": 844},
                                      is_mobile=True, has_touch=True)
        page.set_default_timeout(8000)
        page.on("request", lambda r: requests.add((r.method, urlsplit(r.url).hostname))
                if urlsplit(r.url).scheme in ("http", "https") else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("response", lambda r: bad_assets.add(r.url)
                if r.status >= 400 and r.request.resource_type == "image" else None)
        page.on("requestfailed", lambda r: bad_assets.add(r.url)
                if r.resource_type == "image" and "ERR_ABORTED" not in (r.failure or "") else None)

        async def view(name):
            await page.wait_for_function("(name) => window.view?.name === name", arg=name)

        async def shot(name):
            await page.evaluate("document.fonts.ready")
            broken = await page.evaluate("""async () => {
              const imgs = [...document.images];
              await Promise.allSettled(imgs.map(i => i.decode()));
              const broken = imgs.filter(i => !i.naturalWidth).map(i => i.src);
              for (const el of document.querySelectorAll(".world,.scene")) {
                const bg = getComputedStyle(el).backgroundImage;
                if (!bg.startsWith('url(')) continue;
                const url = bg.slice(4, -1).replace(/^"|"$/g, '');
                const image = new Image(); image.src = url;
                try { await image.decode(); } catch { broken.push(image.src); }
              }
              return broken;
            }""")
            bad_assets.update(broken)
            layouts[name] = await page.evaluate("""() => ({
              screen: [innerWidth, innerHeight],
              documentWidth: document.documentElement.scrollWidth,
              navTop: document.querySelector('.nav')?.getBoundingClientRect().top ?? null,
              saveBottom: document.querySelector('[data-act=saveLook]')?.getBoundingClientRect().bottom ?? null
            })""")
            await page.screenshot(path=args.output / (name + ".png"))

        async def tap(selector):
            await page.locator(selector).tap()

        async def choose_and_finish(level):
            await tap(f"[data-level={level}]")
            await view("play")
            if level == "pv1":
                await shot("04-question")
            for _ in range(20):
                if await page.evaluate("view.name") != "play":
                    break
                opts = await page.evaluate("""() => {
                  const q = view.P.qs[view.P.i];
                  return {correct: q.opts.map((o, i) => o.ok ? i : -1).filter(i => i >= 0), multi: !!q.multi};
                }""")
                for i in opts["correct"]:
                    await tap(f"[data-opt='{i}']")
                if opts["multi"]:
                    await tap("[data-act=submitMulti]")
                await tap("[data-act=next]")
                await page.wait_for_function("() => view.name !== 'play' || (view.P.i < view.P.qs.length && !view.P.cur.solved)")
            await view("result")
            assert await page.evaluate("view.R.stars") == 3
            checks.append(level + " score=result/3 stars")

        await page.goto(args.url, wait_until="domcontentloaded")
        assert await page.evaluate("typeof window.MOCK_API === 'function' && typeof window.RESET_TRIAL === 'function'"), "Not the isolated trial build"
        await view("login")
        await shot("01-login")
        await tap("[data-tab=reg]")
        await page.select_option("#f-gender", "boy")
        await page.fill("#f-name", "手機測試員")
        await page.fill("#f-pw", "trial1234")
        await page.fill("#f-pin", "1234")
        await tap("[data-act=register]")
        await view("pet")
        await shot("02-pet")
        await tap("[data-pet=shiba]")
        await view("map")
        await shot("03-map")
        checks.append("register + pet + map")

        await tap("[data-island=pv]")
        await view("levels")
        await choose_and_finish("pv1")
        await shot("05-result")
        await choose_and_finish("pv2")

        await tap("[data-go=map]")
        await view("map")
        await tap(".nav [data-go=shop]")
        await view("shop")
        for tab in ("outfit", "hair", "head", "back", "home", "yard", "music"):
            await tap(f"[data-tab={tab}]")
            await expect(page.locator(".item").first).to_be_visible()
            await shot("06-shop-" + tab)
        await tap("[data-tab=head]")
        await tap("[data-buy=bow]")
        await page.wait_for_function("S.owned.includes('bow')")
        checks.append("seven shop tabs + purchase")

        await tap(".nav [data-go=dress]")
        await view("dress")
        await tap("[data-dress-tab=head]")
        await tap("[data-look=head][data-val=bow]")
        await tap("[data-dress-tab=face]")
        await tap("[data-look=face][data-val=wink]")
        await shot("07-dress")
        await tap("[data-act=saveLook]")
        await page.wait_for_function("S.look.head === 'bow' && S.look.face === 'wink'")
        await expect(page.locator(".toast")).to_have_count(0)
        checks.append("dress + saved selection")

        await tap(".nav [data-go=house]")
        await view("house")
        await shot("08-house-yard")
        await tap(".tabs [data-area=room]")
        await shot("09-house-room")
        checks.append("house yard + room")

        await tap(".nav [data-go=friends]")
        await view("friends")
        await expect(page.get_by_text("還沒有其他朋友加入。")).to_be_visible()
        await shot("10-friends")
        await tap(".nav [data-go=map]")
        await tap("[data-act=logout]")
        await view("login")
        await page.reload(wait_until="domcontentloaded")
        await view("login")
        await page.fill("#f-name", "手機測試員")
        await page.fill("#f-pw", "trial1234")
        await tap("[data-act=login]")
        await view("map")
        assert await page.evaluate("S.look.head === 'bow' && S.progress.pv1.stars === 3")
        checks.append("logout + reload + login and preserved progress")

        await tap("[data-act=logout]")
        await view("login")
        await tap("[data-tab=parent]")
        await page.fill("#f-name", "手機測試員")
        await page.fill("#f-pin", "1234")
        await tap("[data-act=parentLogin]")
        await view("parent")
        assert await page.evaluate("view.R.answered > 0")
        await shot("11-parent")
        checks.append("parent report")
        await browser.close()

    report = {"url": args.url, "checks": checks, "page_errors": errors,
              "failed_assets": sorted(bad_assets), "http_origins_and_methods": sorted(requests),
              "layout_checks": layouts}
    text = json.dumps(report, ensure_ascii=False, indent=2)
    (args.output / "report.json").write_text(text + "\n", encoding="utf-8")
    print(text)
    assert not errors, errors
    assert not bad_assets, bad_assets
    unexpected = [(method, host) for method, host in requests if method != "GET" or host not in allowed_hosts]
    assert not unexpected, unexpected
    assert all(layout["screen"] == [390, 844] and layout["documentWidth"] == 390
               for layout in layouts.values()), layouts
    dress = layouts["07-dress"]
    assert dress["saveBottom"] is not None and dress["navTop"] is not None, dress
    assert dress["saveBottom"] <= dress["navTop"], dress


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=(ROOT / "trial/index.html").as_uri())
    parser.add_argument("--output", type=Path, default=Path("/tmp/math-quest-mobile"))
    asyncio.run(main(parser.parse_args()))
