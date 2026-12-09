import asyncio
from playwright.async_api import async_playwright
COMBOS=[('girl','sidetail','dino','catears','devil','smile'),('girl','bob','tee','catears','rocket','smile'),('girl','palace','royal','catears','devil','smile'),('girl','longcurl','dress','catears','rocket','smile'),('boy','spiky','dreamy','catears','rocket','smile'),('boy','short','tee','catears','devil','smile'),('boy','topknot','pjs','catears','devil','wink'),('boy','curly','track','mortarboard','rocket','smile')]
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--allow-file-access-from-files'])
        page=await b.new_page(viewport={'width':390,'height':844})
        errs=[]; page.on('pageerror',lambda e:errs.append(str(e)))
        await page.goto('file:///home/claude/trial/index.html'); await page.wait_for_timeout(500)
        await page.click('[data-tab=reg]'); await page.fill('#f-name','小美'); await page.fill('#f-pw','abcd'); await page.fill('#f-pin','1234')
        await page.click('[data-act=register]'); await page.wait_for_timeout(400)
        await page.click('[data-pet=fox]'); await page.wait_for_timeout(500)
        html=''
        for g,h,o,hd,bk,f in COMBOS:
            html+=await page.evaluate(f"'<div style=\"display:inline-block;background:#cfe6d0;margin:2px\">'+dollHTML({{gender:'{g}',hair:'{h}',outfit:'{o}',head:'{hd}',back:'{bk}',face:'{f}',skin:0}},240)+'</div>'")
        await page.evaluate("h=>{document.body.innerHTML='<div id=t style=\"width:1000px\">'+h+'</div>'}", html)
        await page.set_viewport_size({'width':1000,'height':700}); await page.wait_for_timeout(800)
        await page.screenshot(path='/tmp/combos.png', full_page=True)
        await b.close()
    print(errs[:5])
asyncio.run(main())
