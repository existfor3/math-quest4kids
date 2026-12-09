"""Distinguish picking positions from changing quantity in the teaching preview."""
import asyncio
import os
import sys
from playwright.async_api import async_playwright, expect

async def check(browser, url, width):
    page = await browser.new_page(viewport={"width": width, "height": 830},
                                  is_mobile=width < 500, has_touch=True)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    base = url.split('#')[0]
    await page.goto(base + '#balance')
    add = page.get_by_role('button', name='加 1 枚方片')
    undo = page.get_by_role('button', name='拿回 1 枚')
    advance = page.locator('[data-act="advance"]')
    await expect(page.locator('[data-mark]')).to_have_count(0)
    await expect(undo).to_have_attribute('aria-disabled', 'true')
    await add.tap()
    await expect(page.locator('.diagram svg')).to_have_attribute('aria-label', '左盤：圓片 5 枚，方片 1 枚；右盤：圓片 4 枚，方片 1 枚')
    await advance.tap()
    await expect(page.locator('.result.err')).not_to_be_empty()
    await add.focus()
    await add.press('Enter')
    await add.press('Space')
    await expect(page.locator('.note')).to_have_text('已補 3 枚')
    await advance.tap()
    await expect(page.locator('.result.err')).not_to_be_empty()
    await undo.tap()
    await expect(page.locator('.note')).to_have_text('已補 2 枚')
    await advance.tap()
    await expect(page.locator('.result.ok')).to_contain_text('兩盤各有 6 枚')
    await advance.tap()
    await page.get_by_role('button', name='圓片不一樣多', exact=True).tap()
    await advance.tap()
    await advance.tap()
    await page.get_by_role('button', name='交換兩整盤').tap()
    await page.get_by_role('button', name='還一樣多', exact=True).tap()
    await advance.tap()
    await advance.tap()
    await expect(page.locator('#step-title')).to_have_text('右盤差幾枚？')
    for _ in range(8):
        await add.tap()
    await expect(add).to_have_attribute('aria-disabled', 'true')
    for _ in range(5):
        await undo.tap()
    await advance.tap()
    await expect(page.locator('.result.ok')).to_contain_text('補進 3 枚')
    await page.goto(base + '#pv')
    await page.reload()
    await advance.tap()
    sticks = page.locator('.sticks button')
    await expect(sticks).to_have_count(13)
    assert not ''.join(await sticks.all_text_contents()).strip()
    for i in range(3, 13):
        await sticks.nth(i).tap()
    await advance.tap()
    await expect(page.locator('.result.ok')).to_contain_text('只改了分組')
    await page.goto(base + '#eq')
    await page.reload()
    await advance.tap()
    cells = page.locator('[data-visual-target]')
    await expect(cells).to_have_count(4)
    await cells.nth(2).tap()
    await cells.nth(0).tap()
    await advance.tap()
    await expect(page.locator('.result.err')).not_to_be_empty()
    await cells.nth(2).focus()
    await cells.nth(2).press('Enter')
    await cells.nth(1).tap()
    await advance.tap()
    await expect(page.locator('.result.ok')).to_contain_text('長度沒有變')
    assert await page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    paper = base.replace('/lessons/', '/bank-samples/paper.html')
    for omitted in range(4):
        await page.goto(paper)
        await page.reload()
        segments = page.locator('[data-seg]')
        await expect(segments).to_have_count(4)
        assert not ''.join(await segments.all_text_contents()).strip()
        for i in range(4):
            if i != omitted:
                await segments.nth(i).tap()
        await expect(page.locator('#picked')).to_have_text('已選 3 段')
        await page.locator('#check-parts').tap()
        await expect(page.locator('#feedback-parts')).to_have_class('note ok')
    assert not errors, errors
    print(f'{width}px: quantities / stock / undo, unnumbered sticks, direct shade and wrong answers OK')
    await page.close()

async def main(url):
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH'))
        await asyncio.gather(*(check(b, url, width) for width in (320, 390, 1024)))
        await b.close()

if __name__ == '__main__':
    asyncio.run(main(sys.argv[1]))
