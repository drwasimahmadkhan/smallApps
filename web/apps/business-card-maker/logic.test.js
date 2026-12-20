const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const defaults = () => Object.fromEntries(app.spec.inputs.map(i => [i.id, i.value]));
const run = over => app.spec.compute(Object.assign(defaults(), over));

test('A4 grid by hand: 190 / 88.9 = 2 across, 277 / 50.8 = 5 down = 10 cards; 85 × 55 and 91 × 55 also give 2 × 5', () => {
  assert.deepEqual(app.sheetGrid(88.9, 50.8), { cols: 2, rows: 5, count: 10 });
  assert.deepEqual(app.sheetGrid(85, 55), { cols: 2, rows: 5, count: 10 });
  assert.deepEqual(app.sheetGrid(91, 55), { cols: 2, rows: 5, count: 10 });
  const r = run({});
  assert.equal(r.items[0].value, '88.9 × 50.8 mm (3.5 × 2 in)');
  assert.equal(r.items[1].value, '10 (2 across × 5 down)');
  assert.equal((r.text.match(/<g transform="translate\(/g) || []).length, 10);
  // grid is centred: (210 - 2 × 88.9) / 2 = 16.1 mm and (297 - 5 × 50.8) / 2 = 21.5 mm
  assert.match(r.text, /<g transform="translate\(16\.1 21\.5\)">/);
  assert.equal(r.filename, 'business-cards-a4.svg');
});

test('one card with bleed: 88.9 + 6 = 94.9 mm by 50.8 + 6 = 56.8 mm, contact text 2.5 mm = 7.1 pt', () => {
  const r = run({ output: 'card' });
  assert.match(r.text, /^<svg xmlns="http:\/\/www\.w3\.org\/2000\/svg" width="94\.9mm" height="56\.8mm" viewBox="0 0 94\.9 56\.8"/);
  assert.equal(r.items[1].value, '94.9 × 56.8 mm');
  assert.equal(r.items[2].value, '7.1 pt');
  assert.match(r.text, />Ayesha Malik<\/text>/);
  assert.match(r.text, />noorinteriors\.pk<\/text>/);
  assert.equal(r.mime, 'image/svg+xml');
});

test('text is escaped, a long line shrinks but stays at 6 pt or more, and https:// is dropped from the website', () => {
  const r = run({ company: 'Ali & Sons <Traders>', website: 'https://ali.pk/', output: 'card' });
  assert.match(r.text, />Ali &amp; Sons &lt;Traders&gt;<\/text>/);
  assert.match(r.text, />ali\.pk<\/text>/);
  // 48 + 12 = 60 characters in the 74.9 mm text width: 74.9 / (60 × 0.54) = 2.31 mm, smaller than the 2.5 mm base
  const lay = app.layout({ layout: 'left', accent: '#000000', name: 'N', title: '', company: '', phone: '', email: 'a'.repeat(48) + '@example.com', website: '', address: '' }, 88.9, 50.8);
  assert.equal(Math.round(lay.lines.find(l => l.text.includes('@')).size * 100) / 100, 2.31);
  const centred = run({ layout: 'center', output: 'card' });
  assert.match(centred.text, /text-anchor="middle"/);
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run({ name: '  ' }), /Enter the name/);
  assert.throws(() => run({ company: 'B'.repeat(59) }), /company name is too long to fit/); // 74.9 / (59 × 0.6) = 2.116 mm, under 6 pt (2.12 mm)
  assert.throws(() => run({ company: 'B'.repeat(61) }), /under 60 characters/);
  assert.throws(() => run({ phone: 'call me' }), /phone with digits/);
  assert.throws(() => run({ email: 'ayesha at x' }), /email like/);
  assert.throws(() => run({ accent: 'teal' }), /accent colour/);
  assert.throws(() => run({ size: 'a5' }), /Choose a valid card size/);
  assert.throws(() => run({ output: 'png' }), /Choose a valid download type/);
});
