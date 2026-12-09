"""Mobile browser regression for the generated preview's disposable test accounts."""
import argparse
import asyncio
import os
from urllib.parse import urljoin

from playwright.async_api import async_playwright, expect


async def run(url):
    fixture_url = urljoin(url, '?test-accounts=1')
    async with async_playwright() as p:
        browser = await p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None)

        async def new_page():
            page = await browser.new_page(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
            errors = []
            page.on('pageerror', lambda e: errors.append(str(e)))
            await page.route('**/*', lambda r: r.abort() if r.request.resource_type in ('image','font','stylesheet') else r.continue_())
            return page, errors

        async def login(page,name,register=False):
            if register:
                await page.locator('[data-tab=reg]').tap()
                await page.select_option('#f-gender','boy')
                await page.fill('#f-pin','1234')
            await page.fill('#f-name',name)
            await page.fill('#f-pw','1234')
            await page.locator('[data-act=' + ('register' if register else 'login')+']').tap()
            await page.wait_for_function("view.name === 'pet' || view.name === 'map'")
            if await page.evaluate("view.name === 'pet'"):
                await page.locator('[data-pet=shiba]').tap()
            await page.wait_for_function("view.name === 'map'")

        async def levels(page, island):
            await page.locator(f'[data-island={island}]').tap()
            await page.wait_for_function("view.name === 'levels'")

        for name in ('boy','girl'):
            page, errors = await new_page()
            await page.goto(fixture_url,wait_until='domcontentloaded')
            await login(page,name)
            assert await page.evaluate("S.previewUnlimited && Object.keys(S.progress).length===0 && S.coins===100000")
            total = await page.evaluate("""() => {
              const counts = [];
              for (const island of C.concepts) {
                go('map',{land:island.land});
                document.querySelector('[data-island='+island.id+']').click();
                counts.push(document.querySelectorAll('button[data-level]:not([disabled])').length);
              }
              go('map',{land:1});
              return {islands:counts.length, levels:counts.reduce((a,b)=>a+b,0)};
            }""")
            assert total == {'islands':23,'levels':97}, total
            await levels(page,'pv')
            await expect(page.locator('[data-level=pv7]')).to_be_enabled()

            async def operate(level, do_finish=True):
                await page.locator(f'[data-level={level}]').tap()
                await page.wait_for_function("view.name === 'play'")
                if not do_finish:
                    return
                while await page.evaluate("view.name === 'play' && view.P.i < view.P.qs.length"):
                    options = await page.evaluate("""() => {const q=view.P.qs[view.P.i]; return {multi:!!q.multi,
                      indexes:q.opts.map((o,i)=>o.ok?i:-1).filter(i=>i>=0)};}""")
                    for i in options['indexes']:
                        await page.locator(f'[data-opt="{i}"]').tap()
                    if options['multi']:
                        await page.locator('[data-act=submitMulti]').tap()
                    await page.locator('[data-act=next]').tap()
                await page.wait_for_function("view.name === 'result'")
                assert await page.evaluate("view.R.stars===3")

            await operate('pv7',do_finish=name=='boy')
            if name=='boy':
                for level in ('pv1','pv2','pv3','pv4'):
                    await page.locator('[data-go=map]').tap()
                    await levels(page,'pv')
                    await operate(level)
                assert await page.evaluate("S.todayNew===5 && S.todayCoins===120 && view.R.coinsEarned===0 && S.coins===100120")
                await page.goto(url,wait_until='domcontentloaded')
                await page.wait_for_function("view.name==='map'")
                assert await page.evaluate("!S.previewUnlimited && S.todayNew===5 && S.coins===100120")
                await levels(page,'pv')
                await expect(page.locator('[data-level=pv5]')).to_contain_text('明天開')
                await expect(page.locator('[data-level=pv6]')).to_have_count(0)
            assert not errors, errors
            print(name,'PASS: 23 islands / 97 levels and direct pv7 entry',flush=True)
            await page.close()

        page, errors = await new_page()
        await page.goto(url,wait_until='domcontentloaded')
        await login(page,'boy',register=True)
        await page.goto(fixture_url,wait_until='domcontentloaded')
        await page.wait_for_function("view.name==='map'")
        assert await page.evaluate("!S.previewUnlimited && S.coins===0 && S.pet==='shiba'")
        await levels(page,'pv')
        await expect(page.locator('[data-level=pv1]')).to_have_count(1)
        await expect(page.locator('[data-level=pv2]')).to_have_count(0)
        assert not errors, errors
        print('PASS: preexisting unmarked boy with exact same login credentials not promoted',flush=True)
        await browser.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--url',default='http://127.0.0.1:7401/')
    asyncio.run(run(parser.parse_args().url))
