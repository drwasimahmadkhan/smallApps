(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'mockup-frame-generator', name: 'Mockup Frame Generator', tagline: 'Place screenshots in device frames',
    features: ['Puts a screenshot inside a simple phone, tablet, laptop or browser-window frame, drawn to fit the screenshot exactly (nothing is cropped)',
      'Phones and tablets turn sideways for landscape screenshots; the browser frame shows the web address you type',
      'Frame colour, background colour or a transparent background, and space around the device',
      'Good for app store pages, portfolios, client presentations and social posts; saved as PNG or JPEG in your browser']
  };

  const DEVICES = { phone: 'Phone', tablet: 'Tablet', laptop: 'Laptop', browser: 'Browser window' };
  const BACKS = { clear: 'Transparent (PNG only)', colour: 'Background colour' };
  const FORMATS = { 'image/png': 'PNG', 'image/jpeg': 'JPEG' };

  const clamp01 = x => (x < 0 ? 0 : x > 1 ? 1 : x);

  /** How much of the pixel whose centre is px, py lies inside the rounded rectangle (0 to 1, anti-aliased). */
  function coverage(px, py, x, y, w, h, r) {
    const rr = Math.max(0, Math.min(r, w / 2, h / 2));
    const qx = Math.abs(px - (x + w / 2)) - (w / 2 - rr), qy = Math.abs(py - (y + h / 2)) - (h / 2 - rr);
    const d = Math.hypot(Math.max(qx, 0), Math.max(qy, 0)) + Math.min(Math.max(qx, qy), 0) - rr;
    return clamp01(0.5 - d);
  }

  /** Paints a rounded rectangle of [r, g, b] (opacity a, 0-255) with smooth edges. */
  function fillRound(img, box, rgb, a) {
    const x0 = Math.max(0, Math.floor(box.x)), y0 = Math.max(0, Math.floor(box.y));
    const x1 = Math.min(img.width, Math.ceil(box.x + box.w)), y1 = Math.min(img.height, Math.ceil(box.y + box.h));
    const c = [rgb[0], rgb[1], rgb[2], 0], alpha = a === undefined ? 255 : a;
    for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) {
      const k = coverage(x + 0.5, y + 0.5, box.x, box.y, box.w, box.h, box.r || 0);
      if (k > 0) { c[3] = alpha * k; L.blendPixel(img.data, (y * img.width + x) * 4, c); }
    }
  }

  /** Draws `top` at whole pixels x, y, clipped to rounded corners of radius r. */
  function drawRounded(img, top, x, y, r) {
    const c = [0, 0, 0, 0];
    for (let j = 0; j < top.height; j++) for (let i = 0; i < top.width; i++) {
      const X = x + i, Y = y + j;
      if (X < 0 || Y < 0 || X >= img.width || Y >= img.height) continue;
      const k = coverage(i + 0.5, j + 0.5, 0, 0, top.width, top.height, r);
      if (k <= 0) continue;
      const s = (j * top.width + i) * 4;
      c[0] = top.data[s]; c[1] = top.data[s + 1]; c[2] = top.data[s + 2]; c[3] = top.data[s + 3] * k;
      L.blendPixel(img.data, (Y * img.width + X) * 4, c);
    }
  }

  /**
   * Frame geometry for a screen of w × h pixels, before padding. Returns { w, h } of the device, the
   * screen box (with its corner radius), and the parts to paint, all relative to the device's top-left corner.
   * Sizes are shares of the screen's shorter side s (phone, tablet) or its width (laptop, browser).
   */
  function frame(device, w, h) {
    const s = Math.min(w, h), land = w > h;
    if (device === 'phone' || device === 'tablet') {
      const phone = device === 'phone';
      const b = Math.max(4, Math.round((phone ? 0.045 : 0.06) * s));
      const screenR = Math.round((phone ? 0.1 : 0.02) * s);
      const out = { w: w + 2 * b, h: h + 2 * b, body: { x: 0, y: 0, w: w + 2 * b, h: h + 2 * b, r: screenR + b }, screen: { x: b, y: b, w, h, r: screenR }, parts: [] };
      if (phone) {
        const pw = Math.round(0.28 * s), ph = Math.round(0.075 * s), off = Math.round(0.025 * s);
        out.parts.push(land ? { kind: 'island', x: b + off, y: b + Math.round((h - pw) / 2), w: ph, h: pw, r: ph / 2 }
          : { kind: 'island', x: b + Math.round((w - pw) / 2), y: b + off, w: pw, h: ph, r: ph / 2 });
      } else {
        const d = Math.max(4, Math.round(0.016 * s));
        out.parts.push(land ? { kind: 'camera', x: Math.round((b - d) / 2), y: b + Math.round((h - d) / 2), w: d, h: d, r: d / 2 }
          : { kind: 'camera', x: b + Math.round((w - d) / 2), y: Math.round((b - d) / 2), w: d, h: d, r: d / 2 });
      }
      return out;
    }
    if (device === 'laptop') {
      const side = Math.max(6, Math.round(0.03 * w)), top = Math.max(8, Math.round(0.045 * w)), bottom = Math.max(8, Math.round(0.05 * w));
      const lidW = w + 2 * side, lidH = h + top + bottom, over = Math.round(0.08 * w), baseH = Math.max(6, Math.round(0.03 * w));
      const W = lidW + 2 * over, notchW = Math.round(0.15 * w), cam = Math.max(3, Math.round(top * 0.2));
      return { w: W, h: lidH + baseH,
        body: { x: over, y: 0, w: lidW, h: lidH, r: Math.round(0.02 * w) },
        screen: { x: over + side, y: top, w, h, r: 0 },
        parts: [{ kind: 'base', x: 0, y: lidH, w: W, h: baseH, r: Math.round(baseH / 2) },
          { kind: 'notch', x: Math.round((W - notchW) / 2), y: lidH, w: notchW, h: Math.max(2, Math.round(baseH * 0.35)), r: 0 },
          { kind: 'camera', x: over + Math.round((lidW - cam) / 2), y: Math.round((top - cam) / 2), w: cam, h: cam, r: cam / 2 }] };
    }
    // Browser window: a title bar with three window buttons and an address bar above the page
    const b = Math.max(1, Math.round(0.002 * w)), t = Math.max(24, Math.round(0.055 * w));
    const dot = Math.max(3, Math.round(t * 0.14)), barX = b + Math.round(t * 2.2), barH = Math.round(t * 0.6);
    const parts = [0, 1, 2].map(k => ({ kind: 'dot' + k, x: b + Math.round(t * 0.5) + k * Math.round(t * 0.45) - dot, y: b + Math.round(t / 2) - dot, w: 2 * dot, h: 2 * dot, r: dot }));
    parts.push({ kind: 'address', x: barX, y: b + Math.round((t - barH) / 2), w: b + w - Math.round(t * 0.5) - barX, h: barH, r: barH / 2 });
    return { w: w + 2 * b, h: h + t + 2 * b, body: { x: 0, y: 0, w: w + 2 * b, h: h + t + 2 * b, r: Math.max(4, Math.round(0.012 * w)) }, screen: { x: b, y: b + t, w, h, r: 0 }, bar: t, parts };
  }

  const mix = (a, b, t) => a.map((x, i) => Math.round(x + (b[i] - x) * t));
  const light = rgb => 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2] > 140;
  const DOTS = [[255, 95, 87], [254, 188, 46], [40, 200, 64]];

  const spec = {
    inputs: [
      { id: 'img', label: 'Screenshot', type: 'image', help: 'A phone, tablet, laptop or web page screenshot. Read in this browser only.' },
      { id: 'device', label: 'Device frame', type: 'select', value: 'phone', options: Object.keys(DEVICES).map(k => ({ value: k, label: DEVICES[k] })) },
      { id: 'width', label: 'Screenshot width inside the frame (pixels, 200-2400)', type: 'number', value: '600', help: 'The height follows the screenshot\'s shape.' },
      { id: 'frameColour', label: 'Frame colour', type: 'color', value: '#1c1c1e' },
      { id: 'url', label: 'Web address shown (browser window only)', type: 'text', value: 'myshop.pk' },
      { id: 'back', label: 'Background', type: 'select', value: 'colour', options: Object.keys(BACKS).map(k => ({ value: k, label: BACKS[k] })) },
      { id: 'backColour', label: 'Background colour', type: 'color', value: '#e8eef7' },
      { id: 'padding', label: 'Space around the device (% of its width, 0-30)', type: 'number', value: '8' },
      { id: 'format', label: 'Save as', type: 'select', value: 'image/png', options: Object.keys(FORMATS).map(k => ({ value: k, label: FORMATS[k] })) }
    ],
    compute(v) {
      const img = L.imageInput(v.img, 'the screenshot');
      const device = L.choice(DEVICES, v.device, 'device') && v.device;
      const sw = L.num(v.width, 'screenshot width', { integer: true, min: 200, max: 2400 });
      const fc = L.parseHexColor(v.frameColour, 'the frame colour');
      const back = L.choice(BACKS, v.back, 'background') && v.back;
      const bc = L.parseHexColor(v.backColour, 'the background colour');
      const padPct = L.num(v.padding, 'space around the device', { min: 0, max: 30 });
      const format = L.choice(FORMATS, v.format, 'file type') && v.format;
      if (back === 'clear' && format === 'image/jpeg') L.fail('JPEG cannot be transparent: choose PNG, or a background colour.');
      const url = String(v.url || '').trim();
      if (Array.from(url).length > 80) L.fail('Keep the web address to 80 characters or fewer.');
      const sh0 = img ? img.height : Math.round(sw * 19.5 / 9);
      const ratio = img ? img.height / img.width : sh0 / sw;
      if (ratio > 4 || ratio < 0.25) L.fail(`The screenshot is ${img.width} × ${img.height} pixels: more than 4 times longer one way than the other. Crop it first (a scrolling full-page capture is too long for a frame).`);
      const sh = Math.max(1, Math.round(sw * ratio));
      const f = frame(device, sw, sh);
      const pad = Math.round(f.w * padPct / 100);
      const W = f.w + 2 * pad, H = f.h + 2 * pad;
      const items = [
        { label: 'Mockup size', value: `${L.fmt(W, 0)} × ${L.fmt(H, 0)} pixels` },
        { label: 'Screen inside the frame', value: `${sw} × ${sh} pixels at ${pad + f.screen.x}, ${pad + f.screen.y}` },
        { label: 'Device', value: DEVICES[device] + (device === 'phone' || device === 'tablet' ? (sw > sh ? ', landscape' : ', portrait') : '') }
      ];
      if (!img) return { items: [{ label: 'Screenshot', value: 'Choose a screenshot above to frame it' }].concat(items.map(i => Object.assign({}, i, { label: i.label + ' (for a typical 9 : 19.5 phone screenshot)' }))) };
      const out = L.imageNew(W, H, back === 'clear' ? [0, 0, 0, 0] : bc.concat(255));
      const at = b => ({ x: b.x + pad, y: b.y + pad, w: b.w, h: b.h, r: b.r });
      fillRound(out, at(f.body), fc);
      const notes = [];
      const labels = [];
      for (const p of f.parts) {
        if (p.kind === 'base') fillRound(out, at(p), mix(fc, [255, 255, 255], 0.55));
        else if (p.kind === 'notch') fillRound(out, at(p), mix(fc, [255, 255, 255], 0.3));
        else if (p.kind === 'camera') fillRound(out, at(p), mix(fc, [0, 0, 0], 0.6).map((x, i) => Math.max(x, [30, 40, 60][i])));
        else if (p.kind.startsWith('dot')) fillRound(out, at(p), DOTS[+p.kind[3]]);
        else if (p.kind === 'address') {
          fillRound(out, at(p), mix(fc, light(fc) ? [0, 0, 0] : [255, 255, 255], 0.14));
          if (url) labels.push({ text: url, x: pad + p.x + Math.round(p.h * 0.6), y: pad + p.y + Math.round(p.h / 2), size: Math.max(9, Math.round(f.bar * 0.36)), color: light(fc) ? '#333333' : '#dddddd', baseline: 'middle', align: 'left', maxWidth: p.w - p.h, maxLines: 1 });
        }
      }
      const shot = sw === img.width && sh === img.height ? img : L.imageResize(img, sw, sh);
      const scr = at(f.screen);
      fillRound(out, scr, [0, 0, 0]); // behind a screenshot with transparent parts
      drawRounded(out, shot, scr.x, scr.y, f.screen.r);
      for (const p of f.parts) if (p.kind === 'island') fillRound(out, at(p), [0, 0, 0]);
      if (sw > img.width * 1.25) notes.push(`The screenshot (${img.width} pixels wide) is enlarged to ${sw} and may look soft; lower the width.`);
      const r = img.height / img.width;
      if ((device === 'laptop' || device === 'browser') && r > 1.2) notes.push('This is a tall screenshot: a phone frame suits it better.');
      const q = Math.max(r, 1 / r); // long side over short side: phones are about 2, tablets 1.3 to 1.6
      if (device === 'phone' && q < 1.5) notes.push('This screenshot is squarer than a phone screen; the tablet frame may suit it better.');
      if (device === 'tablet' && q > 1.9) notes.push('This screenshot is as long as a phone screen; the phone frame may suit it better.');
      const final = format === 'image/jpeg' ? L.imageFlatten(out, bc) : out;
      return {
        image: { width: W, height: H, data: final.data, format, quality: 0.92, labels, filename: (img.name || 'screenshot').replace(/\.[A-Za-z0-9]{1,5}$/, '') + '-' + device + '-mockup', caption: DEVICES[device] + ' frame', alt: 'Screenshot in a ' + DEVICES[device].toLowerCase() + ' frame' },
        items,
        note: notes.concat(['The frame is a plain, generic drawing (not any brand\'s device), sized around your screenshot so nothing is cut off; the phone\'s camera cut-out covers a little of the top centre.']).join(' ')
      };
    }
  };
  return { meta, spec, frame, coverage, fillRound, drawRounded };
});
