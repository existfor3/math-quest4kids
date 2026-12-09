// Load the real Apps Script helper, with just its date-formatting dependency mocked.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { execFileSync } = require('node:child_process');

if (!process.argv.includes('--in-tz')) {
  for (const tz of ['Asia/Taipei', 'UTC', 'America/Los_Angeles']) {
    execFileSync(process.execPath, [__filename, '--in-tz'], {
      env: {...process.env, TZ: tz}, stdio: 'inherit',
    });
  }
} else {
  const env = {Utilities: {formatDate(date, timeZone) {
    const format = new Intl.DateTimeFormat('en-CA', {timeZone, year: 'numeric', month: '2-digit', day: '2-digit'});
    return format.format(date);
  }}};
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../app/Code.gs'), 'utf8'), env);
  for (const [date, days, want] of [
    ['2026-03-08', 1, '2026-03-09'], ['2026-03-07', 2, '2026-03-09'],
    ['2026-11-01', 1, '2026-11-02'], ['2026-12-31', 1, '2027-01-01'],
    ['2028-02-28', 1, '2028-02-29'], ['2028-02-29', 3, '2028-03-03'],
  ]) {
    assert.equal(env.addDays_(date, days), want, `${process.env.TZ}: ${date} + ${days}`);
  }
  console.log('Review due dates pass with host timezone', process.env.TZ);
}
