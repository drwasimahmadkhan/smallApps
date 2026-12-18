const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');

const video = (extra) => Object.assign({ name: 'holiday.mp4', type: 'video/mp4', size: 1e6, width: 1920, height: 1080, duration: 12.5 }, extra);
const run = (clip, o) => app.spec.compute(Object.assign({ clip, mode: 'list', times: '0, 0:01, 0:02', every: '5', width: 'original', format: 'png' }, o));
/** Frames as the runtime would grab them: each pixel holds the frame number. */
const grabbed = req => req.times.map((t, i) => ({ time: t, width: req.width, height: req.height, data: new Uint8ClampedArray(req.width * req.height * 4).fill(i + 1) }));

test('typed times ask the runtime for those frames, then give one image per frame with a time table', () => {
  const v = video();
  assert.throws(() => run(v, { times: '0.5, 1:05.25' }), /Time 2 \(1:05\.3\) is after the end of the video, which is 0:12\.50 long/);
  const r1 = run(v, { times: '0.5, 0:05.25, 12.5', width: '640' });
  assert.deepEqual(r1.grab, { input: 'clip', times: [0.5, 5.25, 12.5], width: 640, height: 360 }); // 1080 × 640 / 1920 = 360
  const r2 = run(Object.assign(v, { frames: grabbed(r1.grab) }), { times: '0.5, 0:05.25, 12.5', width: '640' });
  assert.equal(r2.grab, undefined);
  assert.equal(r2.images.length, 3);
  assert.equal(r2.images[1].data[0], 2);
  assert.deepEqual(r2.images.map(i => i.filename), ['holiday-01-0m00s.png', 'holiday-02-0m05s.png', 'holiday-03-0m12s.png']);
  assert.equal(r2.images[1].caption, 'Frame 2 at 0:05.25');
  assert.deepEqual(r2.table.rows[1], [2, '0:05.25', '5.250', 'holiday-02-0m05s.png']);
  assert.equal(r2.items[2].value, '640 × 360 px (scaled down)');
  // 12.498 s is shown as 0:12.50; typing 12.5 asks for the last moment of the video.
  assert.deepEqual(run(video({ duration: 12.498 }), { times: '12.5' }).grab.times, [12.498]);
});

test('one frame every N seconds: 0, 5, 10 for a 12.5 s video, never the very last instant', () => {
  const r = run(video(), { mode: 'every', every: '5' });
  assert.deepEqual(r.grab.times, [0, 5, 10]);
  assert.deepEqual(r.grab.width, 1920);
  assert.deepEqual(run(video({ duration: 10 }), { mode: 'every', every: '5' }).grab.times, [0, 5]); // 10 s is the end itself
  assert.deepEqual(app.everyTimes(0.1, 0.35), [0, 0.1, 0.2, 0.3]);
  assert.throws(() => run(video({ duration: 600 }), { mode: 'every', every: '5' }), /a 10:00 video is 120 frames; the most at once is 60\. Use a longer gap \(at least 10\.0 s\)/);
});

test('JPEG frames, a narrower size never enlarges, and file-name times read h, m and s', () => {
  const small = video({ width: 480, height: 270 });
  const r1 = run(small, { width: '1280', format: 'jpeg', times: '1' });
  assert.deepEqual([r1.grab.width, r1.grab.height], [480, 270]); // already smaller than 1280: kept
  const r2 = run(Object.assign(small, { frames: grabbed(r1.grab) }), { width: '1280', format: 'jpeg', times: '1' });
  assert.equal(r2.images[0].format, 'image/jpeg');
  assert.equal(r2.images[0].filename, 'holiday-01-0m01s.jpg');
  assert.equal(app.fileTime(75.3), '1m15s');
  assert.equal(app.fileTime(3723), '1h02m03s');
});

test('no video yet gives guidance; bad settings and times are refused with friendly messages', () => {
  assert.equal(run('').items[0].value, 'Choose a video file above');
  assert.throws(() => run(video(), { times: '' }), /Type at least one time/);
  assert.throws(() => run(video(), { times: '1, soon' }), /time 2 \("soon"\)/);
  assert.throws(() => run(video(), { times: '0:61' }), /seconds in time 1 \("0:61"\) must be below 60/);
  assert.throws(() => run(video(), { times: new Array(61).fill('1').join(',') }), /61 times; the most at once is 60/);
  assert.throws(() => run('', { mode: 'every', every: '0' }), /gap between frames must be at least 0\.04/);
  assert.throws(() => run('', { width: '4k' }), /Choose a valid frame size/);
  assert.throws(() => run('', { format: 'gif' }), /Choose a valid file type/);
  assert.throws(() => run({ width: 640, height: 360, duration: Infinity }), /length of this video could not be read/);
  // 40 full-HD frames are 82.9 megapixels, over the 48 megapixel limit: the message suggests a smaller width.
  assert.throws(() => run(video({ duration: 400 }), { mode: 'every', every: '10' }), /40 frames of 1,920 × 1,080 pixels \(82\.9 megapixels in all\).*smaller width/);
});
