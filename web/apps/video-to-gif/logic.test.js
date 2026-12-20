const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');

const video = (extra) => Object.assign({ name: 'cat jump.mp4', type: 'video/mp4', size: 5e6, width: 1280, height: 720, duration: 20 }, extra);
const run = (clip, o) => app.spec.compute(Object.assign({ clip, start: '0', length: '3', fps: '10', width: '320', colors: '256', loop: true }, o));
/** Frames as the runtime grabs them: frame i is a solid colour (red when even, blue when odd). */
const grabbed = req => req.times.map((t, i) => {
  const d = new Uint8ClampedArray(req.width * req.height * 4);
  for (let p = 0; p < d.length; p += 4) d.set(i % 2 ? [0, 0, 255, 255] : [255, 0, 0, 255], p);
  return { time: t, width: req.width, height: req.height, data: d };
});

/** Reads the parts of a GIF the app controls: size, loop block, frame count and delays. */
function gifInfo(b) {
  let p = 13 + 3 * (2 << (b[10] & 7));
  const info = { sig: String.fromCharCode(...b.subarray(0, 6)), width: b[6] | (b[7] << 8), height: b[8] | (b[9] << 8), loops: false, frames: 0, delays: [] };
  for (;;) {
    const t = b[p++];
    if (t === 0x3B) return info;
    if (t === 0x21) {
      const label = b[p++];
      if (label === 0xF9) info.delays.push(b[p + 2] | (b[p + 3] << 8));
      if (label === 0xFF && String.fromCharCode(...b.subarray(p + 1, p + 12)) === 'NETSCAPE2.0') info.loops = true;
      for (let n = b[p++]; n; n = b[p++]) p += n;
      continue;
    }
    info.frames++; p += 9; p++; // descriptor, then LZW minimum code size
    for (let n = b[p++]; n; n = b[p++]) p += n;
  }
}

test('3 s at 10 fps from 1:00 asks for 30 frames 0.1 s apart at 320 × 180, then makes a looping GIF', () => {
  const v = video({ duration: 90 });
  const r1 = run(v, { start: '1:00' });
  assert.equal(r1.grab.times.length, 30);                      // 3 s × 10 fps
  assert.deepEqual(r1.grab.times.slice(0, 3), [60, 60.1, 60.2]);
  assert.equal(r1.grab.times[29], 62.9);
  assert.deepEqual([r1.grab.width, r1.grab.height], [320, 180]); // 720 × 320 / 1280
  const r2 = run(Object.assign(v, { frames: grabbed(r1.grab) }), { start: '1:00' });
  const g = gifInfo(r2.files[0].bytes);
  assert.equal(g.sig, 'GIF89a');
  assert.deepEqual([g.width, g.height, g.frames], [320, 180, 30]);
  assert.ok(g.delays.every(d => d === 10));                    // 100 / 10 fps hundredths
  assert.equal(g.loops, true);
  assert.equal(r2.files[0].filename, 'cat-jump.gif');
  assert.equal(r2.files[0].mime, 'image/gif');
  assert.equal(r2.items[1].value, '320 × 180 px, 30 frames at 10 fps');
  assert.equal(r2.items[2].value, '1:00.00 to 1:03.00 (3.00 s)');
  assert.match(r2.items[0].value, /^\d+(\.\d)? KB$|^\d+ bytes$/);
});

test('15 fps uses 7, 6, 7 hundredths; "play once" leaves out the loop block; the end of the video shortens the GIF', () => {
  const v = video({ duration: 4 });
  const r1 = run(v, { start: '3', length: '2', fps: '15', loop: false });
  assert.equal(r1.grab.times.length, 15);                      // only 1 s is left after 0:03
  assert.match(r1.note, /The video ends at 0:04\.00, so the GIF is 1\.00 s long, not 2\.00 s/);
  const r2 = run(Object.assign(v, { frames: grabbed(r1.grab) }), { start: '3', length: '2', fps: '15', loop: false });
  const g = gifInfo(r2.files[0].bytes);
  assert.deepEqual(g.delays.slice(0, 6), [7, 6, 7, 7, 6, 7]);
  assert.equal(g.delays.reduce((a, b) => a + b, 0), 100);    // 15 frames in exactly 1 s
  assert.equal(g.loops, false);
  assert.match(r2.note, /a mix of 6 and 7 hundredths per frame/);
});

test('a narrow video is never enlarged; size warnings start above 3 MB and 8 MB', () => {
  const r = run(video({ width: 200, height: 400 }), { width: '480' });
  assert.deepEqual([r.grab.width, r.grab.height], [200, 400]);
  assert.equal(app.sizeWarning(2 * 1048576), '');
  assert.match(app.sizeWarning(4 * 1048576), /^Large for a GIF/);
  assert.match(app.sizeWarning(9 * 1048576), /^Very large for a GIF/);
  assert.deepEqual(app.frameTimes(0, 0.1, 5, 10), [0]);        // at least one frame
});

test('no video yet gives guidance; bad settings are refused with friendly messages', () => {
  assert.equal(run('').items[0].value, 'Choose a video file above, then press Make GIF');
  assert.throws(() => run('', { length: '20' }), /length must be at most 15/);
  assert.throws(() => run('', { length: '0' }), /length must be at least 0\.1/);
  assert.throws(() => run('', { length: 'three' }), /valid number for the length/);
  assert.throws(() => run('', { fps: '30' }), /Choose a valid frame rate/);
  assert.throws(() => run('', { width: '1080' }), /Choose a valid width/);
  assert.throws(() => run('', { colors: '512' }), /Choose a valid number of colours/);
  assert.throws(() => run('', { start: '1:99' }), /seconds in the start must be below 60/);
  assert.throws(() => run(video({ duration: 5 }), { start: '5' }), /at or after the end of the video, which is 0:05\.00 long/);
});
