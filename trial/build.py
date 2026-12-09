"""把 Apps Script 版組成可在 Artifact 裡試玩的單頁：後端在瀏覽器裡跑，資料存在這台裝置。"""
import re, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = ROOT + '/app/'
html = open(APP + 'Index.html', encoding='utf-8').read()
code = open(APP + 'Code.gs', encoding='utf-8').read()
content = open(APP + 'Content.gs', encoding='utf-8').read()
mock = open(ROOT + '/test/gas-mock.js', encoding='utf-8').read()

ISLANDS = {  # 島號: (草地色, 符號)
    1: ('#7CC67A', '10'), 2: ('#8FD3E8', '+ −'), 3: ('#F6B26B', '='), 4: ('#C9A0DC', '× ÷'),
    5: ('#F49AB4', '½'), 6: ('#9FC5E8', 'cm'), 7: ('#FFD966', '△□'),
}

shim = r'''
<script>
/* 試玩版：沒有 Google 試算表，資料存在這台裝置的瀏覽器 */
(function () {
  window.LESSON_PREVIEW_ENABLED = true;
  var KEY = 'mq_trial_book_v1';
  var ISL = %s;
  function islandSVG(n) {
    var c = ISL[n] || ['#ccc', '?'];
    var svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 420 480">' +
      '<defs><linearGradient id="r" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#B98B5E"/><stop offset="1" stop-color="#7A5530"/></linearGradient></defs>' +
      '<path d="M40 250 Q210 520 380 250 Z" fill="url(#r)"/><path d="M120 300 L150 420 L180 310 Z M240 310 L265 400 L290 300 Z" fill="#8A6440" opacity=".6"/>' +
      '<ellipse cx="210" cy="250" rx="175" ry="62" fill="' + c[0] + '" stroke="#2E3A59" stroke-opacity=".25" stroke-width="4"/>' +
      '<ellipse cx="190" cy="236" rx="120" ry="30" fill="#fff" opacity=".25"/>' +
      '<circle cx="90" cy="215" r="26" fill="#5BA65A"/><circle cx="110" cy="200" r="20" fill="#6DBF6B"/><rect x="96" y="222" width="8" height="26" fill="#7A5530"/>' +
      '<rect x="150" y="105" width="150" height="130" rx="28" fill="#fff" stroke="#2E3A59" stroke-width="6"/>' +
      '<text x="225" y="196" font-family="Fredoka, sans-serif" font-weight="700" font-size="' + (c[1].length > 2 ? 56 : 76) + '" text-anchor="middle" fill="#2E3A59">' + c[1] + '</text>' +
      '</svg>';
    return 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg);
  }
  window.ASSET_OVERRIDE = function (name) {
    return 'v1/' + name + '.webp';
  };
  var saved = null;
  try { saved = JSON.parse(localStorage.getItem(KEY) || 'null'); } catch (e) {}
  if (saved) Object.keys(saved).forEach(function (n) {
    var sh = SpreadsheetApp.getActiveSpreadsheet().insertSheet(n); sh.data = saved[n];
  });
  var fixtureMode = new URLSearchParams(window.location.search).get('test-accounts') === '1';
  window.trialUnlimitedForUser_ = function (u, state) {
    return fixtureMode && state.previewFixtureV1 === true &&
      (u.nickname === 'boy' || u.nickname === 'girl') && u.gender === u.nickname &&
      rows_('users').filter(function (row) { return row.id === u.id; }).length === 1;
  };
  var raw = window.MOCK_API;
  function saveTrialBook() {
    try { var o = {}; Object.keys(MOCK_BOOK).forEach(function (n) { o[n] = MOCK_BOOK[n].data; }); localStorage.setItem(KEY, JSON.stringify(o)); return true; } catch (e) { return false; }
  }
  window.MOCK_API = function (a, p) {
    var r = raw(a, p);
    saveTrialBook();
    return r;
  };

  // 僅在明確開啟試玩測試連結時，建立這台瀏覽器的兩個假帳號。
  function seedTestAccount(name) {
    var credentials = { nickname: name, gender: name, password: '1234', parentPin: '1234' };
    var result;
    var existing = findUserByName_(name);
    if (existing) {
      // 不能把原本同名的試玩帳號變成測試帳號，即使恰好也用了 1234。
      if (stateOf_(existing).previewFixtureV1 !== true || !raw('parentLogin', credentials).ok) return false;
      result = raw('login', credentials);
    } else {
      // 模擬器重新載入後流水號會歸零；只有測試帳號的 ID 改用不重複的隨機值。
      var uuid = Utilities.getUuid;
      Utilities.getUuid = function () {
        Utilities.getUuid = uuid;
        var id;
        do { id = crypto.getRandomValues(new Uint32Array(1))[0].toString(16).padStart(8, '0'); } while (findUserById_(id));
        return id;
      };
      try { result = raw('register', credentials); } finally { Utilities.getUuid = uuid; }
    }
    if (!result.ok) return false;
    var token = result.data.token;
    try {
      var u = auth_(token);
      var unique = rows_('users').filter(function (row) { return row.id === u.id; }).length === 1;
      if (!unique || u.nickname !== name || u.gender !== name) return false;
      var s = stateOf_(u);
      if (!s.previewFixtureV1) {
        s.coins += 100000;
        s.previewFixtureV1 = true;
        saveState_(u, s);
      }
      return true;
    } finally { raw('logout', { token: token }); }
  }
  if (fixtureMode) {
    var testBoy = seedTestAccount('boy'), testGirl = seedTestAccount('girl');
    var stored = saveTrialBook();
    document.addEventListener('DOMContentLoaded', function () {
      toast(!stored ? '這個瀏覽器無法儲存試玩帳號。' : testBoy && testGirl
        ? 'boy 和 girl 已準備好：試玩關卡全開，仍有每日金幣上限。'
        : '部分測試帳號無法建立。同名的原有帳號不會變更。', 4500);
    });
  }
  window.RESET_TRIAL = function () { try { localStorage.removeItem(KEY); localStorage.removeItem('mq_token'); } catch (e) {} location.reload(); };
})();
</script>''' % ('{' + ','.join('%d:["%s","%s"]' % (k, v[0], v[1]) for k, v in ISLANDS.items()) + '}')

# 日期要用台灣時間，存檔要能還原成 Date
mock = mock.replace("formatDate: function (d, tz, f) { var t = new Date(d.getTime() + 8 * 3600e3 + (window.DAY_SHIFT || 0) * 864e5); return t.toISOString().slice(0, 10); }",
                    "formatDate: function (d, tz, f) { d = new Date(d); var t = new Date(d.getTime() + 8 * 3600e3); return t.toISOString().slice(0, 10); }")
assert 'd = new Date(d)' in mock

def patch_once(source, original, updated):
    if source.count(original) != 1:
        raise ValueError('Trial override no longer matches app source: ' + original)
    return source.replace(original, updated, 1)

# 僅修改生成的試玩副本，正式 Apps Script 與一般試玩規則完全不動。
code = patch_once(code, 'var out = withUser_(p.token, function (u, s) {\n    var prev',
                  'var out = withUser_(p.token, function (u, s) {\n    var unrestrictedTrial = trialUnlimitedForUser_(u, s);\n    var prev')
code = patch_once(code, 'if (d.newLevels.length >= DAILY_NEW_LEVELS &&',
                  'if (!unrestrictedTrial && d.newLevels.length >= DAILY_NEW_LEVELS &&')
code = patch_once(code, 'todayNew: s.daily.date === t ?',
                  'previewUnlimited: trialUnlimitedForUser_(u, s), todayNew: s.daily.date === t ?')
html = patch_once(html, 'var open = i === 0 ||', 'var open = S.previewUnlimited || i === 0 ||')
html = patch_once(html, "if (view.mode !== 'review' && r.firstClear)",
                  "if (!S.previewUnlimited && view.mode !== 'review' && r.firstClear)")
html = patch_once(html, 'function quotaHTML() {', """function quotaHTML() {
  if (S.previewUnlimited) return '<div class="quota">測試帳號：關卡全開，每日金幣上限不變</div>';""")
html = patch_once(html, 'function newLeft() { return Math.max(',
                  'function newLeft() { if (S.previewUnlimited) return Infinity; return Math.max(')

# The themed login and five-second intro only exist in the generated trial.
login_intro = open(os.path.join(ROOT, 'trial', 'login_intro.html'), encoding='utf-8').read()
html = patch_once(html, '</head>', login_intro + '\n</head>')
html = patch_once(html, "var tab = view.tab || 'login';\n    var t = '<div class=\"col\" style=\"padding-top:30px\">' +\n      '<h1 class=\"center\">數學闖關島</h1>' +",
                  "var tab = view.tab || 'login';\n    view.after = window.TRIAL_LOGIN_INTRO;\n    var t = '<div class=\"col trial-login\">' + window.TRIAL_LOGIN_HERO() +")
html = patch_once(html, "'<div class=\"card col\">';\n    if (tab === 'login')",
                  "'<div class=\"card col trial-login-form\">';\n    if (tab === 'login')")

# Preview-only navigation. A route is only acted on after authenticated fixture state.
html = patch_once(html, 'function go(name, extra) {', '''function enterTrialMap_() {
  if (!S.pet) return go('pet');
  if (S.previewUnlimited === true) {
    var params = new URLSearchParams(window.location.search);
    var requested = params.get('test-accounts') === '1' && params.get('island');
    var island = requested && C.concepts.find(function (c) { return c.open && c.id === requested; });
    if (island) { MAPPOS.land = island.land; MAPPOS.focus = island.id; return go('levels', { concept: island.id }); }
  }
  return go('map');
}
function go(name, extra) {''')
assert html.count("go(S.pet ? 'map' : 'pet');") == 2
html = html.replace("go(S.pet ? 'map' : 'pet');", 'enterTrialMap_();')
html = patch_once(html, "call('choosePet', { pet: d.pet }).then(function (st) { S = st; go('map'); })",
                  "call('choosePet', { pet: d.pet }).then(function (st) { S = st; enterTrialMap_(); })")

backend = '<script>\n' + mock + '\n</script>\n<script>\n' + content + '\n' + code + '\n</script>\n' + shim
html = html.replace('<base target="_top">\n', '')
html = html.replace('<title>', '<title>', 1)
html = html.replace('<head>', '<head>\n<title>星算群島（試玩）</title>\n<meta name="claude:search" content="給小學一到三年級孩子鞏固數學觀念的闖關遊戲試玩版。在漂浮島地圖上選島闖關，答題、看提示、拿金幣，再到商城買衣服配件、幫紙娃娃換裝、佈置小屋。也有家長報表，看孩子卡在哪個錯誤觀念。">', 1)
html = html.replace('<div id="app">', backend + '\n<div id="app">', 1)
# 登入頁加一個「清除試玩資料」
html = html.replace("""    return t + '</div></div>';
  },

  pet:""", """    return t + '</div><p class="muted center">試玩版：資料只存在這台裝置。<button class="btn" style="min-height:36px;font-size:14px" onclick="RESET_TRIAL()">清除試玩資料</button></p></div>';
  },

  pet:""")
assert 'RESET_TRIAL()' in html
open(ROOT + '/trial/index.html', 'w', encoding='utf-8').write(html)
print('ok', len(html))
