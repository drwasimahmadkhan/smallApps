(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'meme-generator', name: 'Meme Generator', tagline: 'Add top and bottom text to images',
    features: ['Classic meme text: bold white letters with a black outline at the top and bottom of your picture',
      'Or a caption style with white bands above and below, so the picture is not covered',
      'Text is wrapped and shrunk to fit the width (up to three lines each); capitals optional; Urdu and other scripts work',
      'Saves as JPEG or PNG in your browser; your picture is never uploaded']
  };

  const STYLES = { classic: 'Classic: outlined text over the picture', bands: 'Caption: black text on white bands above and below' };
  const FORMATS = { 'image/jpeg': 'JPEG (smaller, for sharing)', 'image/png': 'PNG (sharpest text)' };
  const FONT = "Impact, 'Arial Black', 'Arial Narrow Bold', sans-serif";
  const CHAR_W = 0.62;   // estimated width of a capital letter as a share of the text size (bold sans-serif)
  const MAX_LINES = 3;

  /** Greedy word wrap using the estimated letter width; a word longer than the line stays on its own line. */
  function wrap(text, size, maxWidth) {
    const per = Math.max(1, Math.floor(maxWidth / (size * CHAR_W)));   // letters that fit on one line
    const lines = [];
    for (const para of String(text).split('\n')) {
      let line = '';
      for (const word of para.split(/\s+/).filter(Boolean)) {
        const t = line ? line + ' ' + word : word;
        if (line && Array.from(t).length > per) { lines.push(line); line = word; } else line = t;
      }
      if (line) lines.push(line);
    }
    return lines;
  }

  /**
   * Text size and lines for one caption on a picture w pixels wide: starts at sizePct of the width and
   * shrinks in 5% steps until the text fits in MAX_LINES lines across 92% of the width (and its longest word
   * fits), but never below 3% of the width. Returns { size, lines, fits }.
   */
  function fitText(text, w, sizePct) {
    const maxWidth = w * 0.92, min = Math.max(8, Math.round(w * 0.03));
    let size = Math.max(min, Math.round(w * sizePct / 100));
    for (;;) {
      const lines = wrap(text, size, maxWidth);
      const longest = Math.max(0, ...lines.map(l => Array.from(l).length));
      const fits = lines.length <= MAX_LINES && longest * size * CHAR_W <= maxWidth;
      if (fits || size <= min) return { size, lines, fits };
      size = Math.max(min, Math.floor(size * 0.95));
    }
  }

  /** Layout of the whole meme: image size, where the picture goes, and the two text labels. */
  function layout(w, h, top, bottom, style, sizePct, upper) {
    const prep = t => (upper ? t.toUpperCase() : t);
    const T = top ? fitText(prep(top), w, sizePct) : null, B = bottom ? fitText(prep(bottom), w, sizePct) : null;
    const pad = Math.round(w * 0.03);
    const lh = s => Math.round(s * 1.1);
    const block = t => (t ? t.lines.length * lh(t.size) : 0);
    const out = { width: w, height: h, photoY: 0, labels: [], top: T, bottom: B, bands: null };
    const label = (t, y, baseline, dark) => ({ text: t.lines.join('\n'), x: Math.round(w / 2), y, size: t.size, lineHeight: lh(t.size), align: 'center', baseline,
      bold: true, font: FONT, color: dark ? '#000000' : '#ffffff', stroke: dark ? undefined : '#000000', maxWidth: Math.round(w * 0.96), maxLines: MAX_LINES + 1 });
    if (style === 'bands') {
      const topBand = T ? block(T) + 2 * pad : 0, botBand = B ? block(B) + 2 * pad : 0;
      out.height = h + topBand + botBand; out.photoY = topBand; out.bands = { top: topBand, bottom: botBand };
      if (T) out.labels.push(label(T, pad, 'top', true));
      if (B) out.labels.push(label(B, topBand + h + pad, 'top', true));
    } else {
      if (T) out.labels.push(label(T, pad, 'top', false));
      if (B) out.labels.push(label(B, h - pad, 'bottom', false));
    }
    return out;
  }

  const spec = {
    inputs: [
      { id: 'img', label: 'Picture', type: 'image', help: 'Read in this browser; it is not uploaded.' },
      { id: 'top', label: 'Top text', type: 'text', value: 'When the electricity comes back' },
      { id: 'bottom', label: 'Bottom text', type: 'text', value: 'For exactly five minutes' },
      { id: 'style', label: 'Style', type: 'select', value: 'classic', options: Object.keys(STYLES).map(k => ({ value: k, label: STYLES[k] })) },
      { id: 'size', label: 'Largest text size (% of the picture width, 4-20)', type: 'number', value: '10', help: 'Long text is made smaller automatically to fit.' },
      { id: 'upper', label: 'ALL CAPITALS', type: 'checkbox', value: true },
      { id: 'format', label: 'Save as', type: 'select', value: 'image/jpeg', options: Object.keys(FORMATS).map(k => ({ value: k, label: FORMATS[k] })) }
    ],
    compute(v) {
      const img = L.imageInput(v.img, 'the picture');
      const top = String(v.top || '').trim(), bottom = String(v.bottom || '').trim();
      if (!top && !bottom) L.fail('Type the top text, the bottom text, or both.');
      if (Array.from(top).length > 120 || Array.from(bottom).length > 120) L.fail('Keep each text to 120 characters or fewer: memes are read in a glance.');
      const style = L.choice(STYLES, v.style, 'style') && v.style;
      const sizePct = L.num(v.size, 'text size', { min: 4, max: 20 });
      const format = L.choice(FORMATS, v.format, 'file type') && v.format;
      if (!img) {
        const p = layout(800, 800, top, bottom, style, sizePct, !!v.upper);
        return { items: [{ label: 'Picture', value: 'Choose a picture above to make the meme' },
          { label: 'On an 800 pixel wide picture the top text would be', value: p.top ? `${p.top.size} px, ${p.top.lines.length} line(s)` : 'none' },
          { label: 'Bottom text', value: p.bottom ? `${p.bottom.size} px, ${p.bottom.lines.length} line(s)` : 'none' },
          { label: 'Style', value: STYLES[style] }] };
      }
      if (img.width < 100 || img.height < 50) L.fail(`The picture is ${img.width} × ${img.height} pixels; use one at least 100 pixels wide and 50 tall so the text can be read.`);
      const p = layout(img.width, img.height, top, bottom, style, sizePct, !!v.upper);
      const out = L.imageNew(p.width, p.height, [255, 255, 255, 255]);
      L.imageDraw(out, img, 0, p.photoY);
      const flat = format === 'image/jpeg' && L.imageSeeThrough(out) ? L.imageFlatten(out, [255, 255, 255]) : out;
      const notes = [];
      [['top', p.top], ['bottom', p.bottom]].forEach(([n, t]) => { if (t && !t.fits) notes.push(`The ${n} text is long for this picture even at the smallest size; shorten it or it may be cut off.`); });
      if (style === 'classic' && p.top && p.bottom && p.top.lines.length * p.top.size + p.bottom.lines.length * p.bottom.size > img.height * 0.8) notes.push('The two texts cover most of the picture; try the caption style or shorter text.');
      const desc = t => (t ? `${t.size} px, ${t.lines.length} line${t.lines.length > 1 ? 's' : ''}` : 'none');
      return {
        image: { width: flat.width, height: flat.height, data: flat.data, labels: p.labels, format, quality: 0.9, filename: (img.name || 'picture').replace(/\.[A-Za-z0-9]{1,5}$/, '') + '-meme', caption: STYLES[style], alt: 'Meme: ' + [top, bottom].filter(Boolean).join(' / ') },
        items: [
          { label: 'Meme size', value: `${L.fmt(p.width, 0)} × ${L.fmt(p.height, 0)} pixels` },
          { label: 'Top text', value: desc(p.top) },
          { label: 'Bottom text', value: desc(p.bottom) },
          { label: 'Style', value: STYLES[style] }
        ],
        note: notes.concat(['Text size is worked out from an estimate of letter width; check the preview. Impact is used where the device has it, otherwise a bold sans-serif. Only use pictures you have the right to share.']).join(' ')
      };
    }
  };
  return { meta, spec, wrap, fitText, layout };
});
