"""Preview 02: verify full inventory selection using the isolated trial only."""
import argparse
import asyncio
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from playwright.async_api import async_playwright, expect


async def main(args):
    args.output.mkdir(parents=True, exist_ok=True)
    results = []
    async with async_playwright() as p:
        options = {}
        if os.getenv("CHROMIUM_PATH"):
            options["executable_path"] = os.environ["CHROMIUM_PATH"]
        if os.getenv("MQ_BROWSER_PROXY"):
            options["proxy"] = {"server": os.environ["MQ_BROWSER_PROXY"]}
        browser = await p.chromium.launch(**options)
        for width, height in [(320, 568), (390, 844)]:
            errors, bad_images, requests = [], [], set()
            page = await browser.new_page(viewport={"width": width, "height": height},
                                          is_mobile=True, has_touch=True)
            page.set_default_timeout(8000)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("response", lambda r: bad_images.append(r.url)
                    if r.status >= 400 and r.request.resource_type == "image" else None)
            page.on("request", lambda r: requests.add((r.method, urlsplit(r.url).hostname))
                    if r.url.startswith(("https://", "http://")) else None)

            async def tap(selector):
                await page.locator(selector).tap()

            async def capture(label):
                await page.evaluate("document.fonts.ready")
                assert await page.evaluate("(w) => document.documentElement.scrollWidth === w", width)
                await page.screenshot(path=args.output / f"{width}-{label}.png")

            async def verify_image(selector):
                img = page.locator(selector).first
                await img.scroll_into_view_if_needed()
                assert await img.evaluate("async i => { await i.decode(); return i.naturalWidth > 0; }")

            await page.goto(args.url, wait_until="domcontentloaded")
            await page.wait_for_function("typeof MOCK_API === 'function' && typeof RESET_TRIAL === 'function' && view.name==='login'")
            await tap("[data-tab=reg]")
            await page.select_option("#f-gender", "girl" if width == 320 else "boy")
            await page.fill("#f-name", "收藏測試")
            await page.fill("#f-pw", "trial1234")
            await page.fill("#f-pin", "1234")
            await tap("[data-act=register]")
            await tap("[data-pet=bunny]")
            await page.wait_for_function("view.name==='map'")
            await page.evaluate("S = withUser_(TOKEN, (_u, s) => { s.owned = C.catalog.map(c => c.id); })")
            await tap(".nav [data-go=dress]")
            await expect(page.locator("[data-dress-tab]")).to_have_count(6)
            await tap("[data-dress-tab=outfit]")
            await expect(page.locator("[data-look=outfit]")).to_have_count(9)
            await verify_image("[data-look=outfit] img")
            await capture("wardrobe")
            await tap("[data-dress-tab=head]")
            await verify_image("[data-look=head][data-val=bow] img")
            await tap("[data-look=head][data-val=bow]")
            await expect(page.locator("[data-look=head][data-val=bow]")).to_have_attribute("aria-pressed", "true")
            await tap("[data-dress-tab=back]")
            back = page.locator("[data-look=back]").last
            back_id = await back.get_attribute("data-val")
            await back.scroll_into_view_if_needed()
            await back.tap()
            await expect(back).to_have_attribute("aria-pressed", "true")
            await tap("[data-act=saveLook]")
            await page.wait_for_function("id=>view.name==='map' && S.look.back===id && S.look.head==='bow'", arg=back_id)

            await tap(".nav [data-go=house]")
            await expect(page.locator("[data-furn]")).to_have_count(10)
            await verify_image("[data-furn] img")
            yard = page.locator("[data-furn]").last
            yard_id = await yard.get_attribute("data-furn")
            await yard.tap()
            await expect(page.locator(f'[data-fid="{yard_id}"]')).to_have_count(1)
            await tap("[data-house-filter=placed]")
            await expect(page.locator("[data-furn]")).to_have_count(1)
            await tap(".house-area-tabs [data-area=room]")
            await tap("[data-house-filter=all]")
            await expect(page.locator("[data-furn]")).to_have_count(11)
            await verify_image("[data-furn] img")
            await capture("house")
            room = page.locator("[data-furn]").last
            room_id = await room.get_attribute("data-furn")
            await room.tap()
            await expect(room).to_have_attribute("aria-pressed", "true")
            await tap("[data-house-filter=placed]")
            await expect(page.locator("[data-furn]")).to_have_count(1)
            await room.tap()
            await expect(page.locator("[data-furn]")).to_have_count(0)
            await page.reload(wait_until="domcontentloaded")
            await page.wait_for_function("({back, yard, room}) => view.name==='map' && S.look.back===back && S.look.head==='bow' && S.house.some(x=>x.id===yard) && !S.house.some(x=>x.id===room)",
                                         arg={"back": back_id, "yard": yard_id, "room": room_id})
            await page.close()
            assert not errors and not bad_images, (errors, bad_images)
            allow = {urlsplit(args.url).hostname, "fonts.googleapis.com", "fonts.gstatic.com"}
            assert all(method == "GET" and host in allow for method, host in requests), sorted(requests)
            results.append({"size": [width, height], "wardrobe_categories": 6, "outfits": 9,
                            "yard_items": 10, "room_items": 11, "saved_after_reload": True})
        await browser.close()
    report = {"url": args.url, "checks": results, "errors": [], "missing_assets": []}
    (args.output / "inventory-report.json").write_text(json.dumps(report, ensure_ascii=False) + "\n")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--url", required=True)
    cli.add_argument("--output", required=True, type=Path)
    asyncio.run(main(cli.parse_args()))
