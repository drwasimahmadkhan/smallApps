(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'aspect-ratio-calculator', name: 'Aspect Ratio Calculator', tagline: 'Resize keeping aspect ratio',
    features: ['Simplest ratio of any size (1920 × 1080 = 16:9) and the nearest common ratio', 'Type a new width or height and get the other side',
      'Give both to fit inside a box (no cropping) or fill it (with the crop shown)', 'Round to whole or even pixels for video, or keep decimals for prints',
      'A table of common widths at the same ratio'] };

  const COMMON = [['1:1', 1], ['5:4', 5 / 4], ['4:3', 4 / 3], ['3:2', 3 / 2], ['16:10', 16 / 10], ['16:9', 16 / 9], ['1.85:1 (cinema)', 1.85],
    ['2:1', 2], ['21:9 (ultrawide, really 64:27)', 64 / 27], ['2.39:1 (cinemascope)', 2.39], ['4:5 (portrait post)', 4 / 5], ['3:4', 3 / 4], ['2:3', 2 / 3], ['9:16 (phone, reels)', 9 / 16]];
  const ROUND = {
    px: { label: 'Whole pixels', f: x => Math.round(x), min: 1, show: x => L.fmt(x, 0) },
    even: { label: 'Even pixels (video)', f: x => 2 * Math.round(x / 2), min: 2, show: x => L.fmt(x, 0) },
    dec: { label: 'Keep 2 decimals (cm, inches)', f: x => L.round(x, 2), min: 0.01, show: x => L.fmtSmart(x, 2) }
  };
  /** A rounded side: never 0, so a very thin picture still gets at least 1 px (2 for video). */
  const side = (rd, x) => Math.max(rd.min, rd.f(x));

  function gcd(a, b) { while (b) { const t = a % b; a = b; b = t; } return a; }

  function ratioText(w, h) {
    // Sizes with up to 3 decimals (8.5 × 11 inches) are scaled to whole numbers first: 17:22.
    for (let k = 1; k <= 1000; k *= 10) {
      const a = Math.round(w * k), b = Math.round(h * k);
      if (Math.abs(a - w * k) < 1e-6 && Math.abs(b - h * k) < 1e-6 && a > 0 && b > 0) { const g = gcd(a, b); return `${a / g}:${b / g}`; }
    }
    return `${L.fmtSmart(w / h, 4)}:1`;
  }
  function nearest(r) {
    let best = COMMON[0];
    for (const c of COMMON) if (Math.abs(Math.log(c[1] / r)) < Math.abs(Math.log(best[1] / r))) best = c;
    return { name: best[0], off: (r / best[1] - 1) * 100 };
  }

  /** Fit (contain) and fill (cover) a w x h picture into a box bw x bh. */
  function fitFill(w, h, bw, bh) {
    const fit = Math.min(bw / w, bh / h), fill = Math.max(bw / w, bh / h);
    return { fit: { w: w * fit, h: h * fit, scale: fit }, fill: { w: w * fill, h: h * fill, scale: fill } };
  }

  const blank = x => x === undefined || x === null || String(x).trim() === '';
  const MAX = 1e6;

  const spec = {
    inputs: [
      { id: 'w', label: 'Original width', type: 'number', value: '1920' },
      { id: 'h', label: 'Original height', type: 'number', value: '1080' },
      { id: 'nw', label: 'New width (optional)', type: 'number', value: '1280' },
      { id: 'nh', label: 'New height (optional)', type: 'number', value: '', help: 'Fill one to get the other. Fill both to fit the picture inside that box.' },
      { id: 'round', label: 'Round results to', type: 'select', value: 'px', options: Object.keys(ROUND).map(k => ({ value: k, label: ROUND[k].label })) }
    ],
    compute(v) {
      const w = L.num(v.w, 'Original width', { positive: true, max: MAX });
      const h = L.num(v.h, 'Original height', { positive: true, max: MAX });
      const rd = L.choice(ROUND, v.round, 'rounding');
      const nw = blank(v.nw) ? null : L.num(v.nw, 'New width', { positive: true, max: MAX });
      const nh = blank(v.nh) ? null : L.num(v.nh, 'New height', { positive: true, max: MAX });
      const r = w / h;
      const near = nearest(r);
      const items = [];
      const exact = x => (Math.abs(side(rd, x) - x) < 1e-9 ? '' : ` (exactly ${L.fmtSmart(x, 4)})`);
      if (nw !== null && nh !== null) {
        const ff = fitFill(w, h, nw, nh);
        items.push({ label: `Fit inside ${rd.show(nw)} × ${rd.show(nh)} (no crop)`, value: `${rd.show(side(rd, ff.fit.w))} × ${rd.show(side(rd, ff.fit.h))}`, highlight: true });
        const bars = ff.fit.w < nw - 1e-9 ? `${rd.show(rd.f(nw - ff.fit.w))} of empty width (side bars)` : ff.fit.h < nh - 1e-9 ? `${rd.show(rd.f(nh - ff.fit.h))} of empty height (top and bottom bars)` : 'none, same shape';
        items.push({ label: 'Empty space when fitted', value: bars });
        const crop = ff.fill.w > nw + 1e-9 ? `${rd.show(rd.f(ff.fill.w - nw))} cut from the width` : ff.fill.h > nh + 1e-9 ? `${rd.show(rd.f(ff.fill.h - nh))} cut from the height` : 'nothing cut';
        items.push({ label: 'Fill the box instead', value: `${rd.show(side(rd, ff.fill.w))} × ${rd.show(side(rd, ff.fill.h))}, ${crop}` });
        items.push({ label: 'Scale when fitted', value: L.fmt(ff.fit.scale * 100, 2) + '%' });
      } else if (nw !== null) {
        const nh2 = nw / r;
        items.push({ label: 'New size', value: `${rd.show(nw)} × ${rd.show(side(rd, nh2))}`, highlight: true });
        items.push({ label: 'New height', value: rd.show(side(rd, nh2)) + exact(nh2) });
        items.push({ label: 'Scale', value: L.fmt(nw / w * 100, 2) + '%' });
      } else if (nh !== null) {
        const nw2 = nh * r;
        items.push({ label: 'New size', value: `${rd.show(side(rd, nw2))} × ${rd.show(nh)}`, highlight: true });
        items.push({ label: 'New width', value: rd.show(side(rd, nw2)) + exact(nw2) });
        items.push({ label: 'Scale', value: L.fmt(nh / h * 100, 2) + '%' });
      }
      items.push({ label: 'Aspect ratio', value: ratioText(w, h), highlight: nw === null && nh === null });
      items.push({ label: 'Width ÷ height', value: L.fmtSmart(r, 4) });
      items.push({ label: 'Nearest common ratio', value: Math.abs(near.off) < 0.005 ? `${near.name} (exact)` : `${near.name} (${near.off > 0 ? 'wider' : 'narrower'} by ${L.fmt(Math.abs(near.off), 2)}%)` });
      const widths = r >= 1 ? [640, 1280, 1920, 2560, 3840] : [360, 720, 1080, 1440, 2160];
      return {
        items,
        table: { caption: 'Common widths at this ratio', columns: ['Width', 'Height', 'Exact?'],
          rows: widths.map(x => { const y = x / r; return [L.fmt(x, 0), rd.show(side(rd, y)), Math.abs(y - Math.round(y)) < 1e-9 ? 'yes' : 'rounded from ' + L.fmtSmart(y, 2)]; }) }
      };
    }
  };
  return { meta, spec, ratioText, nearest, fitFill, gcd };
});
