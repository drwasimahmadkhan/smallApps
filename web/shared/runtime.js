/*
 * smallApps web runtime: renders an app's declarative spec into a form,
 * recomputes results on input, and shows them. Uses textContent everywhere
 * (never innerHTML with user data) so tools are safe from XSS.
 */
(function () {
  'use strict';
  const L = window.SmallLib;
  const app = window.SmallApp;
  const mount = document.getElementById('app');
  if (!app || !mount) { if (mount) mount.textContent = 'This app failed to load.'; return; }

  const meta = app.meta || {};
  const spec = app.spec || { inputs: [] };
  const storeKey = 'smallapps:web:' + (meta.slug || document.title);

  function el(tag, attrs, children) {
    const e = document.createElement(tag);
    if (attrs) for (const k of Object.keys(attrs)) {
      const v = attrs[k];
      if (v === undefined || v === null || v === false) continue;
      if (k === 'text') e.textContent = v;
      else if (k === 'class') e.className = v;
      else if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
      else e.setAttribute(k, v === true ? '' : v);
    }
    (children || []).forEach(c => c && e.appendChild(typeof c === 'string' ? document.createTextNode(c) : c));
    return e;
  }

  function defaults() {
    const v = {};
    for (const inp of spec.inputs || []) {
      let d = typeof inp.value === 'function' ? inp.value() : inp.value;
      if (d === undefined) d = inp.type === 'checkbox' ? false : inp.type === 'rows' ? [] : '';
      v[inp.id] = inp.type === 'rows' ? JSON.parse(JSON.stringify(d)) : d;
    }
    return v;
  }

  const SECRET_KEY_RE = /(?:token|secret|password|passwd|pwd|jwt|credential|api[-_]?key|authorization|cookie)/i;
  const JWT_RE = /eyJ[A-Za-z0-9_-]*\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]*/;
  const BEARER_RE = /\bBearer\s+[A-Za-z0-9._~+/=-]{8,}/i;
  function isSecretInput(inp) {
    return !!(inp && (inp.secret === true || inp.sensitive === true || inp.persist === false ||
      SECRET_KEY_RE.test(String(inp.id || ''))));
  }
  function containsSecret(value) {
    if (typeof value === 'string') return JWT_RE.test(value) || BEARER_RE.test(value);
    if (Array.isArray(value)) return value.some(containsSecret);
    if (value && typeof value === 'object') {
      return Object.keys(value).some(k => containsSecret(k) || containsSecret(value[k]));
    }
    return false;
  }
  const inputsById = new Map((spec.inputs || []).map(inp => [inp.id, inp]));

  function loadState() {
    const base = defaults();
    try {
      const saved = JSON.parse(localStorage.getItem(storeKey) || 'null');
      if (saved && typeof saved === 'object') {
        for (const k of Object.keys(base)) {
          const inp = inputsById.get(k);
          if (isSecretInput(inp)) continue;
          if (k in saved && typeof saved[k] === typeof base[k] && !containsSecret(saved[k])) base[k] = saved[k];
        }
      }
    } catch (e) { /* ignore broken storage */ }
    return base;
  }

  let values = loadState();
  function save() {
    try {
      const persisted = {};
      for (const inp of spec.inputs || []) {
        if (isSecretInput(inp)) continue;
        const v = values[inp.id];
        if (!containsSecret(v)) persisted[inp.id] = v;
      }
      if (Object.keys(persisted).length) localStorage.setItem(storeKey, JSON.stringify(persisted));
      else localStorage.removeItem(storeKey);
    } catch (e) { /* private mode */ }
  }
  save();

  // ---------- layout ----------
  document.title = (meta.name || 'App') + ' · smallApps';
  const header = el('header', { class: 'sa-header' }, [
    el('a', { class: 'sa-brand', href: '../../../index.html', text: 'smallApps' }),
    el('span', { class: 'sa-crumb', text: '/ Web' })
  ]);
  const hero = el('section', { class: 'sa-hero' }, [
    el('h1', { text: meta.name || 'App' }),
    meta.tagline ? el('p', { class: 'sa-tagline', text: meta.tagline }) : null
  ]);
  const form = el('form', { class: 'sa-form', novalidate: true, onsubmit: e => { e.preventDefault(); run(true); } });
  const results = el('section', { class: 'sa-results', 'aria-live': 'polite' });
  const toolbar = el('div', { class: 'sa-toolbar' });
  const card = el('main', { class: 'sa-main' }, [
    el('div', { class: 'sa-card sa-input-card' }, [form]),
    el('div', { class: 'sa-card sa-output-card' }, [el('h2', { class: 'sa-h2', text: 'Result' }), results, toolbar])
  ]);
  const footer = el('footer', { class: 'sa-footer' }, [
    el('span', { text: 'Runs entirely in your browser. Nothing you type is uploaded.' })
  ]);
  mount.append(header, hero, card, footer);

  // ---------- inputs ----------
  function fieldId(id) { return 'f_' + id; }

  function renderRows(inp) {
    const wrap = el('div', { class: 'sa-rows', role: 'group' });
    function redraw() {
      wrap.textContent = '';
      const table = el('table', { class: 'sa-rows-table' });
      const head = el('tr', null, inp.columns.map(c => el('th', { text: c.label })).concat([el('th', { text: '' })]));
      table.appendChild(el('thead', null, [head]));
      const body = el('tbody');
      values[inp.id].forEach((row, ri) => {
        const tr = el('tr');
        inp.columns.forEach(c => {
          let control;
          if (c.type === 'select') {
            control = el('select', { 'aria-label': c.label, onchange: e => { row[c.id] = e.target.value; changed(); } },
              (c.options || []).map(o => { const ov = typeof o === 'object' ? o.value : o; return el('option', { value: ov, text: typeof o === 'object' ? o.label : o, selected: String(row[c.id]) === String(ov) }); }));
          } else {
            control = el('input', { type: c.type === 'number' ? 'text' : (c.type || 'text'), inputmode: c.type === 'number' ? 'decimal' : null, 'aria-label': c.label, placeholder: c.placeholder || '', value: row[c.id] === undefined ? '' : row[c.id], oninput: e => { row[c.id] = e.target.value; changed(); } });
          }
          tr.appendChild(el('td', null, [control]));
        });
        tr.appendChild(el('td', null, [el('button', { type: 'button', class: 'sa-icon-btn', title: 'Remove row', 'aria-label': 'Remove row', text: '×', onclick: () => {
          values[inp.id].splice(ri, 1);
          redraw();
          changed();
          const remaining = wrap.querySelectorAll('tbody .sa-icon-btn');
          if (remaining.length) remaining[Math.min(ri, remaining.length - 1)].focus();
          else { const add = wrap.querySelector('.sa-add-row'); if (add) add.focus(); }
        } })]));
        body.appendChild(tr);
      });
      table.appendChild(body);
      wrap.appendChild(el('div', { class: 'sa-table-scroll' }, [table]));
      wrap.appendChild(el('button', { type: 'button', class: 'sa-btn sa-btn-ghost sa-add-row', text: '+ Add ' + (inp.rowName || 'row'), onclick: () => {
        const r = {}; inp.columns.forEach(c => { r[c.id] = c.value !== undefined ? c.value : ''; });
        values[inp.id].push(r); redraw(); changed();
      } }));
    }
    redraw();
    return wrap;
  }

  function renderInput(inp) {
    const id = fieldId(inp.id);
    const labelId = 'l_' + inp.id;
    let control;
    const v = values[inp.id];
    const onval = e => { values[inp.id] = inp.type === 'checkbox' ? e.target.checked : e.target.value; changed(); };
    switch (inp.type) {
      case 'textarea':
        control = el('textarea', { id, rows: inp.rows || 6, placeholder: inp.placeholder || '', spellcheck: inp.spellcheck ? 'true' : 'false', oninput: onval });
        control.value = v;
        break;
      case 'select':
        control = el('select', { id, onchange: onval }, (inp.options || []).map(o => {
          const ov = typeof o === 'object' ? o.value : o;
          return el('option', { value: ov, text: typeof o === 'object' ? o.label : o, selected: String(v) === String(ov) });
        }));
        break;
      case 'checkbox':
        control = el('input', { id, type: 'checkbox', onchange: onval });
        control.checked = !!v;
        break;
      case 'rows':
        control = renderRows(inp);
        break;
      case 'file':
        control = el('input', { id, type: 'file', accept: inp.accept || '', onchange: e => {
          const f = e.target.files && e.target.files[0];
          if (!f) return;
          const reader = new FileReader();
          reader.onload = () => { values[inp.id] = String(reader.result); changed(); };
          reader.readAsText(f);
        } });
        break;
      default: {
        const t = inp.type === 'number' ? 'text' : (inp.type || 'text');
        control = el('input', { id, type: t, inputmode: inp.type === 'number' ? 'decimal' : null, placeholder: inp.placeholder || '', min: inp.min, max: inp.max, step: inp.step, autocomplete: 'off', oninput: onval });
        control.value = v;
      }
    }
    if (inp.type === 'rows') control.setAttribute('aria-labelledby', labelId);
    const label = el('label', { for: inp.type === 'rows' ? undefined : id, id: labelId, class: 'sa-label', text: inp.label });
    const row = el('div', { class: 'sa-field sa-field-' + (inp.type || 'text') + (inp.wide ? ' sa-wide' : '') }, [
      inp.type === 'checkbox' ? el('div', { class: 'sa-check' }, [control, label]) : label,
      inp.type === 'checkbox' ? null : control,
      inp.help ? el('small', { class: 'sa-help', text: inp.help }) : null
    ]);
    return row;
  }

  const grid = el('div', { class: 'sa-grid' }, (spec.inputs || []).map(renderInput));
  form.appendChild(grid);
  const actions = el('div', { class: 'sa-actions' });
  if (spec.button) actions.appendChild(el('button', { type: 'submit', class: 'sa-btn sa-btn-primary', text: spec.button }));
  actions.appendChild(el('button', { type: 'button', class: 'sa-btn sa-btn-ghost', text: 'Reset', onclick: () => {
    values = defaults();
    try { localStorage.removeItem(storeKey); } catch (e) { /* private mode */ }
    grid.textContent = ''; (spec.inputs || []).forEach(i => grid.appendChild(renderInput(i))); run(true);
  } }));
  form.appendChild(actions);

  // ---------- results ----------
  let lastResult = null;
  function renderResult(r) {
    results.textContent = '';
    toolbar.textContent = '';
    lastResult = r;
    if (!r) return;
    if (r.swatch && /^#[0-9a-f]{6}$/i.test(r.swatch)) {
      const sw = el('div', { class: 'sa-swatch', role: 'img', 'aria-label': 'Colour preview ' + r.swatch });
      sw.style.background = r.swatch;
      results.appendChild(sw);
    }
    if (r.items && r.items.length) {
      const dl = el('dl', { class: 'sa-items' });
      r.items.forEach((it, i) => {
        dl.appendChild(el('div', { class: 'sa-item' + (it.highlight || (i === 0 && r.highlightFirst !== false) ? ' sa-item-main' : '') }, [
          el('dt', { text: it.label }), el('dd', { text: String(it.value) })
        ]));
      });
      results.appendChild(dl);
    }
    if (r.bars && r.bars.length) {
      const max = Math.max.apply(null, r.bars.map(b => Math.abs(b.value)).concat([1e-9]));
      results.appendChild(el('div', { class: 'sa-bars' }, r.bars.map(b => el('div', { class: 'sa-bar-row' }, [
        el('span', { class: 'sa-bar-label', text: b.label }),
        el('span', { class: 'sa-bar-track' }, [el('span', { class: 'sa-bar-fill', style: 'width:' + Math.max(1, Math.round(Math.abs(b.value) / max * 100)) + '%' })]),
        el('span', { class: 'sa-bar-value', text: b.display !== undefined ? b.display : L.fmtSmart(b.value, 2) })
      ]))));
    }
    if (r.text !== undefined) {
      const pre = el('pre', { class: 'sa-pre', text: r.text });
      results.appendChild(pre);
      toolbar.appendChild(el('button', { type: 'button', class: 'sa-btn', text: 'Copy text', onclick: ev => copy(r.text, ev.target) }));
      if (r.filename) toolbar.appendChild(el('button', { type: 'button', class: 'sa-btn', text: 'Download', onclick: () => download(r.filename, r.text, r.mime || 'text/plain') }));
    }
    if (r.table && r.table.rows) {
      const t = r.table;
      const table = el('table', { class: 'sa-table' }, [
        el('thead', null, [el('tr', null, t.columns.map(c => el('th', { text: c })))]),
        el('tbody', null, t.rows.slice(0, t.limit || 1000).map(row => el('tr', null, row.map(c => el('td', { text: String(c) })))))
      ]);
      if (t.caption) results.appendChild(el('p', { class: 'sa-caption', text: t.caption }));
      results.appendChild(el('div', { class: 'sa-table-scroll' }, [table]));
      if (t.rows.length > (t.limit || 1000)) results.appendChild(el('p', { class: 'sa-help', text: `Showing first ${t.limit || 1000} of ${t.rows.length} rows. Download the CSV for all.` }));
      toolbar.appendChild(el('button', { type: 'button', class: 'sa-btn', text: 'Download CSV', onclick: () => download((meta.slug || 'table') + '.csv', L.toCSV(t.columns, t.rows), 'text/csv') }));
    }
    if (r.note) results.appendChild(el('p', { class: 'sa-note', text: r.note }));
    if (r.items && r.items.length) {
      const txt = r.items.map(i => i.label + ': ' + i.value).join('\n');
      toolbar.appendChild(el('button', { type: 'button', class: 'sa-btn', text: 'Copy results', onclick: ev => copy(txt, ev.target) }));
    }
    toolbar.appendChild(el('button', { type: 'button', class: 'sa-btn sa-btn-ghost', text: 'Print', onclick: () => window.print() }));
  }

  function renderError(msg) {
    results.textContent = '';
    toolbar.textContent = '';
    results.appendChild(el('p', { class: 'sa-error', role: 'alert', text: msg }));
  }

  function copy(text, btn) {
    const done = () => { const o = btn.textContent; btn.textContent = 'Copied'; setTimeout(() => { btn.textContent = o; }, 1200); };
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(done, () => fallbackCopy(text, done));
    else fallbackCopy(text, done);
  }
  function fallbackCopy(text, done) {
    const ta = el('textarea'); ta.value = text; document.body.appendChild(ta); ta.select();
    try { document.execCommand('copy'); done(); } catch (e) { /* ignore */ }
    ta.remove();
  }
  function download(name, content, mime) {
    const blob = new Blob([content], { type: mime + ';charset=utf-8' });
    const a = el('a', { href: URL.createObjectURL(blob), download: name });
    document.body.appendChild(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 0);
  }

  let runId = 0;
  function fail(e) {
    if (e && e.name === 'InputError') renderError(e.message);
    else { renderError('Something went wrong. Please check your inputs.'); if (window.console) console.error(e); }
  }
  function run(force) {
    if (spec.button && !force) return;
    const id = ++runId;
    try {
      const r = spec.compute(Object.assign({}, values));
      if (r && typeof r.then === 'function') {
        // Async apps (hashing, image work): ignore results of older runs.
        results.setAttribute('aria-busy', 'true');
        r.then(x => { if (id === runId) { results.removeAttribute('aria-busy'); renderResult(x); } },
               e => { if (id === runId) { results.removeAttribute('aria-busy'); fail(e); } });
      } else renderResult(r);
    } catch (e) { fail(e); }
  }

  let timer = null;
  function changed() { save(); clearTimeout(timer); timer = setTimeout(() => run(false), 120); }

  window.SmallRuntime = { run: () => run(true), getValues: () => values, lastResult: () => lastResult };
  run(true);
})();
