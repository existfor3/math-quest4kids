import asyncio, json, sys
from playwright.async_api import async_playwright

ROOT = 'file:///home/claude/test/index.html'

async def answer_level(page, wrong_first=False):
    """Answer all questions in the current level. Returns number answered."""
    n = 0
    while True:
        if await page.locator('[data-act=next]').count() == 0 and await page.locator('.opt').count() == 0:
            break
        P = await page.evaluate("view.name==='play' ? (function(){var q=view.P.qs[view.P.i];return {multi:!!q.multi, ok:q.opts.map(function(o){return o.ok})}})() : null")
        if not P: break
        if P['multi']:
            if wrong_first:
                await page.locator('.opt').nth(P['ok'].index(False) if False in P['ok'] else 0).click()
                await page.click('[data-act=submitMulti]')
            for i, ok in enumerate(P['ok']):
                if ok: await page.locator('.opt').nth(i).click()
            await page.click('[data-act=submitMulti]')
        else:
            if wrong_first:
                await page.locator('.opt').nth(P['ok'].index(False)).click()
            if await page.locator('[data-act=next]').count() == 0:
                await page.locator('.opt').nth(P['ok'].index(True)).click()
        await page.click('[data-act=next]')
        n += 1
        await page.wait_for_timeout(60)
    return n

async def main():
    errors = []
    async with async_playwright() as p:
        b = await p.chromium.launch()
        page = await b.new_page(viewport={'width': 390, 'height': 844})
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('console', lambda m: m.type == 'error' and 'net::' not in m.text and 'Failed to load resource' not in m.text and errors.append(m.text))
        await page.goto(ROOT); await page.wait_for_timeout(300)
        # 註冊
        await page.click('[data-tab=reg]')
        await page.fill('#f-name', '小美'); await page.fill('#f-pw', 'abcd'); await page.fill('#f-pin', '1234')
        await page.click('[data-act=register]'); await page.wait_for_timeout(200)
        assert await page.evaluate('view.name') == 'pet', 'should go to pet'
        await page.click('[data-pet=fox]'); await page.wait_for_timeout(200)
        assert await page.evaluate('view.name') == 'map'
        await page.screenshot(path='/home/claude/test/s1-map.png', full_page=False)
        # 鎖住的島
        # 第 1 關，全對
        await page.click('[data-island=eq]'); await page.wait_for_timeout(100)
        await page.click('[data-level=eq1]'); await page.wait_for_timeout(100)
        await page.screenshot(path='/home/claude/test/s2-q.png')
        n = await answer_level(page)
        await page.wait_for_timeout(200)
        r = await page.evaluate('view.R'); print('L1 result', n, r)
        assert r['stars'] == 3 and r['coinsEarned'] == 30
        await page.screenshot(path='/home/claude/test/s3-result.png')
        # 重玩第 1 關（樣板題會換數字），不應再給金幣
        await page.evaluate("go('levels',{concept:view.concept||'eq'})"); await page.wait_for_timeout(100)
        await page.click('[data-level=eq1]'); await page.wait_for_timeout(100)
        stems = await page.evaluate('view.P.qs.map(function(q){return q.stem+(q.variant?" [變]":"")})'); print('\n'.join(stems))
        await answer_level(page); await page.wait_for_timeout(200)
        r = await page.evaluate('view.R'); print('L1 replay', r); assert r['coinsEarned'] == 0
        # 第 2 關，每題先錯一次 → 1 星，10 金幣，產生複習
        await page.evaluate("go('levels',{concept:view.concept||'eq'})"); await page.wait_for_timeout(100)
        await page.click('[data-level=eq2]'); await page.wait_for_timeout(100)
        await answer_level(page, wrong_first=True); await page.wait_for_timeout(200)
        r = await page.evaluate('view.R'); print('L2 wrong-first', r); assert r['stars'] == 1 and r['coinsEarned'] == 10
        st = await page.evaluate('S'); print('coins', st['coins'], 'due', st['dueReviews'])
        # 剩下 5 關全對
        for lv in ['eq3', 'eq4', 'eq5', 'eq6', 'eq7']:
            await page.evaluate("go('levels',{concept:view.concept||'eq'})"); await page.wait_for_timeout(100)
            if lv == 'eq5':
                q = await page.evaluate("[S.todayNew, S.dailyNew, document.querySelector('.quota').textContent]"); print('quota', q)
                assert q[0] == 4
                await page.click('[data-level=eq1]'); await page.wait_for_timeout(100)
                assert await page.evaluate("view.name") == 'play', 'replay should work'
                await answer_level(page); await page.wait_for_timeout(200)
                await page.evaluate("go('levels',{concept:'eq'})"); await page.wait_for_timeout(100)
                await page.screenshot(path='/home/claude/test/s-quota.png')
                await page.click('[data-level=eq5]'); await page.wait_for_timeout(100)
                assert await page.evaluate("view.name") == 'levels', 'new level should be blocked'
                r = await page.evaluate("call('finishLevel',{levelId:'eq5',stars:3,attempts:[]}).then(function(){return 'ok'}).catch(function(e){return String(e.message||e)})"); print('backend block ->', r)
                assert '明天' in r
                await page.evaluate("DAILY_NEW_LEVELS=999; S.dailyNew=999")
            await page.click(f'[data-level={lv}]'); await page.wait_for_timeout(100)
            await answer_level(page); await page.wait_for_timeout(200)
        r = await page.evaluate('view.R'); print('L7', r); assert r['conceptDone']
        await page.evaluate("DAILY_COIN_CAP=99999")
        allc = await page.evaluate("C.concepts.filter(function(c){return c.id!=='eq'}).map(function(c){return [c.id, levelsOf(c.id).map(function(l){return l.id})]})")
        for c, lvs in allc:
            for lid in lvs:
                await page.evaluate(f"go('levels',{{concept:'{c}'}})"); await page.wait_for_timeout(60)
                await page.click(f'[data-level={lid}]'); await page.wait_for_timeout(60)
                await answer_level(page); await page.wait_for_timeout(150)
            r = await page.evaluate('view.R'); print(c, r); assert r['conceptDone']
        st = await page.evaluate('S'); print('coins', st['coins'], 'conceptsDone', st['conceptsDone'], 'petStage', st['petStage'], 'today', st['todayCoins'])
        # 讓複習到期（把 due 改成今天）再做複習
        await page.evaluate("""(function(){var sh=MOCK_BOOK.users;var row=sh.data[1];var s=JSON.parse(row[7]);s.reviews.forEach(function(r){r.due='2000-01-01'});row[7]=JSON.stringify(s);})()""")
        await page.evaluate("call('state').then(function(st){S=st;go('map')})"); await page.wait_for_timeout(200)
        due = await page.evaluate('S.dueReviews'); print('due now', due)
        await page.click('[data-go=review]'); await page.wait_for_timeout(100)
        await answer_level(page); await page.wait_for_timeout(200)
        r = await page.evaluate('view.R'); print('review', r)
        st = await page.evaluate('S'); print('coins after review', st['coins'], 'today', st['todayCoins'], 'due', st['dueReviews'])
        # 商城：買蝴蝶結、天使翅膀(買不起?)、地毯
        await page.click('[data-go=map]'); await page.wait_for_timeout(100)
        await page.click('.nav [data-go=shop]'); await page.wait_for_timeout(100)
        await page.click('[data-buy=bow]'); await page.wait_for_timeout(150)
        await page.click('[data-tab=home]'); await page.wait_for_timeout(50)
        await page.click('[data-buy=rug]'); await page.wait_for_timeout(150)
        await page.click('[data-tab=back]'); await page.wait_for_timeout(50)
        await page.screenshot(path='/home/claude/test/s4-shop.png')
        st = await page.evaluate('S'); print('owned', st['owned'], 'coins', st['coins'])
        # 換裝
        await page.click('.nav [data-go=dress]'); await page.wait_for_timeout(100)
        await page.click('[data-look=head][data-val=bow]'); await page.click('[data-look=face][data-val=wink]'); await page.click('[data-look=skin][data-val="1"]')
        await page.click('[data-act=saveLook]'); await page.wait_for_timeout(150)
        st = await page.evaluate('S.look'); print('look', st); assert st['head'] == 'bow' and st['skin'] == 1
        # 偷改：裝備沒買的東西 → 後端應擋
        res = await page.evaluate("call('setLook',{look:{gender:'girl',hair:'bob',head:'crown',back:'angel',outfit:'dress'}}).then(function(s){return s.look})")
        print('cheat look ->', res); assert res['head'] == 'none' and res['back'] == 'none' and res['outfit'] == 'tee'
        # 小屋
        await page.click('.nav [data-go=house]'); await page.wait_for_timeout(100)
        await page.click('.tabs [data-area=room]'); await page.wait_for_timeout(100)
        await page.click('[data-furn=rug]'); await page.wait_for_timeout(150)
        print('house', await page.evaluate('S.house'))
        # 第二個孩子 → 看朋友、按讚
        await page.evaluate("store('mq_token',null)"); await page.click('.nav [data-go=map]'); await page.click('[data-act=logout]'); await page.wait_for_timeout(100)
        await page.click('[data-tab=reg]')
        await page.fill('#f-name', '小明'); await page.fill('#f-pw', 'qwer'); await page.select_option('#f-gender', 'boy'); await page.fill('#f-pin', '5678')
        await page.click('[data-act=register]'); await page.wait_for_timeout(200)
        await page.click('[data-pet=dragon]'); await page.wait_for_timeout(100)
        await page.click('.nav [data-go=friends]'); await page.wait_for_timeout(300)
        await page.click('[data-friend="0"]'); await page.wait_for_timeout(100)
        await page.click('[data-like]'); await page.wait_for_timeout(150)
        lk = await page.evaluate("call('like',{toId:view.friend.id}).then(function(){return call('friends')})")
        print('friends', [(f['nickname'], f['likes'], f['likedToday']) for f in lk]); assert lk[0]['likes'] == 1
        # 重複名字、錯密碼
        e1 = await page.evaluate("call('register',{nickname:'小美',password:'xxxx',parentPin:'1111'}).then(function(){return 'no'},function(e){return e.message})"); print('dup', e1)
        e2 = await page.evaluate("call('login',{nickname:'小美',password:'wrong'}).then(function(){return 'no'},function(e){return e.message})"); print('badpw', e2)
        # 家長
        await page.click('.nav [data-go=map]'); await page.click('[data-act=logout]'); await page.wait_for_timeout(100)
        await page.click('[data-tab=parent]')
        await page.fill('#f-name', '小美'); await page.fill('#f-pin', '1234'); await page.click('[data-act=parentLogin]'); await page.wait_for_timeout(200)
        R = await page.evaluate('view.R'); print('report top', R['top'], 'answered', R['answered'], 'rate', R['correctRate'])
        await page.fill('#r-text', '週末去公園'); await page.click('[data-act=addReward]'); await page.wait_for_timeout(150)
        await page.screenshot(path='/home/claude/test/s5-parent.png', full_page=True)
        e3 = await page.evaluate("call('parentLogin',{nickname:'小美',parentPin:'0000'}).then(function(){return 'no'},function(e){return e.message})"); print('badpin', e3)
        print('ERRORS', errors)
        await b.close()

asyncio.run(main())
