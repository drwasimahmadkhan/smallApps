const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const form = { text: 'SOS Help needed', direction: 'auto', wpm: '20', freq: '600', play: false };

test('text to Morse (ITU table): SOS, HELP and punctuation', () => {
  assert.equal(app.encode('SOS').out, '... --- ...');
  assert.equal(app.encode('Help me').out, '.... . .-.. .--. / -- .');
  assert.equal(app.encode('73!').out, '--... ...-- -.-.--');
  const e = app.encode('café ñ');
  assert.equal(e.out, '-.-. .- ..-. ..-..'); // ITU accented E is ..-..
  assert.deepEqual(e.skipped, ['Ñ']);
});

test('Morse to text with / , | or double spaces between words and • – symbols', () => {
  assert.equal(app.decode('... --- ... / .... . .-.. .--.').out, 'SOS HELP');
  assert.equal(app.decode('•••  –––  •••').out, 'S O S');
  assert.equal(app.decode('•••|–––').out, 'S O');
  assert.equal(app.decode('.... .. / - .... . .-. .').out, 'HI THERE');
  const bad = app.decode('...... .-');
  assert.equal(bad.out, '*A');
  assert.deepEqual(bad.unknown, ['......']);
});

test('PARIS timing: 43 units plus a 7-unit word gap is the standard 50; SOS is 27 units = 1.62 s at 20 WPM', () => {
  assert.equal(app.units(app.encode('PARIS').out), 43);
  assert.equal(app.units(app.encode('PARIS PARIS').out), 43 + 7 + 43);
  const r = app.spec.compute({ ...form, text: 'SOS' });
  assert.equal(r.items[4].value, '27'); // S 5 + O 11 + S 5 + two letter gaps of 3
  assert.equal(r.items[2].value, '1.6 s'); // 27 x 60 ms
  assert.equal(r.items[3].value, '60 ms (dash 180 ms)'); // 1200 / 20 WPM
});

test('auto-detects direction and round-trips', () => {
  const enc = app.spec.compute(form);
  assert.equal(enc.items[1].value, 'Text → Morse');
  const dec = app.spec.compute({ ...form, text: enc.text });
  assert.equal(dec.items[1].value, 'Morse → Text');
  assert.equal(dec.text, 'SOS HELP NEEDED');
  // Ticking "play" in Node (no audio) never throws.
  assert.doesNotThrow(() => { app.spec.compute(form); app.spec.compute({ ...form, play: true }); });
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...form, text: '   ' }), /Type some text/);
  assert.throws(() => app.spec.compute({ ...form, text: '... abc', direction: 'decode' }), /only contain dots, dashes/);
  assert.throws(() => app.spec.compute({ ...form, text: '¿¿', direction: 'encode' }), /None of these characters/);
  assert.throws(() => app.spec.compute({ ...form, wpm: 'fast' }), /valid number for Speed/);
  assert.throws(() => app.spec.compute({ ...form, wpm: '100' }), /at most 60/);
  assert.throws(() => app.spec.compute({ ...form, freq: '50' }), /at least 200/);
});

test('times near a whole minute round correctly', () => {
  assert.equal(app.seconds(1.62), '1.6 s');
  assert.equal(app.seconds(59.96), '1 min 0 s');
  assert.equal(app.seconds(119.76), '2 min 0 s'); // was shown as "1 min 60 s"
  assert.equal(app.seconds(125.4), '2 min 5 s');
  // PARIS PARIS ... 25 words at 5 WPM: 25 x 50 - 7 units = 1,243 units x 240 ms = 298.3 s
  const r = app.spec.compute({ ...form, text: Array(25).fill('PARIS').join(' '), wpm: '5' });
  assert.equal(r.items[2].value, '4 min 58 s');
  assert.equal(app.decode('..-..').out, 'É');
});
