"""Focused mobile gate for Preview 01; does not run the full Preview 00 suite."""
import argparse
import asyncio
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from playwright.async_api import async_playwright, expect


async def main(args):
    args.output.mkdir(parents=True, exist_ok=True)
    errors, bad_images, requests = [], [], set()
    async with async_playwright() as p:
        options = {}
        if os.getenv("CHROMIUM_PATH"):
            options["executable_path"] = os.environ["CHROMIUM_PATH"]
        if os.getenv("MQ_BROWSER_PROXY"):
            options["proxy"] = {"server": os.environ["MQ_BROWSER_PROXY"]}
        browser = await p.chromium.launch(**options)
        page = await browser.new_page(viewport={"width": 390, "height": 844},
                                      is_mobile=True, has_touch=True)
        page.set_default_timeout(8000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: requests.add((r.method, urlsplit(r.url).hostname))
                if r.url.startswith(("http://", "https://")) else None)
        page.on("response", lambda r: bad_images.append(r.url)
                if r.status >= 400 and r.request.resource_type == "image" else None)
        await page.goto(args.url, wait_until="domcontentloaded")
        await page.wait_for_function("typeof MOCK_API === 'function' && view.name === 'login'")
        assert "maximum-scale" not in await page.locator("meta[name=viewport]").get_attribute("content")
        await page.locator("[data-tab=reg]").tap()
        await page.select_option("#f-gender", "boy")
        await page.fill("#f-name", "手機穩定測試長暱稱")
        await page.fill("#f-pw", "trial1234")
        await page.fill("#f-pin", "1234")
        await page.locator("[data-act=register]").tap()
        await page.locator("[data-pet=shiba]").tap()
        await page.wait_for_function("view.name === 'map'")
        await page.screenshot(path=args.output / "preview01-map.png")
        await page.locator("[data-island=pv]").tap()
        await page.locator("[data-level=pv1]").tap()
        for qindex in range(6):
            await page.wait_for_function("(i) => view.name === 'play' && view.P.i === i", arg=qindex)
            index = await page.evaluate("view.P.qs[view.P.i].opts.findIndex(o => o.ok)")
            await page.locator(f"[data-opt='{index}']").tap()
            await page.locator("[data-act=next]").tap()
        await page.wait_for_function("view.name === 'result'")
        assert await page.evaluate("view.R.stars === 3 && view.R.coinsEarned === 30")
        await expect(page.get_by_text("太厲害了！")).to_be_visible()
        await page.reload(wait_until="domcontentloaded")
        await page.wait_for_function("view.name === 'map' && S.progress.pv1.stars === 3")
        await page.screenshot(path=args.output / "preview01-reopened.png")
        assert await page.evaluate("document.documentElement.scrollWidth === 390")
        await browser.close()
    allowed = {urlsplit(args.url).hostname, "fonts.googleapis.com", "fonts.gstatic.com"}
    assert not errors and not bad_images, (errors, bad_images)
    assert all(method == "GET" and host in allowed for method, host in requests), sorted(requests)
    report = {"url": args.url, "size": [390, 844], "smoke": "register, play, persist",
              "page_errors": errors, "failed_images": bad_images, "requests": sorted(requests)}
    (args.output / "quick-report.json").write_text(json.dumps(report, ensure_ascii=False) + "\n")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    argp = argparse.ArgumentParser(description=__doc__)
    argp.add_argument("--url", required=True)
    argp.add_argument("--output", required=True, type=Path)
    asyncio.run(main(argp.parse_args()))
