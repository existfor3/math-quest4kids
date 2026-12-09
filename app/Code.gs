/**
 * 數學闖關 app — 後端（Google Apps Script）
 * 資料存在綁定的 Google 試算表；第一次開啟網頁時會自動建立工作表。
 */

var SHEETS = {
  users: ['id', 'nickname', 'pwHash', 'salt', 'pinHash', 'gender', 'createdAt', 'state'],
  sessions: ['token', 'userId', 'expires'],
  attempts: ['ts', 'userId', 'qid', 'levelId', 'choice', 'correct', 'misconception', 'usedHint', 'mode'],
  likes: ['fromId', 'toId', 'date']
};
var DAILY_COIN_CAP = 120;      // 一天最多拿 120 金幣（= 4 個新關卡 × 3 星 × 10）
var DAILY_NEW_LEVELS = 4;      // 一天最多完成 4 個「沒玩過」的關卡；玩過的關卡不限次數
var SESSION_DAYS = 60;

function doGet() {
  ensureSheets_();
  // 手機安裝版：網頁從網路載入（MQ_HTML_ 由「安裝碼」提供）；一般安裝版：讀專案裡的 Index 檔
  var out = typeof MQ_HTML_ === 'function' ? HtmlService.createHtmlOutput(MQ_HTML_()) : HtmlService.createHtmlOutputFromFile('Index');
  return out
    .setTitle('數學闖關')
    .addMetaTag('viewport', 'width=device-width, initial-scale=1');
}

/** 前端唯一的入口：api(action, payload) */
function api(action, payload) {
  try {
    payload = payload || {};
    var fn = ACTIONS[action];
    if (!fn) throw new Error('未知的動作：' + action);
    return { ok: true, data: fn(payload) };
  } catch (e) {
    return { ok: false, error: String(e && e.message || e) };
  }
}

var ACTIONS = {
  content: function () { return { lands: LANDS, concepts: CONCEPTS, levels: LEVELS, questions: QUESTIONS, catalog: CATALOG, misconceptions: MISCONCEPTIONS }; },
  dollimgs: dollImgs_,
  register: register_,
  login: login_,
  logout: function (p) { deleteSession_(p.token); return true; },
  state: function (p) { var u = auth_(p.token); return publicState_(u); },
  choosePet: function (p) {
    return withUser_(p.token, function (u, s) {
      if (s.pet) throw new Error('已經選過寵物了');
      if (['fox', 'bunny', 'dragon', 'shiba'].indexOf(p.pet) < 0) throw new Error('沒有這隻寵物');
      s.pet = p.pet;
    });
  },
  finishLevel: finishLevel_,
  finishReview: finishReview_,
  buy: buy_,
  setLook: setLook_,
  setHouse: setHouse_,
  setMusic: setMusic_,
  friends: friends_,
  like: like_,
  parentLogin: parentLogin_,
  setReward: setReward_
};

/* ---------- 紙娃娃圖（第二版放在雲端硬碟，ID 寫在 _app 分頁 A2） ---------- */
function dollFileId_() {
  var sh = ss_().getSheetByName('_app');
  return sh ? String(sh.getRange(2, 1).getValue() || '').trim() : '';
}
function dollImgs_(p) {
  var names = (p.names || []).slice(0, 60).map(String), fid = dollFileId_(), out = {};
  if (!fid || !names.length) return out;
  var cache = CacheService.getScriptCache(), key = function (n) { return 'di:' + fid + ':' + n; };
  var got = cache.getAll(names.map(key));
  var miss = names.filter(function (n) { return !got[key(n)]; });
  if (miss.length) {
    var all = JSON.parse(DriveApp.getFileById(fid).getBlob().getDataAsString());
    var put = {};
    miss.forEach(function (n) { if (all[n]) { got[key(n)] = all[n]; put[key(n)] = all[n]; } });
    if (Object.keys(put).length) cache.putAll(put, 21600);
  }
  names.forEach(function (n) { if (got[key(n)]) out[n] = 'data:image/webp;base64,' + got[key(n)]; });
  return out;
}

/* ---------- 試算表 ---------- */
// 手機安裝版是獨立的 Apps Script 專案，用 MQ_SHEET_ID_ 指定試算表；一般安裝版綁在試算表裡
function ss_() { return typeof MQ_SHEET_ID_ !== 'undefined' && MQ_SHEET_ID_ ? SpreadsheetApp.openById(MQ_SHEET_ID_) : SpreadsheetApp.getActiveSpreadsheet(); }
function ensureSheets_() {
  var ss = ss_();
  Object.keys(SHEETS).forEach(function (name) {
    var sh = ss.getSheetByName(name);
    if (!sh) { sh = ss.insertSheet(name); sh.appendRow(SHEETS[name]); sh.setFrozenRows(1); }
  });
}
function sheet_(name) { ensureSheets_(); return ss_().getSheetByName(name); }
function rows_(name) {
  var v = sheet_(name).getDataRange().getValues();
  var head = v.shift();
  return v.map(function (r, i) { var o = { _row: i + 2 }; head.forEach(function (h, j) { o[h] = r[j]; }); return o; });
}

/* ---------- 帳號 ---------- */
function hash_(salt, text) {
  var b = Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256, salt + '|' + text, Utilities.Charset.UTF_8);
  return b.map(function (x) { return ('0' + (x & 255).toString(16)).slice(-2); }).join('');
}
function cleanName_(n) {
  n = String(n || '').trim();
  if (n.length < 1 || n.length > 12) throw new Error('暱稱要 1 到 12 個字');
  if (/[<>"'&]/.test(n)) throw new Error('暱稱不能有特殊符號');
  return n;
}
function findUserByName_(name) {
  var list = rows_('users');
  for (var i = 0; i < list.length; i++) if (String(list[i].nickname) === name) return list[i];
  return null;
}
function findUserById_(id) {
  var list = rows_('users');
  for (var i = 0; i < list.length; i++) if (String(list[i].id) === String(id)) return list[i];
  return null;
}
function newState_() {
  return {
    coins: 0, pet: '', progress: {}, reviews: [], daily: { date: '', coins: 0 },
    look: { gender: 'girl', hair: 'tails', skin: 0, face: 'smile', outfit: 'tee', head: 'none', back: 'none' },
    owned: ['tee'], house: [], music: 'cozy', rewards: [], lastPlayed: ''
  };
}
function register_(p) {
  var name = cleanName_(p.nickname);
  var pw = String(p.password || '');
  var pin = String(p.parentPin || '');
  if (pw.length < 4) throw new Error('密碼至少 4 個字');
  if (!/^\d{4}$/.test(pin)) throw new Error('家長密碼要 4 個數字');
  var lock = LockService.getScriptLock(); lock.waitLock(10000);
  try {
    if (findUserByName_(name)) throw new Error('這個暱稱有人用了，換一個吧');
    var id = Utilities.getUuid().slice(0, 8);
    var salt = Utilities.getUuid();
    var st = newState_();
    st.look.gender = p.gender === 'boy' ? 'boy' : 'girl';
    st.look.hair = st.look.gender === 'boy' ? 'short' : 'tails';
    sheet_('users').appendRow([id, name, hash_(salt, pw), salt, hash_(salt, 'pin:' + pin), st.look.gender, new Date(), JSON.stringify(st)]);
  } finally { lock.releaseLock(); }
  return login_({ nickname: name, password: pw });
}
function login_(p) {
  var name = cleanName_(p.nickname);
  var u = findUserByName_(name);
  if (!u || hash_(u.salt, String(p.password || '')) !== u.pwHash) throw new Error('暱稱或密碼不對');
  var token = Utilities.getUuid();
  var exp = new Date(Date.now() + SESSION_DAYS * 864e5);
  sheet_('sessions').appendRow([token, u.id, exp]);
  return { token: token, state: publicState_(u) };
}
function deleteSession_(token) {
  var list = rows_('sessions');
  for (var i = list.length - 1; i >= 0; i--) if (list[i].token === token) sheet_('sessions').deleteRow(list[i]._row);
}
function auth_(token) {
  if (!token) throw new Error('請先登入');
  var list = rows_('sessions');
  for (var i = 0; i < list.length; i++) {
    if (list[i].token === token) {
      if (new Date(list[i].expires) < new Date()) throw new Error('登入過期了，請重新登入');
      var u = findUserById_(list[i].userId);
      if (!u) throw new Error('找不到帳號');
      return u;
    }
  }
  throw new Error('請重新登入');
}
function stateOf_(u) {
  var s; try { s = JSON.parse(u.state); } catch (e) { s = newState_(); }
  var d = newState_(); Object.keys(d).forEach(function (k) { if (s[k] === undefined) s[k] = d[k]; });
  if (u.gender === 'boy' || u.gender === 'girl') s.look.gender = u.gender;
  return s;
}
function saveState_(u, s) {
  var col = SHEETS.users.indexOf('state') + 1;
  sheet_('users').getRange(u._row, col).setValue(JSON.stringify(s));
}
function withUser_(token, fn) {
  var lock = LockService.getScriptLock(); lock.waitLock(10000);
  try {
    var u = auth_(token); var s = stateOf_(u);
    var extra = fn(u, s);
    saveState_(u, s);
    var out = publicState_(u, s);
    if (extra) out.result = extra;
    return out;
  } finally { lock.releaseLock(); }
}
function today_() { return Utilities.formatDate(new Date(), 'Asia/Taipei', 'yyyy-MM-dd'); }
function addDays_(d, n) {
  // Taiwan uses a fixed offset. Host-local setDate() can shift an hour across DST.
  var taipeiMidnight = new Date(d + 'T00:00:00+08:00').getTime();
  return Utilities.formatDate(new Date(taipeiMidnight + n * 864e5), 'Asia/Taipei', 'yyyy-MM-dd');
}
function publicState_(u, s) {
  s = s || stateOf_(u);
  var t = today_();
  return {
    id: u.id, nickname: u.nickname, coins: s.coins, pet: s.pet, progress: s.progress,
    look: s.look, owned: s.owned, house: s.house, music: s.music, rewards: s.rewards,
    dueReviews: s.reviews.filter(function (r) { return r.due <= t; }).map(function (r) { return r.qid; }),
    todayCoins: s.daily.date === t ? s.daily.coins : 0, dailyCap: DAILY_COIN_CAP,
    todayNew: s.daily.date === t ? (s.daily.newLevels || []).length : 0, dailyNew: DAILY_NEW_LEVELS,
    conceptsDone: conceptsDone_(s), petStage: petStage_(s)
  };
}
function conceptsDone_(s) {
  var done = 0;
  CONCEPTS.forEach(function (c) {
    var lv = LEVELS.filter(function (l) { return l.concept === c.id; });
    if (lv.length && lv.every(function (l) { return s.progress[l.id] && s.progress[l.id].stars > 0; })) done++;
  });
  return done;
}
/** 破幾個觀念進化到第 2、3、4 階段。試玩期只開放 1 個觀念，可暫時改成 [1, 4, 7]。 */
var EVOLVE_AT = [2, 4, 7];
function petStage_(s) { var d = conceptsDone_(s); return d >= EVOLVE_AT[2] ? 4 : d >= EVOLVE_AT[1] ? 3 : d >= EVOLVE_AT[0] ? 2 : 1; }
function daily_(s) {
  var t = today_();
  if (!s.daily || s.daily.date !== t) s.daily = { date: t, coins: 0, newLevels: [] };
  if (!s.daily.newLevels) s.daily.newLevels = [];
  return s.daily;
}
function giveCoins_(s, n) {
  daily_(s);
  var room = Math.max(0, DAILY_COIN_CAP - s.daily.coins);
  var got = Math.min(room, Math.max(0, n));
  s.daily.coins += got; s.coins += got;
  return got;
}

/* ---------- 闖關與複習 ---------- */
function logAttempts_(u, list, mode) {
  if (!list || !list.length) return;
  var now = new Date();
  var rows = list.slice(0, 60).map(function (a) {
    return [now, u.id, String(a.qid), String(a.levelId || ''), String(a.choice || ''), a.correct ? 1 : 0, String(a.misconception || ''), a.usedHint ? 1 : 0, mode];
  });
  var sh = sheet_('attempts');
  sh.getRange(sh.getLastRow() + 1, 1, rows.length, rows[0].length).setValues(rows);
}
function finishLevel_(p) {
  var level = LEVELS.filter(function (l) { return l.id === p.levelId; })[0];
  if (!level) throw new Error('沒有這一關');
  var stars = Math.max(1, Math.min(3, Number(p.stars) || 1));
  var u0 = auth_(p.token);
  var out = withUser_(p.token, function (u, s) {
    var prev = (s.progress[level.id] && s.progress[level.id].stars) || 0;
    var d = daily_(s);
    if (!prev) {
      if (d.newLevels.length >= DAILY_NEW_LEVELS && d.newLevels.indexOf(level.id) < 0) throw new Error('今天的 ' + DAILY_NEW_LEVELS + ' 個新關卡已經完成了，明天再來挑戰！');
      if (d.newLevels.indexOf(level.id) < 0) d.newLevels.push(level.id);
    }
    var before = conceptsDone_(s);
    var earned = 0;
    if (stars > prev) earned = (stars - prev) * 10;
    s.progress[level.id] = { stars: Math.max(prev, stars), last: today_() };
    var got = giveCoins_(s, earned);
    // 間隔複習：答錯過的題目明天再出現；另外抽一題鞏固
    var wrong = (p.attempts || []).filter(function (a) { return !a.correct; }).map(function (a) { return String(a.qid); });
    var pool = QUESTIONS.filter(function (q) { return q.level === level.id; }).map(function (q) { return q.id; });
    var pick = pool[Math.floor(Math.random() * pool.length)];
    var add = wrong.concat([pick]);
    add.forEach(function (qid) {
      if (!s.reviews.some(function (r) { return r.qid === qid; })) s.reviews.push({ qid: qid, due: addDays_(today_(), 1), step: 0 });
    });
    s.lastPlayed = today_();
    var after = conceptsDone_(s);
    var gifts = [];
    if (after > before) {
      CATALOG.forEach(function (it) {
        if (it.milestone === level.concept && s.owned.indexOf(it.id) < 0) { s.owned.push(it.id); gifts.push(it.id); }
      });
    }
    return { coinsEarned: got, coinsWanted: earned, stars: stars, newBest: stars > prev, conceptDone: after > before, gifts: gifts, petStage: petStage_(s), firstClear: !prev };
  });
  logAttempts_(u0, p.attempts, 'level');
  return out;
}
function finishReview_(p) {
  var u0 = auth_(p.token);
  logAttempts_(u0, p.attempts, 'review');
  return withUser_(p.token, function (u, s) {
    var gaps = [7, 21];
    var earned = 0;
    (p.attempts || []).forEach(function (a) {
      var r = s.reviews.filter(function (x) { return x.qid === String(a.qid); })[0];
      if (!r) return;
      if (a.correct && !a.usedHint) {
        earned += 5;
        if (r.step >= gaps.length) s.reviews = s.reviews.filter(function (x) { return x !== r; });
        else { r.due = addDays_(today_(), gaps[r.step]); r.step++; }
      } else { r.due = addDays_(today_(), 1); r.step = 0; }
    });
    s.lastPlayed = today_();
    return { coinsEarned: giveCoins_(s, earned), coinsWanted: earned };
  });
}

/* ---------- 商城與換裝 ---------- */
function item_(id) { return CATALOG.filter(function (c) { return c.id === id; })[0]; }
function buy_(p) {
  return withUser_(p.token, function (u, s) {
    var it = item_(p.itemId);
    if (!it || it.price < 0) throw new Error('沒有這個商品');
    if (s.owned.indexOf(it.id) >= 0) throw new Error('已經買過了');
    if (it.gender && it.gender !== (u.gender === 'boy' ? 'boy' : 'girl')) throw new Error('這個髮型不適合你的角色');
    if (s.coins < it.price) throw new Error('金幣不夠，再闖幾關吧！');
    s.coins -= it.price; s.owned.push(it.id);
    return { bought: it.id };
  });
}
function setLook_(p) {
  return withUser_(p.token, function (u, s) {
    var L = p.look || {};
    var hairs = { boy: ['short', 'spiky', 'curly'], girl: ['tails', 'bob', 'bun'] };
    var g = u.gender === 'boy' ? 'boy' : 'girl';   // 性別跟著帳號，不能在換裝改
    // 商城買的髮型（同性別、已擁有）也能用
    CATALOG.forEach(function (c) { if (c.slot === 'hair' && c.gender === g && s.owned.indexOf(c.id) >= 0) hairs[g].push(c.hair); });
    var look = {
      gender: g,
      hair: hairs[g].indexOf(L.hair) >= 0 ? L.hair : hairs[g][0],
      skin: L.skin === 1 ? 1 : 0,
      face: ['smile', 'laugh', 'wink'].indexOf(L.face) >= 0 ? L.face : 'smile',
      outfit: L.outfit, head: L.head, back: L.back
    };
    ['outfit', 'head', 'back'].forEach(function (slot) {
      var v = look[slot];
      if (v === 'none' && slot !== 'outfit') return;
      var it = item_(v);
      if (!it || it.slot !== slot || s.owned.indexOf(v) < 0) look[slot] = slot === 'outfit' ? 'tee' : 'none';
    });
    s.look = look;
  });
}
function setHouse_(p) {
  return withUser_(p.token, function (u, s) {
    var seen = {};
    s.house = (p.house || []).map(function (h) {
      var id = typeof h === 'string' ? h : h && h.id;
      var it = item_(id);
      if (!it || (it.slot !== 'home' && it.slot !== 'yard') || s.owned.indexOf(id) < 0 || seen[id]) return null;
      seen[id] = 1;
      var o = { id: id };
      if (h && typeof h === 'object' && isFinite(h.x) && isFinite(h.y)) { o.x = Math.max(0, Math.min(100, Number(h.x))); o.y = Math.max(0, Math.min(100, Number(h.y))); }
      return o;
    }).filter(Boolean);
  });
}

function setMusic_(p) {
  return withUser_(p.token, function (u, s) {
    var id = String(p.music || 'cozy'), it = item_(id);
    if (id !== 'cozy' && (!it || it.slot !== 'music' || s.owned.indexOf(id) < 0)) throw new Error('還沒有這首曲子');
    s.music = id;
  });
}

/* ---------- 朋友小屋 ---------- */
function friends_(p) {
  var me = auth_(p.token);
  var t = today_();
  var likes = rows_('likes');
  return rows_('users').filter(function (u) { return u.id !== me.id; }).map(function (u) {
    var s = stateOf_(u);
    return {
      id: u.id, nickname: u.nickname, pet: s.pet, petStage: petStage_(s), look: s.look, house: s.house, music: s.music,
      likes: likes.filter(function (l) { return String(l.toId) === String(u.id); }).length,
      likedToday: likes.some(function (l) { return String(l.fromId) === String(me.id) && String(l.toId) === String(u.id) && l.date === t; })
    };
  });
}
function like_(p) {
  var me = auth_(p.token); var t = today_();
  var dup = rows_('likes').some(function (l) { return String(l.fromId) === String(me.id) && String(l.toId) === String(p.toId) && l.date === t; });
  if (!dup && String(p.toId) !== String(me.id)) sheet_('likes').appendRow([me.id, p.toId, t]);
  return true;
}

/* ---------- 家長 ---------- */
function parentAuth_(p) {
  var u = findUserByName_(cleanName_(p.nickname));
  if (!u || hash_(u.salt, 'pin:' + String(p.parentPin || '')) !== u.pinHash) throw new Error('暱稱或家長密碼不對');
  return u;
}
function parentLogin_(p) {
  var u = parentAuth_(p); var s = stateOf_(u);
  var since = new Date(Date.now() - 14 * 864e5);
  var att = rows_('attempts').filter(function (a) { return String(a.userId) === String(u.id) && new Date(a.ts) >= since; });
  var counts = {};
  att.forEach(function (a) { if (!a.correct && a.misconception) counts[a.misconception] = (counts[a.misconception] || 0) + 1; });
  var top = Object.keys(counts).map(function (k) { return { code: k, count: counts[k] }; }).sort(function (a, b) { return b.count - a.count; });
  var days = {};
  att.forEach(function (a) { days[Utilities.formatDate(new Date(a.ts), 'Asia/Taipei', 'yyyy-MM-dd')] = 1; });
  return {
    nickname: u.nickname, coins: s.coins, progress: s.progress, pet: s.pet, petStage: petStage_(s),
    top: top, activeDays: Object.keys(days).sort(), answered: att.length,
    correctRate: att.length ? Math.round(100 * att.filter(function (a) { return a.correct; }).length / att.length) : null,
    reviewsDue: s.reviews.filter(function (r) { return r.due <= today_(); }).length,
    rewards: s.rewards, lastPlayed: s.lastPlayed
  };
}
function setReward_(p) {
  var u = parentAuth_(p);
  var lock = LockService.getScriptLock(); lock.waitLock(10000);
  try {
    var s = stateOf_(u);
    var text = String(p.text || '').trim().slice(0, 40);
    if (p.remove != null) s.rewards.splice(Number(p.remove), 1);
    else {
      if (!text) throw new Error('請寫獎勵內容');
      var goal = String(p.goal || '');
      if (!/^(concept:\w+|level:\w+|surprise)$/.test(goal)) throw new Error('目標格式不對');
      s.rewards.push({ goal: goal, text: text, created: today_() });
    }
    saveState_(u, s);
    return s.rewards;
  } finally { lock.releaseLock(); }
}
