"""Confirm each test-only island link resolves to the corresponding visual lesson."""
import argparse
import asyncio
import json
import os
from pathlib import Path

from playwright.async_api import async_playwright, expect


async def check(args):
    args.output.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as p:
        conf={}
        if os.getenv("CHROMIUM_PATH"):
            conf["executable_path"]=os.environ["CHROMIUM_PATH"]
        if os.getenv("MQ_BROWSER_PROXY"):
            conf["proxy"]={"server":os.environ["MQ_BROWSER_PROXY"]}
        browser=await p.chromium.launch(**conf)
        page=await browser.new_page(viewport={"width":390,"height":844},is_mobile=True,has_touch=True)
        errors=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        await page.goto(args.url,wait_until="domcontentloaded")
        await page.wait_for_function("typeof MOCK_API==='function' && typeof RESET_TRIAL==='function'")
        await page.locator("[data-tab=reg]").tap()
        await page.select_option("#f-gender","girl")
        await page.fill("#f-name","觀念島驗收")
        await page.fill("#f-pw","trial1234")
        await page.fill("#f-pin","1234")
        await page.locator("[data-act=register]").tap()
        await page.locator("[data-pet=shiba]").tap()
        await page.wait_for_function("view.name==='map'")
        ids=await page.evaluate("C.concepts.map(c=>c.id)")
        assert len(ids)==len(set(ids))==23
        alias={"eq":"balance","f2":"eq"}
        entry=page.get_by_role("link",name="觀念教學",exact=False)
        for i in ids:
            await page.evaluate("id=>go('levels',{concept:id})",i)
            href=await entry.get_attribute("href")
            assert href=="lessons/#"+alias.get(i,i),(i,href)
        # Check the actual click/navigation for the two historically aliased IDs.
        clicked=[]
        for i,heading in [("eq","等號島"),("f2","等值分數島")]:
            await page.evaluate("id=>go('levels',{concept:id})",i)
            async with page.expect_popup() as info:
                await entry.tap()
            lesson=await info.value
            await lesson.wait_for_load_state("domcontentloaded")
            await expect(lesson.locator("#step-title")).to_be_visible()
            assert lesson.url.endswith("#"+alias[i])
            await expect(lesson.locator(".track")).to_contain_text(heading)
            assert await lesson.evaluate("lessons.length") == 23
            await expect(lesson.get_by_role("link",name="返回遊戲地圖")).to_have_attribute("href","../")
            await lesson.close()
            assert await page.evaluate("view.name==='levels' && S.coins===0")
            clicked.append(i)
        await page.evaluate("window.LESSON_PREVIEW_ENABLED=false;render()")
        await expect(entry).to_have_count(0)
        assert not errors,errors
        await browser.close()
    report={"url":args.url,"exact_links":len(ids),"opened":clicked,"preview_flag_off_hides_link":True}
    (args.output/"lesson-entry-report.json").write_text(json.dumps(report,ensure_ascii=False)+"\n")
    print(json.dumps(report,ensure_ascii=False))

if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--url",required=True)
    cli.add_argument("--output",required=True,type=Path)
    asyncio.run(check(cli.parse_args()))
