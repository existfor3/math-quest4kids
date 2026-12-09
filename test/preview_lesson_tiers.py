
"""Touch through every lesson. For every tier, also try a wrong response."""
import argparse
import asyncio
import json
import os
from pathlib import Path
from playwright.async_api import async_playwright,expect

WAVE={"md","fr","sp"}
async def test(b,url,out,w,h):
 p=await b.new_page(viewport={"width":w,"height":h},is_mobile=True,has_touch=True)
 p.set_default_timeout(5500);errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
 await p.goto(url)
 rows=await p.evaluate("lessons")
 roots=await p.evaluate("Object.fromEntries(Object.entries(tierRoots).map(([root,rows])=>[root,rows.map(t=>t[0])]))")
 assert all(k in roots for k in WAVE)
 assert len(rows)==23+2*len(roots)==len({x["id"] for x in rows})
 tier_to_root={id:root for root,r in roots.items() for id in r[1:]}
 n=0; new=0
 for l in rows:
  id=l["id"]; root=tier_to_root.get(id,id)
  nav=p.locator(f'#islands [data-island="{root}"]')
  if await nav.count(): await nav.tap()
  else: await p.locator("#extra-select").select_option(root)
  if root!=id:
   await expect(p.locator("#equality-tiers")).to_be_visible()
   await p.locator(f'[data-tier="{id}"]').tap()
   assert p.url.endswith("#"+id)
  if root in WAVE:
   await expect(p.locator("#equality-tiers button")).to_have_text(["基礎","進階","挑戰"])
  for j,row in enumerate(l["steps"]):
   t=row["task"]; k=t["type"]; a=p.locator('[data-act="advance"]')
   await expect(p.locator("#step-title")).to_have_text(row["title"])
   assert await p.evaluate("document.documentElement.scrollWidth<=innerWidth"),(w,id,j)
   if row.get("context"):
    await expect(p.locator(".question-context strong")).to_have_text([r[1] for r in row["context"]])
   if row.get("scene"):
    assert await p.locator("svg[role=img],svg[role=group]").count()==1,(id,j)
   if root in WAVE and root!=id and j==0:
    await p.locator("#lesson").screenshot(path=out/f"{w}-{id}.png")
   if k=="read":await a.tap();n+=1;new+=(root in WAVE and root!=id);continue
   if root!=id:
    await a.tap()
    await expect(p.locator(".result.err")).not_to_be_empty()
   if k=="swapChoice":await p.locator("[data-act=swap]").tap()
   if k in ("choice","swapChoice"):
    if root!=id:
     wrong=(t["answer"]+1)%len(t["options"])
     await p.locator(f'[data-choice="{wrong}"]').tap();await a.tap()
     await expect(p.locator(".result.err")).not_to_be_empty()
    await p.locator(f'[data-choice="{t["answer"]}"]').tap()
   elif k in ("endpoint","fields"):
    if k=="endpoint": await p.locator(f'[data-choice="{t["target"]}"]').tap()
    if root!=id and t.get("answer"):
     for i,x in enumerate(t["answer"]):await p.locator(f'[data-field="{i}"]').fill(str(x+1))
     await a.tap()
     await expect(p.locator(".result.err")).not_to_be_empty()
    for i,x in enumerate(t.get("answer",[])):await p.locator(f'[data-field="{i}"]').fill(str(x))
   elif k=="pack":
    for _ in range(t["total"]//t["capacity"]):await p.locator('[data-act=pack]').tap()
   elif k in ("bundle","countMarks","diagramPick","shade"):
    seq=t["answer"] if k=="diagramPick" else t["target"] if k=="shade" else range(t["target"])
    for x in seq:
     if k=="diagramPick":
      await p.locator(f'[data-visual-target="{x}"] .visual-target-shape').tap()
     elif k=="countMarks":
      await p.locator('[data-act="add-piece"]').tap()
     elif k=="shade":
      await p.locator(f'[data-visual-target="{x}"]').tap()
     else:
      await p.locator(f'[data-mark="{x}"]').tap()
   else: raise AssertionError((id,k))
   await a.tap(); await expect(p.locator(".result.ok")).to_have_text(row["good"])
   if row.get("reveal"):
    assert await p.locator("svg[role=img],svg[role=group]").count()==1,(id,j,"missing reveal")
   if root in WAVE and root!=id and j==len(l["steps"])-1:
    await p.locator("#lesson").screenshot(path=out/f"{w}-{id}-last.png")
   await a.tap();n+=1;new+=(root in WAVE and root!=id)
  await expect(p.locator(".completion")).to_be_visible()
 for root in WAVE:
  await p.goto(url+"#"+root+"-challenge")
  await expect(p.locator(f'[data-tier="{root}-challenge"]')).to_have_attribute("aria-pressed","true")
 assert not errors,errors
 print(json.dumps({"width":w,"lessons":len(rows),"all_steps":n,"new_steps":new,"roots":sorted(roots)},ensure_ascii=False))
 await p.close()

async def main(a):
 a.output.mkdir(parents=True,exist_ok=True)
 async with async_playwright() as pw:
  opt={}
  if os.getenv("CHROMIUM_PATH"):opt["executable_path"]=os.environ["CHROMIUM_PATH"]
  b=await pw.chromium.launch(**opt)
  await asyncio.gather(test(b,a.url,a.output,320,568),test(b,a.url,a.output,390,844))
  await b.close()
if __name__=="__main__":
 a=argparse.ArgumentParser()
 a.add_argument("--url",required=True)
 a.add_argument("--output",type=Path,required=True)
 asyncio.run(main(a.parse_args()))
