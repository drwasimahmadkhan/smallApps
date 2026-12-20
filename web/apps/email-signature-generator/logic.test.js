const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const base = { name: 'Sana Iqbal', title: 'Sales Manager', company: 'Indus Packaging', phone: '0300-1234567', cc: '92', email: 'sana@induspack.example',
  website: 'www.induspack.example', address: 'Lahore', color: '#0f6e56', font: 'arial', layout: 'bar', disclaimer: '', format: 'html' };
const run = o => app.spec.compute(Object.assign({}, base, o));

test('phone links: a leading 0 becomes +92, 00 becomes +, + is kept, a local number stays local', () => {
  assert.equal(app.telLink('0300-1234567', '92'), 'tel:+923001234567');
  assert.equal(app.telLink('+92 300 1234567', '92'), 'tel:+923001234567');
  assert.equal(app.telLink('0092 42 3576 1234', '92'), 'tel:+924235761234');
  assert.equal(app.telLink('(042) 35761234', '92'), 'tel:+924235761234');
  assert.equal(app.telLink('35761234', '92'), 'tel:35761234');
});
test('website links get https:// unless http:// was typed; shown without it', () => {
  assert.deepEqual(app.webLink('www.example.com/'), { href: 'https://www.example.com/', shown: 'www.example.com' });
  assert.deepEqual(app.webLink('http://shop.example.pk/team'), { href: 'http://shop.example.pk/team', shown: 'shop.example.pk/team' });
});
test('contrast on white by the WCAG formula: black 21, white 1, #767676 is 4.54', () => {
  assert.ok(Math.abs(app.contrastOnWhite('#000000') - 21) < 1e-9);
  assert.ok(Math.abs(app.contrastOnWhite('#ffffff') - 1) < 1e-9);
  assert.ok(Math.abs(app.contrastOnWhite('#767676') - 4.54) < 0.005);
  assert.match(run({ color: '#ffcc00' }).items[0].value, /too light/);
  assert.match(run({ color: '#000000' }).items[0].value, /^21\.00 : 1 \(easy to read\)/);
});
test('defaults: HTML with all three links and the coloured bar', () => {
  const r = run({});
  assert.equal(r.items[1].value, 'tel:+923001234567');
  assert.equal(r.items[2].value, 'mailto:sana@induspack.example');
  assert.equal(r.items[3].value, 'https://www.induspack.example');
  assert.match(r.text, /<a href="tel:\+923001234567" style="color:#0f6e56;/);
  assert.match(r.text, /border-left:4px solid #0f6e56/);
  assert.match(r.text, /<meta charset="utf-8">/);
  assert.equal(r.filename, 'email-signature.html');
});
test('names and notes are escaped, so & and < show as text, never as code', () => {
  const r = run({ name: 'Ali & <b>Sons</b>', disclaimer: 'Line one\n"Confidential"' });
  assert.ok(r.text.includes('Ali &amp; &lt;b&gt;Sons&lt;/b&gt;'));
  assert.ok(!r.text.includes('<b>Sons'));
  assert.ok(r.text.includes('Line one<br>&quot;Confidential&quot;'));
});
test('plain text version, with only the fields given', () => {
  const r = run({ format: 'text', title: '', website: '', address: '' });
  assert.equal(r.text, '--\nSana Iqbal\nIndus Packaging\n0300-1234567 | sana@induspack.example');
  assert.equal(r.items[4].value, '4');
});
test('refuses missing or malformed details with a friendly message', () => {
  assert.throws(() => run({ name: ' ' }), /Fill in your name/);
  assert.throws(() => run({ email: 'sana@' }), /email address does not look right/);
  assert.throws(() => run({ email: '', phone: '' }), /phone number or an email/);
  assert.throws(() => run({ phone: '0300-CALL-ME' }), /digits, spaces or dashes/);
  assert.throws(() => run({ website: 'not a site' }), /www.example.com/);
  assert.throws(() => run({ color: 'red' }), /accent colour/);
  assert.throws(() => run({ cc: '+92a' }), /country code/);
  assert.throws(() => run({ layout: '__proto__' }), /valid layout/);
  assert.throws(() => run({ name: 'x'.repeat(61) }), /too long/);
});
