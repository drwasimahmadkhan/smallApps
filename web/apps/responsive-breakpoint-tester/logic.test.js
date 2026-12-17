const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = { url: 'https://example.com', set: 'all', extra: '', scale: '50', height: '900' };
const run = o => app.spec.compute(Object.assign({}, base, o));

test('breakpoint tiers follow the Bootstrap 5 and Tailwind CSS documentation', () => {
  // Bootstrap 5: sm 576, md 768, lg 992, xl 1200, xxl 1400. Tailwind: sm 640, md 768, lg 1024, xl 1280, 2xl 1536.
  assert.equal(app.bootstrap(375), 'xs (< 576px)');
  assert.equal(app.bootstrap(991), 'md (≥ 768px)');
  assert.equal(app.bootstrap(992), 'lg (≥ 992px)');
  assert.equal(app.bootstrap(1366), 'xl (≥ 1200px)');
  assert.equal(app.tailwind(639), 'base (< 640px)');
  assert.equal(app.tailwind(1024), 'lg (≥ 1024px)');
  assert.equal(app.tailwind(1366), 'xl (≥ 1280px)');
  assert.equal(app.tailwind(1920), '2xl (≥ 1536px)');
  // Bootstrap's media-breakpoint-only: the next tier's width minus 0.02px
  assert.equal(app.tierQuery(800), '@media (min-width: 768px) and (max-width: 991.98px)');
  assert.equal(app.tierQuery(360), '@media (max-width: 575.98px)');
  assert.equal(app.tierQuery(1920), '@media (min-width: 1400px)');
});

test('addresses are tidied: https added, localhost kept on http, quotes encoded', () => {
  assert.equal(app.cleanUrl(' example.com '), 'https://example.com/');
  assert.equal(app.cleanUrl('localhost:3000'), 'http://localhost:3000/');
  assert.equal(app.cleanUrl('https://shop.pk/a?q="x"'), 'https://shop.pk/a?q=%22x%22');
  assert.deepEqual(app.parseWidths('320, 1280px;320 1600'), [320, 1280, 1600]);
});

test('the preview file frames each size at its real width, scaled down, safely escaped', () => {
  const r = run({ set: 'key', extra: '320' });
  // sizes sorted by width: 320 (custom), 375, 768, 1366
  assert.deepEqual(r.table.rows.map(x => x[1]), ['320 × 900', '375 × 667', '768 × 1024', '1366 × 768']);
  assert.equal(r.items[2].value, '683 px (1366 px at 50%)');           // 1366 × 0.5
  assert.match(r.text, /width:188px;height:334px"><iframe src="https:\/\/example.com\/" width="375" height="667"/); // 375 × 0.5 = 187.5 → 188
  assert.match(r.text, /sandbox="allow-scripts allow-same-origin allow-forms allow-popups"/);
  assert.equal((r.text.match(/<iframe /g) || []).length, 4);
  assert.equal(r.filename, 'breakpoints-example.com.html');
  // the height cap shortens tall frames: 1024 → 700
  assert.match(run({ set: 'tablet', height: '700' }).text, /width="768" height="700"/);
  // an address with markup characters cannot break out of the attribute
  const x = run({ url: "https://evil.pk/'><script>" });
  assert.doesNotMatch(x.text, /<script>/);
  assert.match(x.text, /src="https:\/\/evil.pk\/&#39;%3E%3Cscript%3E"/);
});

test('phones only, and the full list has ten common sizes', () => {
  assert.deepEqual(run({ set: 'phone' }).table.rows.map(x => x[0]), ['Small Android phone', 'iPhone SE', 'iPhone 14', 'Pixel 7']);
  assert.equal(run({}).table.rows.length, 10);
  assert.deepEqual(run({ set: 'custom', extra: '1440' }).table.rows[0].slice(2, 4), ['xxl (≥ 1400px)', 'xl (≥ 1280px)']);
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run({ url: '' }), /Type the web address/);
  assert.throws(() => run({ url: 'javascript:alert(1)' }), /Only http/);
  assert.throws(() => run({ url: 'file:///C:/site/index.html' }), /Only http/);
  assert.throws(() => run({ url: 'my site.com' }), /cannot contain spaces/);
  assert.throws(() => run({ url: 'https://user:pw@example.com' }), /user name and password/);
  assert.throws(() => run({ extra: '100' }), /at least 240/);
  assert.throws(() => run({ extra: 'wide' }), /valid number for the width "wide"/);
  assert.throws(() => run({ set: 'custom', extra: '' }), /at least one width/);
  assert.throws(() => run({ scale: '150' }), /at most 100/);
});
