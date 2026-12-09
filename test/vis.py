import asyncio, os
from playwright.async_api import async_playwright
DIRS=['/home/claude/doll/out','/home/claude/items','/home/claude/pets']
async def route(r):
    name=r.request.url.rsplit('/',1)[-1]
    for d in DIRS:
        p=os.path.join(d,name)
        if os.path.exists(p): return await r.fulfill(path=p, content_type='image/webp')
    # 島：用灰色方塊代替
    svg='<svg xmlns="http://www.w3.org/2000/svg" width="423" height="480"><ellipse cx="211" cy="300" rx="200" ry="150" fill="#9CCB7A"/><text x="211" y="300" font-size="60" text-anchor="middle">'+name[:9]+'</text></svg>'
    await r.fulfill(body=svg, content_type='image/svg+xml')
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(); page=await b.new_page(viewport={'width':390,'height':844}, device_scale_factor=1)
        await page.route('https://huggingface.co/**', route)
        page.on('pageerror',lambda e:print('ERR',e))
        await page.goto('file:///home/claude/test/index.html'); await page.wait_for_timeout(300)
        await page.click('[data-tab=reg]'); await page.fill('#f-name','小美'); await page.fill('#f-pw','abcd'); await page.fill('#f-pin','1234')
        await page.click('[data-act=register]'); await page.wait_for_timeout(300)
        await page.screenshot(path='v0-pet.png')
        await page.click('[data-pet=fox]'); await page.wait_for_timeout(500)
        await page.screenshot(path='v1-map.png', full_page=True)
        await page.click('[data-island=eq]'); await page.wait_for_timeout(200)
        await page.click('[data-level=eq1]'); await page.wait_for_timeout(300)
        # 答錯一次看提示
        ok=await page.evaluate("view.P.qs[0].opts.map(function(o){return o.ok})")
        await page.locator('.opt').nth(ok.index(False)).click(); await page.wait_for_timeout(300)
        await page.screenshot(path='v2-q.png')
        await page.evaluate("S.coins=999;S.owned=S.owned.concat(['dress','bow','angel','bed','desk','plant','lamp','shelf','rug','halo','catears']);S.house=['bed','desk','plant','lamp','shelf','rug'];S.look.outfit='dress';S.look.back='angel';S.look.head='bow';go('dress')")
        await page.wait_for_timeout(500); await page.screenshot(path='v3-dress.png')
        await page.evaluate("go('house')"); await page.wait_for_timeout(500); await page.screenshot(path='v4-house.png')
        await page.evaluate("go('shop',{tab:'outfit'})"); await page.wait_for_timeout(500); await page.screenshot(path='v5-shop.png')
        await b.close()
asyncio.run(main())
