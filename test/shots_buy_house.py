import asyncio
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--allow-file-access-from-files'])
        page=await b.new_page(viewport={'width':390,'height':844})
        errs=[]; page.on('pageerror',lambda e:errs.append(str(e)))
        await page.goto('file:///home/claude/trial/index.html'); await page.wait_for_timeout(500)
        await page.click('[data-tab=reg]'); await page.fill('#f-name','小美'); await page.fill('#f-pw','abcd'); await page.fill('#f-pin','1234')
        await page.click('[data-act=register]'); await page.wait_for_timeout(400)
        await page.click('[data-pet=fox]'); await page.wait_for_timeout(500)
        # 真的走後端：給錢、買東西、換裝
        await page.evaluate("call('state').then(function(){})")
        await page.evaluate("""(async()=>{ var u=MOCK_BOOK; })()""")
        r=await page.evaluate("""new Promise(res=>{ var sh=SpreadsheetApp.getActiveSpreadsheet().getSheetByName('users'); var row=sh.data[1]; var st=JSON.parse(row[7]); st.coins=9999; row[7]=JSON.stringify(st);
           var ids=['h-longcurl','h-topknot','dino','fairy','telescope','slide','beanbag','fishbowl','toybox','yard-treehouse','yard-balloon','yard-pond','yard-campfire','yard-seesaw'];
           var out=[]; (function next(i){ if(i>=ids.length) return res(out); call('buy',{itemId:ids[i]}).then(function(s){S=s;out.push(ids[i]+':ok');next(i+1)}).catch(function(e){out.push(ids[i]+':'+e.message);next(i+1)}); })(0); })""")
        print(r)
        r=await page.evaluate("""call('setLook',{look:{hair:'longcurl',outfit:'dino',head:'none',back:'fairy',face:'smile',skin:0}}).then(function(s){S=s;return JSON.stringify(s.look)})""")
        print('look',r)
        r=await page.evaluate("""call('setLook',{look:{hair:'palace',outfit:'dino'}}).then(function(s){S=s;return s.look.hair})""")
        print('palace not owned ->',r)
        await page.evaluate("call('setLook',{look:{hair:'longcurl',outfit:'dino',back:'fairy'}}).then(function(s){S=s;})")
        await page.wait_for_timeout(200)
        await page.evaluate("go('dress')"); await page.wait_for_timeout(700); await page.screenshot(path='/tmp/h_dress.png')
        await page.evaluate("S.house=['telescope','slide','beanbag','fishbowl','toybox','yard-treehouse','yard-balloon','yard-pond','yard-campfire','yard-seesaw','bed'];go('house',{area:'yard'})"); await page.wait_for_timeout(800); await page.screenshot(path='/tmp/h_yard.png')
        await page.evaluate("go('house',{area:'room'})"); await page.wait_for_timeout(800); await page.screenshot(path='/tmp/h_room.png')
        await b.close()
    print(errs[:5])
asyncio.run(main())
