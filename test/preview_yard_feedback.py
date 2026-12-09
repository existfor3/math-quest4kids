"""Preview yard feedback: full layout and explicit tidy/undo preserve saved placements."""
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
        config = {}
        if os.getenv("CHROMIUM_PATH"):
            config["executable_path"] = os.environ["CHROMIUM_PATH"]
        if os.getenv("MQ_BROWSER_PROXY"):
            config["proxy"] = {"server": os.environ["MQ_BROWSER_PROXY"]}
        b = await p.chromium.launch(**config)
        for width, height in [(320, 568), (390, 844)]:
            pg = await b.new_page(viewport={"width": width, "height": height}, is_mobile=True, has_touch=True)
            pg.set_default_timeout(9000)
            errors, failed, requests = [], [], set()
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.on("request", lambda r: requests.add((r.method, urlsplit(r.url).hostname))
                  if r.url.startswith(("http:", "https:")) else None)
            pg.on("response", lambda r: failed.append(r.url)
                  if r.status >= 400 and r.request.resource_type == "image" else None)
            await pg.goto(args.url, wait_until="domcontentloaded")
            await pg.wait_for_function("typeof MOCK_API==='function' && typeof RESET_TRIAL==='function' && view.name==='login'")
            await pg.locator("[data-tab=reg]").tap()
            await pg.select_option("#f-gender", "girl" if width==320 else "boy")
            await pg.fill("#f-name", "庭院驗收")
            await pg.fill("#f-pw", "trial1234")
            await pg.fill("#f-pin", "1234")
            await pg.locator("[data-act=register]").tap()
            await pg.locator("[data-pet=shiba]").tap()
            await pg.wait_for_function("view.name==='map'")
            # Local fixture only: replicate an existing player with explicit yard coordinates,
            # an indoor rug, and a full purchased inventory. Never point this at production.
            old = await pg.evaluate("""() => {
                const coords = [[24,51],[79,53],[42,59],[70,59],[62,56],[31,52],[41,49.5],[68,58],[34,58.5],[73,51]];
                const order = ['treehouse','balloon','pond','campfire','seesaw','flowers','mailbox','bench','swing','pethouse'];
                const house = order.map((n,i)=>({id:'yard-'+n,x:coords[i][0],y:coords[i][1]}));
                house.push({id:'rug',x:52,y:95});
                S = withUser_(TOKEN, (_u,s)=>{s.owned=C.catalog.map(c=>c.id);s.house=house;});
                return house;
            }""")
            await pg.locator(".nav [data-go=house]").tap()
            await expect(pg.locator("#house [data-fid]")).to_have_count(10)
            assert await pg.evaluate("baseline=>JSON.stringify(S.house)===JSON.stringify(baseline)",old)

            tidy = pg.locator('[data-act=tidyYard]')
            undo = pg.locator('[data-act=undoYard]')
            await tidy.tap()
            await expect(undo).to_be_visible()

            # Make the viewport cover the scene, so every target can be physically inspected.
            await pg.locator("#house").evaluate("el=>el.scrollIntoView({block:'center'})")
            hit = await pg.locator("#house").evaluate("""async holder => {
                const items=[...holder.querySelectorAll('[data-fid]')];
                await Promise.all(items.map(e=>e.decode()));
                const o=holder.getBoundingClientRect();
                return {height:Math.round(o.height),items:items.map(e=>{
                  const r=e.getBoundingClientRect(), x=(r.left+r.right)/2,y=(r.top+r.bottom)/2;
                  const top=document.elementsFromPoint(x,y).find(el=>el.closest('#house'));
                  return {id:e.dataset.fid,hit:top?.dataset.fid===e.dataset.fid,
                      inScene:r.left>=o.left && r.right<=o.right && r.top>=o.top && r.bottom<=o.bottom};
                })};
            }""")
            assert len(hit["items"]) == 10 and all(e["hit"] and e["inScene"] for e in hit["items"]), hit
            assert hit["height"] >= width * 0.9, hit
            await pg.locator(".toast").wait_for(state="hidden")
            await pg.locator("#house").evaluate("el=>el.scrollIntoView({block:'center'})")
            await pg.screenshot(path=args.output/f"{width}-expanded-yard.png")
            await undo.tap()
            await expect(undo).to_have_count(0)
            assert await pg.evaluate("baseline=>JSON.stringify(S.house)===JSON.stringify(baseline)",old)
            await tidy.tap()
            await expect(undo).to_be_visible()
            # Move one item through its legitimate keyboard UI; then reload and confirm persistence.
            item=pg.locator('[data-fid="yard-flowers"]')
            x=await pg.evaluate("S.house.find(x=>x.id==='yard-flowers').x")
            await item.press("ArrowRight")
            await pg.wait_for_function("x=>S.house.find(n=>n.id==='yard-flowers').x>x",arg=x)
            await pg.reload(wait_until="domcontentloaded")
            await pg.wait_for_function("x=>view.name==='map' && S.house.find(n=>n.id==='yard-flowers').x>x",arg=x)
            assert await pg.evaluate("S.house.find(n=>n.id==='rug').x===52")
            await pg.locator(".nav [data-go=dress]").tap()
            await pg.locator("[data-dress-tab=back]").tap()
            for back in ["starpack", "rocket", "cape"]:
                await pg.locator(f'[data-look=back][data-val="{back}"]').tap()
                summary=pg.get_by_text("看背飾細節", exact=True)
                await summary.tap()
                detail=pg.locator(".wardrobe-back-detail")
                await expect(detail).to_have_attribute("open","")
                assert await detail.locator("img").evaluate("async i=>{await i.decode();return i.naturalWidth>0}")
            await pg.screenshot(path=args.output/f"{width}-back-detail.png")
            await pg.locator('[data-act=saveLook]').tap()
            await pg.wait_for_function("view.name==='map' && S.look.back==='cape'")
            await pg.close()
            assert not errors and not failed,(errors,failed)
            valid={urlsplit(args.url).hostname,"fonts.googleapis.com","fonts.gstatic.com"}
            assert all(m=="GET" and h in valid for m,h in requests),requests
            results.append({"size":[width,height],"yard_pixels_high":hit["height"],
                            "reachable":len(hit["items"]),"undo_exact":True,"persisted":True,"back_details":["starpack","rocket","cape"]})
        await b.close()
    report={"url":args.url,"checks":results}
    (args.output/"yard-report.json").write_text(json.dumps(report,ensure_ascii=False)+"\n")
    print(json.dumps(report,ensure_ascii=False))


if __name__ == "__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--url",required=True)
    cli.add_argument("--output",type=Path,required=True)
    asyncio.run(main(cli.parse_args()))
