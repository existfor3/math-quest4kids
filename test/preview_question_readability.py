
"""Check the entire static quiz bank and dynamic variants in the isolated trial."""
import argparse
import asyncio
import json
import os
from pathlib import Path
from playwright.async_api import async_playwright, expect

AUDIT=r"""() => {
 const assert=(v,m)=>{if(!v)throw Error(m);};
 assert(QUESTIONS.length===582 && new Set(QUESTIONS.map(q=>q.id)).size===582,'question IDs');
 assert(LEVELS.length===97,'level count');
 const app=document.querySelector('#app');
 let diagrams=0;
 function draw(q,solved=false){
  view={name:'play',P:{qs:[q],i:0,cur:{out:[],sel:[],solved,firstOk:true}}};
  app.innerHTML=VIEWS.play();
  assert(app.querySelector('.stem').textContent.length>0,q.id+' missing stem');
  assert(app.querySelectorAll('[data-opt]').length===q.opts.length,q.id+' choice count');
  assert(document.documentElement.scrollWidth<=innerWidth,q.id+' horizontal overflow');
  const svg=app.querySelector('#qcard svg');
  if(q.scene){
    assert(svg && svg.children.length>0,q.id+' empty scene');
    assert((app.querySelector('.stem').compareDocumentPosition(svg)&Node.DOCUMENT_POSITION_FOLLOWING)!==0,q.id+' stem before figure');
  }
  return svg;
 }
 for(const q of QUESTIONS){
   assert(q.opts.filter(o=>o.ok).length===(q.multi?3:1)||q.multi&&q.opts.some(o=>o.ok),q.id+' answer count');
   assert(new Set(q.opts.map(o=>o.t)).size===q.opts.length,q.id+' duplicate options');
   const svg=draw(q);
   if(q.scene){diagrams++;
      if(q.scene.ruler) assert(svg.querySelectorAll('line[stroke-dasharray]').length===2,q.id+' ruler endpoints');
      if(q.scene.item) assert(svg.querySelectorAll('[data-object="'+q.scene.item+'"]').length===q.scene.groups.reduce((a,b)=>a+b,0),q.id+' objects');
      if(q.scene.blocks?.sticks) assert(svg.querySelectorAll('[data-stick-bundle]').length===q.scene.blocks.t,q.id+' sticks');
      if(q.scene.share) assert(svg.querySelectorAll('[data-object=candy]').length===q.scene.share.total,q.id+' candy');
      if(q.scene.tilt==='?'){
        assert(!svg.querySelector('g[transform="rotate(-7)"]'),q.id+' reveals before answer');
        const result=draw(q,true), expected=q.scene.revealTilt==='L'?-7:0;
        assert(result.querySelector('g[transform="rotate('+expected+')"]'),q.id+' balance result');
      }
   }
 }
 const savedRandom=Math.random;
 let n=0, fallback=0, seed=12345678;
 Math.random=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296);
 const refs=QUESTIONS.filter(q=>q.tpl);
 try{
   for(const q of refs){
     for(let i=0;i<120;i++){
       const a=variantOf(q);
       if(a===q){fallback++;continue;}
       n++;
       assert(a.opts.filter(o=>o.ok).length===1,q.id+' variant correct count');
       assert(new Set(a.opts.map(o=>o.t)).size===a.opts.length,q.id+' variant duplicate');
       if(q.tpl.kind==='pv_digit3')assert(a.stem.includes('百位'),q.id+' variant place');
       if(q.tpl.kind==='bag')assert(a.stem.includes('不算袋重'),q.id+' variant bag assumption');
       if(i===0)draw(a);
     }
   }
 }finally{ Math.random=savedRandom; }
 assert(diagrams===36 && refs.length===32 && new Set(refs.map(q=>q.tpl.kind)).size===29,'coverage');
 return {width:innerWidth,static:QUESTIONS.length,diagrams,templates:29,generated:n,fallback};
}"""
async def main(args):
 args.output.mkdir(parents=True,exist_ok=True)
 async with async_playwright() as p:
  opts={}
  if os.getenv("CHROMIUM_PATH"): opts["executable_path"]=os.environ["CHROMIUM_PATH"]
  b=await p.chromium.launch(**opts)
  for w,h in ((320,568),(390,844)):
   page=await b.new_page(viewport={"width":w,"height":h},is_mobile=True,has_touch=True)
   errors=[]
   page.on("pageerror",lambda err:errors.append(str(err)))
   await page.goto(args.url,wait_until="domcontentloaded")
   await page.wait_for_function("typeof MOCK_API==='function'")
   print(json.dumps(await page.evaluate(AUDIT),ensure_ascii=False))
   for i in ("1-1","1-6","a1-1","p1-2","u2-4","d5-1","d6-6","t3-2","q3-3","j2-4"):
    await page.evaluate("""id=>{view={name:'play',P:{qs:[QUESTIONS.find(q=>q.id===id)],i:0,cur:{out:[],sel:[],solved:false}}};document.querySelector('#app').innerHTML=VIEWS.play();}""",i)
    await expect(page.locator("#qcard")).to_be_visible()
    await page.locator("#qcard").screenshot(path=args.output/f'{w}-{i}.png')
   assert not errors,errors
   await page.close()
  await b.close()

if __name__=="__main__":
 p=argparse.ArgumentParser()
 p.add_argument("--url",required=True)
 p.add_argument("--output",required=True,type=Path)
 asyncio.run(main(p.parse_args()))
