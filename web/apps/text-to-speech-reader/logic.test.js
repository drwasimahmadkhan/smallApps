const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const { spec, chunks, words, pickVoice, setSpeech } = app;
const base = { text: 'One two three. Four five! Six?', lang: 'en-GB', rate: '1', pitch: '1', from: '1', local: true, read: false };
const run = o => spec.compute(Object.assign({}, base, o));
const item = (r, label) => r.items.find(i => i.label === label).value;

function fakeSpeech(voices) {
  const log = { spoken: [], cancels: 0 };
  return {
    log,
    speechSynthesis: { speak: u => log.spoken.push(u), cancel: () => { log.cancels++; }, getVoices: () => voices },
    SpeechSynthesisUtterance: function (t) { this.text = t; }
  };
}

test('splits text into sentences, including Urdu full stops, and counts words', () => {
  setSpeech(null);
  assert.deepEqual(chunks('One two three. Four five! Six?'), ['One two three.', 'Four five!', 'Six?']);
  assert.deepEqual(chunks('یہ پہلا جملہ ہے۔ یہ دوسرا ہے؟'), ['یہ پہلا جملہ ہے۔', 'یہ دوسرا ہے؟']);
  assert.equal(words('  One two\nthree  '), 3);
  // 50 words of "abcd" = 249 characters: cut at the last space before 200 -> 40 words + 10 words
  const long = chunks(Array(50).fill('abcd').join(' '));
  assert.equal(long.length, 2);
  assert.equal(long[0].length, 199);
  assert.equal(long[1], Array(10).fill('abcd').join(' '));
});

test('length and listening-time estimate at 150 words a minute', () => {
  setSpeech(null);
  const r = run({});
  assert.equal(item(r, 'Length'), '6 words in 3 sentences');
  assert.equal(item(r, 'Listening time (estimate)'), '0 min 2 s at 1× speed'); // 6/150 min = 2.4 s
  const big = run({ text: Array(300).fill('word').join(' ') + '.', rate: '2' });
  assert.equal(item(big, 'Listening time (estimate)'), '1 min 0 s at 2× speed'); // 300/(150*2) = 1 min
  assert.equal(r.table.rows.length, 3);
  assert.match(item(r, 'Status'), /cannot read aloud/);
});

test('picks a matching voice, on-device first', () => {
  const voices = [
    { name: 'Online UK', lang: 'en-GB', localService: false },
    { name: 'Device UK', lang: 'en-GB', localService: true },
    { name: 'Device US', lang: 'en-US', localService: true },
    { name: 'Urdu', lang: 'ur-PK', localService: true }
  ];
  assert.equal(pickVoice(voices, 'en-GB', true).voice.name, 'Device UK');
  assert.equal(pickVoice(voices, 'en-GB', false).voice.name, 'Online UK');
  assert.equal(pickVoice(voices, 'en-IN', true).voice.name, 'Device UK'); // same language, other accent
  assert.equal(pickVoice(voices, 'en-GB', true).count, 3);
  assert.equal(pickVoice(voices, 'hi-IN', true).voice, null);
});

test('reads each sentence with the chosen settings, and stops when unticked', () => {
  const f = fakeSpeech([{ name: 'Device UK', lang: 'en-GB', localService: true }]);
  setSpeech(f);
  const r = run({ read: true, rate: '1.5', pitch: '0.8', from: '2' });
  assert.deepEqual(f.log.spoken.map(u => u.text), ['Four five!', 'Six?']);
  assert.equal(f.log.spoken[0].lang, 'en-GB');
  assert.equal(f.log.spoken[0].rate, 1.5);
  assert.equal(f.log.spoken[0].pitch, 0.8);
  assert.equal(f.log.spoken[0].voice.name, 'Device UK');
  assert.equal(item(r, 'Status'), 'Reading sentence 2 of 3');
  run({ read: true, rate: '1.5', pitch: '0.8', from: '2' }); // same settings: no repeat
  assert.equal(f.log.spoken.length, 2);
  const cancelsBefore = f.log.cancels;
  assert.match(item(run({ read: false }), 'Status'), /Ready/);
  assert.equal(f.log.cancels, cancelsBefore + 1);
  f.log.spoken[1].onend && f.log.spoken[1].onend();
  setSpeech(null);
});

test('refuses bad input', () => {
  setSpeech(null);
  assert.throws(() => run({ text: '   ' }), /Paste or type/);
  assert.throws(() => run({ rate: '3' }), /Speed/);
  assert.throws(() => run({ pitch: 'x' }), /Pitch/);
  assert.throws(() => run({ lang: 'xx-XX' }), /language/);
  assert.throws(() => run({ from: '4' }), /sentence number/);
  assert.throws(() => run({ text: 'a'.repeat(50001) }), /50,000/);
});
