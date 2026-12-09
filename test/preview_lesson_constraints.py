
"""Regression: a stated cap is not silently treated as a required length."""
import argparse
import asyncio
import os
from pathlib import Path
from playwright.async_api import async_playwright, expect

async def check(b,url,out,w,h):
 p=await b.new_page(viewport={"width":w,"height":h},is_mobile=True,has_touch=True)
 p.set_default_timeout(6000);errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
 await p.goto(url+"#pr-challenge")
 assert p.url.endswith("#pr-challenge")
 scenarios=[
  ("照 1：100 畫，圖上多長？",[12,4],[4,1],["只用這個比例尺","1：100"]),
  ("整段要剛好畫 6 公分",[200,2],[300,4.0/3],["圖上整段","剛好 6 公分"]),
  ("先用兩入口的距離定比例尺",[100,12],[200,6],["圖上兩入口間","剛好 2 公分"]),
  ("整段剛好 4 公分",[400,"１．５０"],[400,1],["圖上整段","剛好 4 公分"])
 ]
 # Compute independently from the metrical premises.
 assert (1200/100,400/100)==(12,4)
 assert (1200/6,400/(1200/6))==(200,2)
 assert (200/2,1200/(200/2))==(100,12)
 assert (1600/4,600/(1600/4))==(400,1.5)
 for i,(title,answer,wrong,context) in enumerate(scenarios):
  await expect(p.locator("#step-title")).to_have_text(title)
  await expect(p.locator(".question-context small")).to_have_text([context[0]])
  await expect(p.locator(".question-context strong")).to_have_text([context[1]])
  assert await p.locator("#lesson").get_by_text("至多").count()==0
  if i==0:
   await expect(p.locator(".question-context strong")).to_have_text(["1：100"])
   assert "6 公分" not in await p.locator("#lesson").inner_text()
  if i==3:
   await expect(p.locator('[data-field="1"]')).to_have_attribute("inputmode","decimal")
   await expect(p.locator(".question-prompt")).to_contain_text("距離可以填小數")
   assert await p.evaluate("""() => {
     const row=lessons.find(l=>l.id==='pr-challenge').steps.at(-1);
     return ['1.5','1.50','１．５０'].every(v=>{const s={fields:['400',v]};score(row,s);return s.passed;}) &&
      ['1.499','1.51','1,5','1.5abc','15',''].every(v=>{const s={fields:['400',v]};score(row,s);return !s.passed;});
   }""")
  for k,x in enumerate(wrong): await p.locator(f'[data-field="{k}"]').fill(str(x))
  await p.get_by_role("button",name="檢查答案").tap()
  await expect(p.locator(".result.err")).not_to_be_empty()
  for k,x in enumerate(answer): await p.locator(f'[data-field="{k}"]').fill(str(x))
  await p.get_by_role("button",name="檢查答案").tap()
  await expect(p.locator(".result.ok")).not_to_be_empty()
  if i in (0,3): await p.locator("#lesson").screenshot(path=out/f"{w}-scale-{i+1}.png")
  assert await p.evaluate("document.documentElement.scrollWidth<=innerWidth")
  await p.locator('[data-act=advance]').tap()
 await expect(p.locator(".completion")).to_be_visible()
 await p.goto(url+"#eq")
 fixed=await p.evaluate("""() => {
  const by=(id,i)=>lessons.find(l=>l.id===id).steps[i].prompt;
  return by('eq',2).includes('四分之幾')&&by('ag',0).includes('所有')&&
    by('pv',3).includes('能綁就繼續綁')&&by('pv-advanced',2).includes('不多拆');
 }""")
 assert fixed and not errors,errors
 await p.close()
 print(w,"fixed/exact/decimal answers and other reviewed conditions passed")

async def main(args):
 args.output.mkdir(parents=True,exist_ok=True)
 async with async_playwright() as pw:
  opts={}
  if os.getenv("CHROMIUM_PATH"): opts["executable_path"]=os.environ["CHROMIUM_PATH"]
  browser=await pw.chromium.launch(**opts)
  await asyncio.gather(check(browser,args.url,args.output,320,568),check(browser,args.url,args.output,390,844))
  await browser.close()

if __name__=="__main__":
 p=argparse.ArgumentParser()
 p.add_argument("--url",required=True)
 p.add_argument("--output",type=Path,required=True)
 asyncio.run(main(p.parse_args()))
