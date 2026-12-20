(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'css-gradient-generator', name: 'CSS Gradient Generator', tagline: 'Build linear gradients and copy the CSS',
    features: ['Any number of colour stops, with or without positions', 'Angles (135deg, 0.25turn) or directions (to right)', 'Hex, rgb(), hsl() and all 148 CSS colour names, with transparency', 'Solid fallback colour for old browsers', 'Shows the colour at any point of the gradient'] };
  // All 148 CSS named colours (CSS Color Module Level 4), name:rrggbb.
  const NAMED = Object.fromEntries(('aliceblue:f0f8ff antiquewhite:faebd7 aqua:00ffff aquamarine:7fffd4 azure:f0ffff beige:f5f5dc bisque:ffe4c4 black:000000 ' +
    'blanchedalmond:ffebcd blue:0000ff blueviolet:8a2be2 brown:a52a2a burlywood:deb887 cadetblue:5f9ea0 chartreuse:7fff00 chocolate:d2691e ' +
    'coral:ff7f50 cornflowerblue:6495ed cornsilk:fff8dc crimson:dc143c cyan:00ffff darkblue:00008b darkcyan:008b8b darkgoldenrod:b8860b ' +
    'darkgray:a9a9a9 darkgreen:006400 darkgrey:a9a9a9 darkkhaki:bdb76b darkmagenta:8b008b darkolivegreen:556b2f darkorange:ff8c00 darkorchid:9932cc ' +
    'darkred:8b0000 darksalmon:e9967a darkseagreen:8fbc8f darkslateblue:483d8b darkslategray:2f4f4f darkslategrey:2f4f4f darkturquoise:00ced1 darkviolet:9400d3 ' +
    'deeppink:ff1493 deepskyblue:00bfff dimgray:696969 dimgrey:696969 dodgerblue:1e90ff firebrick:b22222 floralwhite:fffaf0 forestgreen:228b22 ' +
    'fuchsia:ff00ff gainsboro:dcdcdc ghostwhite:f8f8ff gold:ffd700 goldenrod:daa520 gray:808080 green:008000 greenyellow:adff2f ' +
    'grey:808080 honeydew:f0fff0 hotpink:ff69b4 indianred:cd5c5c indigo:4b0082 ivory:fffff0 khaki:f0e68c lavender:e6e6fa ' +
    'lavenderblush:fff0f5 lawngreen:7cfc00 lemonchiffon:fffacd lightblue:add8e6 lightcoral:f08080 lightcyan:e0ffff lightgoldenrodyellow:fafad2 lightgray:d3d3d3 ' +
    'lightgreen:90ee90 lightgrey:d3d3d3 lightpink:ffb6c1 lightsalmon:ffa07a lightseagreen:20b2aa lightskyblue:87cefa lightslategray:778899 lightslategrey:778899 ' +
    'lightsteelblue:b0c4de lightyellow:ffffe0 lime:00ff00 limegreen:32cd32 linen:faf0e6 magenta:ff00ff maroon:800000 mediumaquamarine:66cdaa ' +
    'mediumblue:0000cd mediumorchid:ba55d3 mediumpurple:9370db mediumseagreen:3cb371 mediumslateblue:7b68ee mediumspringgreen:00fa9a mediumturquoise:48d1cc mediumvioletred:c71585 ' +
    'midnightblue:191970 mintcream:f5fffa mistyrose:ffe4e1 moccasin:ffe4b5 navajowhite:ffdead navy:000080 oldlace:fdf5e6 olive:808000 ' +
    'olivedrab:6b8e23 orange:ffa500 orangered:ff4500 orchid:da70d6 palegoldenrod:eee8aa palegreen:98fb98 paleturquoise:afeeee palevioletred:db7093 ' +
    'papayawhip:ffefd5 peachpuff:ffdab9 peru:cd853f pink:ffc0cb plum:dda0dd powderblue:b0e0e6 purple:800080 rebeccapurple:663399 ' +
    'red:ff0000 rosybrown:bc8f8f royalblue:4169e1 saddlebrown:8b4513 salmon:fa8072 sandybrown:f4a460 seagreen:2e8b57 seashell:fff5ee ' +
    'sienna:a0522d silver:c0c0c0 skyblue:87ceeb slateblue:6a5acd slategray:708090 slategrey:708090 snow:fffafa springgreen:00ff7f ' +
    'steelblue:4682b4 tan:d2b48c teal:008080 thistle:d8bfd8 tomato:ff6347 turquoise:40e0d0 violet:ee82ee wheat:f5deb3 ' +
    'white:ffffff whitesmoke:f5f5f5 yellow:ffff00 yellowgreen:9acd32').split(' ').map(x => x.split(':')));
  /** CSS colour text → {r, g, b, a} (0-255, alpha 0-1). Hex, rgb()/rgba(), hsl()/hsla(), common names, transparent. */
  function parseColor(input, label) {
    const s = String(input || '').trim().toLowerCase();
    const bad = () => L.fail(`${label}: "${String(input || '').trim()}" is not a colour. Use #RRGGBB, rgb(…), hsl(…) or a name like red.`);
    if (!s) L.fail(`${label}: enter a colour.`);
    if (s === 'transparent') return { r: 0, g: 0, b: 0, a: 0 };
    let hex = Object.prototype.hasOwnProperty.call(NAMED, s) ? NAMED[s] : undefined;
    if (!hex && s[0] === '#') {
      const h = s.slice(1);
      if (!/^[0-9a-f]+$/.test(h) || ![3, 4, 6, 8].includes(h.length)) bad();
      hex = h.length <= 4 ? h.split('').map(c => c + c).join('') : h;
    }
    if (hex) return { r: parseInt(hex.slice(0, 2), 16), g: parseInt(hex.slice(2, 4), 16), b: parseInt(hex.slice(4, 6), 16), a: hex.length === 8 ? Math.round(parseInt(hex.slice(6, 8), 16) / 255 * 1000) / 1000 : 1 };
    const m = /^(rgba?|hsla?)\(\s*([^)]*)\)$/.exec(s);
    if (!m) bad();
    const parts = m[2].includes(',') ? m[2].split(',').map(x => x.trim()) : m[2].replace('/', ' / ').split(/\s+/).filter(x => x && x !== '/');
    if (parts.length !== 3 && parts.length !== 4) bad();
    const numPart = (x, max, pctScale) => {
      const isPct = x.endsWith('%');
      const n = Number(isPct ? x.slice(0, -1) : x.replace(/deg$/, ''));
      if (!/^[-+]?(\d+\.?\d*|\.\d+)(%|deg)?$/.test(x) || !Number.isFinite(n)) bad();
      const val = isPct ? n / 100 * pctScale : n;
      if (val < 0 || val > max) L.fail(`${label}: "${x}" is out of range.`);
      return val;
    };
    const a = parts.length === 4 ? numPart(parts[3], 1, 1) : 1;
    if (m[1][0] === 'r') return { r: Math.round(numPart(parts[0], 255, 255)), g: Math.round(numPart(parts[1], 255, 255)), b: Math.round(numPart(parts[2], 255, 255)), a };
    const hRaw = Number(parts[0].replace(/deg$/, ''));
    if (!/^[-+]?(\d+\.?\d*|\.\d+)(deg)?$/.test(parts[0]) || !Number.isFinite(hRaw)) bad();
    if (!parts[1].endsWith('%') || !parts[2].endsWith('%')) L.fail(`${label}: in hsl() saturation and lightness need a % sign.`);
    const hh = ((hRaw % 360) + 360) % 360 / 360, sat = numPart(parts[1], 1, 1), lig = numPart(parts[2], 1, 1);
    const f = n => { const k = (n + hh * 12) % 12; return lig - sat * Math.min(lig, 1 - lig) * Math.max(-1, Math.min(k - 3, 9 - k, 1)); };
    return { r: Math.round(f(0) * 255), g: Math.round(f(8) * 255), b: Math.round(f(4) * 255), a };
  }
  function hex6(c) { return '#' + [c.r, c.g, c.b].map(x => Math.round(x).toString(16).padStart(2, '0')).join(''); }
  /** Shortest exact CSS for a colour: #rrggbb when opaque, else rgba(). */
  function cssColor(c) { return c.a >= 1 ? hex6(c) : `rgba(${Math.round(c.r)}, ${Math.round(c.g)}, ${Math.round(c.b)}, ${Number(c.a.toFixed(3))})`; }

  const SIDES = { 'to top': 0, 'to right': 90, 'to bottom': 180, 'to left': 270, 'to top right': 45, 'to right top': 45, 'to bottom right': 135, 'to right bottom': 135, 'to bottom left': 225, 'to left bottom': 225, 'to top left': 315, 'to left top': 315 };

  /** L.num, but refuses 0x/0b/0o forms and other non-decimal text. */
  function plainNum(s, label, o) {
    if (!/^[-+]?(\d+\.?\d*|\.\d+)$/.test(String(s).trim().replace(/,/g, ''))) L.fail(`Enter a valid number for ${label}.`);
    return L.num(s, label, o);
  }

  /** Direction text → { css, deg, corner } */
  function parseDirection(text) {
    const s = String(text || '').trim().toLowerCase().replace(/\s+/g, ' ');
    if (!s) return { css: '', deg: 180, corner: false };        // CSS default: top to bottom
    if (Object.prototype.hasOwnProperty.call(SIDES, s)) return { css: s, deg: SIDES[s], corner: s.split(' ').length === 3 };
    const m = /^([-+]?(?:\d+\.?\d*|\.\d+))\s*(deg|turn|rad|grad)?$/.exec(s);
    if (!m) L.fail('Direction: use an angle like 90 or 135deg, or words like "to right" or "to bottom left".');
    const n = L.num(m[1], 'Angle', { min: -3600, max: 3600 });
    const unit = m[2] || 'deg';
    const deg = unit === 'turn' ? n * 360 : unit === 'rad' ? n * 180 / Math.PI : unit === 'grad' ? n * 0.9 : n;
    return { css: L.round(n, 4) + unit, deg, corner: false };
  }

  function describe(dir) {
    if (dir.corner) return dir.css.replace('to ', 'towards the ') + ' corner (the angle depends on the box shape)';
    const d = ((dir.deg % 360) + 360) % 360;
    const names = { 0: 'bottom → top', 90: 'left → right', 180: 'top → bottom', 270: 'right → left', 45: 'bottom-left → top-right', 135: 'top-left → bottom-right', 225: 'top-right → bottom-left', 315: 'bottom-right → top-left' };
    return L.round(d, 2) + '° (' + (names[L.round(d, 2)] || 'clockwise from pointing up') + ')';
  }

  /** "colour [position%]" lines → stops with every position filled in as CSS does. */
  function parseStops(text) {
    const lines = L.lines(text).map(l => l.trim()).filter(Boolean);
    if (lines.length < 2) L.fail('Add at least two colour stops, one per line (for example  #ff7e5f 0%).');
    if (lines.length > 50) L.fail('Use at most 50 colour stops.');
    const stops = lines.map((line, i) => {
      if (/\s[-+]?(\d+\.?\d*|\.\d+)(px|em|rem|vw|vh|cm|mm|in|pt)$/i.test(line)) L.fail(`Stop ${i + 1}: give the position in % (for example  #ff7e5f 40%).`);
      const m = /^(.*?)(?:\s+([-+]?(?:\d+\.?\d*|\.\d+))%)?$/.exec(line);
      const color = parseColor(m[1], `Stop ${i + 1}`);
      const pos = m[2] === undefined ? null : L.num(m[2], `Stop ${i + 1} position`, { min: 0, max: 100 });
      return { text: m[1].trim(), color, pos };
    });
    if (stops[0].pos === null) stops[0].pos = 0;
    if (stops[stops.length - 1].pos === null) stops[stops.length - 1].pos = 100;
    let last = 0;
    for (let i = 0; i < stops.length; i++) {
      if (stops[i].pos === null) continue;
      if (stops[i].pos < last) L.fail(`Stop ${i + 1}: positions must not go backwards (${stops[i].pos}% after ${last}%). Repeat a position for a hard edge.`);
      last = stops[i].pos;
    }
    // Missing positions are spread evenly between the known ones (CSS Images 3, colour stop fix-up).
    for (let i = 1; i < stops.length; i++) {
      if (stops[i].pos !== null) continue;
      let j = i; while (stops[j].pos === null) j++;
      const a = stops[i - 1].pos, b = stops[j].pos;
      for (let k = i; k < j; k++) stops[k].pos = a + (b - a) * (k - i + 1) / (j - i + 1);
    }
    return stops;
  }

  /** Colour at t% along the gradient, interpolated in premultiplied sRGB like browsers do. */
  function colorAt(stops, t) {
    if (t <= stops[0].pos) return stops[0].color;
    for (let i = 1; i < stops.length; i++) {
      const a = stops[i - 1], b = stops[i];
      if (t <= b.pos) {
        if (b.pos === a.pos) return b.color;
        const f = (t - a.pos) / (b.pos - a.pos);
        const alpha = a.color.a + (b.color.a - a.color.a) * f;
        const ch = k => alpha === 0 ? 0 : (a.color[k] * a.color.a + (b.color[k] * b.color.a - a.color[k] * a.color.a) * f) / alpha;
        return { r: ch('r'), g: ch('g'), b: ch('b'), a: alpha };
      }
    }
    return stops[stops.length - 1].color;
  }

  function gradientCss(dir, stops, repeating) {
    const fmtPos = p => L.round(p, 2) + '%';
    const list = stops.map(s => cssColor(s.color) + ' ' + fmtPos(s.pos)).join(', ');
    return (repeating ? 'repeating-linear-gradient(' : 'linear-gradient(') + (dir.css ? dir.css + ', ' : '') + list + ')';
  }

  const spec = {
    inputs: [
      { id: 'direction', label: 'Direction (angle like 135deg, or "to right")', type: 'text', value: '135deg' },
      { id: 'stops', label: 'Colour stops, one per line: colour and optional position %', type: 'textarea', rows: 4, value: '#01411c 0%\n#ffffff 100%' },
      { id: 'kind', label: 'Type', type: 'select', value: 'linear', options: [{ value: 'linear', label: 'Linear' }, { value: 'repeating', label: 'Repeating linear' }] },
      { id: 'probe', label: 'Show the colour at (%)', type: 'number', value: '50' },
      { id: 'fallback', label: 'Add a solid fallback colour line', type: 'checkbox', value: true }
    ],
    compute(v) {
      if (v.kind !== 'linear' && v.kind !== 'repeating') L.fail('Choose a gradient type.');
      const dir = parseDirection(v.direction);
      const stops = parseStops(v.stops);
      const probeRaw = String(v.probe === undefined ? '' : v.probe).trim();
      const probe = probeRaw === '' ? 50 : plainNum(probeRaw, 'Colour position', { min: 0, max: 100 });
      if (v.kind === 'repeating' && stops[stops.length - 1].pos === stops[0].pos) L.fail('A repeating gradient needs stops at different positions.');
      const grad = gradientCss(dir, stops, v.kind === 'repeating');
      // A repeating gradient repeats its stop pattern every (last - first) percent, in both directions.
      const first = stops[0].pos, period = stops[stops.length - 1].pos - first;
      const place = t => v.kind === 'repeating' ? first + (((t - first) % period) + period) % period : t;
      const mid = colorAt(stops, place(50)), at = colorAt(stops, place(probe));
      const css = (v.fallback ? 'background: ' + cssColor(mid) + ';\n' : '') + 'background: ' + grad + ';';
      return {
        swatch: hex6(at),
        items: [{ label: 'Colour at ' + L.fmtSmart(probe, 2) + '%', value: cssColor(at) }, { label: 'Direction', value: describe(dir) },
          { label: 'Colour stops', value: String(stops.length) }, { label: 'Fallback (middle colour)', value: cssColor(mid) }],
        text: css, filename: 'gradient.css',
        table: { columns: ['Stop', 'Colour', 'Position'], rows: stops.map((s, i) => [i + 1, cssColor(s.color), L.round(s.pos, 2) + '%']) },
        note: v.kind === 'repeating' ? `The stop pattern repeats every ${L.fmtSmart(period, 2)}%; the colour shown is where the pattern is at the point you chose.` : 'The colour box shows the colour at the point you chose; paste the CSS into your stylesheet to see the full gradient.'
      };
    }
  };
  return { meta, spec, parseColor, parseDirection, parseStops, colorAt, gradientCss, cssColor };
});
