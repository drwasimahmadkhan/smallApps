const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');

// A 10-samples-a-second test signal keeps the arithmetic easy to check by hand.
const flat = (value, n, rate) => ({ sampleRate: rate || 10, channels: [new Float32Array(n).fill(value)], name: 'talk.mp3', size: 1234 });
const run = (file, o) => app.spec.compute(Object.assign({ file, start: '0', end: '', fadeIn: '0', fadeOut: '0', normalise: 'off', channels: 'keep', name: '' }, o));
const near = (a, b, tol) => assert.ok(Math.abs(a - b) <= (tol || 1e-6), `${a} is not ${b}`);

test('cuts 0.5 s to 1.5 s of a 2 s file to exactly 10 samples, with linear fades', () => {
  const r = run(flat(0.5, 20), { start: '0.5', end: '1.5', fadeIn: '0.3', fadeOut: '0.2' });
  const clip = r.files[0].wav.channels[0];
  assert.equal(clip.length, 10);                 // (1.5 − 0.5) s × 10 per second
  // fade-in over 3 samples: gains 0, 1/3, 2/3; fade-out over 2: gains 1/2, 0 at the very end
  const want = [0, 0.5 / 3, 1 / 3, 0.5, 0.5, 0.5, 0.5, 0.5, 0.25, 0];
  want.forEach((x, i) => near(clip[i], x));
  assert.equal(r.items[0].value, '0:01.00 (1.000 s)');
  assert.equal(r.items[1].value, '0:00.50 to 0:01.50 of 0:02.00');
  assert.equal(r.items[4].value, '0.30 s in, 0.20 s out');
  assert.equal(r.items[5].value, '10 Hz, mono, 16-bit, 64 bytes'); // 44-byte header + 10 samples × 2 bytes
  assert.equal(r.files[0].filename, 'talk-clip.wav');
});

test('times can be typed as m:ss, and a blank end keeps to the end of the file', () => {
  const a = flat(0.25, 900);                     // 90 s
  const r = run(a, { start: '1:15', end: '' });  // 75 s to 90 s
  assert.equal(r.files[0].wav.channels[0].length, 150);
  assert.equal(r.items[1].value, '1:15.00 to 1:30.00 of 1:30.00');
  const r2 = run(a, { start: '0:01.5', end: '0:02' });
  assert.equal(r2.files[0].wav.channels[0].length, 5);
  // A 1.996 s file is shown as 0:02.00; typing that end is taken as the very end (1,996 samples at 1 kHz).
  const odd = flat(0.25, 1996, 1000);
  assert.equal(run(odd, { end: '0:02.00' }).files[0].wav.channels[0].length, 1996);
  assert.throws(() => run(odd, { end: '2.01' }), /only 0:02\.00 long/);
});

test('normalising sets the loudest peak to −6 dBFS (0.501187), and stereo mixes to mono by averaging', () => {
  const r = run(flat(0.25, 20), { normalise: '-6' });
  near(r.files[0].wav.channels[0][3], Math.pow(10, -6 / 20), 1e-6); // 10^(−6/20) = 0.501187
  assert.equal(r.items[2].value, '-12.0 dBFS → -6.0 dBFS'); // 20 log10(0.25) = −12.04
  assert.equal(r.items[3].value, '+6.04 dB');    // 20 log10(0.501187 / 0.25)
  const st = { sampleRate: 10, channels: [new Float32Array(10).fill(0.6), new Float32Array(10).fill(0.2)], name: 'song.wav' };
  const m = run(st, { channels: 'mono' });
  assert.equal(m.files[0].wav.channels.length, 1);
  near(m.files[0].wav.channels[0][0], 0.4);      // (0.6 + 0.2) / 2
  assert.match(m.items[5].value, /mono/);
  assert.equal(run(st).files[0].wav.channels.length, 2);
});

test('a real-rate tone: cutting 0.5 s to 1.5 s of a 1 kHz sine at 44.1 kHz keeps 44,100 samples in phase', () => {
  const rate = 44100, n = 2 * rate;
  const sine = new Float32Array(n).map((x, i) => Math.sin(2 * Math.PI * 1000 * i / rate));
  const r = run({ sampleRate: rate, channels: [sine], name: 'tone.wav' }, { start: '0.5', end: '1.5' });
  const c = r.files[0].wav.channels[0];
  assert.equal(c.length, 44100);
  near(c[0], Math.sin(2 * Math.PI * 1000 * 22050 / rate), 1e-5); // sample 22,050 of the original
  near(c[11], Math.sin(2 * Math.PI * 1000 * 22061 / rate), 1e-5);
  assert.match(r.items[2].value, /^0\.0 dBFS → 0\.0 dBFS$/);      // a full-scale sine peaks at 1
  assert.match(r.svg, /^<svg /);
  assert.match(r.svg, /fill-opacity="0\.55"/);                    // the cut-off parts are greyed
});

test('bad times, fades and settings are refused with friendly messages', () => {
  const a = flat(0.5, 20); // 2 s
  assert.throws(() => run(a, { end: '3' }), /only 0:02\.00 long, so the end can be at most that/);
  assert.throws(() => run(a, { start: '1.5', end: '1' }), /The end \(0:01\.0\) must be after the start \(0:01\.5\)/);
  assert.throws(() => run(a, { start: '2' }), /at or past the end of the file/);
  assert.throws(() => run(a, { start: '0:75' }), /seconds in the start must be below 60/);
  assert.throws(() => run(a, { start: 'ten' }), /Enter the start in seconds/);
  assert.throws(() => run(a, { fadeIn: '1.5', fadeOut: '1' }), /fades \(1\.50 s in \+ 1\.00 s out\) are longer than the clip \(2\.00 s\)/);
  assert.throws(() => run(a, { fadeIn: '-1' }), /fade-in must be at least 0/);
  assert.throws(() => run(a, { fadeOut: 'abc' }), /valid number for the fade-out/);
  assert.throws(() => run(a, { normalise: 'max' }), /Choose a valid volume setting/);
  assert.throws(() => run({ sampleRate: 10, channels: [new Float32Array(0)] }), /This audio is empty/);
});

test('no file gives guidance; a silent clip is not normalised; the original file is never changed', () => {
  const r = run('');
  assert.equal(r.items[0].value, 'Choose an audio file above to trim it');
  assert.equal(r.files, undefined);
  const quiet = flat(0, 20);
  const q = run(quiet, { normalise: '-1' });
  assert.equal(q.items[2].value, 'silent → silent');
  assert.match(q.note, /silent, so it was not normalised/);
  const a = flat(0.5, 20);
  run(a, { fadeIn: '1', normalise: '-1' });
  assert.equal(a.channels[0][0], 0.5, 'the decoded file is left as it was');
  assert.match(run(flat(0.01, 20), { normalise: '-1' }).note, /Raised by 39\.0 dB/); // 20 log10(0.891 / 0.01)
});
