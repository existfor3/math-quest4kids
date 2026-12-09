// 在瀏覽器裡模擬 Apps Script 環境，讓 Code.gs 原封不動跑起來（只供本機測試）
(function () {
  var book = {};
  function Sheet(name) { this.name = name; this.data = []; }
  Sheet.prototype.appendRow = function (r) { this.data.push(r.slice()); };
  Sheet.prototype.setFrozenRows = function () {};
  Sheet.prototype.getLastRow = function () { return this.data.length; };
  Sheet.prototype.deleteRow = function (i) { this.data.splice(i - 1, 1); };
  Sheet.prototype.getDataRange = function () { var s = this; return { getValues: function () { return s.data.map(function (r) { return r.slice(); }); } }; };
  Sheet.prototype.getRange = function (row, col, nr, nc) {
    var s = this;
    return {
      setValue: function (v) { while (s.data.length < row) s.data.push([]); s.data[row - 1][col - 1] = v; },
      setValues: function (vals) { vals.forEach(function (r, i) { while (s.data.length < row + i) s.data.push([]); r.forEach(function (v, j) { s.data[row - 1 + i][col - 1 + j] = v; }); }); }
    };
  };
  window.SpreadsheetApp = { getActiveSpreadsheet: function () { return {
    getSheetByName: function (n) { return book[n] || null; },
    insertSheet: function (n) { book[n] = new Sheet(n); return book[n]; }
  }; } };
  window.LockService = { getScriptLock: function () { return { waitLock: function () {}, releaseLock: function () {} }; } };
  var uid = 0;
  window.Utilities = {
    DigestAlgorithm: { SHA_256: 1 }, Charset: { UTF_8: 1 },
    computeDigest: function (a, s) { var h = 0, out = []; for (var i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) | 0; for (var k = 0; k < 32; k++) { h = (h * 1103515245 + 12345) | 0; out.push(((h >> 16) & 255) - 128); } return out; },
    getUuid: function () { uid++; return ('00000000' + uid.toString(16)).slice(-8) + '-aaaa-bbbb-cccc-' + Math.random().toString(16).slice(2, 14); },
    formatDate: function (d, tz, f) { var t = new Date(d.getTime() + 8 * 3600e3 + (window.DAY_SHIFT || 0) * 864e5); return t.toISOString().slice(0, 10); }
  };
  window.MOCK_BOOK = book;
  window.MOCK_API = function (a, p) { return window.api(a, p); };
})();
