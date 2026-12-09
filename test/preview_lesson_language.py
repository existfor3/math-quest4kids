
import argparse
import asyncio
import os
from pathlib import Path
from playwright.async_api import async_playwright, expect

async def run(b,url,out,w,h):
 p=await b.new_page(viewport={"width":w,"height":h},is_mobile=True,has_touch=True)
 p.set_default_timeout(6000);errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
 await p.goto(url+"#fr")
 assert await p.evaluate("""() => {
  const fr=lessons.find(l=>l.id==='fr');
  const fields=fr.steps.flatMap(s=>[s.prompt,s.hint,s.good,s.bad,s.scene?.label,...(s.task.options||[])]);
  return fields.every(text=>!text||!text.includes('塊'));
 }""")
 await expect(p.locator(".question-prompt")).to_contain_text("每一段")
 await p.locator('[data-visual-target="0"] .visual-target-shape').tap()
 await p.get_by_role("button",name="檢查答案").tap()
 await expect(p.locator(".result.ok")).to_contain_text("四段")
 await p.get_by_role("button",name="下一步").tap()
 await expect(p.locator(".question-prompt")).to_have_text("緞帶剪成 4 段，每段都一樣長。先取 2 段，再取 1 段。")
 await expect(p.locator("svg[role=img]")).to_have_attribute("aria-label","整條緞帶分成 4 段等長的緞帶，先取 2 段，再取 1 段。")
 await p.locator("#lesson").screenshot(path=out/f"{w}-ribbon.png")
 await p.get_by_role("button",name="四分之三",exact=True).tap()
 await p.get_by_role("button",name="檢查答案").tap()
 await expect(p.locator(".result.ok")).to_contain_text("四分之三")
 await p.get_by_role("button",name="下一步").tap()
 await expect(p.locator(".question-prompt")).to_contain_text("先塗 2 段，再塗 1 段")
 await p.locator('[data-choice="0"]').tap();await p.get_by_role("button",name="檢查答案").tap()
 await expect(p.locator(".result.ok")).to_contain_text("3 段是六分之三")
 assert not errors,errors
 await p.close()
 print(w,"ribbon wording, diagram and grading matched")
async def main(x):
 x.output.mkdir(parents=True,exist_ok=True)
 async with async_playwright() as pw:
  opt={}
  if os.getenv("CHROMIUM_PATH"):opt["executable_path"]=os.environ["CHROMIUM_PATH"]
  b=await pw.chromium.launch(**opt)
  await asyncio.gather(run(b,x.url,x.output,320,568),run(b,x.url,x.output,390,844))
  await b.close()
if __name__=="__main__":
 a=argparse.ArgumentParser();a.add_argument("--url",required=True);a.add_argument("--output",type=Path,required=True)
 asyncio.run(main(a.parse_args()))
