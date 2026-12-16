(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'speech-timer-estimator',
    name: 'Speech Timer Estimator',
    tagline: 'Speaking time of a script',
    features: ['Speaking time at a slow, average or fast pace, or your own words per minute',
      'Adds a pause at each paragraph', 'Tells you how many words to cut or add to hit a time limit',
      'Time at five common speaking speeds side by side; works for English and Urdu scripts']
  };
  const PACES = { slow: 110, average: 130, fast: 160 };
  const MAX = 500000;

  // L.num also reads 0x/0b/0o forms; only plain decimal numbers are accepted here.
  function num(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim().replace(/,/g, '');
    if (s !== '' && !/^[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?$/i.test(s)) L.fail(`Enter a valid number for ${label}.`);
    return L.num(value, label, opts);
  }
  const blank = x => x === undefined || x === null || String(x).trim() === '';

  function countWords(text) { return (String(text).match(/[\p{L}\p{M}\p{N}]+(?:['’.,-][\p{L}\p{M}\p{N}]+)*/gu) || []).length; }
  function countParagraphs(text) { return String(text).split(/\r?\n/).filter(l => countWords(l) > 0).length; }

  /** Seconds to speak `words` at `wpm`, plus `pause` seconds between each of `paras` paragraphs. */
  function seconds(words, wpm, paras, pause) { return words / wpm * 60 + Math.max(0, paras - 1) * pause; }

  function clock(sec) {
    const s = Math.round(sec);
    const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), r = s % 60;
    return (h ? h + ':' + String(m).padStart(2, '0') : String(m)) + ':' + String(r).padStart(2, '0');
  }

  const spec = {
    inputs: [
      { id: 'script', label: 'Your script', type: 'textarea', rows: 8, value: 'Assalam-o-Alaikum and good morning, everyone.\nToday I will talk about saving electricity at home.\nSmall habits, like switching off fans in empty rooms, add up to real savings on the monthly bill.\nThank you.', wide: true },
      { id: 'pace', label: 'Speaking pace', type: 'select', value: 'average', options: [
        { value: 'slow', label: 'Slow and clear, 110 words a minute' }, { value: 'average', label: 'Average, 130 words a minute' },
        { value: 'fast', label: 'Fast, 160 words a minute' }, { value: 'custom', label: 'My own speed' }] },
      { id: 'wpm', label: 'My own speed (words a minute)', type: 'number', value: '140', help: 'Used only when the pace is "My own speed". Time yourself reading one minute aloud to find it.' },
      { id: 'pause', label: 'Pause at each new paragraph (seconds)', type: 'number', value: '2', help: 'Each line with words counts as a paragraph.' },
      { id: 'target', label: 'Time limit (minutes, optional)', type: 'number', value: '' }
    ],
    compute(v) {
      const text = String(v.script === undefined || v.script === null ? '' : v.script);
      if (text.length > MAX) L.fail('The script is too long (over 500,000 characters).');
      const words = countWords(text);
      if (!words) L.fail('Paste your script to time it.');
      let wpm;
      if (v.pace === 'custom') wpm = num(v.wpm, 'My own speed', { min: 50, max: 300 });
      else if (PACES[v.pace]) wpm = PACES[v.pace];
      else L.fail('Choose a speaking pace.');
      const pause = blank(v.pause) ? 0 : num(v.pause, 'Pause at each paragraph', { min: 0, max: 60 });
      const paras = countParagraphs(text);
      const total = seconds(words, wpm, paras, pause);
      const pauses = Math.max(0, paras - 1) * pause;
      const items = [
        { label: 'Speaking time', value: clock(total) + ' (min:sec)' },
        { label: 'Words', value: L.fmtSmart(words) },
        { label: 'Pace', value: `${L.fmtSmart(wpm, 1)} words a minute` },
        { label: 'Paragraphs', value: String(paras) },
        { label: 'Pauses included', value: clock(pauses) }
      ];
      if (!blank(v.target)) {
        const target = num(v.target, 'Time limit', { positive: true, max: 600 });
        const fit = Math.floor(Math.max(0, target * 60 - pauses) * wpm / 60);
        const diff = words - fit;
        items.splice(1, 0, { label: `Against ${L.fmtSmart(target, 2)} minute${target === 1 ? '' : 's'}`, highlight: diff > 0,
          value: diff > 0 ? `Over: cut about ${L.fmtSmart(diff)} words (${L.fmtSmart(fit)} fit)` : diff < 0 ? `Under: room for about ${L.fmtSmart(-diff)} more words` : 'Exactly on time' });
      }
      const speeds = [100, 120, 130, 150, 170];
      return {
        items,
        table: { caption: 'At other speeds (same pauses)', columns: ['Words a minute', 'Speaking time'], rows: speeds.map(s => [s, clock(seconds(words, s, paras, pause))]) },
        note: 'An estimate: numbers, dates and abbreviations take longer to say than one word, and nerves usually make people speak faster. Rehearse with a stopwatch.'
      };
    }
  };
  return { meta, spec, countWords, countParagraphs, seconds, clock };
});
