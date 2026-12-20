const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const defaults = () => Object.fromEntries(app.spec.inputs.map(i => [i.id, i.value]));
const allOff = () => Object.assign(defaults(), { contact: false, accounts: false, orders: false, newsletter: false, analytics: false, ads: false, children: false });

test('defaults: 10 fixed sections + Cookies (analytics is on) = 11; names the payment and analytics services', () => {
  const r = app.spec.compute(defaults());
  assert.match(r.items[0].value, /^11 sections, \d+ words$/);
  assert.equal(r.items[1].value, 'contact, orders, analytics');
  assert.match(r.text, /^Privacy Policy for Noor Crafts\nEffective date: 1 January 2027\n/);
  assert.match(r.text, /handled by JazzCash and Easypaisa/);
  assert.match(r.text, /4\. Cookies\n- Google Analytics uses cookies/);
  assert.match(r.text, /no longer than 24 months after your last contact or order, except order records/);
  assert.equal(r.filename, 'privacy-policy.txt');
});

test('only what is ticked appears: nothing ticked gives 10 sections and no cookie, order or newsletter text', () => {
  const r = app.spec.compute(allOff());
  assert.match(r.items[0].value, /^10 sections/);
  assert.equal(r.items[1].value, 'only basic visit logs');
  for (const word of ['Cookies', 'courier', 'newsletter', 'Google Analytics', 'except order records']) assert.ok(!r.text.includes(word), word);
  const n = app.spec.compute(Object.assign(allOff(), { newsletter: true, accounts: true, children: true }));
  assert.match(n.text, /Unsubscribe from the newsletter/);
  assert.match(n.text, /Essential cookies keep you signed in/);
  assert.match(n.text, /meant for children and families/);
  assert.match(n.items[2].value, /ask a lawyer/);
});

test('website is tidied: https:// added, trailing slash removed; an http site gets no encryption claim', () => {
  const r = app.spec.compute(Object.assign(defaults(), { site: 'noorcrafts.pk/' }));
  assert.match(r.text, /visit https:\/\/noorcrafts\.pk\. /);
  const h = app.spec.compute(Object.assign(defaults(), { site: 'http://noorcrafts.pk' }));
  assert.ok(!h.text.includes('uses HTTPS'));
  assert.match(h.items[2].value, /move the site to https/);
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => app.spec.compute(Object.assign(defaults(), { name: '  ' })), /business or site name/);
  assert.throws(() => app.spec.compute(Object.assign(defaults(), { site: 'my shop' })), /like https:\/\/example.com/);
  assert.throws(() => app.spec.compute(Object.assign(defaults(), { email: 'hello at noorcrafts' })), /contact email/);
  assert.throws(() => app.spec.compute(Object.assign(defaults(), { months: '0' })), /at least 1/);
  assert.throws(() => app.spec.compute(Object.assign(defaults(), { months: '6.5' })), /whole number/);
  assert.throws(() => app.spec.compute(Object.assign(defaults(), { date: '2027-13-01' })), /Effective date/);
});
