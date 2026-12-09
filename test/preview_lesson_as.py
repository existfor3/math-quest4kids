import json
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from os import environ
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright, expect

BUILD=Path(__file__).resolve().parents[1]/'trial'/'bank-samples'
SHOTS=Path(environ.get('MQ_AS_EVIDENCE','/tmp/mq-as-evidence'))
SHOTS.mkdir(exist_ok=True)
class Quiet(SimpleHTTPRequestHandler):
 def log_message(self,*args): pass
server=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=BUILD))
Thread(target=server.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{server.server_port}/as.html'

def note(p,title):
 expect(p.locator('#step-title')).to_have_text(title)
 assert p.locator('#step-title').is_visible()

def pick(p,value):
 p.locator(f'.choice-row:has(input[value="{value}"])').tap()

def submit(p,ok):
 p.get_by_role('button',name='確認答案').tap()
 f=p.locator('#feedback')
 expect(f).not_to_be_empty()
 if ok:
  expect(f).to_have_class('status pass')
  expect(p.locator('#next')).to_be_focused()
 else:
  expect(f).to_have_class('status')
  expect(p.locator('#next')).to_have_count(0)

def next_(p): p.locator('#next').tap()

def shot(p,w,name): p.screenshot(path=SHOTS/f'{w}-{name}.png',full_page=True)
reports=[]
try:
 with sync_playwright() as m:
  browser=m.chromium.launch(executable_path=environ.get('CHROMIUM_PATH'))
  for w,h in ((320,568),(390,844)):
   ctx=browser.new_context(viewport={'width':w,'height':h},is_mobile=True,has_touch=True)
   p=ctx.new_page();p.set_default_timeout(7000)
   errors=[]; external=[]; failed=[]
   p.on('pageerror',lambda e:errors.append(str(e)))
   p.on('request',lambda r: external.append(r.url) if not r.url.startswith(url) else None)
   p.on('requestfailed',lambda r: failed.append(r.url))
   assert p.goto(url+'#advanced',wait_until='domcontentloaded').ok
   note(p,'原來有多少？')
   assert p.locator('.diagram svg').get_attribute('aria-label').startswith('整條括線')
   assert '7 顆' not in p.locator('.diagram').inner_text()
   unknown=float(p.locator('.diagram .unknown').get_attribute('width'))
   added=float(p.locator('.diagram .piece').get_attribute('width'))
   assert abs(added/(unknown+added)-4/11)<.003
   assert p.evaluate('document.documentElement.scrollWidth')==w
   assert p.locator('[data-tier=advanced]').get_attribute('aria-current')=='true'
   shot(p,w,'advanced-entry')
   submit(p,False);expect(p.locator('#feedback')).to_contain_text('先填')
   p.fill('#answer','11');submit(p,False);expect(p.locator('#answer')).to_have_value('11')
   p.locator('#hint').tap();expect(p.locator('#hint-text')).to_be_visible()
   p.fill('#answer','７顆');submit(p,True);next_(p)
   note(p,'拿走多少？')
   retained=float(p.locator('.diagram .whole').get_attribute('height'))
   departed=float(p.locator('.diagram .unknown').get_attribute('height'))
   assert retained/(retained+departed)==8/12
   shot(p,w,'advanced-vertical')
   p.fill('#answer','4')
   p.locator('[data-tier=challenge]').tap()
   note(p,'先排事情順序')
   p.locator('[data-tier=advanced]').tap()
   note(p,'拿走多少？');expect(p.locator('#answer')).to_have_value('4')
   submit(p,True);next_(p);note(p,'聽到「多」就加嗎？');shot(p,w,'advanced-compare')
   total=float(p.locator('.diagram .whole').get_attribute('width'))
   extra=float(p.locator('.diagram .piece').get_attribute('width'))
   short=float(p.locator('.diagram .unknown').get_attribute('width'))
   assert abs(extra/total-5/13)<.003 and total-extra==short
   pick(p,'plus');submit(p,False);expect(p.locator('input[value=plus]')).to_be_checked()
   # Arrow + Space work with native radios, including after a retry.
   radio=p.locator('input[value=minus]');radio.focus();radio.press('Space');expect(radio).to_be_checked()
   p.get_by_role('button',name='確認答案').focus();p.keyboard.press('Enter')
   expect(p.locator('#feedback')).to_have_class('status pass')
   next_(p);note(p,'自己驗證')
   p.fill('#answer','8張');submit(p,False)
   p.fill('#answer','8');submit(p,True);next_(p);note(p,'完成進階！')
   p.locator('[data-tier=challenge]').tap();note(p,'先排事情順序')
   shot(p,w,'challenge-entry')
   pick(p,'bothminus');submit(p,False);pick(p,'minusplus');submit(p,True)
   next_(p);note(p,'現在還有幾本？')
   assert p.locator('.diagram svg rect').count()==11
   p.fill('#answer','11');submit(p,True);next_(p);note(p,'倒回去看');shot(p,w,'challenge-inverse')
   assert '拿掉' not in p.locator('.diagram').inner_text()
   assert '還原' not in p.locator('.diagram').inner_text()
   pick(p,'forwardagain');submit(p,False);expect(p.locator('#feedback')).to_contain_text('中間')
   pick(p,'inverse');submit(p,True);next_(p);note(p,'自己驗證')
   pick(p,'reordered');submit(p,False);expect(p.locator('#feedback')).to_contain_text('順序')
   pick(p,'inverse');submit(p,True);next_(p);note(p,'完成挑戰！')
   p.locator('[data-tier=advanced]').tap();note(p,'完成進階！')
   p.locator('#reset').tap();note(p,'原來有多少？')
   p.locator('[data-tier=challenge]').tap();note(p,'完成挑戰！')
   # A fresh document opened directly via the challenge hash must not start at advanced.
   assert p.goto(url+'?direct=1#challenge',wait_until='domcontentloaded').ok
   note(p,'先排事情順序')
   assert p.locator('[data-tier=challenge]').get_attribute('aria-current')=='true'
   assert p.evaluate('document.documentElement.scrollWidth')==w
   assert p.locator('nav a').first.bounding_box()['height']>=44
   assert p.locator('.choice-row').first.bounding_box()['height']>=44
   assert not errors and not external and not failed, (errors,external,failed)
   reports.append({'viewport':[w,h],'stepsPassed':8,'wrongAndCorrectBranches':True,'actualNumbersInDiagrams':True,'svgBarProportions':True,'cjk/fullwidthInputAccepted':True,'wrongUnitRejected':True,'nativeKeyboardRadioAndEnter':True,'touchActions':True,'directChallengeHash':True,'isolatedTierStatesAndReset':True,'noPageErrors':True,'noExternalRequests':True,'noHorizontalOverflow':True})
   ctx.close()
  browser.close()
finally:
 server.shutdown()
out={'source':'as.html (isolated local HTTP)','runs':reports}
(SHOTS/'report.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(out,ensure_ascii=False))
