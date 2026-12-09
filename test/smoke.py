import asyncio
from pathlib import Path
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--allow-file-access-from-files','--autoplay-policy=no-user-gesture-required'])
        page=await b.new_page(viewport={'width':390,'height':844})
        errs=[]; page.on('pageerror',lambda e:errs.append(str(e)))
        await page.goto((Path(__file__).resolve().parents[1] / 'trial/index.html').as_uri()); await page.wait_for_timeout(500)
        await page.click('[data-tab=reg]'); await page.select_option('#f-gender','boy'); await page.fill('#f-name','小明'); await page.fill('#f-pw','abcd'); await page.fill('#f-pin','1234')
        await page.click('[data-act=register]'); await page.wait_for_timeout(400)
        await page.click('[data-pet=shiba]'); await page.wait_for_timeout(500)
        await page.click('[data-island=pv]'); await page.wait_for_timeout(300)
        await page.click('[data-level=pv1]'); await page.wait_for_timeout(400)
        for i in range(12):
            if await page.evaluate("view.name")!='play': break
            ok=await page.evaluate("view.P.qs[view.P.i].opts.map(function(o){return o.ok})")
            await page.locator('.opt').nth(ok.index(True)).click(); await page.wait_for_timeout(250)
            nx=page.locator('[data-act=next]')
            if await nx.count(): await nx.first.click(); await page.wait_for_timeout(250)
        print('view',await page.evaluate("view.name"), 'music playing', await page.evaluate("SND.music"))
        await page.evaluate("go('shop',{tab:'hair'})"); await page.wait_for_timeout(500)
        print('hair items', await page.evaluate("[...document.querySelectorAll('.item')].map(e=>e.innerText.split('\\n')[0]).join(',')"))
        await page.screenshot(path='/tmp/sm.png')
        await b.close()
    assert not errs, errs
asyncio.run(main())
