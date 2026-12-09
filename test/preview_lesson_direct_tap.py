
"""Direct figure taps, keyboard access, and collapsed alternative choices."""
import argparse
import asyncio
import os
from pathlib import Path
from playwright.async_api import async_playwright, expect
async def check(browser,url,out,w,h):
 page=await browser.new_page(viewport={"width":w,"height":h},is_mobile=True,has_touch=True)
 errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
 await page.goto(url+"#md-advanced")
 await expect(page.locator('#step-title')).to_have_text('哪一盒比較少？')
 await page.locator('[data-visual-target="2"] .visual-target-shape').tap()
 await page.get_by_role("button",name="檢查答案").tap()
 await page.get_by_role("button",name="下一步").tap()
 await expect(page.locator("#step-title")).to_have_text("把每盒補到 4 塊")
 details=page.locator(".diagram-text-fallback")
 summary=details.locator("summary")
 await expect(summary).to_have_text("文字輔助")
 await expect(details).not_to_have_attribute("open","")
 await expect(details.locator("[data-mark]").first).to_be_hidden()
 await expect(page.locator('svg[role=group] [role=button]')).to_have_count(12)
 await page.locator("#lesson").screenshot(path=out/f"{w}-tap-first.png")
 g=lambda i:page.locator(f'g[data-visual-target="{i}"][role="button"]')
 hit=[await g(i).locator(".visual-hit").bounding_box() for i in range(12)]
 assert all(c and c["height"]>=23 and c["width"]>=24 for c in hit),hit
 # Tap one empty cell with a finger. A keyboard can choose the other.
 await g(10).locator(".visual-target-shape").tap()
 await expect(g(10)).to_have_attribute("aria-pressed","true")
 await g(11).focus()
 await page.keyboard.press("Space")
 await expect(g(11)).to_have_attribute("aria-pressed","true")
 await expect(g(11)).to_be_focused()
 # Mistap an occupied cell; it must be wrong and can be toggled off.
 await g(0).locator(".visual-target-shape").tap()
 await page.get_by_role("button",name="檢查答案").tap()
 await expect(page.locator(".result.err")).not_to_be_empty()
 await g(0).focus()
 await page.keyboard.press("Enter")
 await expect(g(0)).to_have_attribute("aria-pressed","false")
 # Optional equivalent text controls stay collapsed until asked for.
 await summary.tap()
 await expect(details).to_have_attribute("open","")
 await expect(details.locator('[data-mark="11"]')).to_have_attribute("aria-pressed","true")
 await details.locator('[data-mark="11"]').tap()
 await expect(details).to_have_attribute("open","")
 await expect(g(11)).to_have_attribute("aria-pressed","false")
 await details.locator('[data-mark="11"]').tap()
 await page.get_by_role("button",name="檢查答案").tap()
 await expect(page.locator(".result.ok")).not_to_be_empty()
 await expect(details).to_have_count(0)
 assert await page.evaluate("document.documentElement.scrollWidth<=innerWidth") and not errors,errors
 await page.close()
 print(w,"direct taps, keyboard, fallback, hit area and marking passed")
async def main(arg):
 arg.output.mkdir(parents=True,exist_ok=True)
 async with async_playwright() as p:
  opt={}
  if os.getenv("CHROMIUM_PATH"):opt["executable_path"]=os.environ["CHROMIUM_PATH"]
  b=await p.chromium.launch(**opt)
  await asyncio.gather(check(b,arg.url,arg.output,320,568),check(b,arg.url,arg.output,390,844))
  await b.close()
if __name__=="__main__":
 a=argparse.ArgumentParser();a.add_argument("--url",required=True);a.add_argument("--output",required=True,type=Path);asyncio.run(main(a.parse_args()))
