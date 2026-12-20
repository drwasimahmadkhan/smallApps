const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const defaults = () => Object.fromEntries(app.spec.inputs.map(i => [i.id, i.value]));
const run = over => app.spec.compute(Object.assign(defaults(), over));

test('WCAG contrast matches published values: black/white 21:1, #767676 on white 4.54:1, #1f2937 on white 14.68:1', () => {
  assert.equal(app.contrast('#000000', '#ffffff'), 21);
  assert.equal(Math.round(app.contrast('#767676', '#ffffff') * 100) / 100, 4.54);
  assert.equal(Math.round(app.contrast('#ffffff', '#1f2937') * 100) / 100, 14.68);
  const r = run({});
  assert.equal(r.items[1].value, '14.68:1 (passes AAA)');
  assert.equal(r.items[2].value, '5.17:1 (passes AA) with white text');
});

test('defaults: Accept and Reject of equal style, 180 days = 180 * 86400 seconds, consent scripts released only on Accept', () => {
  const r = run({});
  assert.equal(r.items[0].value, 'Accept and Reject, remembered for 180 days');
  assert.match(r.text, /<button type="button" id="cb-reject">Reject<\/button>\n    <button type="button" id="cb-accept">Accept<\/button>/);
  assert.match(r.text, /var NAME = "cookie_consent", DAYS = 180;/);
  assert.match(r.text, /max-age=' \+ DAYS \* 86400/);
  assert.match(r.text, /if \(choice === 'yes'\) runConsentScripts\(\); else if \(choice !== 'no'\) box\.hidden = false;/);
  assert.match(r.text, /<a href="\/privacy">Privacy policy<\/a>/);
  assert.equal(r.filename, 'cookie-banner.html');
});

test('typed text is escaped, notice mode has one button, a light button gets black text, and low contrast is flagged', () => {
  const r = run({ message: 'We use <b>cookies</b> & "more"', accept: '<script>x</script>', mode: 'notice', position: 'corner', button: '#facc15', bg: '#ffffff', fg: '#999' });
  assert.match(r.text, /We use &lt;b&gt;cookies&lt;\/b&gt; &amp; &quot;more&quot;/);
  assert.match(r.text, /id="cb-accept">&lt;script&gt;x&lt;\/script&gt;<\/button>/);
  assert.ok(!r.text.includes('cb-reject'));
  assert.match(r.text, /left:16px;bottom:16px;max-width:360px/);
  assert.match(r.items[2].value, /with black text$/);
  assert.equal(r.items[1].value, '2.85:1 (too low: needs 4.5:1 for AA)');
  assert.match(run({ policy: '' }).text, /visitors use it\.<\/p>/);
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => run({ message: '  ' }), /Enter the message/);
  assert.throws(() => run({ policy: 'javascript:alert(1)' }), /policy link/);
  assert.throws(() => run({ bg: 'blue' }), /background colour as a hex colour/);
  assert.throws(() => run({ days: '400' }), /at most 395/);
  assert.throws(() => run({ days: '0' }), /at least 1/);
  assert.throws(() => run({ days: '30.5' }), /whole number/);
  assert.throws(() => run({ cookie: 'my cookie;' }), /cookie name/);
  assert.throws(() => run({ reject: '' }), /Reject button text/);
  assert.throws(() => run({ position: 'middle' }), /Choose a valid position/);
});
