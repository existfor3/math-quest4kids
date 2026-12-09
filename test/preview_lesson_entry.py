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
        for i,heading in [("eq","等號島"),("f2","等值分數島"),("dv","除法餘數島"),("pv","位值島"),("ar","面積周長島"),("pr","比例尺島"),("md","一樣多的幾份"),("fr","分數島"),("sp","同樣一秒")]:
            await page.evaluate("id=>go('levels',{concept:id})",i)
            async with page.expect_popup() as info:
                await entry.tap()
            lesson=await info.value
            await lesson.wait_for_load_state("domcontentloaded")
            await expect(lesson.locator("#step-title")).to_be_visible()
            assert lesson.url.endswith("#"+alias.get(i,i))
            await expect(lesson.locator(".track")).to_contain_text(heading)
            assert await lesson.evaluate("lessons.filter(l=>!tierDrafts.has(l.id)).length") == 23
            assert await lesson.evaluate("lessons.length === 23 + tierDrafts.size")
            if i=="eq":
                tiers=lesson.locator("#equality-tiers")
                await expect(tiers.locator("button")).to_have_text(["基礎","進階","挑戰"])
                await tiers.get_by_role("button",name="進階").tap()
                assert lesson.url.endswith("#balance-advanced")
                await expect(lesson.locator("#step-title")).to_contain_text("空格怎麼填")
                await tiers.get_by_role("button",name="挑戰").tap()
                assert lesson.url.endswith("#balance-challenge")
                await expect(lesson.locator("#step-title")).to_contain_text("先預測")
                await lesson.get_by_role("button",name="差 1 枚",exact=True).tap()
                await lesson.get_by_role("button",name="檢查答案").tap()
                await expect(lesson.locator(".result.err")).to_contain_text("同時看")
                await lesson.get_by_role("button",name="差 2 枚",exact=True).tap()
                await lesson.get_by_role("button",name="檢查答案").tap()
                await expect(lesson.locator(".result.ok")).to_contain_text("差 2")
            elif i=="dv":
                tiers=lesson.locator("#equality-tiers")
                await expect(tiers.locator("button")).to_have_text(["基礎","進階","挑戰"])
                await tiers.get_by_role("button",name="進階").tap()
                assert lesson.url.endswith("#dv-advanced")
                await expect(lesson.locator("#step-title")).to_have_text("只算裝滿的盒子")
                await lesson.locator('[data-field="0"]').fill("3")
                await lesson.locator('[data-field="1"]').fill("2")
                await lesson.get_by_role("button",name="檢查答案").tap()
                await lesson.get_by_role("button",name="下一步").tap()
                await expect(lesson.locator("#step-title")).to_have_text("最少要用幾盒？")
                facts=lesson.locator(".question-context")
                await expect(facts).to_contain_text("14 支筆")
                await expect(facts).to_contain_text("每盒最多")
                await expect(facts).to_contain_text("4 支")
                stem=lesson.locator(".question-prompt")
                await expect(stem).to_contain_text("裝滿一盒，再用下一盒")
                await expect(stem).to_contain_text("最後一盒可以留空格")
                await lesson.locator('[data-field="0"]').fill("4")
                await lesson.locator('[data-field="1"]').fill("2")
                await lesson.get_by_role("button",name="檢查答案").tap()
                await expect(lesson.locator(".result.ok")).to_contain_text("還空 2 格")
                await tiers.get_by_role("button",name="挑戰").tap()
                assert lesson.url.endswith("#dv-challenge")
                await expect(lesson.locator("#step-title")).to_have_text("怎麼知道已經最少？")
                await lesson.locator('[data-field="0"]').fill("1")
                await lesson.locator('[data-field="1"]').fill("3")
                await lesson.get_by_role("button",name="檢查答案").tap()
                await expect(lesson.locator(".result.ok")).to_contain_text("最少 4 桌")
            elif i in ("pv","ar","pr","md","fr","sp"):
                tiers=lesson.locator("#equality-tiers")
                await expect(tiers.locator("button")).to_have_text(["基礎","進階","挑戰"])
                for tier,label in [("advanced","進階"),("challenge","挑戰")]:
                    await tiers.get_by_role("button",name=label).tap()
                    assert lesson.url.endswith("#"+i+"-"+tier)
                    await expect(lesson.locator(".track")).to_contain_text(label)
                if i=="pr":
                    await expect(lesson.locator("#step-title")).to_have_text("圖上各有多長？")
                    await expect(lesson.locator(".question-context strong")).to_have_text("1：100")
                    await lesson.locator('[data-field="0"]').fill("12")
                    await lesson.locator('[data-field="1"]').fill("4")
                    await lesson.get_by_role("button",name="檢查答案").tap()
                    await expect(lesson.locator(".result.ok")).to_contain_text("實際 1 公尺畫成圖上 1 公分")
                if i=="md":
                    await tiers.get_by_role("button",name="進階").tap()
                    await lesson.locator('[data-visual-target="2"] .visual-target-shape').tap()
                    await lesson.get_by_role("button",name="檢查答案").tap()
                    await lesson.get_by_role("button",name="下一步").tap()
                    await expect(lesson.locator("#step-title")).to_have_text("把每盒補到 4 塊")
                    await expect(lesson.locator(".diagram-text-fallback")).not_to_have_attribute("open","")
                    await expect(lesson.locator(".diagram-text-fallback [data-mark]").first).to_be_hidden()
                    await lesson.locator('[data-visual-target="10"] .visual-target-shape').tap()
                    await lesson.locator('[data-visual-target="11"] .visual-target-shape').tap()
                    await lesson.get_by_role("button",name="檢查答案").tap()
                    await expect(lesson.locator(".result.ok")).not_to_be_empty()
            else:
                await expect(lesson.locator("#equality-tiers")).to_be_hidden()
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
