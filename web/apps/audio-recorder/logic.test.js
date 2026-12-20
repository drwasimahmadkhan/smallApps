const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');

const RATE = 48000;
const tone = (hz, amp, secs, rate) => new Float32Array(Math.round((secs || 1) * (rate || RATE))).map((x, i) => amp * Math.sin(2 * Math.PI * hz * i / (rate || RATE)));
const recording = (channels, extra) => Object.assign({ source: 'microphone', type: 'audio/webm;codecs=opus', size: 15000, duration: 1.02, blob: { size: 15000 },
  audio: { sampleRate: RATE, channels, name: 'voice-note', size: 15000 }, audioError: '' }, extra);
const run = (rec, o) => app.spec.compute(Object.assign({ rec, clean: true, rate: 'same', channels: 'mono', name: 'voice-note' }, o));

test('a 1 s, 440 Hz note at half volume: length, sizes and levels worked out by hand', () => {
  const r = run(recording([tone(440, 0.5)]));
  assert.equal(r.items[0].value, '0:01.0');
  assert.equal(r.items[1].value, 'WebM (Opus), 14.6 KB');                    // 15,000 / 1,024
  assert.equal(r.items[2].value, '48,000 Hz, mono, 16-bit, 93.8 KB');        // 44 + 48,000 × 2 = 96,044 bytes
  assert.equal(r.items[3].value, '-6.0 dBFS: good');                         // 20 log10(0.5) = −6.02
  assert.equal(r.items[4].value, '-9.0 dBFS');                               // sine RMS 0.5 / √2 = 0.3536 → −9.03
  assert.deepEqual(r.files.map(f => f.filename), ['voice-note.wav', 'voice-note.webm']);
  assert.equal(r.files[1].blob.size, 15000, 'the original is offered exactly as recorded');
  assert.match(r.svg, /^<svg /);
});

test('16 kHz WAV for speech: a third of the samples, the 440 Hz tone kept, a 12 kHz tone filtered out', () => {
  const r = run(recording([tone(440, 0.5)]), { rate: '16000' });
  const c = r.files[0].wav.channels[0];
  assert.equal(c.length, 16000);
  assert.equal(r.items[2].value, '16,000 Hz, mono, 16-bit, 31.3 KB');        // 44 + 16,000 × 2 = 32,044 bytes
  let worst = 0;
  for (let i = 1000; i < 15000; i++) worst = Math.max(worst, Math.abs(c[i] - 0.5 * Math.sin(2 * Math.PI * 440 * i / 16000)));
  assert.ok(worst < 0.002, 'tone matches the ideal 16 kHz samples, worst error ' + worst);
  // 12 kHz is above the new limit of 8 kHz: without a filter it would fold down to a false 4 kHz tone.
  const hiss = app.resample(tone(12000, 0.5), RATE, 16000);
  let s = 0; for (let i = 1000; i < 15000; i++) s += hiss[i] * hiss[i];
  assert.ok(Math.sqrt(s / 14000) < 0.005, 'a 12 kHz tone is cut by more than 37 dB');
  const dc = app.resample(new Float32Array(48000).fill(0.3), RATE, 22050);
  assert.equal(dc.length, 22050);
  assert.ok(dc.every(x => Math.abs(x - 0.3) < 1e-6), 'a steady level stays exact, edges included');
});

test('mono averages the channels; "as recorded" keeps stereo; levels warn about clipping and quiet notes', () => {
  const st = recording([new Float32Array(480).fill(0.6), new Float32Array(480).fill(0.2)]);
  const m = run(st);
  assert.equal(m.files[0].wav.channels.length, 1);
  assert.ok(Math.abs(m.files[0].wav.channels[0][7] - 0.4) < 1e-6); // (0.6 + 0.2) / 2
  assert.equal(run(st, { channels: 'keep' }).files[0].wav.channels.length, 2);
  assert.match(run(recording([tone(440, 1)])).items[3].value, /^0\.0 dBFS: clipped/);
  assert.match(run(recording([tone(440, 0.01)])).items[3].value, /^-40\.0 dBFS: very quiet/); // 20 log10(0.01)
  assert.match(run(recording([new Float32Array(480)])).items[3].value, /^silent: check that the right microphone/);
});

test('when the browser cannot decode its own recording, the original is still offered', () => {
  const r = run(recording(null, { audio: null, audioError: 'This file is not audio this browser can decode.', type: 'audio/mp4', duration: 3.4 }));
  assert.equal(r.items[0].value, '0:03.4 (timed while recording)');
  assert.match(r.items[2].value, /^not available: This file is not audio/);
  assert.equal(r.files.length, 1);
  assert.equal(r.files[0].filename, 'voice-note.m4a');
  assert.equal(r.files[0].preview, 'audio');
});

test('no recording yet gives guidance; bad settings and an empty recording are refused', () => {
  assert.equal(run('').items[0].value, 'Press Start recording, speak, then press Stop');
  assert.throws(() => run('', { rate: '96000' }), /Choose a valid WAV quality/);
  assert.throws(() => run('', { channels: 'surround' }), /Choose a valid channel setting/);
  assert.throws(() => run('', { name: 'x'.repeat(81) }), /80 characters or fewer/);
  assert.throws(() => run(recording([tone(440, 0.5)], { size: 0 })), /empty: the browser saved no data/);
  assert.equal(run(recording([tone(440, 0.5)]), { name: 'Meeting notes: 12/3' }).files[0].filename, 'Meeting-notes-12-3.wav');
});
