from playwright.sync_api import sync_playwright
from urllib.parse import urlsplit, parse_qs
import os,re
base=os.getenv('MQ_BETA_BASE','http://127.0.0.1:7389/').rstrip('/')+'/'
with sync_playwright() as p:
 b=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None,args=['--mute-audio'])
 c=b.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
 c.route('**/*',lambda r:r.abort() if r.request.resource_type in ('image','font','media') else r.continue_())
 page=c.new_page(); js_errors=[];page.on('pageerror',lambda e:js_errors.append(str(e)))
 page.goto(base+'beta/',wait_until='domcontentloaded');page.locator('#island-grid h3').first.wait_for()
 lessonlinks=[];gamelinks=[];practices={}
 expected={
   ('dv','基礎'):'/bank-samples/#remainder',('dv','進階'):'/bank-samples/remainder.html#int',('dv','挑戰'):'/bank-samples/remainder.html#chal',
   ('fr','基礎'):'/bank-samples/paper.html#basic',('fr','進階'):'/bank-samples/#fraction',('fr','挑戰'):'/bank-samples/paper.html#challenge',
   ('fm','基礎'):'/bank-samples/sky.html#factor',('f2','進階'):'/bank-samples/sky.html#fraction',('rt','基礎'):'/bank-samples/sky.html#ratio',
   ('vl','基礎'):'/bank-samples/#altitude',('vl','進階'):'/bank-samples/altitude.html#v2',('vl','挑戰'):'/bank-samples/altitude.html#v3',
 }
 for region in ['earth','sea','sky']:
  page.locator('[data-zone='+region+']').tap()
  lessonlinks.extend(page.locator('#island-grid a[href*="lessons/#"]').evaluate_all('xs=>xs.map(x=>x.href)'))
  for a,stage,href in page.locator('#island-grid a[data-practice]').evaluate_all(
      "xs=>xs.map(x=>[x.closest('[data-island]').dataset.island,x.closest('[data-tier]').dataset.tier,x.href])"):
   assert (a,stage) not in practices
   practices[(a,stage)]=href
  if region=='sky':
   assert page.locator('[data-island="f2"] [data-tier="進階"]').get_attribute('data-playable')=='false'
   assert '整階待補' in page.locator('[data-island="vl"] [data-tier="挑戰"] .state').inner_text()
  gamelinks.extend(page.locator('#island-grid a[href*="&island="]').evaluate_all('xs=>xs.map(x=>x.href)'))
 samplelinks=page.locator('.sample-list a').evaluate_all('xs=>xs.map(x=>x.href)')
 assert {k:(v.removeprefix(base.rstrip('/'))) for k,v in practices.items()}==expected,practices
 assert set(practices.values())==set(samplelinks)
 assert page.locator('#practice-count').inner_text()=='12 道已審練習'
 assert len(set(lessonlinks))==39 and len(set(gamelinks))==23 and len(set(samplelinks))==12,(len(lessonlinks),len(gamelinks),len(samplelinks))
 for island,filename,heading,nav_current in [
     ('as','as.html','#step-title','true'),
     ('ms','measurement.html',None,'page'),
     ('sh','shapes.html','#step-heading','page'),
 ]:
  page.goto(base+'beta/#island-'+island,wait_until='domcontentloaded')
  page.locator('#island-'+island).wait_for()
  for label,fragment in [('進階','advanced'),('挑戰','challenge')]:
   tier=page.locator('[data-island="'+island+'"] [data-tier="'+label+'"]')
   assert tier.get_attribute('data-trial-lesson')=='true'
   assert tier.locator('a[data-trial-link]').get_attribute('href')=='../bank-samples/'+filename+'#'+fragment
   link=tier.locator('a[data-trial-link]').evaluate('a=>a.href')
   temp=c.new_page()
   temp.goto(link,wait_until='domcontentloaded')
   assert temp.locator(heading or '#'+fragment).is_visible(),link
   assert temp.locator('a[href="#'+fragment+'"]').get_attribute('aria-current')==nav_current,link
   temp.close()
 page.goto(base+'beta/#island-vl',wait_until='domcontentloaded')
 page.locator('#island-vl').wait_for()
 assert page.locator('[data-zone=sky]').get_attribute('aria-pressed')=='true'
 assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
 sample=c.new_page()
 for url in samplelinks:
  sample.goto(url,wait_until='domcontentloaded');ref=urlsplit(url).fragment
  control=sample.locator('button[data-view="'+ref+'"]')
  if control.count(): assert control.get_attribute('aria-pressed')=='true',url
  assert sample.locator('#'+ref).is_visible(),url
 for url in lessonlinks:
  sample.goto(url,wait_until='domcontentloaded');ref=urlsplit(url).fragment
  assert sample.evaluate('active')==ref,url
  assert sample.locator('#step-title').is_visible(),url
 sample.close()
 # Bring a fixture through the normal login and pet picker before the deep link is allowed.
 page.goto(gamelinks[0],wait_until='domcontentloaded')
 page.wait_for_function("view.name==='login'")
 page.fill('#f-name','boy');page.fill('#f-pw','1234');page.locator('[data-act=login]').tap()
 page.wait_for_function("view.name==='pet'")
 page.locator('[data-pet=shiba]').tap()
 page.wait_for_function("view.name==='levels'")
 assert page.evaluate('view.concept')==parse_qs(urlsplit(gamelinks[0]).query)['island'][0]
 for url in gamelinks:
  page.goto(url,wait_until='domcontentloaded')
  page.wait_for_function("view.name==='levels'")
  assert page.evaluate("S.previewUnlimited && view.concept===new URL(location.href).searchParams.get('island')"),url
 assert not js_errors,js_errors
 page.goto(base+'?test-accounts=1&island=not-a-real-island',wait_until='domcontentloaded')
 page.wait_for_function("view.name==='map'")
 page.goto(base+'?island=fr',wait_until='domcontentloaded')
 page.wait_for_function("view.name==='map'")
 assert not page.evaluate('S.previewUnlimited')
 print('PASS: 23 login-gated fixture game entries, 39 exact lesson chapters, 12 selected samples, no bad or nonfixture route',flush=True)
 b.close()
