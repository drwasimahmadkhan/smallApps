const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');

const rec = extra => Object.assign({ source: 'screen', type: 'video/webm;codecs=vp9,opus', size: 7500000, duration: 60, blob: { size: 7500000 }, audio: null,
  width: 1920, height: 1080, withMic: false, hasAudio: false, sharedSound: false, note: '' }, extra);
const run = (r, o) => app.spec.compute(Object.assign({ rec: r, fps: '30', limit: '30', name: 'screen-recording' }, o));

test('a 1-minute, 7.5 MB recording: size, format, resolution and 1.00 Mbit/s worked out by hand', () => {
  const r = run(rec());
  assert.equal(r.items[0].value, '1:00.0');
  assert.equal(r.items[1].value, '7.15 MB');            // 7,500,000 / 1,048,576
  assert.equal(r.items[2].value, 'WebM (VP9, Opus)');
  assert.equal(r.items[3].value, '1,920 × 1,080 px');
  assert.equal(r.items[4].value, '1.00 Mbit/s');        // 7,500,000 × 8 bits / 60 s
  assert.equal(r.items[5].value, 'none');
  assert.equal(r.files[0].filename, 'screen-recording.webm');
  assert.equal(r.files[0].label, 'WebM video');
  assert.equal(r.files[0].blob.size, 7500000, 'the video is offered exactly as recorded');
  assert.match(r.note, /without a stored length/);
});

test('sound sources are named; Safari MP4 recordings keep their type; the stop reason is shown', () => {
  assert.equal(run(rec({ hasAudio: true, withMic: true, sharedSound: true })).items[5].value, 'microphone and shared sound, mixed');
  assert.equal(run(rec({ hasAudio: true, withMic: true })).items[5].value, 'microphone');
  assert.equal(run(rec({ hasAudio: true, sharedSound: true })).items[5].value, 'shared tab or system sound');
  const mp4 = run(rec({ type: 'video/mp4', note: 'Sharing was stopped, so the recording ended.' }), { name: 'Bug report #12' });
  assert.equal(mp4.files[0].filename, 'Bug-report-12.mp4');
  assert.equal(mp4.items[2].value, 'MP4');
  assert.match(mp4.note, /^Sharing was stopped/);
  assert.doesNotMatch(mp4.note, /WebM/);
});

test('the time limit and frame rate reach the recorder when Start is pressed', () => {
  const opts = app.spec.inputs[0].options;
  assert.deepEqual(opts({ fps: '15', limit: '5' }), { frameRate: 15, maxSeconds: 300 });
  assert.deepEqual(opts({ fps: '60', limit: 'abc' }), { frameRate: 60, maxSeconds: 1800 }); // a bad limit records with the 30-minute default
  assert.equal(app.spec.inputs[0].maxSeconds, 7200);
});

test('no recording yet gives guidance; bad settings and an empty recording are refused', () => {
  const r = run('');
  assert.equal(r.items[0].value, 'Press Start recording and choose what to share');
  assert.equal(r.items[1].value, '30 minutes');
  assert.match(r.note, /most phones and tablets/i);
  assert.throws(() => run('', { limit: '0' }), /time limit must be at least 1/);
  assert.throws(() => run('', { limit: '500' }), /time limit must be at most 120/);
  assert.throws(() => run('', { limit: '2.5' }), /time limit must be a whole number/);
  assert.throws(() => run('', { fps: '24' }), /Choose a valid frame rate/);
  assert.throws(() => run(rec({ size: 0 })), /empty: the browser saved no data/);
  assert.equal(run(rec({ duration: 0.2 })).items[4].value, '—', 'no bit rate from a fraction of a second');
});
