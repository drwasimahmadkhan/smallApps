(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'responsive-breakpoint-tester', name: 'Responsive Breakpoint Tester', tagline: 'Preview a URL at common device widths',
    features: ['Makes a small preview page (an HTML file you download and open) that shows your URL side by side at phone, tablet, laptop and desktop widths',
      'Each frame is the real CSS width (360, 390, 768, 1366 and so on), shrunk on screen so wide ones fit; works with http://localhost while you develop',
      'A table of the common device sizes with the Bootstrap 5 and Tailwind CSS breakpoint each one falls in, and the matching media queries',
      'Add your own widths; nothing is fetched or uploaded by this page']
  };

  // CSS viewport sizes of common devices (the screen size in CSS pixels; a browser's own bars make the page area a little shorter).
  const DEVICES = [
    { name: 'Small Android phone', w: 360, h: 640, group: 'phone' },
    { name: 'iPhone SE', w: 375, h: 667, group: 'phone' },
    { name: 'iPhone 14', w: 390, h: 844, group: 'phone' },
    { name: 'Pixel 7', w: 412, h: 915, group: 'phone' },
    { name: 'Older iPad (portrait)', w: 768, h: 1024, group: 'tablet' },
    { name: 'iPad Air (portrait)', w: 820, h: 1180, group: 'tablet' },
    { name: 'Older iPad (landscape)', w: 1024, h: 768, group: 'tablet' },
    { name: 'Laptop (HD)', w: 1366, h: 768, group: 'desktop' },
    { name: 'Laptop (Full HD at 125%)', w: 1536, h: 864, group: 'desktop' },
    { name: 'Desktop (Full HD)', w: 1920, h: 1080, group: 'desktop' }
  ];
  const SETS = { all: 'All common sizes', phone: 'Phones only', tablet: 'Tablets only', desktop: 'Laptops and desktops only', key: 'One of each: 375, 768, 1366', custom: 'Only my own widths below' };

  const KEY = ['iPhone SE', 'Older iPad (portrait)', 'Laptop (HD)'];
  const BOOTSTRAP = [['xs', 0], ['sm', 576], ['md', 768], ['lg', 992], ['xl', 1200], ['xxl', 1400]];
  const TAILWIND = [['(base)', 0], ['sm', 640], ['md', 768], ['lg', 1024], ['xl', 1280], ['2xl', 1536]];

  /** The largest breakpoint whose min-width is at or below the width (both frameworks are mobile first). */
  function tier(list, w) { let t = list[0]; for (const b of list) if (w >= b[1]) t = b; return t; }
  function bootstrap(w) { const t = tier(BOOTSTRAP, w); return t[1] ? `${t[0]} (≥ ${t[1]}px)` : 'xs (< 576px)'; }
  /** Bootstrap's own media query for exactly the tier w falls in (its "media-breakpoint-only" mixin, next tier minus 0.02px). */
  function tierQuery(w) {
    const i = BOOTSTRAP.indexOf(tier(BOOTSTRAP, w)), lo = BOOTSTRAP[i][1], next = BOOTSTRAP[i + 1];
    const max = next ? `(max-width: ${next[1] - 1}.98px)` : '';
    return '@media ' + (lo ? `(min-width: ${lo}px)` + (max ? ' and ' + max : '') : max);
  }
  function tailwind(w) { const t = tier(TAILWIND, w); return t[1] ? `${t[0]} (≥ ${t[1]}px)` : 'base (< 640px)'; }

  /** A web address checked and tidied: http(s) only, no spaces, no user name or password inside. */
  function cleanUrl(text) {
    let s = String(text || '').trim();
    if (!s) L.fail('Type the web address to preview, like https://example.com or http://localhost:3000.');
    if (s.length > 2000) L.fail('That address is longer than 2,000 characters.');
    if (/\s/.test(s)) L.fail('A web address cannot contain spaces.');
    // A scheme is "name://" or a known non-web one; "localhost:3000" and "example.com:8080" have none.
    if (!/^[a-z][a-z0-9+.-]*:\/\//i.test(s) && !/^(javascript|data|file|mailto|vbscript|blob|about|tel):/i.test(s)) s = (/^(localhost|127\.|\[::1\])/i.test(s) ? 'http://' : 'https://') + s;
    let u;
    try { u = new URL(s); } catch (e) { L.fail('That does not look like a web address. Try something like https://example.com.'); }
    if (u.protocol !== 'http:' && u.protocol !== 'https:') L.fail('Only http:// and https:// addresses can be previewed.');
    if (!u.hostname) L.fail('The address needs a site name, like example.com.');
    if (u.username || u.password) L.fail('Leave the user name and password out of the address.');
    return u.href;
  }

  /** Extra widths typed as "320, 1280": whole CSS pixels from 240 to 3840, without repeats. */
  function parseWidths(text) {
    const out = [];
    for (const part of String(text || '').split(/[,;\s]+/).filter(Boolean)) {
      const w = L.num(part.replace(/px$/i, ''), `the width "${part}"`, { integer: true, min: 240, max: 3840 });
      if (!out.includes(w)) out.push(w);
    }
    if (out.length > 12) L.fail('Add at most 12 widths of your own.');
    return out;
  }

  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  /** The preview page: one sandboxed frame per size, drawn at its real width and scaled down on screen. */
  function previewHtml(url, sizes, scale, heightCap) {
    const frames = sizes.map(d => {
      const h = Math.min(d.h, heightCap);
      return `<figure><figcaption>${esc(d.name)} · ${d.w} × ${h}px · Bootstrap ${esc(bootstrap(d.w))} · Tailwind ${esc(tailwind(d.w))}</figcaption>
<div class="box" style="width:${Math.round(d.w * scale)}px;height:${Math.round(h * scale)}px"><iframe src="${esc(url)}" width="${d.w}" height="${h}" style="transform:scale(${scale})" loading="lazy" referrerpolicy="no-referrer" sandbox="allow-scripts allow-same-origin allow-forms allow-popups" title="${esc(d.name)} ${d.w}px"></iframe></div></figure>`;
    }).join('\n');
    return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Breakpoints: ${esc(url)}</title>
<style>
body{font:14px system-ui,sans-serif;margin:16px;background:#f2f4f7;color:#222}
h1{font-size:18px;margin:0 0 4px}p{margin:0 0 12px;color:#555}
main{display:flex;flex-wrap:wrap;gap:20px;align-items:flex-start}
figure{margin:0}figcaption{font-size:12px;margin-bottom:4px;color:#333}
.box{overflow:hidden;background:#fff;border:1px solid #c8ced6;border-radius:6px}
iframe{border:0;transform-origin:0 0;display:block}
</style>
</head>
<body>
<h1>${esc(url)}</h1>
<p>Each frame is the real CSS width shown at ${Math.round(scale * 100)}% size. A blank frame means the site refuses to be shown inside another page (X-Frame-Options or a Content-Security-Policy frame-ancestors rule): open it in your browser's device mode instead. Reload this file after changing your site.</p>
<main>
${frames}
</main>
</body>
</html>
`;
  }

  const spec = {
    inputs: [
      { id: 'url', label: 'Web address to preview', type: 'text', value: 'https://example.com', help: 'Your own site or one under development, such as http://localhost:3000.' },
      { id: 'set', label: 'Sizes', type: 'select', value: 'all', options: Object.keys(SETS).map(k => ({ value: k, label: SETS[k] })) },
      { id: 'extra', label: 'Your own widths (CSS pixels, comma separated)', type: 'text', value: '', placeholder: '320, 1280' },
      { id: 'scale', label: 'Shown at (% of real size, 20-100)', type: 'number', value: '50', help: 'Frames are always the real width inside; this only shrinks them on screen.' },
      { id: 'height', label: 'Frame height cap (CSS pixels, 300-2000)', type: 'number', value: '900' }
    ],
    compute(v) {
      const url = cleanUrl(v.url);
      const set = L.choice(SETS, v.set, 'set of sizes') && v.set;
      const extra = parseWidths(v.extra);
      const scale = L.num(v.scale, 'the display size', { min: 20, max: 100 }) / 100;
      const cap = L.num(v.height, 'the height cap', { integer: true, min: 300, max: 2000 });
      let sizes = set === 'all' ? DEVICES : set === 'key' ? DEVICES.filter(d => KEY.includes(d.name)) : set === 'custom' ? [] : DEVICES.filter(d => d.group === set);
      sizes = sizes.concat(extra.map(w => ({ name: 'Custom width', w, h: cap })));
      if (!sizes.length) L.fail('Type at least one width of your own, like 320, or choose a set of sizes.');
      sizes.sort((a, b) => a.w - b.w || a.h - b.h);
      const host = new URL(url).hostname;
      const rows = sizes.map(d => [d.name, `${d.w} × ${d.h}`, bootstrap(d.w), tailwind(d.w), tierQuery(d.w)]);
      const widest = sizes[sizes.length - 1].w;
      return {
        items: [
          { label: 'Preview file', value: `${sizes.length} frame${sizes.length > 1 ? 's' : ''} of ${host}: press Download, then open the file` },
          { label: 'Widths', value: sizes.map(d => d.w).join(', ') + ' px' },
          { label: 'Widest frame on screen', value: `${Math.round(widest * scale)} px (${widest} px at ${Math.round(scale * 100)}%)` },
          { label: 'Bootstrap 5 breakpoints', value: 'sm 576 · md 768 · lg 992 · xl 1200 · xxl 1400' },
          { label: 'Tailwind CSS breakpoints', value: 'sm 640 · md 768 · lg 1024 · xl 1280 · 2xl 1536' }
        ],
        text: previewHtml(url, sizes, scale, cap), filename: 'breakpoints-' + host.replace(/[^A-Za-z0-9.-]+/g, '-') + '.html', mime: 'text/html',
        table: { caption: 'Sizes in the preview and the breakpoint each falls in', columns: ['Device', 'Width × height (CSS px)', 'Bootstrap 5', 'Tailwind CSS', 'CSS for this Bootstrap tier only'], rows },
        note: 'This page cannot load another site itself (there is no network access here, and many sites forbid being framed). The downloaded file frames the address in your own browser: sites that send X-Frame-Options or a CSP frame-ancestors rule will show blank frames, so use your browser\'s device mode (F12, then the phone icon) for those. Heights are screen sizes; the visible page area is shorter because of the browser\'s own bars.'
      };
    }
  };
  return { meta, spec, bootstrap, tailwind, tierQuery, cleanUrl, parseWidths, previewHtml, DEVICES };
});
