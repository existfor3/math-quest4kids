import asyncio, sys
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--allow-file-access-from-files'])
        page=await b.new_page(viewport={'width':390,'height':844}, device_scale_factor=1)
        errs=[]
        page.on('pageerror',lambda e:errs.append(str(e)))
        page.on('requestfailed',lambda r:errs.append('FAIL '+r.url[-60:]))
        await page.goto('file:///home/claude/trial/index.html'); await page.wait_for_timeout(500)
        await page.evaluate("RESET_TRIAL && 0")
        await page.click('[data-tab=reg]'); await page.fill('#f-name','小美'); await page.fill('#f-pw','abcd'); await page.fill('#f-pin','1234')
        g=sys.argv[1] if len(sys.argv)>1 else 'girl'
        if g=='boy':
            await page.evaluate("var e=document.querySelector('[data-gender=boy],[data-val=boy]'); e&&e.click()")
        await page.click('[data-act=register]'); await page.wait_for_timeout(400)
        await page.click('[data-pet=fox]'); await page.wait_for_timeout(600)
        await page.screenshot(path=f'/tmp/sh_{g}_map.png')
        await page.evaluate("S.coins=9999;render()")
        for tab in ['outfit','hair','head','back','home','yard']:
            await page.evaluate(f"go('shop',{{tab:'{tab}'}})"); await page.wait_for_timeout(500)
            await page.screenshot(path=f'/tmp/sh_{g}_shop_{tab}.png', full_page=True)
        await b.close()
    print('\n'.join(errs[:20]))
asyncio.run(main())
