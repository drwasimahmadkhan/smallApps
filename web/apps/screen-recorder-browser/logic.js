(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'screen-recorder-browser', name: 'Screen Recorder (browser)', tagline: 'Record screen to a video file',
    features: ['Records a whole screen, one window or one browser tab, chosen in your browser\'s own sharing dialog',
      'Optionally adds your microphone; tab or system sound is included when the browser offers it', 'A red notice with the running time while it records; stops at your time limit or when you stop sharing',
      'Play it back, then download the video exactly as recorded (WebM in Chrome, Edge and Firefox; MP4 in Safari)', 'Shows length, file size, resolution and average bit rate',
      'Works on desktop Chrome, Edge and Firefox (and Safari 13 or later on a Mac); most phones and tablets cannot record the screen from a web page']
  };

  const FPS = { 15: 15, 30: 30, 60: 60 };
  const MAX_MINUTES = 120;

  function limitMinutes(text) { return L.num(text, 'the time limit', { min: 1, max: MAX_MINUTES, integer: true }); }

  function soundText(r) {
    if (!r.hasAudio) return 'none';
    if (r.withMic && r.sharedSound) return 'microphone and shared sound, mixed';
    if (r.withMic) return 'microphone';
    return 'shared tab or system sound';
  }

  const spec = {
    inputs: [
      { id: 'rec', label: 'Screen recording', type: 'record', source: 'screen', micOption: true, wide: true, maxSeconds: MAX_MINUTES * 60,
        options: v => {
          let max = 30;
          try { max = limitMinutes(v.limit); } catch (e) { /* the result shows the problem; record with the default */ }
          return { frameRate: L.own(FPS, v.fps, 30), maxSeconds: max * 60 };
        },
        help: 'Press Start, then pick a screen, window or tab in the dialog. To record sound from a tab, tick "Share tab audio" there (Chrome and Edge).' },
      { id: 'fps', label: 'Frames per second', type: 'select', value: '30', options: [{ value: '15', label: '15 (slides, documents: smaller)' }, { value: '30', label: '30 (most uses)' }, { value: '60', label: '60 (games, fast motion: larger)' }] },
      { id: 'limit', label: 'Stop by itself after (minutes)', type: 'number', value: '30', help: 'At most 120. Long recordings use a lot of memory, as the video is kept in the page until you download it.' },
      { id: 'name', label: 'File name', type: 'text', value: 'screen-recording' }
    ],
    compute(v) {
      L.choice(FPS, v.fps, 'frame rate');
      const limit = limitMinutes(v.limit);
      const name = String(v.name || '').trim();
      if (name.length > 80) L.fail('Keep the file name to 80 characters or fewer.');
      const rec = L.recordingInput(v.rec, 'the recording');
      if (!rec) {
        return { items: [{ label: 'Ready', value: 'Press Start recording and choose what to share' }, { label: 'Stops by itself after', value: limit + (limit === 1 ? ' minute' : ' minutes') }, { label: 'Saved as', value: 'WebM (MP4 in Safari)' }],
          note: 'Works in desktop Chrome, Edge and Firefox, and Safari 13 or later on a Mac. Most phones and tablets do not let web pages record the screen. The recording stays in this page until you download it: closing or reloading the tab loses it.' };
      }
      const ext = L.mediaExtension(rec.type);
      const secs = rec.duration;
      const items = [
        { label: 'Length', value: L.fmtTime(secs, 1) },
        { label: 'File size', value: L.fileSize(rec.size) },
        { label: 'Format', value: L.mediaFormatName(rec.type) },
        { label: 'Resolution', value: rec.width && rec.height ? L.fmt(rec.width, 0) + ' × ' + L.fmt(rec.height, 0) + ' px' : 'as shared' },
        { label: 'Average bit rate', value: secs >= 0.5 ? L.fmt(rec.size * 8 / secs / 1e6, 2) + ' Mbit/s' : '—' },
        { label: 'Sound', value: soundText(rec) }
      ];
      const notes = [];
      if (rec.note) notes.push(rec.note);
      if (ext === 'webm') notes.push('Browsers save WebM recordings without a stored length, so some players show no total time or cannot jump ahead; browsers and VLC play them fully. Convert to MP4 in another app if a site will not take WebM.');
      return {
        items,
        files: [{ label: (ext === 'bin' ? 'video' : L.mediaFormatName(rec.type).split(' (')[0] + ' video'), filename: L.mediaFilename(name || 'screen-recording', ext === 'bin' ? 'webm' : ext), blob: rec.blob, preview: 'video', caption: 'Recorded ' + L.fmtTime(secs, 1) }],
        note: notes.join(' ')
      };
    }
  };

  return { meta, spec };
});
