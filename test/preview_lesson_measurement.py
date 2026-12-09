import asyncio,json,os
from pathlib import Path
from playwright.async_api import async_playwright,expect
BASE=Path(__file__).resolve().parents[1]/'trial'/'bank-samples'
ENTRY=os.environ.get('MEASUREMENT_URL',(BASE/'measurement.html').as_uri())
OUT=Path(os.getenv('MQ_MEASUREMENT_EVIDENCE','/tmp/mq-measurement-evidence'))
OUT.mkdir(exist_ok=True)
async def run():
 records=[]
 async with async_playwright() as p:
  browser=await p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH'))
  for w,h in ((320,568),(390,844)):
   page=await browser.new_page(viewport={'width':w,'height':h},is_mobile=True,has_touch=True)
   page.set_default_timeout(8000)
   errors=[]
   page.on('pageerror',lambda e:errors.append(str(e)))
   await page.goto(ENTRY+'#advanced')
   await expect(page.locator('#advanced')).to_be_visible()
   await expect(page.locator('#challenge')).to_be_hidden()
   assert await page.evaluate('document.documentElement.scrollWidth')==w

   async def feedback(card,css,text):
    await expect(page.locator('#'+card+' .feedback')).to_have_class('feedback '+css)
    await expect(page.locator('#'+card+' .feedback')).to_contain_text(text)
   async def type_value(card,value):
    i=page.locator('#'+card+' input')
    await i.fill(value);await i.press('Enter')
   def select(card,id):return page.locator(f'#{card} [data-answer="{id}"]')
   async def keyboard(card,id):
    await select(card,id).focus();await page.keyboard.press('Space')
   async def check(card):
    await page.locator(f'#{card} [data-check]').tap()
   async def snap(card, name):
    await page.locator('#'+card).screenshot(path=OUT/f'{w}-{name}.png')
   async def svg_positions(card, guide_list, ticks):
    svg=page.locator('#'+card+' svg')
    actual=await svg.locator('.guide').evaluate_all("(es)=>es.map(e=>e.getAttribute('d'))")
    assert actual==guide_list,actual
    assert await svg.locator('.tick').count()==ticks

   await svg_positions('ms-a1',['M60 21V46M180 21V46'],11)
   await type_value('ms-a1','8'); await feedback('ms-a1','bad','右端位置')
   await type_value('ms-a1','６ 公分'); await feedback('ms-a1','ok','6 公分')
   await snap('ms-a1','ruler')
   assert [await page.locator(f'#ms-a2 [data-answer={i}] .coin').count() for i in ['one10','two5','one5two1','unavailable']]==[1,2,3,6]
   await select('ms-a2','unavailable').tap();await check('ms-a2');await feedback('ms-a2','bad','只有 2 枚')
   await select('ms-a2','unavailable').tap()
   await keyboard('ms-a2','two5');await check('ms-a2');await feedback('ms-a2','bad','每種付法')
   await keyboard('ms-a2','one10');await check('ms-a2');await feedback('ms-a2','ok','剛好 10 元')
   await snap('ms-a2','coins')
   await select('ms-a3','12').tap();await feedback('ms-a3','bad','看短針')
   await keyboard('ms-a3','7');await feedback('ms-a3','ok','7 點整')
   boxes=await page.locator('#ms-a3 .clockpin').evaluate_all('es=>es.map(e=>{const r=e.getBoundingClientRect();return [r.x,r.y,r.right,r.bottom,r.width,r.height]})')
   assert all(x[4]>=44 and x[5]>=44 for x in boxes)
   assert all(min(a[2],b[2])<=max(a[0],b[0]) or min(a[3],b[3])<=max(a[1],b[1]) for i,a in enumerate(boxes) for b in boxes[i+1:])
   await snap('ms-a3','clock')
   await type_value('ms-a4','7'); await feedback('ms-a4','bad','1 公分的間隔')
   await type_value('ms-a4','4.00'); await feedback('ms-a4','ok','4 公分')

   await page.goto(ENTRY+'#challenge')
   await expect(page.locator('#challenge')).to_be_visible()
   await expect(page.locator('#advanced')).to_be_hidden()
   assert await page.evaluate('document.documentElement.scrollWidth')==w
   await select('ms-c1','clock').tap();await check('ms-c1');await feedback('ms-c1','bad','時間')
   await select('ms-c1','clock').tap()
   await keyboard('ms-c1','tape');await keyboard('ms-c1','ruler');await check('ms-c1');await feedback('ms-c1','ok','都有公分刻度')
   await snap('ms-c1','tools')
   await svg_positions('ms-c2',['M40 21V91M180 21V91','M60 52V91M240 52V91'],13)
   await select('ms-c2','8and11').tap();await feedback('ms-c2','bad','各用右端位置減左端位置')
   await keyboard('ms-c2','7and9');await feedback('ms-c2','ok','乙從 2 到 11，長 9 公分')
   await snap('ms-c2','same-scale-ruler')
   await select('ms-c3','a').tap();await feedback('ms-c3','bad','不能接長')
   await keyboard('ms-c3','b');await feedback('ms-c3','ok','剪掉 1 公分')
   await snap('ms-c3','threshold')
   await select('ms-c4','ten').tap();await check('ms-c4');await feedback('ms-c4','bad','剛好 8 公分')
   await keyboard('ms-c4','eight');await check('ms-c4');await feedback('ms-c4','ok','剪掉 2 公分')
   tracks=await page.locator('#ms-c4 .bar').evaluate_all('es=>es.map(e=>{let r=e.getBoundingClientRect();return [r.x,r.width]})')
   assert all(abs(x[0]-tracks[0][0])<.1 for x in tracks),tracks
   assert abs(tracks[0][1]-tracks[1][1])<.1 and abs(tracks[2][1]/tracks[1][1]-1.25)<.01,tracks
   await snap('ms-c4','inclusive')
   assert not errors,errors
   records.append({'view':[w,h],'paths_tested':8,'all_wrong_then_right':True,'clock_touch_boxes':boxes,'same_scale_8_8_10_px':tracks})
   await page.close()
  await browser.close()
 (OUT/'report.json').write_text(json.dumps(records,indent=2)+'\n')
 print(json.dumps(records))
asyncio.run(run())
