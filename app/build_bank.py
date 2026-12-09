"""把 bank.txt 轉成 Content.gs 裡的資料（放在 BANK 標記之間）。"""
import json, re, sys
src = open('bank.txt', encoding='utf-8').read().splitlines()
mis, levels, qs = {}, [], []
cur = None
def flush():
    if cur: qs.append(cur)
for ln in src:
    if not ln.strip() or ln.startswith('# '): continue
    if ln.startswith('#M '):
        c, n, e, t = ln[3:].split('|'); mis[c] = {'name': n, 'example': e, 'tip': t}
    elif ln.startswith('#L '):
        i, c, n, name, stage = ln[3:].split('|'); levels.append({'id': i, 'concept': c, 'n': int(n), 'name': name, 'stage': stage})
    elif ln.startswith('Q '):
        flush(); i, lv, stem = ln[2:].split('|', 2); cur = {'id': i, 'level': lv, 'stem': stem, 'opts': []}
    elif ln.startswith('+ '): cur['opts'].append({'t': ln[2:], 'ok': True, 'm': ''})
    elif ln.startswith('- '):
        t, _, m = ln[2:].partition('|'); cur['opts'].append({'t': t, 'ok': False, 'm': m})
    elif ln.startswith('H '): cur['hint'] = ln[2:]
    elif ln.startswith('S '): cur['scene'] = json.loads(ln[2:])
    elif ln.startswith('#'): continue
    else: sys.exit('看不懂這一行：' + ln)
flush()
# 檢查
lvids = {l['id'] for l in levels}
ids = [q['id'] for q in qs]
assert len(ids) == len(set(ids)), 'duplicate id'
for q in qs:
    assert q['level'] in lvids, q['id']
    assert sum(o['ok'] for o in q['opts']) == 1, q['id']
    assert 'hint' in q, q['id']
    assert len(set(o['t'] for o in q['opts'])) == len(q['opts']), ('dup opt', q['id'])
for l in levels:
    n = sum(q['level'] == l['id'] for q in qs)
    assert n == 6, (l['id'], n)
codes = set(mis)
used = {o['m'] for q in qs for o in q['opts'] if o['m']}
print('levels', len(levels), 'questions', len(qs), 'new codes', len(mis), 'codes used but not defined here:', sorted(used - codes))
js = ('/* BANK-START：由 bank.txt 自動產生，請改 bank.txt 再執行 build_bank.py */\n'
      'Object.assign(MISCONCEPTIONS, ' + json.dumps(mis, ensure_ascii=False, indent=0) + ');\n'
      'LEVELS = LEVELS.concat(' + json.dumps(levels, ensure_ascii=False, indent=0) + ');\n'
      'QUESTIONS = QUESTIONS.concat(' + json.dumps(qs, ensure_ascii=False, indent=0) + ');\n'
      '/* BANK-END */\n')
c = open('Content.gs', encoding='utf-8').read()
if '/* BANK-START' in c:
    c = re.sub(r'/\* BANK-START.*?/\* BANK-END \*/\n', lambda m: js, c, flags=re.S)
else:
    k = c.index('/**\n * 商城')
    c = c[:k] + js + '\n' + c[k:]
open('Content.gs', 'w', encoding='utf-8').write(c)
