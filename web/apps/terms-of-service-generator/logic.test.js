const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const defaults = () => Object.fromEntries(app.spec.inputs.map(i => [i.id, i.value]));
const run = over => app.spec.compute(Object.assign(defaults(), over));
const titles = r => r.text.split('\n').filter(l => /^\d+\. /.test(l));

test('defaults (shop, posts allowed, no accounts): 15 sections with delivery, 7-day returns and Lahore courts', () => {
  const r = run({});
  assert.match(r.items[0].value, /^15 sections, \d+ words$/);
  assert.equal(r.items[1].value, '7 days to ask');
  assert.match(r.text, /^Terms of Service for Noor Crafts\nEffective date: 1 January 2027\n/);
  assert.deepEqual(titles(r).slice(0, 6), ['1. Agreement', '2. Who may use the site', '3. Orders and payment', '4. Delivery', '5. Returns and refunds', '6. What you post']);
  assert.match(r.text, /within 7 days of delivery by contacting hello@noorcrafts\.pk/);
  assert.match(r.text, /governed by the laws of Pakistan\. Any dispute will be decided by the courts of Lahore, Pakistan\./);
  assert.match(r.text, /privacy policy: https:\/\/noorcrafts\.pk\/privacy/);
  assert.equal(r.filename, 'terms-of-service.txt');
});

test('an information site with nothing extra gets 11 sections and no order, refund or account text', () => {
  const r = run({ type: 'info', content: false, accounts: false, refundDays: 'ignored for info', age: '13', city: '' });
  assert.equal(titles(r).length, 11);
  for (const w of ['Orders and payment', 'Returns and refunds', 'Your account', 'What you post', 'Delivery']) assert.ok(!r.text.includes(w), w);
  assert.match(r.text, /at least 13 years old to use the site\. If you are under 18, a parent or guardian must agree to these terms for you\./);
  assert.match(r.text, /decided by the courts of Pakistan\./);
  assert.equal(r.items[1].value, 'Not selling, so no refund section');
});

test('a service with accounts and no refunds: renewals, account rules and the faulty-item promise; 1 day is singular', () => {
  const r = run({ type: 'service', accounts: true, refundDays: '0', privacy: '' });
  assert.match(r.text, /cancel future renewals/);
  assert.match(r.text, /Keep your password secret/);
  assert.match(r.text, /All sales are final/);
  assert.match(r.text, /If the service does not work as described, we fix it/);
  assert.match(r.items[2].value, /publish a privacy policy/);
  assert.match(r.items[2].value, /no-refund rule is allowed/);
  assert.match(run({ refundDays: '1' }).text, /within 1 day of delivery/);
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run({ name: ' ' }), /business or site name/);
  assert.throws(() => run({ site: 'my shop' }), /like https:\/\/example.com/);
  assert.throws(() => run({ email: 'hello at x' }), /contact email/);
  assert.throws(() => run({ refundDays: '-1' }), /at least 0/);
  assert.throws(() => run({ refundDays: 'seven' }), /valid number for refund days/);
  assert.throws(() => run({ age: '10' }), /at least 13/);
  assert.throws(() => run({ type: 'blog' }), /Choose a valid site type/);
  assert.throws(() => run({ privacy: 'see footer' }), /privacy policy link/);
  assert.throws(() => run({ date: '2027-02-30' }), /Effective date is not a real calendar date/);
});
