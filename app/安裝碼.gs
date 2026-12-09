/**
 * 數學闖關島：手機安裝碼
 * 在 script.google.com 新增專案，把這整份貼到「程式碼.gs」（取代原本內容），其他檔案都不用貼。
 * 真正的程式是你 Google 雲端硬碟裡的「數學闖關島-程式包-….gz」。
 * 之後更新程式只要換那個檔案（Claude 會把新檔的 ID 寫進試算表的 _app 分頁），不用重新部署。
 */
var MQ_SHEET_ID_ = '10yrBfmSSEbfAU5pG5GVZ4bZ5_TDjrKBCU5Lwr6X3fUw';   // 數學闖關島 試算表
var MQ_FILE_ID = '18kU_Cmt0H-JVl0RnVo9ZOiqI_JoAoytQ';    // 雲端硬碟裡的程式包

function doGet(e) { return mqApp_().doGet(e); }
function api(action, payload) { return mqApp_().api(action, payload); }

var MQ_MOD_ = null, MQ_HTML_TEXT_ = null;
function MQ_HTML_() { mqApp_(); return MQ_HTML_TEXT_; }

function mqFileId_() {
  var sh = SpreadsheetApp.openById(MQ_SHEET_ID_).getSheetByName('_app');
  var id = sh && String(sh.getRange(1, 1).getValue() || '').trim();
  return id || MQ_FILE_ID;
}

function mqApp_() {
  if (MQ_MOD_) return MQ_MOD_;
  var id = mqFileId_(), cache = CacheService.getScriptCache();
  var n = Number(cache.get('mq:' + id + ':n') || 0), b64 = null;
  if (n) {
    var keys = [];
    for (var i = 0; i < n; i++) keys.push('mq:' + id + ':' + i);
    var got = cache.getAll(keys);
    if (Object.keys(got).length === n) b64 = keys.map(function (k) { return got[k]; }).join('');
  }
  var bytes;
  if (b64) bytes = Utilities.base64Decode(b64);
  else {
    bytes = DriveApp.getFileById(id).getBlob().getBytes();
    var s = Utilities.base64Encode(bytes), parts = {}, size = 90000, m = Math.ceil(s.length / size);
    for (var j = 0; j < m; j++) parts['mq:' + id + ':' + j] = s.slice(j * size, (j + 1) * size);
    parts['mq:' + id + ':n'] = String(m);
    cache.putAll(parts, 21600);   // 快取 6 小時
  }
  var bundle = JSON.parse(Utilities.ungzip(Utilities.newBlob(bytes, 'application/x-gzip')).getDataAsString('UTF-8'));
  MQ_HTML_TEXT_ = bundle.html;
  MQ_MOD_ = new Function(bundle.code + '\nreturn __mq();')();
  return MQ_MOD_;
}
