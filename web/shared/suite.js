// The page of a suite: navigation, search with instant answers, and forms and results for every tool (see suite-core.js).
// Text from people is only ever set with textContent or as an input's value, never as HTML.
(function () {
  'use strict';
  const L = window.SmallLib, Core = window.SuiteCore;
  const app = slug => window.SmallApps[slug];

  function el(tag, attrs, children) {
    const e = document.createElement(tag);
    for (const k of Object.keys(attrs || {})) {
      const v = attrs[k];
      if (v === undefined || v === null || v === false) continue;
      if (k === 'text') e.textContent = v; else if (k === 'class') e.className = v; else if (k.startsWith('on')) e.addEventListener(k.slice(2), v); else e.setAttribute(k, v === true ? '' : v);
    }
    (children || []).forEach(c => { if (c) e.appendChild(typeof c === 'string' ? document.createTextNode(c) : c); });
    return e;
  }

  // ---------- icons: 24 x 24 line drawings ----------
  const ICONS = {
    calculator: 'M6 3h12a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2zM8 7h8M8 12h.01M12 12h.01M16 12h.01M8 16.5h.01M12 16.5h.01M16 16.5h.01',
    convert: 'M4 8h14M14.5 4.5 18 8l-3.5 3.5M20 16H6M9.5 12.5 6 16l3.5 3.5', percent: 'M19 5 5 19M7.5 10a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5zM16.5 19a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z',
    calendar: 'M5 5h14a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1zM4 10h16M8 3v4M16 3v4', dice: 'M6 4h12a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2zM8.5 8.5h.01M15.5 8.5h.01M12 12h.01M8.5 15.5h.01M15.5 15.5h.01',
    room: 'M4 20V6l8-3 8 3v14M4 20h16M9.5 20v-6h5v6M9 9.5h.01M15 9.5h.01', bolt: 'M13 3 5 14h6l-1 7 8-11h-6z', plot: 'M4 5h16v14H4zM4 12h8M12 5v14M16 12h4', kitchen: 'M5 9h11v6a4 4 0 0 1-4 4H9a4 4 0 0 1-4-4zM16 10.5h2a2 2 0 0 1 0 4h-2M8 3.5v2M12.5 3.5v2',
    shirt: 'M8.5 4 4 6.5l2 4 2-1V20h8V9.5l2 1 2-4L15.5 4a3.5 3.5 0 0 1-7 0z', car: 'M4 16v-3.5L6 7.5A2 2 0 0 1 7.900 6h8.200A2 2 0 0 1 18 7.5l2 5V16zM4 12.5h16M6 16v2M18 16v2M7.5 14.300h.01M16.5 14.300h.01',
    maths: 'M5 7h6M8 4v6M14 7h5M5.5 15.5l5 4M10.5 15.5l-5 4M14 16h5M14 19h5', shapes: 'M8 4l4.5 8h-9zM17 13.5a3.5 3.5 0 1 0 0 7 3.5 3.5 0 0 0 0-7zM4 15h7v5.5H4zM15.5 4.5H20V9h-4.5z',
    circuit: 'M3 12h4l1.5-4 3 8 3-8 1.5 4h5', screen: 'M4 5h16v11H4zM9 20h6M12 16v4', home: 'M4 11l8-7 8 7M6 9.5V20h12V9.5M10 20v-5h4v5', search: 'M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14zM16 16l4.5 4.5',
    star: 'M12 4l2.5 5.200 5.600.8-4.100 4 1 5.700-5-2.700-5 2.700 1-5.700-4.100-4 5.600-.8z', swap: 'M7 4v14M3.5 14.5 7 18l3.5-3.5M17 20V6M13.5 9.5 17 6l3.5 3.5', theme: 'M12 4a8 8 0 1 0 8 8 6 6 0 0 1-8-8z', back: 'M20 6H9l-5 6 5 6h11zM12.5 9.5l5 5M17.5 9.5l-5 5'
  };
  function icon(name) {
    const NS = 'http://www.w3.org/2000/svg', svg = document.createElementNS(NS, 'svg'), p = document.createElementNS(NS, 'path');
    svg.setAttribute('viewBox', '0 0 24 24'); svg.setAttribute('class', 'su-icon'); svg.setAttribute('aria-hidden', 'true');
    p.setAttribute('d', ICONS[name] || ICONS.calculator); svg.appendChild(p);
    return svg;
  }

  // ---------- what is kept on this device ----------
  function createStore(key) {
    let data = {};
    try { const d = JSON.parse(localStorage.getItem(key) || '{}'); if (d && typeof d === 'object' && !Array.isArray(d)) data = d; } catch (e) { /* damaged or private mode: start empty */ }
    const save = () => { try { localStorage.setItem(key, JSON.stringify(data)); } catch (e) { /* private mode or full */ } };
    return { get: (k, d) => L.own(data, k, d), set(k, v) { if (v === undefined) delete data[k]; else data[k] = v; save(); } };
  }

  let copyNote = null;
  function copy(text, button) {
    const done = ok => { const old = button.textContent; clearTimeout(copyNote); button.textContent = ok ? 'Copied' : 'Press Ctrl+C'; copyNote = setTimeout(() => { button.textContent = old === 'Copied' || old === 'Press Ctrl+C' ? 'Copy' : old; }, 1400); };
    const byHand = () => { const t = el('textarea', { class: 'su-sr' }); t.value = text; document.body.appendChild(t); t.select(); let ok = false; try { ok = document.execCommand('copy'); } catch (e) { /* not allowed */ } t.remove(); button.focus(); done(ok); };
    if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(text).then(() => done(true), byHand); else byHand();
  }

  // ---------- form fields ----------
  let nextId = 0;
  /** One labelled input. onchange(value) runs on every edit. Returns { node, input, setLabel(text), show(bool), set(value) }. */
  function field(input, value, onchange) {
    const id = 'su' + (++nextId), opts = (input.options || []).map(o => (typeof o === 'object' ? o : { value: o, label: String(o) }));
    const label = el('label', { for: id, id: id + 'l', class: 'su-label', text: input.label });
    let control, set;
    const segmented = input.type === 'select' && opts.length <= 4 && opts.length > 1 && opts.reduce((n, o) => n + o.label.length, 0) <= 18;
    const wide = input.type === 'rows' || input.type === 'textarea' || input.type === 'select' && opts.some(o => o.label.length > 24); // long choices get the whole line, so they are not cut
    if (segmented) {
      control = el('div', { class: 'su-seg', role: 'radiogroup', 'aria-labelledby': id + 'l' }, opts.map(o => el('label', null, [
        el('input', { type: 'radio', name: id, value: o.value, checked: String(o.value) === String(value), onchange: () => onchange(o.value) }), el('span', { text: o.label })])));
      label.removeAttribute('for');
      set = v => control.querySelectorAll('input').forEach(r => { r.checked = r.value === String(v); });
    } else if (input.type === 'select') {
      control = el('select', { id, onchange: e => onchange(e.target.value) }, opts.map(o => el('option', { value: o.value, text: o.label })));
      set = v => { control.value = v; };
    } else if (input.type === 'checkbox') {
      control = el('input', { id, type: 'checkbox', onchange: e => onchange(e.target.checked) });
      set = v => { control.checked = !!v; };
    } else if (input.type === 'textarea') {
      control = el('textarea', { id, rows: input.rows || 6, placeholder: input.placeholder, spellcheck: 'false', oninput: e => onchange(e.target.value) });
      set = v => { control.value = v; };
    } else if (input.type === 'rows') {
      control = rowsField(input, value, onchange, id);
      label.removeAttribute('for');
      set = () => {};
    } else {
      control = el('input', { id, type: ['date', 'time'].includes(input.type) ? input.type : 'text', inputmode: input.type === 'number' ? 'decimal' : null, placeholder: input.placeholder, autocomplete: 'off', oninput: e => onchange(e.target.value) });
      set = v => { control.value = v; };
    }
    set(value);
    const help = input.help ? el('small', { class: 'su-help', id: id + 'h', text: input.help }) : null;
    if (help && !segmented) control.setAttribute('aria-describedby', id + 'h');
    const node = el('div', { class: 'su-field su-field-' + input.type + (wide ? ' su-wide' : '') },
      input.type === 'checkbox' ? [el('div', { class: 'su-check' }, [control, label]), help] : [label, control, help]);
    return { node, input: control, set, setLabel: t => { label.textContent = t; }, show: on => { node.hidden = !on; } };
  }

  function rowsField(input, rows, onchange, id) {
    const wrap = el('div', { class: 'su-rows', role: 'group', 'aria-labelledby': id + 'l' });
    const name = input.rowName || 'row';
    function draw() {
      wrap.textContent = '';
      const table = el('table', null, [el('thead', null, [el('tr', null, input.columns.map(c => el('th', { text: c.label })).concat(el('th', null, [el('span', { class: 'su-sr', text: 'Remove' })])))])]);
      const body = el('tbody');
      rows.forEach((row, i) => {
        body.appendChild(el('tr', null, input.columns.map(c => {
          let box;
          if (c.type === 'select') {
            box = el('select', { 'aria-label': `${c.label}, ${name} ${i + 1}`, onchange: e => { row[c.id] = e.target.value; onchange(rows); } }, (c.options || []).map(o => el('option', { value: typeof o === 'object' ? o.value : o, text: typeof o === 'object' ? o.label : o })));
          } else box = el('input', { type: c.type === 'date' || c.type === 'time' ? c.type : 'text', inputmode: c.type === 'number' ? 'decimal' : null, 'aria-label': `${c.label}, ${name} ${i + 1}`, placeholder: c.placeholder, autocomplete: 'off', oninput: e => { row[c.id] = e.target.value; onchange(rows); } });
          box.value = row[c.id] === undefined ? '' : row[c.id];
          return el('td', { 'data-label': c.label, class: c.type === 'number' ? 'su-num' : null }, [box]);
        }).concat(el('td', { class: 'su-remove' }, [el('button', { type: 'button', class: 'su-x', 'aria-label': `Remove ${name} ${i + 1}`, title: 'Remove', text: '×', onclick: () => {
          rows.splice(i, 1); draw(); onchange(rows);
          const left = wrap.querySelectorAll('.su-x'); (left[Math.min(i, left.length - 1)] || wrap.querySelector('.su-add')).focus();
        } })]))));
      });
      table.appendChild(body);
      wrap.append(table, el('button', { type: 'button', class: 'su-btn su-add', text: `Add ${/^[aeiou]/i.test(name) ? 'an' : 'a'} ${name}`, onclick: () => {
        const r = {}; input.columns.forEach(c => { r[c.id] = c.value !== undefined ? c.value : c.type === 'select' && c.options ? (typeof c.options[0] === 'object' ? c.options[0].value : c.options[0]) : ''; });
        rows.push(r); draw(); onchange(rows);
        const last = wrap.querySelector('tbody tr:last-child input'); if (last) last.focus();
      } }));
    }
    draw();
    return wrap;
  }

  // ---------- results ----------
  const asText = r => (r.items || []).map(i => `${i.label}: ${i.value}`).concat(r.text ? ['', r.text] : []).join('\n');
  const dl = items => el('dl', { class: 'su-items' }, items.map(i => el('div', null, [el('dt', { text: i.label }), el('dd', { text: i.value })])));
  function table(t) {
    const max = Math.min(t.limit || 200, 200), rows = t.rows || [];
    return el('figure', { class: 'su-table' }, [t.caption ? el('figcaption', { text: t.caption }) : null,
      el('div', { class: 'su-scroll', tabindex: '0', role: 'group', 'aria-label': t.caption || 'Table' }, [el('table', null, [el('thead', null, [el('tr', null, t.columns.map(c => el('th', { text: c })))]), el('tbody', null, rows.slice(0, max).map(r => el('tr', null, r.map(c => el('td', { text: c === undefined || c === null ? '' : String(c) })))))])]),
      rows.length > max ? el('p', { class: 'su-note', text: `The first ${max} of ${rows.length} rows are shown.` }) : null]);
  }
  function bars(list) {
    const top = Math.max(...list.map(b => b.max || b.value), 1e-9);
    return el('div', { class: 'su-bars' }, list.slice(0, 30).map(b => { const fill = el('i'); fill.style.width = Math.max(0, Math.min(100, b.value / (b.max || top) * 100)) + '%'; return el('div', null, [el('span', { text: b.label }), el('b', { text: b.display || L.fmtSmart(b.value, 2) }), el('div', { class: 'su-track' }, [fill])]); }));
  }
  /** Draws a result into `box`. compact: the main answer and two more lines, the rest behind "Details" (kept open if it was). */
  function drawResult(box, r, o) {
    const items = r.items || [], open = !!(box.querySelector('details') || {}).open;
    box.textContent = '';
    const main = r.highlightFirst === false && !items.some(i => i.highlight) ? null : items.find(i => i.highlight) || items[0];
    const rest = items.filter(i => i !== main), few = o.compact ? rest.slice(0, 2) : rest, more = o.compact ? rest.slice(2) : [];
    if (main) box.appendChild(el('div', { class: 'su-main' + (String(main.value).length > 26 ? ' su-long' : String(main.value).length > 14 ? ' su-mid' : '') }, [el('span', { text: main.label }), el('strong', { text: main.value })]));
    if (r.text && o.lead === 'text') box.appendChild(el('pre', { class: 'su-pre', text: r.text }));
    if (few.length) box.appendChild(dl(few));
    const extra = [more.length ? dl(more) : null, r.bars && r.bars.length ? bars(r.bars) : null, r.table && (r.table.rows || []).length ? table(r.table) : null, r.text && o.lead !== 'text' ? el('pre', { class: 'su-pre', text: r.text }) : null, o.compact && r.note ? el('p', { class: 'su-note', text: r.note }) : null].filter(Boolean);
    if (extra.length) { const d = el('details', { class: 'su-more' }, [el('summary', { text: 'Details' })].concat(extra)); d.open = open; box.appendChild(d); }
    if (!o.compact && r.note) box.appendChild(el('p', { class: 'su-note', text: r.note }));
    if (!o.compact) box.appendChild(el('button', { type: 'button', class: 'su-btn su-copy', text: 'Copy', onclick: e => copy(asText(r), e.currentTarget) }));
  }
  function drawProblem(box, message) { box.textContent = ''; box.appendChild(el('p', { class: 'su-problem', role: 'status', text: message })); }

  // ---------- a tool made of apps ----------
  function toolPage(ctx, tool, tab, params) {
    const { store } = ctx, key = 'v:' + tool.id + '/' + tab.id;
    const saved = store.get(key, {}), sharedList = Core.sharedInputs(tab, app);
    /** Defaults with what was kept on this device, and values from a link (an answer opened from the search box), on top. */
    const fill = (inputs, kept) => { const v = Core.defaults(inputs); inputs.forEach(i => { const k = L.own(kept || {}, i.id); if (k !== undefined && typeof k === typeof v[i.id]) v[i.id] = k; if (L.hasOwn(params, i.id)) v[i.id] = params[i.id]; }); return v; };
    let shared = fill(sharedList, saved.shared);
    const parts = tab.parts.map(part => { const inputs = Core.ownInputs(part, tab, app); return { part, inputs, own: fill(inputs, (saved.parts || {})[part.app]), spec: app(part.app).spec }; });
    // Only what differs from the default is kept, so a default such as today's date stays fresh.
    const changed = (inputs, v) => { const d = Core.defaults(inputs), out = {}; inputs.forEach(i => { if (JSON.stringify(v[i.id]) !== JSON.stringify(d[i.id])) out[i.id] = v[i.id]; }); return out; };
    function save() {
      const out = { shared: changed(sharedList, shared), parts: {} };
      parts.forEach(p => { const c = changed(p.inputs, p.own); if (Object.keys(c).length) out.parts[p.part.app] = c; });
      store.set(key, Object.keys(out.shared).length || Object.keys(out.parts).length ? out : undefined);
    }
    const many = tab.parts.length > 1 || sharedList.length > 0;

    function run(p, pressed) {
      if (p.spec.button && !pressed) return;
      p.last = null;
      try { p.last = Core.compute(p.part, tab, app, shared, p.own); drawResult(p.box, p.last, { compact: many, lead: p.part.app === 'recipe-scaler' ? 'text' : '' }); } catch (e) {
        if (e.name !== 'InputError') { if (window.console) console.error(e); }
        drawProblem(p.box, e.name === 'InputError' ? e.message : 'Something went wrong with these numbers. Please check them.');
      }
      if (p.copy) p.copy.hidden = !p.last;
    }
    const problem = el('p', { class: 'su-problem', role: 'status', hidden: true });
    function runAll() {
      let bad = '';
      if (tab.check) try { tab.check(shared); } catch (e) { if (e.name !== 'InputError') throw e; bad = e.message; }
      problem.textContent = bad; problem.hidden = !bad;
      if (cards) cards.classList.toggle('su-dim', !!bad);
      if (!bad) parts.forEach(p => run(p, false));
    }
    let timer = null;
    const later = fn => { clearTimeout(timer); timer = setTimeout(() => { save(); fn(); }, 90); };

    /** The form of one part; fields that do not matter for the chosen values are hidden, and labels follow the choice. */
    function form(p) {
      const fields = p.inputs.map(i => ({ i, f: field(i, p.own[i.id], v => { p.own[i.id] = v; tidy(); later(() => run(p, false)); }) }));
      function tidy() { const labels = p.part.labels ? p.part.labels(p.own) : {}; fields.forEach(({ i, f }) => { f.show(Core.shown(p.part, i.id, p.own)); f.setLabel(L.own(labels, i.id, i.label)); }); }
      tidy();
      const kids = fields.map(x => x.f.node);
      if (p.part.intro) kids.unshift(el('p', { class: 'su-intro su-wide', text: p.part.intro }));
      return el('form', { class: 'su-form', novalidate: true, onsubmit: e => { e.preventDefault(); save(); run(p, true); } }, kids.concat(p.spec.button ? el('button', { type: 'submit', class: 'su-btn su-go su-wide', text: p.spec.button }) : []));
    }

    const page = el('div', { class: 'su-tool' });
    let cards = null;
    if (many) {
      const sharedForm = el('form', { class: 'su-form su-shared', novalidate: true, onsubmit: e => e.preventDefault() }, sharedList.map(i => field(i, shared[i.id], v => { shared[i.id] = v; later(runAll); }).node));
      page.appendChild(el('section', { class: 'su-card' }, [sharedForm, problem]));
      cards = el('div', { class: 'su-cards' }, parts.map(p => {
        p.box = el('div', { class: 'su-result', 'aria-live': 'polite' });
        p.copy = el('button', { type: 'button', class: 'su-link', text: 'Copy', 'aria-label': 'Copy: ' + p.part.name, onclick: e => copy(p.part.name + '\n' + asText(p.last), e.currentTarget) });
        return el('section', { class: 'su-card' }, [el('div', { class: 'su-cardhead' }, [el('h2', { text: p.part.name }), p.copy]), p.box, p.inputs.length ? el('details', { class: 'su-adjust' }, [el('summary', { text: 'Options' }), form(p)]) : null]);
      }));
      page.appendChild(cards);
    } else {
      const p = parts[0];
      p.box = el('div', { class: 'su-result', 'aria-live': 'polite' });
      if (p.spec.button) p.box.appendChild(el('p', { class: 'su-empty', text: `Press ${p.spec.button} to see the result here.` }));
      page.appendChild(el('div', { class: 'su-two' }, [el('section', { class: 'su-card' }, [form(p)]), el('section', { class: 'su-card su-stick' }, [el('h2', { class: 'su-sr', text: 'Result' }), p.box])]));
    }
    page.appendChild(el('p', { class: 'su-foot' }, [el('button', { type: 'button', class: 'su-link', text: 'Start again with the example values', onclick: () => { clearTimeout(timer); store.set(key, undefined); ctx.go(tool.id + '/' + tab.id, null, true); } })]));
    runAll();
    return page;
  }

  // ---------- the whole page ----------
  /** config: { meta, tools, groups, examples, screens: { id: (ctx, params, sub) => node }, answer(text), bar: [tool ids] } */
  function start(config) {
    const { meta, tools } = config, mount = document.getElementById('app');
    const store = createStore('smallapps:suite:' + meta.id);
    const byId = id => tools.find(t => t.id === id);
    const favourites = () => { const f = store.get('fav', []); return Array.isArray(f) ? f.filter(byId) : []; };
    const href = path => '#/' + path;

    // light, dark or as the device is set
    const THEMES = ['auto', 'light', 'dark'];
    const themeButton = el('button', { type: 'button', class: 'su-theme', onclick: () => { store.set('theme', THEMES[(THEMES.indexOf(store.get('theme', 'auto')) + 1) % 3]); theme(); } }, [icon('theme'), el('span')]);
    function theme() { const t = THEMES.includes(store.get('theme')) ? store.get('theme') : 'auto'; if (t === 'auto') document.documentElement.removeAttribute('data-theme'); else document.documentElement.setAttribute('data-theme', t); themeButton.lastChild.textContent = { auto: 'Theme: as device', light: 'Theme: light', dark: 'Theme: dark' }[t]; }
    theme();

    const main = el('main', { id: 'su-page', class: 'su-page' });
    const ctx = { store, el, icon, field, copy, drawProblem, go, main };
    function parseHash() {
      const raw = location.hash.replace(/^#\/?/, ''), [path, query] = raw.split('?'), [id, sub] = path.split('/'), params = {};
      try { new URLSearchParams(query || '').forEach((v, k) => { params[k] = v; }); } catch (e) { /* not a query */ }
      return { id: id || '', sub: sub || '', params };
    }
    let here = null;
    function go(path, params, force) {
      const next = href(path) + (params ? '?' + new URLSearchParams(params) : '');
      if (location.hash === next || force) { if (location.hash !== next) history.replaceState(null, '', next); show(); } else location.hash = next;
    }

    function home() {
      const tile = t => el('a', { class: 'su-tile', href: href(t.id) }, [icon(t.icon), el('b', { text: t.name }), el('span', { text: t.blurb })]);
      const fav = favourites().map(byId);
      return el('div', { class: 'su-home' }, [
        el('div', { class: 'su-hero' }, [el('h1', { tabindex: '-1', text: meta.name }), el('p', { text: 'Type a question above, or pick a tool. Try:' }),
          el('div', { class: 'su-chips' }, config.examples.map(x => el('button', { type: 'button', class: 'su-chip', text: x, onclick: () => ask(x) })))]),
        fav.length ? el('section', null, [el('h2', { text: 'Favourites' }), el('div', { class: 'su-tiles' }, fav.map(tile))]) : null
      ].concat(config.groups.map(g => el('section', null, [el('h2', { text: g }), el('div', { class: 'su-tiles' }, tools.filter(t => t.group === g).map(tile))]))));
    }

    function toolHead(t) {
      const on = favourites().includes(t.id);
      const star = el('button', { type: 'button', class: 'su-star', 'aria-pressed': String(on), 'aria-label': 'Favourite', title: 'Keep on the first page', onclick: () => {
        const f = favourites(), next = f.includes(t.id) ? f.filter(x => x !== t.id) : f.concat(t.id);
        store.set('fav', next.length ? next : undefined); star.setAttribute('aria-pressed', String(next.includes(t.id)));
      } }, [icon('star')]);
      return el('header', { class: 'su-head' }, [el('div', null, [el('h1', { tabindex: '-1', text: t.name }), el('p', { text: t.blurb })]), star]);
    }

    function show() {
      const first = here === null, r = parseHash(), t = byId(r.id);
      const last = here; here = r;
      main.textContent = '';
      if (!t) { main.appendChild(home()); document.title = meta.name + ' · smallApps'; } else {
        main.appendChild(toolHead(t));
        document.title = t.name + ' · ' + meta.name;
        if (t.screen) main.appendChild(config.screens[t.screen](ctx, r.params, r.sub));
        else {
          const tab = t.tabs.find(x => x.id === r.sub) || t.tabs[0];
          if (t.tabs.length > 1) main.appendChild(el('nav', { class: 'su-tabs', 'aria-label': t.name }, t.tabs.map(x => el('a', { href: href(t.id + '/' + x.id), 'aria-current': x === tab ? 'page' : null, text: x.name }))));
          main.appendChild(toolPage(ctx, t, tab, r.params));
          const cur = main.querySelector('.su-tabs [aria-current]'); if (cur && cur.scrollIntoView && !first) cur.scrollIntoView({ block: 'nearest', inline: 'center' });
        }
        // Values from a link are now in the form; without them in the address, a reload keeps later edits.
        if (Object.keys(r.params).length) history.replaceState(null, '', href(r.id + (r.sub ? '/' + r.sub : '')));
      }
      document.querySelectorAll('.su-nav a[data-id], .su-bar a').forEach(a => { if (a.getAttribute('data-id') === (t ? t.id : '')) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current'); });
      if (!first && (!last || last.id !== r.id)) { window.scrollTo(0, 0); const h = main.querySelector('h1'); if (h && document.activeElement !== search) h.focus({ preventScroll: true }); }
    }

    // ---------- search with instant answers ----------
    const listId = 'su-found', found = el('div', { id: listId, class: 'su-found', role: 'listbox', 'aria-label': 'Answers and tools', hidden: true });
    const search = el('input', { type: 'text', class: 'su-search', role: 'combobox', 'aria-expanded': 'false', 'aria-controls': listId, 'aria-autocomplete': 'list', 'aria-label': 'Type a sum, a conversion or a tool', placeholder: config.hint || 'Type a question or a tool', autocomplete: 'off', autocapitalize: 'off', spellcheck: 'false',
      oninput: () => look(), onfocus: () => { if (search.value.trim()) look(); }, onkeydown: e => {
        const opts = [...found.querySelectorAll('[role=option]')], at = opts.findIndex(o => o.getAttribute('aria-selected') === 'true');
        if (e.key === 'Escape') { if (!found.hidden) close(); else search.value = ''; } else if ((e.key === 'ArrowDown' || e.key === 'ArrowUp') && opts.length) { e.preventDefault(); select(opts, (at + (e.key === 'ArrowDown' ? 1 : opts.length - 1)) % opts.length); } else if (e.key === 'Enter' && opts.length) { e.preventDefault(); opts[Math.max(0, at)].click(); }
      } });
    function select(opts, k) { opts.forEach((o, i) => o.setAttribute('aria-selected', String(i === k))); if (opts[k]) { search.setAttribute('aria-activedescendant', opts[k].id); if (opts[k].scrollIntoView) opts[k].scrollIntoView({ block: 'nearest' }); } }
    function close() { found.hidden = true; search.setAttribute('aria-expanded', 'false'); search.removeAttribute('aria-activedescendant'); }
    function open(path, params) { close(); search.value = ''; search.blur(); go(path, params); }
    function look() {
      const text = search.value.trim();
      found.textContent = '';
      if (!text) { close(); return; }
      const a = config.answer(text), hits = Core.search(tools, text);
      if (a && a.kind === 'problem') found.appendChild(el('p', { class: 'su-none', text: a.title }));
      else if (a) found.appendChild(el('div', { id: 'su-o0', class: 'su-answer', role: 'option', 'aria-selected': 'false', onclick: () => open(a.go.path, a.go.params) }, [el('span', { text: a.title }), el('strong', { text: a.value }), a.extra ? el('small', { text: a.extra }) : null]));
      hits.forEach((h, i) => found.appendChild(el('div', { id: 'su-o' + (i + 1), class: 'su-hit', role: 'option', 'aria-selected': 'false', onclick: () => open(h.path) }, [icon(h.tool.icon), el('b', { text: h.name }), el('span', { text: h.tab ? h.tool.name : h.tool.blurb })])));
      if (!a && !hits.length) found.appendChild(el('p', { class: 'su-none', text: 'Nothing found. Try a sum like 12 * 8, a conversion like 5 kg to lb, or a word like tiles.' }));
      select([...found.querySelectorAll('[role=option]')], 0);
      found.hidden = false; search.setAttribute('aria-expanded', 'true');
    }
    function ask(text) { search.value = text; search.focus(); look(); }

    const navLink = t => el('a', { href: href(t.id), 'data-id': t.id }, [icon(t.icon), el('span', { text: t.name })]);
    const bar = (config.bar || []).map(byId).filter(Boolean);
    mount.textContent = '';
    mount.append(
      el('a', { class: 'su-skip', href: '#su-page', text: 'Skip to the tool', onclick: e => { e.preventDefault(); const h = main.querySelector('h1'); if (h) h.focus(); } }),
      el('nav', { class: 'su-nav', 'aria-label': 'Tools' }, [el('a', { class: 'su-brand', href: href(''), 'data-id': '' }, [icon('calculator'), el('span', { text: meta.name })])]
        .concat(config.groups.map(g => el('div', null, [el('h2', { text: g })].concat(tools.filter(t => t.group === g).map(navLink)))), el('div', { class: 'su-navfoot' }, [themeButton, el('a', { href: meta.back || '../../../index.html', text: 'All smallApps' })]))),
      el('div', { class: 'su-body' }, [el('div', { class: 'su-top' }, [el('div', { class: 'su-searchbox' }, [icon('search'), search, found])]), main,
        el('footer', { class: 'su-end', text: 'Everything is worked out on this device. Nothing you type is sent anywhere.' })]),
      el('nav', { class: 'su-bar', 'aria-label': 'Main tools' }, [el('a', { href: href(''), 'data-id': '' }, [icon('home'), el('span', { text: 'Home' })])].concat(bar.map(t => el('a', { href: href(t.id), 'data-id': t.id }, [icon(t.icon), el('span', { text: t.short || t.name })])))));
    document.addEventListener('pointerdown', e => { if (!e.target.closest || !e.target.closest('.su-searchbox')) close(); });
    document.addEventListener('keydown', e => { if (e.key === '/' && !/^(INPUT|TEXTAREA|SELECT)$/.test((document.activeElement || {}).tagName)) { e.preventDefault(); search.focus(); } });
    window.addEventListener('hashchange', show);
    show();
    return { go, ask, store };
  }

  window.SuiteUI = { start, el, icon };
})();
