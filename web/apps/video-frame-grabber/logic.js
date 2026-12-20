(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'video-frame-grabber', name: 'Video Frame Grabber', tagline: 'Save frames from a video',
    features: ['Opens MP4, WebM and other videos your browser can play; nothing is uploaded',
      'Frames at the times you type (seconds, m:ss or h:mm:ss), or one every N seconds', 'Full size or scaled down to 1280, 854, 640 or 320 pixels wide, keeping the shape',
      'Each frame as a PNG (exact) or JPEG (smaller) download, named with its number and time', 'A table of frame times you can copy or download as CSV',
      'A player under the file chooser shows the position when you pause, to find the times you want', 'Up to 60 frames at a time']
  };

  const MAX_FRAMES = 60;
  const MODES = { list: 'list', every: 'every' };
  const WIDTHS = { original: 0, 1280: 1280, 854: 854, 640: 640, 320: 320 };
  const FORMATS = { png: 'image/png', jpeg: 'image/jpeg' };

  /** The times typed in the box, in order: separated by commas, spaces, semicolons or new lines. */
  function readTimes(text, duration) {
    const parts = String(text || '').split(/[\s,;]+/).filter(Boolean);
    if (!parts.length) L.fail('Type at least one time, like 0:05 or 12.5.');
    if (parts.length > MAX_FRAMES) L.fail(`That is ${parts.length} times; the most at once is ${MAX_FRAMES}.`);
    return parts.map((p, i) => {
      const t = L.parseTime(p, `time ${i + 1} ("${p.slice(0, 12)}")`);
      if (t > duration + 0.006) L.fail(`Time ${i + 1} (${L.fmtTime(t)}) is after the end of the video, which is ${L.fmtTime(duration, 2)} long.`);
      return Math.min(t, duration);
    });
  }

  /** 0, every, 2 × every … up to (not including) the very end, where many videos have no picture. */
  function everyTimes(every, duration) {
    const n = Math.floor((duration - 1e-6) / every) + 1;
    if (n > MAX_FRAMES) L.fail(`One frame every ${L.fmt(every, 2)} s of a ${L.fmtTime(duration, 0)} video is ${n} frames; the most at once is ${MAX_FRAMES}. Use a longer gap (at least ${L.fmt(Math.ceil(duration / MAX_FRAMES * 10) / 10, 1)} s) or type the times.`);
    const out = [];
    for (let i = 0; i < n; i++) out.push(Math.round(i * every * 1e6) / 1e6);
    return out;
  }

  /** A file-name part for a time: 75.3 s → "1m15s", 3723 s → "1h02m03s" (whole seconds; the frame number keeps names apart). */
  function fileTime(t) {
    const s = Math.floor(t + 1e-9), h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), sec = s % 60;
    return (h ? h + 'h' + String(m).padStart(2, '0') + 'm' : m + 'm') + String(sec).padStart(2, '0') + 's';
  }

  const spec = {
    inputs: [
      { id: 'clip', label: 'Video file', type: 'video', wide: true },
      { id: 'mode', label: 'Which frames', type: 'select', value: 'list', options: [{ value: 'list', label: 'At the times I type' }, { value: 'every', label: 'One every N seconds' }] },
      { id: 'times', label: 'Times (for "at the times I type")', type: 'textarea', rows: 3, value: '0, 0:01, 0:02', help: 'Seconds (12.5), m:ss (1:05) or h:mm:ss, separated by commas or new lines.' },
      { id: 'every', label: 'Every N seconds (for "one every N seconds")', type: 'number', value: '5' },
      { id: 'width', label: 'Frame size', type: 'select', value: 'original', options: [
        { value: 'original', label: 'Same as the video' }, { value: '1280', label: '1280 px wide' }, { value: '854', label: '854 px wide' }, { value: '640', label: '640 px wide' }, { value: '320', label: '320 px wide' }] },
      { id: 'format', label: 'Save as', type: 'select', value: 'png', options: [{ value: 'png', label: 'PNG (exact, larger)' }, { value: 'jpeg', label: 'JPEG (smaller)' }] }
    ],
    compute(v) {
      const mode = L.choice(MODES, v.mode, 'way to pick frames');
      const maxW = L.choice(WIDTHS, v.width, 'frame size');
      const format = L.choice(FORMATS, v.format, 'file type');
      const every = mode === 'every' ? L.num(v.every, 'the gap between frames', { min: 0.04, max: 86400 }) : 0;
      const vid = L.videoInput(v.clip, 'this video');
      if (!vid) {
        return { items: [{ label: 'Video', value: 'Choose a video file above' }, { label: 'Times', value: 'Type 75 or 1:15 for 1 minute 15 seconds' }, { label: 'Most at once', value: MAX_FRAMES + ' frames' }],
          note: 'The video is read inside your browser; nothing is uploaded. MP4 (H.264) and WebM open in every current browser; HEVC or .mov files from some phones may not.' };
      }
      const times = mode === 'list' ? readTimes(v.times, vid.duration) : everyTimes(every, vid.duration);
      const w = maxW && maxW < vid.width ? maxW : vid.width;
      const h = w === vid.width ? vid.height : Math.max(1, Math.round(vid.height * w / vid.width));
      const frames = L.videoFrames(vid, times, w, h);
      const items = [
        { label: 'Frames', value: times.length + (times.length === 1 ? ' frame' : ' frames') },
        { label: 'Video', value: L.fmt(vid.width, 0) + ' × ' + L.fmt(vid.height, 0) + ' px, ' + L.fmtTime(vid.duration, 2) + ' long' },
        { label: 'Frame size', value: L.fmt(w, 0) + ' × ' + L.fmt(h, 0) + ' px' + (w === vid.width ? ' (full size)' : ' (scaled down)') }
      ];
      const base = String(vid.name || 'video').replace(/\.[A-Za-z0-9]{1,5}$/, '');
      const names = times.map((t, i) => L.imageFilename(base + '-' + String(i + 1).padStart(2, '0') + '-' + fileTime(t), format));
      const table = { caption: 'Frame times', columns: ['#', 'Time', 'Seconds', 'File name'], rows: times.map((t, i) => [i + 1, L.fmtTime(t, 2), L.fmt(t, 3), names[i]]) };
      if (!frames) return { grab: L.grabRequest('clip', times, w, h), items, table };
      return {
        items, table,
        images: frames.map((f, i) => ({ width: f.width, height: f.height, data: f.data, format, quality: 0.92, filename: names[i], caption: 'Frame ' + (i + 1) + ' at ' + L.fmtTime(f.time, 2), alt: 'Frame at ' + L.fmtTime(f.time, 2) })),
        note: 'Each frame has its own Download button. A frame is the picture the browser shows at that moment, which can be up to one frame (about 1/30 s) early or late in some videos.'
      };
    }
  };

  return { meta, spec, readTimes, everyTimes, fileTime };
});
