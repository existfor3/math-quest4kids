from pathlib import Path
from playwright.sync_api import sync_playwright, expect
import os,math
url=os.getenv('SHAPES_TEST_URL') or (Path(__file__).resolve().parents[1]/'trial'/'bank-samples'/'shapes.html').as_uri()
with sync_playwright() as p:
 b=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'),args=['--no-sandbox'])
 for w,h in ((320,568),(390,844)):
  page=b.new_page(viewport={'width':w,'height':h},is_mobile=True,has_touch=True)
  errs=[];page.on('pageerror',lambda e:errs.append(str(e)))
  ans=lambda x:page.locator('[data-choice='+x+']')
  stat=page.locator('#shape-feedback')
  button=page.locator('#shape-next')
  def correct():expect(stat).to_have_attribute('data-outcome','correct');expect(button).to_be_visible()
  def retry():expect(stat).to_have_attribute('data-outcome','retry');expect(button).to_be_hidden()
  def next_step():button.tap()
  check=lambda:page.locator('#shape-check').tap()
  page.goto(url+'#advanced')
  expect(page.locator('#step-heading')).to_have_text('尖朝下也是三角形嗎？')
  expect(ans('up').locator('polygon')).to_have_count(1)
  expect(ans('down').locator('polygon')).to_have_count(1)
  expect(ans('open').locator('polygon')).to_have_count(0)
  expect(ans('open').locator('polyline')).to_have_count(1)
  expect(ans('open').locator('polyline')).to_have_attribute('fill','none')
  for v in ('up','down','open','four'):
   box=ans(v).bounding_box();assert box['width']>=44 and box['height']>=44
  for a in ('up','open'):ans(a).tap()
  check();retry()
  ans('open').focus();page.keyboard.press('Space');ans('down').tap();check();correct();next_step()
  expect(ans('yes')).to_be_hidden()
  before=page.locator('.scene polygon').get_attribute('points')
  page.locator('#shape-rotate').tap()
  expect(page.locator('.scene polygon')).to_have_attribute('transform','rotate(45 50 50)')
  expect(page.locator('.scene polygon')).to_have_attribute('points',before)
  ans('no').tap();retry();ans('yes').tap();correct();next_step()
  expect(page.locator('[data-face-trace]')).to_have_count(0)
  expect(page.locator('[data-face-top]')).to_have_count(0)
  ans('cube').tap();retry();expect(page.locator('[data-face-trace]')).to_have_count(0)
  ans('square').tap();correct();expect(page.locator('[data-face-trace]')).to_have_count(1)
  expect(page.locator('[data-face-top]')).to_have_attribute('height','54')
  expect(page.locator('[data-face-top]')).to_have_attribute('width','54')
  expect(page.locator('.top-view')).to_contain_text('從上面看紙上的圖');next_step()
  ans('no').tap();retry();ans('yes').tap();correct()
  page.goto(url+'#challenge')
  expect(page.locator('#step-heading')).to_have_text('先找條件')
  ans('screen').tap();retry();ans('corners').tap();correct();next_step()
  def raw(elt,sel='polygon'):
   return [tuple(map(float,v.split(','))) for v in elt.locator(sel).get_attribute('points').split()]
  def deltas(pts):
   return [(b[0]-a[0],b[1]-a[1]) for a,b in zip(pts,pts[1:]+pts[:1])]
  for k in ('flat','rotated','slanted'):
   vs=deltas(raw(ans(k)));lens=[math.hypot(*v) for v in vs]
   assert all(abs(x-45)<1e-4 for x in lens),(k,lens)
   dots=[abs(v[0]*r[0]+v[1]*r[1]) for v,r in zip(vs,vs[1:]+vs[:1])]
   assert (max(dots)<1e-3)==(k!='slanted'),(k,dots)
  ans('slanted').tap();ans('flat').tap();check();retry()
  ans('slanted').tap();ans('rotated').focus();page.keyboard.press('Enter');check();correct();next_step()
  vs=deltas(raw(ans('rhombus')))
  assert all(math.hypot(*v)==50 for v in vs) and abs(vs[0][0]*vs[1][0]+vs[0][1]*vs[1][1])>0
  ans('triangle').tap();retry();ans('square').tap();retry();ans('rhombus').tap();correct();next_step()
  expect(page.locator('#exercise')).to_contain_text('其中一個角和書角對不上')
  ans('same').tap();retry();ans('no').tap();correct()
  assert page.evaluate('document.documentElement.scrollWidth===innerWidth')
  assert not errs,errs
  print(f'PASS {w}x{h}: direct hash, 8 instructional/check steps, wrong→right, keyboard + touch, equal-length and right-angle SVG geometry, rotation same points, face trace gated')
 b.close()
