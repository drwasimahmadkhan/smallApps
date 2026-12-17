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

  function defaultFor(inp) {
    let d = typeof inp.value === 'function' ? inp.value() : inp.value;
    if (d === undefined) d = inp.type === 'checkbox' ? false : inp.type === 'rows' ? [] : '';
    return inp.type === 'rows' ? JSON.parse(JSON.stringify(d)) : d;
  }

  function defaults() {
    const v = {};
    for (const inp of spec.inputs || []) v[inp.id] = defaultFor(inp);
    return v;
  }

  /** Deep copy of plain input data (objects, arrays, file bytes), so compute can never change saved values. */
  function clone(x) {
    if (Array.isArray(x)) return x.map(clone);
    if (x && typeof x === 'object') {
      if (ArrayBuffer.isView(x)) return typeof x.slice === 'function' ? x.slice() : x;
      if (Object.prototype.toString.call(x) !== '[object Object]') return x;
      const o = {};
      for (const k of Object.keys(x)) o[k] = clone(x[k]);
      return o;
    }
    return x;
  }

  // Inputs whose default is a function (such as "today") are evaluated fresh on
  // every load while the user has not changed them, so yesterday's default never
  // comes back. Once the user edits one, it is listed under editedKey and their
  // value is saved and restored like any other (a chosen month, a list of rows).
  const fresh = new Map((spec.inputs || []).filter(i => typeof i.value === 'function').map(i => [i.id, i]));
  // Inputs marked noSave (passwords, secret text) are never written to, or read from, this browser's storage.
  const noSaveIds = new Set((spec.inputs || []).filter(i => i.noSave).map(i => i.id));
  const editedKey = storeKey + ':edited';
  let edited = new Set();

  function loadState() {
    const base = defaults();
    try {
      const list = JSON.parse(localStorage.getItem(editedKey) || '[]');
      edited = new Set(Array.isArray(list) ? list.filter(id => fresh.has(id)) : []);
    } catch (e) { edited = new Set(); }
    try {
      const saved = JSON.parse(localStorage.getItem(storeKey) || 'null');
      if (saved && typeof saved === 'object') {
        for (const k of Object.keys(base)) if (!noSaveIds.has(k) && (!fresh.has(k) || edited.has(k)) && L.hasOwn(saved, k) && typeof saved[k] === typeof base[k]) base[k] = saved[k];
      }
    } catch (e) { /* ignore broken storage */ }
    return base;
  }

  /** Notes that the user changed input `id`; back at its fresh default it is fresh again. */
  function touch(id) {
    const inp = fresh.get(id);
    if (!inp) return;
    if (JSON.stringify(values[id]) === JSON.stringify(defaultFor(inp))) edited.delete(id);
    else edited.add(id);
  }

  let values = loadState();
  // File bytes (binary file inputs) are not saved: they are large and JSON cannot hold them.
  const storable = (k, v) => (v && typeof v === 'object' && ArrayBuffer.isView(v) ? undefined : v);
  function save() {
    try {
      const keep = {};
      for (const k of Object.keys(values)) if (!noSaveIds.has(k)) keep[k] = values[k];
      localStorage.setItem(storeKey, JSON.stringify(keep, storable));
      if (edited.size) localStorage.setItem(editedKey, JSON.stringify([...edited]));
      else localStorage.removeItem(editedKey);
    } catch (e) { /* private mode */ }
  }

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
    const wrap = el('div', { class: 'sa-rows' });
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
            control = el('select', { 'aria-label': c.label, onchange: e => { row[c.id] = e.target.value; changed(inp.id); } },
              (c.options || []).map(o => { const ov = typeof o === 'object' ? o.value : o; return el('option', { value: ov, text: typeof o === 'object' ? o.label : o, selected: String(row[c.id]) === String(ov) }); }));
          } else {
            control = el('input', { type: c.type === 'number' ? 'text' : (c.type || 'text'), inputmode: c.type === 'number' ? 'decimal' : null, 'aria-label': c.label, placeholder: c.placeholder || '', value: row[c.id] === undefined ? '' : row[c.id], oninput: e => { row[c.id] = e.target.value; changed(inp.id); } });
          }
          tr.appendChild(el('td', null, [control]));
        });
        tr.appendChild(el('td', null, [el('button', { type: 'button', class: 'sa-icon-btn', title: 'Remove row', 'aria-label': 'Remove row', text: '×', onclick: () => { values[inp.id].splice(ri, 1); redraw(); changed(inp.id); } })]));
        body.appendChild(tr);
      });
      table.appendChild(body);
      wrap.appendChild(el('div', { class: 'sa-table-scroll' }, [table]));
      wrap.appendChild(el('button', { type: 'button', class: 'sa-btn sa-btn-ghost', text: '+ Add ' + (inp.rowName || 'row'), onclick: () => {
        const r = {}; inp.columns.forEach(c => { r[c.id] = c.value !== undefined ? c.value : ''; });
        values[inp.id].push(r); redraw(); changed(inp.id);
      } }));
    }
    redraw();
    return wrap;
  }

  function renderInput(inp) {
    const id = fieldId(inp.id);
    let control;
    const v = values[inp.id];
    const onval = e => { values[inp.id] = inp.type === 'checkbox' ? e.target.checked : e.target.value; changed(inp.id); };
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
          // binary: true gives compute the file's bytes (a Uint8Array); otherwise its text.
          const reader = new FileReader();
          reader.onload = () => { values[inp.id] = inp.binary ? new Uint8Array(reader.result) : String(reader.result); changed(inp.id); };
          if (inp.binary) reader.readAsArrayBuffer(f); else reader.readAsText(f);
        } });
        break;
      default: {
        const t = inp.type === 'number' ? 'text' : (inp.type || 'text');
        control = el('input', { id, type: t, inputmode: inp.type === 'number' ? 'decimal' : null, placeholder: inp.placeholder || '', min: inp.min, max: inp.max, step: inp.step, autocomplete: 'off', oninput: onval });
        control.value = v;
      }
    }
    const label = el('label', { for: inp.type === 'rows' ? null : id, class: 'sa-label', text: inp.label });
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
  function reset() {
    values = defaults(); edited.clear(); save(); grid.textContent = ''; (spec.inputs || []).forEach(i => grid.appendChild(renderInput(i))); run(true);
  }
  // Reset asks first (inline, so it works without native dialogs) whenever it
  // would throw away anything: typed values or saved rows.
  const resetBtn = el('button', { type: 'button', class: 'sa-btn sa-btn-ghost sa-reset', text: 'Reset', onclick: () => {
    if (JSON.stringify(values) === JSON.stringify(defaults())) { reset(); return; }
    resetBtn.hidden = true; confirmBox.hidden = false; confirmBox.querySelector('.sa-reset-cancel').focus();
  } });
  function closeConfirm() { confirmBox.hidden = true; resetBtn.hidden = false; }
  const confirmBox = el('span', { class: 'sa-confirm', role: 'group', 'aria-label': 'Confirm reset', hidden: true }, [
    el('span', { class: 'sa-confirm-text', text: 'Clear all inputs and saved rows? ' }),
    el('button', { type: 'button', class: 'sa-btn sa-btn-danger sa-reset-yes', text: 'Yes, reset', onclick: () => { closeConfirm(); reset(); resetBtn.focus(); } }),
    el('button', { type: 'button', class: 'sa-btn sa-btn-ghost sa-reset-cancel', text: 'Cancel', onclick: () => { closeConfirm(); resetBtn.focus(); } })
  ]);
  actions.appendChild(resetBtn);
  actions.appendChild(confirmBox);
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
      // A bar's own max (or r.barsMax) is the full width when given; otherwise
      // bars are drawn relative to the largest one.
      const givenMax = b => {
        const m = b.max !== undefined ? b.max : r.barsMax;
        return typeof m === 'number' && Number.isFinite(m) && m > 0 ? m : null;
      };
      const largest = Math.max.apply(null, r.bars.filter(b => givenMax(b) === null).map(b => Math.abs(b.value)).filter(Number.isFinite).concat([1e-9]));
      const scale = b => givenMax(b) || largest;
      const width = b => Number.isFinite(b.value) ? Math.min(100, Math.max(1, Math.round(Math.abs(b.value) / scale(b) * 100))) : 0;
      results.appendChild(el('div', { class: 'sa-bars' }, r.bars.map(b => el('div', { class: 'sa-bar-row' }, [
        el('span', { class: 'sa-bar-label', text: b.label }),
        el('span', { class: 'sa-bar-track' }, [el('span', { class: b.value < 0 ? 'sa-bar-fill sa-bar-neg' : 'sa-bar-fill', style: 'width:' + width(b) + '%' })]),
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
      toolbar.appendChild(el('button', { type: 'button', class: 'sa-btn', text: 'Download CSV', onclick: () => download((meta.slug || 'table') + '.csv', L.csvFile(t.columns, t.rows), 'text/csv') }));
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
    // Excel reads a CSV without a byte order mark as the local code page, garbling Urdu and accents.
    if (mime === 'text/csv' && typeof content === 'string' && content.charAt(0) !== L.CSV_BOM) content = L.CSV_BOM + content;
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
      const r = spec.compute(clone(values));
      if (r && typeof r.then === 'function') {
        // Async apps (hashing, image work): ignore results of older runs.
        results.setAttribute('aria-busy', 'true');
        r.then(x => { if (id === runId) { results.removeAttribute('aria-busy'); renderResult(x); } },
               e => { if (id === runId) { results.removeAttribute('aria-busy'); fail(e); } });
      } else renderResult(r);
    } catch (e) { fail(e); }
  }

  let timer = null;
  function changed(id) { if (id !== undefined) touch(id); save(); clearTimeout(timer); timer = setTimeout(() => run(false), 120); }

  window.SmallRuntime = { run: () => run(true), getValues: () => values, lastResult: () => lastResult, reset };
  run(true);
})();
