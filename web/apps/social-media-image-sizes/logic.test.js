const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const run = o => app.spec.compute(Object.assign({ platform: 'All platforms', target: 'ig-portrait', w: '4000', h: '3000', mode: 'fill' }, o));

test('a 4000 × 3000 photo filling an Instagram portrait post (1080 × 1350), worked by hand', () => {
  // scale = max(1080/4000, 1350/3000) = 0.45; keep 1080/0.45 = 2400 of the 4000 width → crop 1,600 (800 each side)
  const r = run({});
  assert.equal(r.items[0].value, '1080 × 1350 px (4:5)');
  assert.equal(r.items[1].value, '4,000 × 3,000 px (4:3)');
  assert.equal(r.items[2].value, '1,600 px of width (800 px from each side), keeping 2,400 × 3,000 px');
  assert.equal(r.items[3].value, '40.0% of the picture'); // 1 − 2400/4000
  assert.equal(r.items[4].value, 'shrunk to 45.0% (fine: platforms prefer at least this size)');
});

test('fitting whole adds bars: 4000 × 3000 into 1080 × 1350 becomes 1080 × 810 with 540 px of bars', () => {
  const r = run({ mode: 'fit' });
  assert.equal(r.items[2].value, '1,080 × 810 px');
  assert.equal(r.items[3].value, '540 px of height (270 px top and bottom)');
});

test('same shape needs no crop; a small image is flagged as blurry; aspect ratios read naturally', () => {
  assert.equal(run({ target: 'yt-thumb', w: '1920', h: '1080' }).items[2].value, 'already the right shape: just resize, nothing is cut off');
  assert.match(run({ target: 'yt-thumb', w: '640', h: '360' }).items[3].value, /enlarged 2.00×/);
  assert.equal(app.ratioText(1080, 566), '1.91:1');
  assert.equal(app.ratioText(1500, 500), '3:1');
  assert.equal(app.ratioText(1000, 1500), '2:3');
  assert.equal(app.ratioText(1200, 630), '1.9:1'); // 40:21 is too unwieldy; 1200 / 630 = 1.905
});

test('table filters by platform', () => {
  const yt = run({ platform: 'YouTube' }).table.rows;
  assert.deepEqual(yt.map(r => r[2]), ['1280 × 720', '2560 × 1440', '800 × 800']);
  assert.equal(run({}).table.rows.length, app.SIZES.length);
  // a tall phone photo filling a landscape link image loses height, not width
  const tall = run({ target: 'web-og', w: '3000', h: '4000' });
  assert.equal(tall.items[2].value, '2,425 px of height (1,213 px from top and bottom), keeping 3,000 × 1,575 px'); // 3000 × 630/1200 = 1575
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run({ w: '0' }), /at least 1/);
  assert.throws(() => run({ h: 'tall' }), /valid number/);
  assert.throws(() => run({ w: '12.5' }), /whole number/);
  assert.throws(() => run({ target: 'myspace' }), /Choose a valid size to fit to/);
  assert.throws(() => run({ platform: 'Orkut' }), /Choose a valid platform/);
});
