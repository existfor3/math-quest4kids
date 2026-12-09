"""Use normal touch events in the isolated preview: tracking, one save, cancel, and reload."""
import argparse
import asyncio
import json
import os
from pathlib import Path

from playwright.async_api import async_playwright, expect


async def run(args):
    args.output.mkdir(parents=True, exist_ok=True)
    result=[]
    async with async_playwright() as p:
        options={}
        if os.getenv("CHROMIUM_PATH"):
            options["executable_path"]=os.environ["CHROMIUM_PATH"]
        if os.getenv("MQ_BROWSER_PROXY"):
            options["proxy"]={"server":os.environ["MQ_BROWSER_PROXY"]}
        browser=await p.chromium.launch(**options)
        for width,height in [(320,568),(390,844)]:
            page=await browser.new_page(viewport={"width":width,"height":height},is_mobile=True,has_touch=True)
            page.set_default_timeout(9000)
            errors=[]
            page.on("pageerror",lambda e:errors.append(str(e)))
            await page.goto(args.url,wait_until="domcontentloaded")
            await page.wait_for_function("typeof MOCK_API==='function' && typeof RESET_TRIAL==='function' && view.name==='login'")
            await page.locator("[data-tab=reg]").tap()
            await page.select_option("#f-gender","boy")
            await page.fill("#f-name","拖曳測試")
            await page.fill("#f-pw","trial1234")
            await page.fill("#f-pin","1234")
            await page.locator("[data-act=register]").tap()
            await page.locator("[data-pet=shiba]").tap()
            await page.wait_for_function("view.name==='map'")
            await page.evaluate("""() => {
                S = withUser_(TOKEN, (_u,s) => {
                  s.owned=C.catalog.map(c=>c.id);
                  s.house=C.catalog.filter(c=>c.slot==='yard').map(c=>({id:c.id}));
                });
                window.qaWrites=0;
                const callMock=window.MOCK_API;
                window.MOCK_API=(a,p)=>{if(a==='setHouse')window.qaWrites++;return callMock(a,p);};
            }""")
            await page.locator('.nav [data-go=house]').tap()
            await expect(page.locator('#house [data-fid]')).to_have_count(10)
            await page.locator('#house').evaluate("e=>e.scrollIntoView({block:'center'})")
            await page.evaluate("""async()=>{await Promise.all([...document.querySelectorAll('#house img')].map(i=>i.decode()));}""")
            widths=await page.locator('#house').evaluate("""e=>Object.fromEntries([...e.querySelectorAll('[data-fid]')].map(i=>[i.dataset.fid,i.getBoundingClientRect().width]))""")
            assert widths["yard-treehouse"]>widths["yard-mailbox"]*1.6 and widths["yard-bench"]>widths["yard-campfire"]*1.5,widths
            cdp=await page.context.new_cdp_session(page)
            item=page.locator('[data-fid="yard-pethouse"]')
            bounds=await item.bounding_box()
            # Offset from the image center so the test catches snapping the grab point.
            x,y=bounds["x"]+bounds["width"]*.38,bounds["y"]+bounds["height"]*.64
            assert await page.evaluate("([x,y])=>document.elementFromPoint(x,y)?.dataset.fid==='yard-pethouse'",[x,y])
            async def send(kind,px=None,py=None):
                await cdp.send("Input.dispatchTouchEvent",{"type":kind,"touchPoints":[] if px is None else [{"x":px,"y":py,"id":1}]})
            async def frame():
                await page.evaluate("()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))")
            await send("touchStart",x,y)
            deltas=[]
            for i in range(1,13):
                dx,dy=i*2,i*2
                await send("touchMove",x+dx,y+dy)
                await frame()
                rect=await item.bounding_box()
                deltas.append(max(abs(rect["x"]-bounds["x"]-dx),abs(rect["y"]-bounds["y"]-dy)))
            assert await page.evaluate("qaWrites") == 0
            last=await item.bounding_box()
            await send("touchEnd")
            await page.wait_for_function("qaWrites===1 && !view.houseSaving")
            await frame()
            ended=await item.bounding_box()
            settle=max(abs(last["x"]-ended["x"]),abs(last["y"]-ended["y"]))
            assert max(deltas)<=4 and settle<=3,(deltas,settle)
            saved=await page.evaluate("S.house.find(it=>it.id==='yard-pethouse')")
            cx,cy=ended["x"]+ended["width"]*.38,ended["y"]+ended["height"]*.64
            await send("touchStart",cx,cy);await send("touchMove",cx+18,cy+5);await frame()
            await send("touchCancel");await frame()
            assert await page.evaluate("qaWrites===1 && !view.houseSaving")
            rebound=await item.bounding_box()
            assert max(abs(rebound["x"]-ended["x"]),abs(rebound["y"]-ended["y"]))<=3
            await page.screenshot(path=args.output/f"{width}-yard-scaled.png")
            await page.reload(wait_until="domcontentloaded")
            await page.wait_for_function("saved=>view.name==='map' && S.house.some(x=>x.id===saved.id && x.x===saved.x && x.y===saved.y)",arg=saved)
            assert not errors, errors
            result.append({"size":[width,height],"sampled_moves":12,"max_follow_error_px":round(max(deltas),2),
                           "drop_shift_px":round(settle,2),"writes":1,"cancel_unchanged":True,"reopened":True,
                           "treehouse_px":round(widths["yard-treehouse"],1),"mailbox_px":round(widths["yard-mailbox"],1)})
            await page.close()
        await browser.close()
    report={"url":args.url,"checks":result}
    (args.output/"drag-report.json").write_text(json.dumps(report,ensure_ascii=False)+"\n")
    print(json.dumps(report,ensure_ascii=False))


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--url",required=True)
    cli.add_argument("--output",required=True,type=Path)
    asyncio.run(run(cli.parse_args()))
