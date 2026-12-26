// Two small charts for suite results: lines over time, and one amount split into parts. Every value is also in the table
// or list beside the chart. Colours come from suite.css (--c1 to --c3, checked for colour blindness in light and dark).
(function () {
  'use strict';
  const L = window.SmallLib, NS = 'http://www.w3.org/2000/svg';
  const svg = (tag, attrs, text) => { const e = document.createElementNS(NS, tag); for (const k of Object.keys(attrs)) e.setAttribute(k, attrs[k]); if (text !== undefined) e.textContent = text; return e; };
  const html = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; };
  const number = x => { const n = Number(String(x).replace(/[−]/g, '-').replace(/[^\d.eE-]/g, '')); return Number.isFinite(n) ? n : null; };

  /** Round steps for an axis: 0, 5 lakh, 10 lakh... about `count` of them. */
  function ticks(lo, hi, count) {
    const span = hi - lo || 1, raw = span / count, p = Math.pow(10, Math.floor(Math.log10(raw))), step = [1, 2, 2.5, 5, 10].map(k => k * p).find(s => s >= raw * 0.999);
    const out = [];
    for (let k = Math.ceil(lo / step - 1e-9); k * step <= hi + step * 1e-9; k++) out.push(k * step);
    return out;
  }
  const short = n => { const a = Math.abs(n), s = n < 0 ? '−' : ''; return a >= 1e7 ? s + L.fmtSmart(a / 1e7, 2) + ' cr' : a >= 1e5 ? s + L.fmtSmart(a / 1e5, 1) + ' lakh' : s + L.fmtSmart(a, 0); };

  function legend(names) {
    const box = html('div', 'su-legend');
    names.forEach(([name, cls, extra]) => { const i = html('span'); i.append(html('i', cls), document.createTextNode(name + (extra ? ' ' : ''))); if (extra) i.append(html('b', '', extra)); box.appendChild(i); });
    return box;
  }

  /**
   * chart: { x: column, y: [columns], names: { column: shown name }, title, near }. table: the app's own table, whose figures are drawn.
   * near: the axis starts near the lowest figure, for readings that never come close to 0 (blood pressure).
   * Returns a figure, or null when there are fewer than two points.
   */
  function lines(chart, table) {
    const xi = table.columns.indexOf(chart.x), ys = chart.y.map(c => table.columns.indexOf(c));
    if (xi < 0 || ys.some(i => i < 0)) return null;
    const rows = table.rows.map(r => ({ x: String(r[xi]), v: ys.map(i => number(r[i])) })).filter(r => r.v.every(v => v !== null));
    if (rows.length < 2) return null;
    const name = c => (chart.names || {})[c] || c, names = chart.y.map(name);
    const fig = html('figure', 'su-chart');
    fig.appendChild(html('figcaption', '', chart.title));
    if (names.length > 1) fig.appendChild(legend(names.map((n, i) => [n, 'su-k' + (i + 1)])));
    const box = html('div', 'su-plot'), tip = html('div', 'su-tip');
    tip.hidden = true;
    fig.appendChild(box);
    const H = 190, top = 10, bottom = 24;
    let drawn = 0;
    function draw() {
      const W = Math.max(240, Math.round(box.clientWidth || 460));
      if (W === drawn) return;
      drawn = W;
      const all = rows.flatMap(r => r.v), lo = chart.near ? Math.min(...all) : Math.min(0, ...all), hi = chart.near ? Math.max(...all) : Math.max(0, ...all), marks = ticks(lo, hi, 3), step = marks.length > 1 ? marks[1] - marks[0] : 0;
      if (step && marks[marks.length - 1] + step - hi < step * 0.4) marks.push(marks[marks.length - 1] + step); // a line just under a round figure gets that figure on the axis
      if (chart.near && marks.length > 0) { const st = step || 1; if (marks[0] > lo) marks.unshift(marks[0] - st); if (marks[marks.length - 1] < hi) marks.push(marks[marks.length - 1] + st); }
      const max = Math.max(hi, marks.length ? marks[marks.length - 1] : 1), min = Math.min(lo, marks.length ? marks[0] : 0);
      const left = 8 + 6.6 * Math.max(...marks.map(m => short(m).length)), right = 10, x = i => left + (W - left - right) * i / (rows.length - 1), y = v => top + (H - top - bottom) * (max - v) / (max - min || 1);
      const s = svg('svg', { viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: 'img', tabindex: '0', 'aria-label': `${chart.title}. ` + names.map((n, k) => `${n}: ${short(rows[0].v[k])} at first, ${short(rows[rows.length - 1].v[k])} at the end`).join('. ') + '. All figures are under Details.' });
      marks.forEach(m => { s.append(svg('line', { x1: left, x2: W - right, y1: y(m), y2: y(m), class: m === 0 ? 'su-axis' : 'su-grid' }), svg('text', { x: left - 6, y: y(m) + 4, 'text-anchor': 'end' }, short(m))); });
      const every = Math.max(1, Math.ceil((rows.length - 1) / Math.max(2, Math.floor((W - left) / 70))));
      rows.forEach((r, i) => { const last = i === rows.length - 1; if (last || (i % every === 0 && rows.length - 1 - i >= every * 0.6)) s.append(svg('text', { x: x(i), y: H - 6, 'text-anchor': i === 0 ? 'start' : last ? 'end' : 'middle' }, (i === 0 ? chart.x + ' ' : '') + r.x)); });
      names.forEach((n, k) => {
        const path = rows.map((r, i) => (i ? 'L' : 'M') + x(i).toFixed(1) + ' ' + y(r.v[k]).toFixed(1)).join('');
        if (names.length === 1 && !chart.near) s.append(svg('path', { d: `${path}L${x(rows.length - 1).toFixed(1)} ${y(0).toFixed(1)}L${x(0).toFixed(1)} ${y(0).toFixed(1)}Z`, class: 'su-wash su-s' + (k + 1) }));
        s.append(svg('path', { d: path, class: 'su-line su-s' + (k + 1) }));
      });
      const hair = svg('line', { y1: top, y2: H - bottom, class: 'su-hair', visibility: 'hidden' }), dots = names.map((n, k) => svg('circle', { r: 4.5, class: 'su-dot su-s' + (k + 1), cx: x(rows.length - 1), cy: y(rows[rows.length - 1].v[k]) }));
      s.append(hair, ...dots);
      let at = rows.length - 1;
      function point(i) {
        at = Math.max(0, Math.min(rows.length - 1, i));
        hair.setAttribute('x1', x(at)); hair.setAttribute('x2', x(at)); hair.setAttribute('visibility', 'visible');
        dots.forEach((d, k) => { d.setAttribute('cx', x(at)); d.setAttribute('cy', y(rows[at].v[k])); });
        tip.textContent = ''; tip.appendChild(html('span', '', chart.x + ' ' + rows[at].x));
        names.forEach((n, k) => { const row = html('div'); row.append(html('i', 'su-k' + (k + 1)), html('b', '', L.fmtSmart(rows[at].v[k], 0)), html('span', '', n)); tip.appendChild(row); });
        tip.hidden = false;
        tip.style.left = Math.max(0, Math.min(W - 180, x(at) + (x(at) > W / 2 ? -180 : 12))) + 'px';
      }
      function leave() { tip.hidden = true; hair.setAttribute('visibility', 'hidden'); dots.forEach((d, k) => { d.setAttribute('cx', x(rows.length - 1)); d.setAttribute('cy', y(rows[rows.length - 1].v[k])); }); }
      s.addEventListener('pointermove', e => { const b = s.getBoundingClientRect(); point(Math.round(((e.clientX - b.left) * W / (b.width || W) - left) / (W - left - right) * (rows.length - 1))); });
      s.addEventListener('pointerdown', e => { const b = s.getBoundingClientRect(); point(Math.round(((e.clientX - b.left) * W / (b.width || W) - left) / (W - left - right) * (rows.length - 1))); });
      s.addEventListener('pointerleave', leave); s.addEventListener('blur', leave); s.addEventListener('focus', () => point(at));
      s.addEventListener('keydown', e => { const d = { ArrowLeft: -1, ArrowRight: 1, Home: -1e9, End: 1e9 }[e.key]; if (d) { e.preventDefault(); point(at + d); } });
      box.textContent = ''; box.append(s, tip);
    }
    draw();
    if (window.ResizeObserver) new ResizeObserver(() => draw()).observe(box);
    return fig;
  }

  /** One whole in up to four parts: [{ label, value, display, rest }]. `rest` marks what is left over, drawn in grey. */
  function split(parts, title) {
    const list = parts.filter(p => p.value > 0), total = list.reduce((t, p) => t + p.value, 0);
    if (list.length < 2) return null;
    const fig = html('figure', 'su-chart'), bar = html('div', 'su-split'), keys = [];
    fig.appendChild(html('figcaption', '', title));
    let n = 0;
    // Whole percents that add up to 100: the largest remainders are rounded up.
    const exact = list.map(p => p.value / total * 100), whole = exact.map(Math.floor);
    exact.map((e, i) => [e - whole[i], i]).sort((a, b) => b[0] - a[0]).slice(0, 100 - whole.reduce((a, b) => a + b, 0)).forEach(([, i]) => { whole[i]++; });
    list.forEach((p, i) => {
      const pct = exact[i], cls = p.rest ? 'su-k0' : 'su-k' + (++n), text = whole[i] + '%', seg = html('span', cls, pct >= 14 ? text : '');
      seg.style.flexGrow = String(p.value / total); seg.title = `${p.label}: ${p.display || L.fmt(p.value, 0)} (${text})`;
      bar.appendChild(seg); keys.push([p.label, cls, p.display || L.fmt(p.value, 0)]);
    });
    bar.setAttribute('role', 'img'); bar.setAttribute('aria-label', list.map((p, i) => `${p.label} ${whole[i]}%`).join(', '));
    fig.append(bar, legend(keys));
    return fig;
  }

  /**
   * Where a value stands on a scale of ranges: { at, min, max, bands: [{ to, label, good }], now: the number of its range, title, text }. The good range is coloured,
   * every range is named under the bar, and the value itself is written on the pointer.
   */
  function scale(o) {
    const place = v => Math.max(0, Math.min(100, (v - o.min) / (o.max - o.min) * 100));
    const fig = html('figure', 'su-chart su-scale'), bar = html('div', 'su-bands'), pin = html('div', 'su-pin'), names = html('div', 'su-bandnames');
    if (o.title) fig.appendChild(html('figcaption', '', o.title));
    let from = o.min, now = '';
    o.bands.forEach((b, k) => {
      const to = Math.min(b.to, o.max), w = place(to) - place(from), seg = html('i', b.good ? 'su-good' : ''), n = html('span', '', b.label);
      seg.style.width = n.style.width = w + '%'; if (b.good) n.className = 'su-good';
      if (k === o.now) { now = b.label; n.classList.add('su-here'); }
      bar.appendChild(seg); names.appendChild(n); from = to;
    });
    pin.appendChild(html('b', '', o.text)); pin.style.left = place(o.at) + '%';
    if (place(o.at) > 85) pin.classList.add('su-end-pin'); else if (place(o.at) < 15) pin.classList.add('su-start-pin');
    bar.appendChild(pin);
    bar.setAttribute('role', 'img'); bar.setAttribute('aria-label', `${o.text}: ${now}`);
    fig.append(bar, names);
    return fig;
  }

  window.SuiteChart = { lines, split, scale, ticks, short };
})();
