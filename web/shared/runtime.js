/*
 * smallApps web runtime: renders an app's declarative spec into a form,
 * recomputes results on input, and shows them. Uses textContent everywhere
 * (never innerHTML with user data) so tools are safe from XSS.
 */
(function () {
  'use strict';
  const L = window.SmallLib;

  // ---------- images ----------
  // Pixels are decoded and encoded with a canvas, which every current browser has.
  // Where there is none (very old browsers, or test DOMs) images are explained, never a crash.
  const MAX_FILE_BYTES = 60 * 1024 * 1024;
  function canDraw() { return typeof window.CanvasRenderingContext2D === 'function' && typeof window.ImageData === 'function'; }

  function decodeImage(file) {
    return new Promise((resolve, reject) => {
      const bad = msg => reject(new L.InputError(msg));
      if (file.size > MAX_FILE_BYTES) return bad(`This file is ${L.fileSize(file.size)}. The limit is ${L.fileSize(MAX_FILE_BYTES)}.`);
      if (!canDraw()) return bad('This browser cannot read images. Try a current version of Chrome, Edge, Firefox or Safari.');
      const url = URL.createObjectURL(file);
      const img = new Image();
      img.onload = () => {
        try {
          const w = img.naturalWidth, h = img.naturalHeight;
          if (!w || !h) return bad('This image has no size the browser can read (an SVG needs a width and height). Try a PNG or JPEG.');
          if (w * h > L.MAX_IMAGE_PIXELS) return bad(`This image is ${L.fmt(w, 0)} × ${L.fmt(h, 0)} pixels (${L.fmt(w * h / 1e6, 1)} megapixels). The limit is ${L.MAX_IMAGE_PIXELS / 1e6} megapixels; shrink it in another app first.`);
          const c = document.createElement('canvas'); c.width = w; c.height = h;
          const ctx = c.getContext('2d');
          if (!ctx) return bad('This browser could not draw the image (it may be out of memory). Try a smaller image.');
          ctx.drawImage(img, 0, 0);
          const data = ctx.getImageData(0, 0, w, h).data;
          resolve({ width: w, height: h, data, name: file.name || 'image', type: file.type || '', size: file.size });
        } catch (e) { bad('This browser could not read the pixels of this image. Try another file.'); } finally { URL.revokeObjectURL(url); }
      };
      img.onerror = () => { URL.revokeObjectURL(url); bad('This file is not an image this browser can open. Use PNG, JPEG, WebP, GIF or BMP (iPhone HEIC photos need converting to JPEG first).'); };
      img.src = url;
    });
  }

  /**
   * Shows `app` (its meta and spec) in `mount`: the form, the result and its buttons. A single app's page shows its
   * one app this way (see the end of this file). A suite page shows several apps, each in its own box, with opts:
   *   key: where its values are kept; prefix: put before every element id, so two apps never share an id;
   *   embedded: true leaves out the page's header, title and footer (the suite has its own);
   *   given: { id: value }, inputs the page supplies itself (one picture for many apps): not shown and not kept.
   *   ready(handle): called with the handle before the first result is worked out.
   * Returns { run, getValues, lastResult, reset, give(id, value) }: give changes a given input and works the result out again.
   */
  function start(app, mount, opts) {
  opts = opts || {};
  const given = Object.assign({}, opts.given);
  const meta = app.meta || {};
  const spec = app.spec || { inputs: [] };
  const storeKey = opts.key || 'smallapps:web:' + (meta.slug || document.title);
  const shownInputs = (spec.inputs || []).filter(i => !L.hasOwn(given, i.id));
  let decodeId = 0;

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

  /** A blank drawing for a draw input: freehand strokes, or a grid of empty cells (pixel art). */
  function emptyDrawing(inp) {
    if (inp.grid) {
      const n = gridStart(inp);
      return { cols: n, rows: n, cells: new Array(n * n).fill(''), width: n, height: n, data: new Uint8ClampedArray(n * n * 4) };
    }
    const w = drawSide(inp.width, 600), h = drawSide(inp.height, 300);
    return { width: w, height: h, strokes: [], data: new Uint8ClampedArray(w * h * 4) };
  }
  function drawSide(n, fallback) { return Number.isInteger(n) && n >= 1 && n <= L.DRAW_MAX_SIDE ? n : fallback; }
  function gridSizes(inp) { return (Array.isArray(inp.grid.sizes) && inp.grid.sizes.length ? inp.grid.sizes : [inp.grid.size || 16]).filter(n => Number.isInteger(n) && n >= 1 && n <= L.GRID_MAX); }
  function gridStart(inp) { const s = gridSizes(inp); return s.indexOf(inp.grid.size) !== -1 ? inp.grid.size : s[0] || 16; }

  function defaultFor(inp) {
    if (inp.type === 'draw') return emptyDrawing(inp);
    let d = typeof inp.value === 'function' ? inp.value() : inp.value;
    if (d === undefined) d = inp.type === 'checkbox' ? false : inp.type === 'rows' ? [] : '';
    return inp.type === 'rows' ? JSON.parse(JSON.stringify(d)) : d;
  }

  function defaults() {
    const v = {};
    for (const inp of spec.inputs || []) v[inp.id] = L.hasOwn(given, inp.id) ? given[inp.id] : defaultFor(inp);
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
  // Image inputs hold decoded pixels (megabytes), so they are never saved either; nor are drawings
  // (a signature must not stay behind in the browser): they live only while the page is open.
  // Audio, video and recordings (megabytes of sound and pictures, possibly private) are never saved either.
  const noSaveIds = new Set((spec.inputs || []).filter(i => i.noSave || L.hasOwn(given, i.id) || i.type === 'image' || i.type === 'draw' || i.type === 'audio' || i.type === 'video' || i.type === 'record').map(i => i.id));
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
  // A value saved before its input was marked noSave (an old JWT, say) is wiped on load, not left behind.
  try {
    const old = JSON.parse(localStorage.getItem(storeKey) || 'null');
    if (old && typeof old === 'object' && [...noSaveIds].some(k => L.hasOwn(old, k))) save();
  } catch (e) { /* ignore broken storage */ }

  // ---------- layout ----------
  if (!opts.embedded) document.title = (meta.name || 'App') + ' · smallApps';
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
  if (opts.embedded) mount.append(card); else mount.append(header, hero, card, footer);

  // ---------- inputs ----------
  function fieldId(id) { return 'f_' + (opts.prefix || '') + id; }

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
            control = el('select', { 'aria-label': c.label, onchange: e => { row[c.id] = e.target.value; changed(inp.id); } },
              (c.options || []).map(o => { const ov = typeof o === 'object' ? o.value : o; return el('option', { value: ov, text: typeof o === 'object' ? o.label : o, selected: String(row[c.id]) === String(ov) }); }));
          } else {
            control = el('input', { type: c.type === 'number' ? 'text' : (c.type || 'text'), inputmode: c.type === 'number' ? 'decimal' : null, 'aria-label': c.label, placeholder: c.placeholder || '', value: row[c.id] === undefined ? '' : row[c.id], oninput: e => { row[c.id] = e.target.value; changed(inp.id); } });
          }
          tr.appendChild(el('td', null, [control]));
        });
        tr.appendChild(el('td', null, [el('button', { type: 'button', class: 'sa-icon-btn', title: 'Remove row', 'aria-label': 'Remove row', text: '×', onclick: () => {
          values[inp.id].splice(ri, 1); redraw(); changed(inp.id);
          // Keep keyboard focus in the table: on the next row's Remove button, or on Add when none is left.
          const remaining = wrap.querySelectorAll('tbody .sa-icon-btn');
          const next = remaining.length ? remaining[Math.min(ri, remaining.length - 1)] : wrap.querySelector('.sa-add-row');
          if (next) next.focus();
        } })]));
        body.appendChild(tr);
      });
      table.appendChild(body);
      wrap.appendChild(el('div', { class: 'sa-table-scroll' }, [table]));
      wrap.appendChild(el('button', { type: 'button', class: 'sa-btn sa-btn-ghost sa-add-row', text: '+ Add ' + (inp.rowName || 'row'), onclick: () => {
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
      case 'audio':
      case 'video':
        control = renderMediaInput(inp, id);
        break;
      case 'record':
        control = renderRecorder(inp, id);
        break;
      case 'draw':
        control = renderDraw(inp, id);
        break;
      case 'image':
        // Decoded here in the browser; compute gets { width, height, data (RGBA), name, type, size }.
        control = el('input', { id, type: 'file', accept: inp.accept || 'image/png,image/jpeg,image/webp,image/gif,image/bmp,image/svg+xml', onchange: e => {
          const f = e.target.files && e.target.files[0];
          if (!f) return;
          const ticket = ++decodeId;
          results.setAttribute('aria-busy', 'true');
          results.textContent = ''; toolbar.textContent = '';
          results.appendChild(el('p', { class: 'sa-note', text: 'Reading the image…' }));
          decodeImage(f).then(img => {
            if (ticket !== decodeId) return;
            results.removeAttribute('aria-busy');
            values[inp.id] = img; changed(inp.id);
          }, err => {
            if (ticket !== decodeId) return;
            results.removeAttribute('aria-busy');
            values[inp.id] = ''; e.target.value = '';
            fail(err);
          });
        } });
        break;
      default: {
        const t = inp.type === 'number' ? 'text' : (inp.type || 'text');
        control = el('input', { id, type: t, inputmode: inp.type === 'number' ? 'decimal' : null, placeholder: inp.placeholder || '', min: inp.min, max: inp.max, step: inp.step, autocomplete: 'off', oninput: onval });
        control.value = v;
      }
    }
    const labelId = 'l_' + (opts.prefix || '') + inp.id;
    if (inp.type === 'rows') control.setAttribute('aria-labelledby', labelId); // a group of rows has no single control to label
    const label = el('label', { for: inp.type === 'rows' || inp.type === 'draw' || inp.type === 'record' ? null : id, id: labelId, class: 'sa-label', text: inp.label });
    const row = el('div', { class: 'sa-field sa-field-' + (inp.type || 'text') + (inp.wide ? ' sa-wide' : '') }, [
      inp.type === 'checkbox' ? el('div', { class: 'sa-check' }, [control, label]) : label,
      inp.type === 'checkbox' ? null : control,
      inp.help ? el('small', { class: 'sa-help', text: inp.help }) : null
    ]);
    return row;
  }

  const grid = el('div', { class: 'sa-grid' }, shownInputs.map(renderInput));
  form.appendChild(grid);
  const actions = el('div', { class: 'sa-actions' });
  if (spec.button) actions.appendChild(el('button', { type: 'submit', class: 'sa-btn sa-btn-primary', text: spec.button }));
  function reset() {
    decodeId++; // an image still being read is dropped, not put back after the reset
    recorders.forEach(r => r.stop(true)); // a running recording is thrown away, as Reset says
    videos.forEach(v => URL.revokeObjectURL(v.url)); videos.clear(); grabbed.clear();
    values = defaults(); edited.clear(); save(); grid.textContent = ''; shownInputs.forEach(i => grid.appendChild(renderInput(i))); run(true);
  }
  // Reset asks first (inline, so it works without native dialogs) whenever it
  // would throw away anything: typed values or saved rows.
  const resetBtn = el('button', { type: 'button', class: 'sa-btn sa-btn-ghost sa-reset', text: 'Reset', onclick: () => {
    if (JSON.stringify(values, storable) === JSON.stringify(defaults(), storable)) { reset(); return; }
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


  // ---------- drawing pads (type: 'draw') ----------
  // Freehand: the user draws strokes with a mouse, finger or pen; compute gets
  // { width, height, strokes: [{ color, size, erase, points: [[x, y], ...] }], data } where data is the
  // ink as RGBA on a transparent background (L.rasterStrokes, so it matches what Node tests compute).
  // Grid (inp.grid = { size, sizes }): a tap fills one cell; compute gets { cols, rows, cells, width, height, data }.
  // Options: width, height, background ('#rrggbb' or 'transparent'), colors, customColor, sizes, size, eraser, fill.
  const DRAW_POINT_STEP = 0.5, DRAW_HISTORY = 200;
  function renderDraw(inp, id) {
    const isGrid = !!inp.grid;
    const colors = (Array.isArray(inp.colors) && inp.colors.length ? inp.colors : ['#000000']).filter(c => /^#[0-9a-f]{6}$/i.test(c));
    const sizes = (Array.isArray(inp.sizes) && inp.sizes.length ? inp.sizes : [3]).filter(n => typeof n === 'number' && n >= 0.5 && n <= 400);
    const tool = { color: colors[0] || '#000000', size: sizes.indexOf(inp.size) !== -1 ? inp.size : sizes[0] || 3, mode: 'pen' };
    let cur = values[inp.id] && typeof values[inp.id] === 'object' ? values[inp.id] : emptyDrawing(inp);
    let history = [], active = null;
    let raster = null; // freehand: the cached ink image, updated stroke by stroke

    const wrap = el('div', { class: 'sa-draw' + (isGrid ? ' sa-draw-grid' : '') });
    const tools = el('div', { class: 'sa-draw-tools', role: 'toolbar', 'aria-label': inp.label + ' tools' });
    const canvas = el('canvas', { id, class: 'sa-draw-canvas', role: 'img', 'aria-label': inp.label + (isGrid ? ': tap a square to colour it' : ': draw here with a mouse, finger or pen') });
    canvas.style.touchAction = 'none';
    const frame = el('div', { class: 'sa-draw-frame' + (inp.background === 'transparent' || isGrid ? ' sa-draw-checker' : '') }, [canvas]);
    if (!isGrid && inp.background !== 'transparent') canvas.style.background = /^#[0-9a-f]{6}$/i.test(inp.background || '') ? inp.background : '#ffffff';
    const status = el('small', { class: 'sa-help sa-draw-status', 'aria-live': 'polite' });

    // Tools: colours, custom colour, pen size, eraser / fill, undo, clear.
    const modeBtns = [];
    const swatches = colors.map(c => {
      const b = el('button', { type: 'button', class: 'sa-draw-swatch', title: c, 'aria-label': 'Colour ' + c, 'aria-pressed': 'false', onclick: () => { tool.color = c; setMode(tool.mode === 'erase' ? 'pen' : tool.mode); } });
      b.style.background = c;
      return b;
    });
    tools.append(...swatches);
    let custom = null;
    if (inp.customColor) {
      custom = el('input', { type: 'color', class: 'sa-draw-custom', 'aria-label': 'Choose another colour', value: tool.color, oninput: e => { tool.color = e.target.value.toLowerCase(); setMode(tool.mode === 'erase' ? 'pen' : tool.mode); } });
      tools.appendChild(custom);
    }
    if (!isGrid && sizes.length > 1) {
      tools.appendChild(el('select', { class: 'sa-draw-size', 'aria-label': 'Pen size', onchange: e => { tool.size = Number(e.target.value); } },
        sizes.map(n => el('option', { value: String(n), text: 'Pen ' + n + ' px', selected: n === tool.size }))));
    }
    const modeButton = (mode, text) => { const b = el('button', { type: 'button', class: 'sa-btn sa-draw-mode', 'data-mode': mode, 'aria-pressed': 'false', text, onclick: () => setMode(tool.mode === mode ? 'pen' : mode) }); modeBtns.push(b); tools.appendChild(b); };
    if (inp.eraser) modeButton('erase', 'Eraser');
    if (isGrid && inp.fill) modeButton('fill', 'Fill');
    let sizeSel = null;
    if (isGrid && gridSizes(inp).length > 1) {
      sizeSel = el('select', { class: 'sa-draw-grid-size', 'aria-label': 'Grid size', onchange: e => resizeGrid(Number(e.target.value)) },
        gridSizes(inp).map(n => el('option', { value: String(n), text: n + ' × ' + n, selected: n === cur.cols })));
      tools.appendChild(sizeSel);
    }
    const undoBtn = el('button', { type: 'button', class: 'sa-btn sa-draw-undo', text: 'Undo', onclick: undo });
    const clearBtn = el('button', { type: 'button', class: 'sa-btn sa-btn-ghost sa-draw-clear', text: 'Clear', title: 'Clear the pad (Undo brings it back)', onclick: clear });
    tools.append(undoBtn, clearBtn);
    wrap.append(tools, frame, status);

    function setMode(m) {
      tool.mode = m;
      swatches.forEach((b, i) => b.setAttribute('aria-pressed', String(m !== 'erase' && colors[i] === tool.color)));
      modeBtns.forEach(b => b.setAttribute('aria-pressed', String(b.getAttribute('data-mode') === m)));
    }
    setMode('pen');

    const empty = () => (isGrid ? cur.cells.every(c => !c) : !cur.strokes.length);
    function refreshButtons() { undoBtn.disabled = !history.length; clearBtn.disabled = empty(); }
    /** Stores the new drawing in values (with its pixels) and recomputes. */
    function commit(next) {
      if (isGrid) next.data = L.cellsImage(next.cols, next.rows, next.cells).data;
      else {
        if (!raster || next.strokes.length !== cur.strokes.length + 1) raster = L.rasterStrokes(next.width, next.height, next.strokes);
        else L.drawStrokes(raster, next.strokes.slice(-1));
        next.data = raster.data;
      }
      cur = next; values[inp.id] = next;
      paint(); refreshButtons(); changed(inp.id);
    }
    function remember() { history.push(cur); if (history.length > DRAW_HISTORY) history.shift(); }
    function undo() { if (!history.length) return; const prev = history.pop(); raster = null; if (isGrid && sizeSel) sizeSel.value = String(prev.cols); commit(Object.assign({}, prev)); }
    function clear() {
      if (empty()) return;
      remember(); raster = null;
      commit(isGrid ? { cols: cur.cols, rows: cur.rows, cells: new Array(cur.cols * cur.rows).fill(''), width: cur.cols, height: cur.rows } : { width: cur.width, height: cur.height, strokes: [] });
      status.textContent = 'Cleared. Undo brings it back.';
    }
    function resizeGrid(n) {
      if (n === cur.cols) return;
      remember();
      const cells = new Array(n * n).fill('');
      for (let y = 0; y < Math.min(n, cur.rows); y++) for (let x = 0; x < Math.min(n, cur.cols); x++) cells[y * n + x] = cur.cells[y * cur.cols + x];
      commit({ cols: n, rows: n, cells, width: n, height: n });
      status.textContent = n < history[history.length - 1].cols ? 'Squares outside the new size were cut off. Undo brings them back.' : '';
    }

    // ---- painting the pad on screen ----
    const can = canDraw();
    const ctx = can ? canvas.getContext('2d') : null;
    if (!ctx) status.textContent = 'This browser cannot show a drawing pad. Try a current version of Chrome, Edge, Firefox or Safari.';
    let cell = 1, dpr = 1;
    function size() {
      if (isGrid) { cell = Math.max(4, Math.floor(512 / cur.cols)); canvas.width = cur.cols * cell; canvas.height = cur.rows * cell; }
      else { dpr = Math.min(2, Math.max(1, window.devicePixelRatio || 1)); canvas.width = Math.round(cur.width * dpr); canvas.height = Math.round(cur.height * dpr); }
    }
    function strokeOn(c, st, from) {
      c.globalCompositeOperation = st.erase ? 'destination-out' : 'source-over';
      c.strokeStyle = c.fillStyle = st.color; c.lineWidth = st.size; c.lineCap = 'round'; c.lineJoin = 'round';
      const p = st.points;
      if (p.length === 1) { c.beginPath(); c.arc(p[0][0], p[0][1], st.size / 2, 0, Math.PI * 2); c.fill(); return; }
      c.beginPath(); c.moveTo(p[Math.max(0, from - 1)][0], p[Math.max(0, from - 1)][1]);
      for (let i = Math.max(1, from); i < p.length; i++) c.lineTo(p[i][0], p[i][1]);
      c.stroke();
    }
    function paint() {
      if (!ctx) return;
      if (canvas.width !== (isGrid ? cur.cols * cell : Math.round(cur.width * dpr)) || (isGrid && canvas.height !== cur.rows * cell)) size();
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.globalCompositeOperation = 'source-over';
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      if (isGrid) {
        cur.cells.forEach((c, i) => { if (c) { ctx.fillStyle = c; ctx.fillRect((i % cur.cols) * cell, Math.floor(i / cur.cols) * cell, cell, cell); } });
        if (cell >= 6) {
          ctx.strokeStyle = 'rgba(0,0,0,0.12)'; ctx.lineWidth = 1; ctx.beginPath();
          for (let k = 1; k < cur.cols; k++) { ctx.moveTo(k * cell + 0.5, 0); ctx.lineTo(k * cell + 0.5, canvas.height); }
          for (let k = 1; k < cur.rows; k++) { ctx.moveTo(0, k * cell + 0.5); ctx.lineTo(canvas.width, k * cell + 0.5); }
          ctx.stroke();
        }
        return;
      }
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      for (const st of cur.strokes) strokeOn(ctx, st, 0);
      if (active) strokeOn(ctx, active, 0);
    }
    if (ctx) { size(); paint(); }
    refreshButtons();

    // ---- pointer input (mouse, touch and pen alike) ----
    function at(e) {
      const r = canvas.getBoundingClientRect();
      const W = isGrid ? cur.cols : cur.width, H = isGrid ? cur.rows : cur.height;
      if (!r.width || !r.height) return null;
      const x = (e.clientX - r.left) / r.width * W, y = (e.clientY - r.top) / r.height * H;
      return [Math.round(Math.max(-W, Math.min(2 * W, x)) * 100) / 100, Math.round(Math.max(-H, Math.min(2 * H, y)) * 100) / 100];
    }
    let pointer = null, gridDraft = null, lastCell = -1;
    function cellAt(p) { const x = Math.floor(p[0]), y = Math.floor(p[1]); return x >= 0 && y >= 0 && x < cur.cols && y < cur.rows ? y * cur.cols + x : -1; }
    function paintCell(k) {
      if (k < 0) return;
      const c = tool.mode === 'erase' ? '' : tool.color;
      if (gridDraft[k] === c) return;
      gridDraft[k] = c;
      if (ctx) { ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.clearRect((k % cur.cols) * cell, Math.floor(k / cur.cols) * cell, cell, cell); if (c) { ctx.fillStyle = c; ctx.fillRect((k % cur.cols) * cell, Math.floor(k / cur.cols) * cell, cell, cell); } }
    }
    function lineCells(a, b) { // every cell on the way from cell a to cell b, so a quick drag leaves no gaps
      let x0 = a % cur.cols, y0 = Math.floor(a / cur.cols); const x1 = b % cur.cols, y1 = Math.floor(b / cur.cols);
      const dx = Math.abs(x1 - x0), dy = -Math.abs(y1 - y0), sx = x0 < x1 ? 1 : -1, sy = y0 < y1 ? 1 : -1;
      let err = dx + dy;
      for (;;) { paintCell(y0 * cur.cols + x0); if (x0 === x1 && y0 === y1) break; const e2 = 2 * err; if (e2 >= dy) { err += dy; x0 += sx; } if (e2 <= dx) { err += dx; y0 += sy; } }
    }
    function floodFill(k) {
      const from = gridDraft[k], to = tool.color;
      if (k < 0 || from === to) return;
      const stack = [k];
      while (stack.length) {
        const i = stack.pop();
        if (gridDraft[i] !== from) continue;
        gridDraft[i] = to;
        const x = i % cur.cols, y = Math.floor(i / cur.cols);
        if (x > 0) stack.push(i - 1); if (x + 1 < cur.cols) stack.push(i + 1);
        if (y > 0) stack.push(i - cur.cols); if (y + 1 < cur.rows) stack.push(i + cur.cols);
      }
    }
    function down(e) {
      if (pointer !== null || (e.button !== undefined && e.button > 0)) return; // a second finger does not start another stroke
      const p = at(e);
      if (!p) return;
      if (e.preventDefault) e.preventDefault();
      if (canvas.setPointerCapture && e.pointerId !== undefined) { try { canvas.setPointerCapture(e.pointerId); } catch (err) { /* not capturable */ } }
      pointer = e.pointerId === undefined ? 'mouse' : e.pointerId;
      if (isGrid) {
        gridDraft = cur.cells.slice();
        const k = cellAt(p);
        if (tool.mode === 'fill') { floodFill(k); finish(); return; }
        lastCell = k; paintCell(k);
        return;
      }
      const total = cur.strokes.reduce((n, st) => n + st.points.length, 0);
      if (cur.strokes.length >= 5000 || total >= 190000) { status.textContent = 'The pad is full. Undo or Clear to draw more.'; pointer = null; return; }
      active = { color: tool.color, size: tool.size, erase: tool.mode === 'erase', points: [p] };
      if (ctx) { ctx.setTransform(dpr, 0, 0, dpr, 0, 0); strokeOn(ctx, active, 0); }
    }
    function move(e) {
      if (pointer === null || (e.pointerId !== undefined && e.pointerId !== pointer && pointer !== 'mouse')) return;
      const list = typeof e.getCoalescedEvents === 'function' ? e.getCoalescedEvents() : [];
      for (const ev of list.length ? list : [e]) {
        const p = at(ev);
        if (!p) continue;
        if (isGrid) { const k = cellAt(p); if (k >= 0 && k !== lastCell) { if (lastCell >= 0) lineCells(lastCell, k); else paintCell(k); lastCell = k; } continue; }
        if (!active || active.points.length >= 10000) continue;
        const q = active.points[active.points.length - 1];
        if (Math.hypot(p[0] - q[0], p[1] - q[1]) < DRAW_POINT_STEP) continue;
        active.points.push(p);
        if (ctx) { ctx.setTransform(dpr, 0, 0, dpr, 0, 0); strokeOn(ctx, active, active.points.length - 1); }
      }
    }
    function finish() {
      if (pointer === null) return;
      pointer = null;
      if (isGrid) {
        const draft = gridDraft; gridDraft = null; lastCell = -1;
        if (!draft || draft.every((c, i) => c === cur.cells[i])) { paint(); return; }
        remember(); commit({ cols: cur.cols, rows: cur.rows, cells: draft, width: cur.cols, height: cur.rows });
        return;
      }
      const st = active; active = null;
      if (!st) return;
      remember(); status.textContent = '';
      commit({ width: cur.width, height: cur.height, strokes: cur.strokes.concat([st]) });
    }
    canvas.addEventListener('pointerdown', down);
    canvas.addEventListener('pointermove', move);
    canvas.addEventListener('pointerup', finish);
    canvas.addEventListener('pointercancel', finish);
    canvas.addEventListener('lostpointercapture', finish);
    return wrap;
  }

  // ---------- SVG drawn into a PNG by the browser (rasterSvg results) ----------
  /**
   * r.rasterSvg = { svg, width, height, background ('#rrggbb' or ''), filename, alt }: the SVG text is
   * loaded into an <img> from a data URL (it can never run as page HTML), drawn onto a canvas of
   * width × height over the background, and offered as a PNG download.
   */
  function renderRasterSvg(o) {
    const fig = el('figure', { class: 'sa-figure sa-raster' });
    const w = o && o.width, h = o && o.height;
    if (!o || typeof o.svg !== 'string' || !Number.isInteger(w) || !Number.isInteger(h) || w < 1 || h < 1 || w * h > L.MAX_IMAGE_PIXELS) {
      fig.appendChild(el('p', { class: 'sa-note', text: 'This SVG could not be drawn (bad size).' }));
      return fig;
    }
    const size = L.fmt(w, 0) + ' × ' + L.fmt(h, 0) + ' px';
    const filename = L.imageFilename(o.filename || meta.slug || 'image', 'image/png');
    const canvas = el('canvas', { class: 'sa-image-canvas', width: w, height: h, role: 'img', 'aria-label': (o.alt || 'PNG preview') + ', ' + size });
    const btn = el('button', { type: 'button', class: 'sa-btn sa-image-download', disabled: true, text: 'Drawing the PNG…' });
    const bar = el('div', { class: 'sa-image-actions' }, [btn]);
    fig.append(el('div', { class: 'sa-image-frame' }, [canvas]), el('figcaption', { class: 'sa-figcaption', text: 'PNG · ' + size }), bar);
    const problem = text => { btn.remove(); bar.appendChild(el('p', { class: 'sa-note sa-raster-problem', text })); };
    if (!canDraw()) { problem('This browser cannot draw the PNG. Try a current version of Chrome, Edge, Firefox or Safari.'); return fig; }
    const img = new Image();
    img.onload = () => {
      try {
        const ctx = canvas.getContext('2d');
        if (o.background && /^#[0-9a-f]{6}$/i.test(o.background)) { ctx.fillStyle = o.background; ctx.fillRect(0, 0, w, h); }
        ctx.drawImage(img, 0, 0, w, h);
        canvas.toBlob(blob => {
          if (!blob) { problem('The browser could not save this PNG (it may be too large). Try a smaller size.'); return; }
          btn.disabled = false;
          btn.textContent = 'Download PNG (' + L.fileSize(blob.size) + ')';
          btn.setAttribute('data-bytes', String(blob.size));
          btn.onclick = () => saveBlob(filename, blob);
        }, 'image/png');
      } catch (e) { problem('This browser would not turn this SVG into a PNG (it may block it for safety, or be out of memory). Try another browser or a smaller size.'); }
    };
    img.onerror = () => problem('This browser could not draw this SVG. It may use features browsers do not draw from a file, such as web fonts or linked images.');
    img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(o.svg);
    return fig;
  }

  const FORMAT_NAME = { 'image/png': 'PNG', 'image/jpeg': 'JPEG', 'image/webp': 'WebP' };
  const ALIGN = { left: 1, center: 1, right: 1 }, BASELINE = { top: 1, middle: 1, bottom: 1, alphabetic: 1 };
  const SAFE_COLOR = /^#(?:[0-9a-f]{3}|[0-9a-f]{6}|[0-9a-f]{8})$/i;
  const SAFE_FONT = /^[A-Za-z0-9 ,'"-]{1,80}$/;

  /** The reason an image result cannot be drawn, or '' when it is fine. */
  function imageProblem(im) {
    if (!im || typeof im !== 'object') return 'missing image';
    const w = im.width, h = im.height;
    if (!Number.isInteger(w) || !Number.isInteger(h) || w < 1 || h < 1) return 'bad size';
    if (w * h > L.MAX_IMAGE_PIXELS) return 'too many pixels';
    if (!im.data || im.data.length !== w * h * 4) return 'pixel data does not match the size';
    return '';
  }

  /** Draws text labels that compute placed (x, y in image pixels); the canvas renders any script, Urdu included. */
  function drawLabels(ctx, labels) {
    for (const lb of labels || []) {
      if (!lb || lb.text === undefined || lb.text === null || String(lb.text) === '') continue;
      const size = Math.max(1, Math.min(2000, Number(lb.size) || 16));
      ctx.save();
      ctx.globalAlpha = Number.isFinite(lb.opacity) ? Math.max(0, Math.min(1, lb.opacity)) : 1;
      ctx.font = (lb.bold ? 'bold ' : '') + size + 'px ' + (SAFE_FONT.test(lb.font || '') ? lb.font : 'sans-serif');
      ctx.fillStyle = SAFE_COLOR.test(lb.color || '') ? lb.color : '#000000';
      ctx.textAlign = ALIGN[lb.align] ? lb.align : 'left';
      ctx.textBaseline = BASELINE[lb.baseline] ? lb.baseline : 'alphabetic';
      if (lb.shadow) { ctx.shadowColor = 'rgba(0,0,0,0.6)'; ctx.shadowBlur = size / 8; ctx.shadowOffsetX = ctx.shadowOffsetY = Math.max(1, size / 20); }
      ctx.translate(Number(lb.x) || 0, Number(lb.y) || 0);
      if (lb.rotate) ctx.rotate(Number(lb.rotate) * Math.PI / 180);
      // Word-wrap to maxWidth when given; lines are spaced lineHeight apart around the anchor.
      let lines = String(lb.text).split('\n');
      if (lb.maxWidth > 0) {
        const wrapped = [];
        for (const para of lines) {
          let line = '';
          for (const word of para.split(/\s+/).filter(Boolean)) {
            const tryLine = line ? line + ' ' + word : word;
            if (line && ctx.measureText(tryLine).width > lb.maxWidth) { wrapped.push(line); line = word; } else line = tryLine;
          }
          wrapped.push(line);
        }
        lines = wrapped.slice(0, lb.maxLines > 0 ? lb.maxLines : 20);
      }
      const lh = lb.lineHeight > 0 ? lb.lineHeight : size * 1.2;
      const top = ctx.textBaseline === 'middle' ? -(lines.length - 1) * lh / 2 : ctx.textBaseline === 'bottom' || ctx.textBaseline === 'alphabetic' ? -(lines.length - 1) * lh : 0;
      lines.forEach((t, i) => {
        if (lb.stroke && SAFE_COLOR.test(lb.stroke)) { ctx.lineWidth = Math.max(1, size / 12); ctx.strokeStyle = lb.stroke; ctx.lineJoin = 'round'; ctx.strokeText(t, 0, top + i * lh); }
        ctx.fillText(t, 0, top + i * lh);
      });
      ctx.restore();
    }
  }

  function blobBytes(blob) {
    if (typeof blob.arrayBuffer === 'function') return blob.arrayBuffer().then(b => new Uint8Array(b));
    return new Promise((res, rej) => { const fr = new FileReader(); fr.onload = () => res(new Uint8Array(fr.result)); fr.onerror = rej; fr.readAsArrayBuffer(blob); });
  }

  function saveBlob(name, blob) {
    const a = el('a', { href: URL.createObjectURL(blob), download: name });
    document.body.appendChild(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 0);
  }

  /** A figure with the image drawn on a canvas (scaled to fit by CSS) and a Download button. Returns { node, encoded }. */
  function renderImage(im) {
    const fig = el('figure', { class: 'sa-figure' });
    const problem = imageProblem(im);
    if (problem) {
      fig.appendChild(el('p', { class: 'sa-note', text: 'This image could not be shown (' + problem + ').' }));
      if (window.console) console.error('image result: ' + problem);
      return { node: fig, encoded: Promise.resolve(null) };
    }
    const format = FORMAT_NAME[im.format] ? im.format : 'image/png';
    const quality = typeof im.quality === 'number' && im.quality >= 0 && im.quality <= 1 ? im.quality : undefined;
    let filename = L.imageFilename(im.filename || meta.slug || 'image', format);
    const size = L.fmt(im.width, 0) + ' × ' + L.fmt(im.height, 0) + ' px';
    const canvas = el('canvas', { class: 'sa-image-canvas' + (im.round ? ' sa-image-round' : ''), width: im.width, height: im.height, role: 'img', 'aria-label': (im.alt || 'Image preview') + ', ' + size });
    fig.appendChild(el('div', { class: 'sa-image-frame' }, [canvas]));
    fig.appendChild(el('figcaption', { class: 'sa-figcaption', text: (im.caption ? im.caption + ' · ' : '') + size }));
    const btn = el('button', { type: 'button', class: 'sa-btn sa-image-download', disabled: true, text: 'Preparing ' + FORMAT_NAME[format] + '…' });
    const bar = el('div', { class: 'sa-image-actions' }, [btn]);
    fig.appendChild(bar);
    if (!canDraw()) {
      btn.remove();
      bar.appendChild(el('p', { class: 'sa-note', text: 'This browser cannot draw the preview or save the image. Try a current version of Chrome, Edge, Firefox or Safari.' }));
      return { node: fig, encoded: Promise.resolve(null) };
    }
    const encoded = new Promise(resolve => {
      try {
        const ctx = canvas.getContext('2d');
        const data = im.data instanceof Uint8ClampedArray ? im.data : new Uint8ClampedArray(im.data.buffer ? im.data.buffer.slice(im.data.byteOffset || 0, (im.data.byteOffset || 0) + im.data.length) : im.data);
        ctx.putImageData(new ImageData(data, im.width, im.height), 0, 0);
        drawLabels(ctx, im.labels);
        canvas.toBlob(blob => {
          if (!blob) { btn.remove(); bar.appendChild(el('p', { class: 'sa-note', text: 'The browser could not save this image (it may be too large). Try a smaller size.' })); resolve(null); return; }
          const got = FORMAT_NAME[blob.type] ? blob.type : 'image/png';
          if (got !== format) {
            filename = L.imageFilename(filename, got);
            bar.appendChild(el('p', { class: 'sa-note', text: 'This browser cannot save ' + FORMAT_NAME[format] + ' files, so this download is ' + FORMAT_NAME[got] + ' instead.' }));
          }
          btn.disabled = false;
          btn.textContent = 'Download ' + FORMAT_NAME[got] + ' (' + L.fileSize(blob.size) + ')';
          btn.setAttribute('data-bytes', String(blob.size));
          btn.onclick = () => saveBlob(filename, blob);
          // Compared with the file the user chose (compressors), so they know whether it really got smaller.
          const orig = Number(im.originalBytes);
          if (orig > 0) {
            const change = (1 - blob.size / orig) * 100;
            bar.appendChild(el('p', { class: 'sa-note sa-image-compare', text: blob.size < orig
              ? L.fmt(change, 0) + '% smaller than the original (' + L.fileSize(orig) + ').'
              : 'Not smaller than the original (' + L.fileSize(orig) + '): keep the original, or lower the quality or size.' }));
          }
          resolve({ blob, type: got, width: im.width, height: im.height, filename });
        }, format, quality);
      } catch (e) {
        btn.remove(); bar.appendChild(el('p', { class: 'sa-note', text: 'The browser could not draw this image (it may be out of memory). Try a smaller size.' }));
        if (window.console) console.error(e);
        resolve(null);
      }
    });
    return { node: fig, encoded };
  }

  /** An SVG result: shown through an <img> with a data URL (so it can never run as page HTML) and offered as a file. */
  function renderSvg(svg, filename, alt, withDownload) {
    const text = String(svg);
    const name = String(filename || (meta.slug || 'image') + '.svg').replace(/[^A-Za-z0-9._-]+/g, '-');
    const fig = el('figure', { class: 'sa-figure' }, [
      el('div', { class: 'sa-image-frame' }, [el('img', { class: 'sa-image-svg', alt: alt || 'SVG preview', src: 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(text) })])
    ]);
    if (withDownload === false) return fig; // the app offers its own file (a print-size SVG) instead
    const bytes = new Blob([text]).size;
    fig.appendChild(el('div', { class: 'sa-image-actions' }, [el('button', { type: 'button', class: 'sa-btn sa-image-download', text: 'Download SVG (' + L.fileSize(bytes) + ')', onclick: () => download(name, text, 'image/svg+xml') })]));
    return fig;
  }

  function renderImages(r) {
    const list = [].concat(r.image ? [r.image] : [], Array.isArray(r.images) ? r.images : []);
    if (!list.length && r.svg === undefined && !r.rasterSvg) return;
    const wrap = el('div', { class: 'sa-images' + (list.length > 1 ? ' sa-images-many' : '') });
    const done = list.map(im => { const x = renderImage(im); wrap.appendChild(x.node); return x.encoded; });
    if (r.rasterSvg) wrap.appendChild(renderRasterSvg(r.rasterSvg));
    if (r.svg !== undefined && r.svg !== null && r.svg !== '') wrap.appendChild(renderSvg(r.svg, r.svgFilename, r.svgAlt, r.svgDownload));
    results.appendChild(wrap);
    // An .ico file packs some of the PNG images (favicons) into one download.
    if (r.ico && Array.isArray(r.ico.from) && r.ico.from.length) {
      const btn = el('button', { type: 'button', class: 'sa-btn sa-btn-primary sa-ico-download', disabled: true, text: 'Preparing .ico…' });
      const box = el('div', { class: 'sa-image-actions sa-ico' }, [btn]);
      results.insertBefore(box, wrap);
      Promise.all(r.ico.from.map(i => done[i] || Promise.resolve(null))).then(parts => {
        if (parts.some(p => !p || p.type !== 'image/png')) { btn.remove(); box.appendChild(el('p', { class: 'sa-note', text: 'The .ico file could not be made in this browser; use the PNG files below.' })); return null; }
        return Promise.all(parts.map(p => blobBytes(p.blob))).then(bytes => {
          const ico = L.icoFromPngs(parts.map((p, k) => ({ width: p.width, height: p.height, bytes: bytes[k] })));
          const blob = new Blob([ico], { type: 'image/x-icon' });
          const name = String(r.ico.filename || 'favicon.ico').replace(/[^A-Za-z0-9._-]+/g, '-');
          btn.disabled = false; btn.textContent = 'Download ' + name + ' (' + L.fileSize(blob.size) + ')';
          btn.setAttribute('data-bytes', String(blob.size));
          btn.onclick = () => saveBlob(name, blob);
        });
      }).catch(e => { btn.remove(); box.appendChild(el('p', { class: 'sa-note', text: 'The .ico file could not be made in this browser; use the PNG files below.' })); if (window.console) console.error(e); });
    }
  }


  // ---------- audio and video files (type: 'audio' / 'video') ----------
  // audio: decoded here with the Web Audio API; compute gets { name, type, size, sampleRate, channels
  //   (Float32Array per channel), frames, duration }. Options: accept, sampleRate (decode rate, default 44100).
  // video: compute gets { name, type, size, width, height, duration, frames }. To look at pictures, compute
  //   returns result.grab = L.grabRequest(inputId, times, width, height); the runtime seeks the video to each
  //   time, draws it at that size and runs compute again with frames = [{ time, width, height, data }]
  //   (L.videoFrames finds them). The last grab is kept, so other changes do not grab again.
  // Media sample data is shared between runs, not copied: compute must treat it as read-only.
  const MAX_AUDIO_FILE_BYTES = 250 * 1024 * 1024;
  const mediaIds = new Set((spec.inputs || []).filter(i => i.type === 'audio' || i.type === 'video' || i.type === 'record').map(i => i.id));
  const videos = new Map();  // input id → { el, url, token, duration } for grabbing frames
  const grabbed = new Map(); // input id → { token, frames } from the last grab
  let mediaToken = 0;

  function audioContextClass() { return window.OfflineAudioContext || window.webkitOfflineAudioContext || null; }

  /** Decodes audio bytes (an ArrayBuffer) at `rate` samples a second into a plain audio value. */
  function decodeAudioBytes(buf, rate, about) {
    return new Promise((resolve, reject) => {
      const Ctx = audioContextClass();
      if (!Ctx) return reject(new L.InputError('This browser cannot decode audio. Try a current version of Chrome, Edge, Firefox or Safari.'));
      let ctx;
      try { ctx = new Ctx(1, 1, rate); } catch (e) { return reject(new L.InputError('This browser could not start its audio decoder. Try a current version of Chrome, Edge, Firefox or Safari.')); }
      let settled = false;
      const ok = b => {
        if (settled) return; settled = true;
        try {
          if (!b || !b.length || !b.numberOfChannels) throw new L.InputError('This file has no sound in it (0 seconds).');
          if (b.length * b.numberOfChannels > L.MAX_AUDIO_SAMPLES) L.audioInput({ sampleRate: b.sampleRate, channels: [{ length: b.length }] }, 'this audio');
          if (b.numberOfChannels > L.MAX_AUDIO_CHANNELS) throw new L.InputError(`This file has ${b.numberOfChannels} channels; the limit is ${L.MAX_AUDIO_CHANNELS}.`);
          const channels = [];
          for (let i = 0; i < b.numberOfChannels; i++) channels.push(b.getChannelData(i));
          resolve(L.audioInput(Object.assign({ sampleRate: b.sampleRate, channels }, about), 'this audio'));
        } catch (e) { reject(e && e.name === 'InputError' ? e : new L.InputError('This audio is too large for this browser to hold. Try a shorter file.')); }
      };
      const bad = () => { if (!settled) { settled = true; reject(new L.InputError('This file is not audio this browser can decode. MP3, WAV, M4A (AAC), Ogg and WebM usually work; formats such as WMA or AMR may not.')); } };
      try { const p = ctx.decodeAudioData(buf, ok, bad); if (p && typeof p.then === 'function') p.then(ok, bad); } catch (e) { bad(); }
    });
  }

  function decodeAudioFile(file, inp) {
    if (file.size > MAX_AUDIO_FILE_BYTES) return Promise.reject(new L.InputError(`This file is ${L.fileSize(file.size)}. The limit is ${L.fileSize(MAX_AUDIO_FILE_BYTES)}.`));
    const rate = Number.isInteger(inp.sampleRate) ? inp.sampleRate : 44100;
    return blobBytes(file).then(b => decodeAudioBytes(b.buffer, rate, { name: file.name || 'audio', type: file.type || '', size: file.size }));
  }

  /** Waits for one of `events` on target (true), or `ms` milliseconds (false). */
  function waitFor(target, events, ms) {
    return new Promise(resolve => {
      const done = ok => { clearTimeout(timer); events.forEach(e => target.removeEventListener(e, on)); resolve(ok); };
      const on = () => done(true);
      const timer = setTimeout(() => done(false), ms);
      events.forEach(e => target.addEventListener(e, on));
    });
  }

  function newVideo() {
    const v = document.createElement('video');
    v.muted = true; v.preload = 'auto'; v.setAttribute('playsinline', ''); v.setAttribute('muted', '');
    return v;
  }

  /** Opens a video file in a hidden <video> and reads its size and length. */
  function openVideo(file) {
    return new Promise((resolve, reject) => {
      const bad = msg => { URL.revokeObjectURL(url); reject(new L.InputError(msg)); };
      const url = URL.createObjectURL(file);
      const v = newVideo();
      let settled = false;
      const timer = setTimeout(() => { if (!settled) { settled = true; bad('The video took too long to open. Try another file or browser.'); } }, 30000);
      v.addEventListener('error', () => { if (settled) return; settled = true; clearTimeout(timer); bad('This file is not a video this browser can play. MP4 (H.264) and WebM work almost everywhere; HEVC or .mov videos from some phones may not.'); });
      v.addEventListener('loadedmetadata', () => {
        if (settled) return;
        settled = true; clearTimeout(timer);
        // Recordings made by browsers often store no length: seeking far past the end makes the browser find it.
        const length = Number.isFinite(v.duration) && v.duration > 0 ? Promise.resolve() : (v.currentTime = 1e7, waitFor(v, ['durationchange', 'seeked'], 8000));
        length.then(() => {
          const w = v.videoWidth, h = v.videoHeight, d = v.duration;
          if (!w || !h) return bad('This file has no picture this browser can show (it may be audio only, or use a video format this browser cannot play).');
          if (!Number.isFinite(d) || d <= 0) return bad('The length of this video could not be read. Try another file or browser.');
          resolve({ el: v, url, value: { name: file.name || 'video', type: file.type || '', size: file.size, width: w, height: h, duration: d } });
        });
      });
      v.src = url;
    });
  }

  /** Seeks the video to t seconds and waits until that picture is ready. */
  function seekVideo(v, t) {
    if (v.readyState >= 2 && !v.seeking && Math.abs(v.currentTime - t) < 1e-6) return Promise.resolve(); // already showing it
    const p = waitFor(v, ['seeked'], 15000);
    v.currentTime = t;
    return p.then(ok => { if (!ok) throw new L.InputError(`The video did not show its picture at ${L.fmtTime(t)} in time. Try again, or another browser.`); });
  }

  /** Grabs the pictures a result asked for; resolves null when a newer run took over. */
  function grabFrames(req, id, progress) {
    const entry = videos.get(req.input);
    if (!entry) return Promise.reject(new L.InputError('Choose the video again: it is no longer open.'));
    const g = L.grabRequest(req.input, req.times, req.width, req.height);
    if (!canDraw()) return Promise.reject(new L.InputError('This browser cannot read pictures from a video. Try a current version of Chrome, Edge, Firefox or Safari.'));
    const late = g.times.find(t => t > entry.duration + 0.05);
    if (late !== undefined) return Promise.reject(new L.InputError(`The video is only ${L.fmtTime(entry.duration)} long, so it has no picture at ${L.fmtTime(late)}.`));
    const c = document.createElement('canvas'); c.width = g.width; c.height = g.height;
    const ctx = c.getContext('2d', { willReadFrequently: true });
    if (!ctx) return Promise.reject(new L.InputError('This browser could not draw the video (it may be out of memory). Try a smaller size.'));
    const frames = [];
    let chain = Promise.resolve();
    g.times.forEach((t, i) => {
      chain = chain.then(() => {
        if (id !== runId) return;
        progress(i, g.times.length);
        return seekVideo(entry.el, Math.min(t, Math.max(0, entry.duration - 0.001))).then(() => {
          ctx.drawImage(entry.el, 0, 0, g.width, g.height);
          frames.push({ time: t, width: g.width, height: g.height, data: ctx.getImageData(0, 0, g.width, g.height).data });
        });
      });
    });
    return chain.then(() => (id === runId ? frames : null));
  }

  /** The chosen file shown with player controls and the playing position, to help pick times. */
  function mediaPreview(kind, url) {
    const player = el(kind, { class: 'sa-media-player', controls: true, preload: 'metadata', src: url });
    if (kind === 'video') player.setAttribute('playsinline', '');
    const pos = el('small', { class: 'sa-help sa-media-pos', 'aria-live': 'off' });
    const show = () => { if (Number.isFinite(player.currentTime)) pos.textContent = 'Position: ' + L.fmtTime(player.currentTime, 1) + ' (pause to read the time to type in)'; };
    player.addEventListener('timeupdate', show); player.addEventListener('seeked', show); player.addEventListener('pause', show);
    return el('div', { class: 'sa-media-preview' }, [player, pos]);
  }

  function renderMediaInput(inp, id) {
    const kind = inp.type;
    const box = el('div', { class: 'sa-media-input' });
    const preview = el('div', { class: 'sa-media-preview-slot' });
    let shownUrl = null;
    const input = el('input', { id, type: 'file', accept: inp.accept || (kind === 'audio' ? 'audio/*,.mp3,.wav,.m4a,.aac,.ogg,.oga,.opus,.webm,.flac' : 'video/*,.mp4,.webm,.mov,.m4v,.ogv'), onchange: e => {
      const f = e.target.files && e.target.files[0];
      if (!f) return;
      const ticket = ++decodeId;
      results.setAttribute('aria-busy', 'true');
      results.textContent = ''; toolbar.textContent = '';
      results.appendChild(el('p', { class: 'sa-note sa-media-progress', text: kind === 'audio' ? 'Reading the audio…' : 'Opening the video…' }));
      const old = videos.get(inp.id);
      const opened = kind === 'audio' ? decodeAudioFile(f, inp).then(value => ({ value })) : openVideo(f);
      opened.then(x => {
        if (ticket !== decodeId) { if (x.url) URL.revokeObjectURL(x.url); return; }
        results.removeAttribute('aria-busy');
        if (old) { URL.revokeObjectURL(old.url); videos.delete(inp.id); }
        grabbed.delete(inp.id);
        const token = ++mediaToken;
        if (x.el) videos.set(inp.id, { el: x.el, url: x.url, token, duration: x.value.duration });
        if (shownUrl) URL.revokeObjectURL(shownUrl);
        preview.textContent = '';
        if (inp.preview !== false && typeof URL.createObjectURL === 'function') { shownUrl = URL.createObjectURL(f); preview.appendChild(mediaPreview(kind, shownUrl)); }
        values[inp.id] = Object.assign(x.value, { token });
        if (spec.button) { results.textContent = ''; results.appendChild(el('p', { class: 'sa-note sa-media-ready', text: (kind === 'audio' ? 'The audio is' : 'The video is') + ' ready. Press "' + spec.button + '".' })); }
        changed(inp.id);
      }, err => {
        if (ticket !== decodeId) return;
        results.removeAttribute('aria-busy');
        values[inp.id] = ''; e.target.value = ''; preview.textContent = '';
        fail(err);
      });
    } });
    box.append(input, preview);
    return box;
  }

  // ---------- recorders (type: 'record') ----------
  // source: 'microphone' (default) or 'screen'. Start asks the browser for the microphone or for a screen,
  // window or tab (getUserMedia / getDisplayMedia) and records it with MediaRecorder. While recording, a red
  // notice with the elapsed time shows on the page and in the tab title. Stop gives compute
  // { source, name, type, size, duration, blob, audio, audioError, width, height, withMic, sharedSound, hasAudio, note }: audio is the
  // decoded sound (microphone recordings), or null with audioError saying why. Nothing is saved or uploaded.
  // Options: maxSeconds (default 3600), sampleRate (decode rate, default 48000), micOption (screen: offer to add
  // the microphone), options(values) → { frameRate, clean (false turns off echo and noise reduction), maxSeconds }.
  const recorders = new Set();
  const MAX_RECORDING_BYTES = 2 * 1024 * 1024 * 1024;

  function recorderProblem(source) {
    if (window.isSecureContext === false) return 'Recording needs a secure page: open this app over https:// (or from localhost).';
    if (typeof window.MediaRecorder !== 'function') return 'This browser cannot record. Use a current Chrome, Edge or Firefox, or Safari 14.1 or later.';
    const md = navigator.mediaDevices;
    if (source === 'screen') {
      if (!md || typeof md.getDisplayMedia !== 'function') return 'This browser cannot record the screen. Screen recording works in desktop Chrome, Edge and Firefox (and Safari 13 or later on a Mac); most phones and tablets do not allow it.';
    } else if (!md || typeof md.getUserMedia !== 'function') return 'This browser cannot use a microphone on this page. Try a current Chrome, Edge, Firefox or Safari.';
    return '';
  }

  function startProblem(err, source) {
    const n = err && err.name;
    if (n === 'NotAllowedError' || n === 'SecurityError' || n === 'PermissionDeniedError') {
      return source === 'screen' ? 'Screen sharing was cancelled or not allowed. Press Start and choose a screen, window or tab to share.'
        : 'The microphone was not allowed. Allow it for this page (the icon at the left of the address bar) and press Start again.';
    }
    if (n === 'NotFoundError' || n === 'OverconstrainedError' || n === 'DevicesNotFoundError') return 'No microphone was found. Plug one in or check your sound settings, then press Start again.';
    if (n === 'NotReadableError' || n === 'TrackStartError') return 'The ' + (source === 'screen' ? 'screen' : 'microphone') + ' could not be opened: another app may be using it. Close it and try again.';
    return 'Recording could not start' + (n ? ' (' + n + ')' : '') + '. Try again, or use another browser.';
  }

  function renderRecorder(inp, id) {
    const source = inp.source === 'screen' ? 'screen' : 'microphone';
    const what = source === 'screen' ? 'your screen' : 'the microphone';
    const startBtn = el('button', { type: 'button', id, class: 'sa-btn sa-btn-primary sa-rec-start', text: values[inp.id] ? 'Record again' : 'Start recording' });
    const stopBtn = el('button', { type: 'button', class: 'sa-btn sa-btn-danger sa-rec-stop', text: 'Stop', disabled: true });
    let micBox = null;
    if (source === 'screen' && inp.micOption) micBox = el('input', { type: 'checkbox', class: 'sa-rec-mic', 'aria-label': 'Also record the microphone' });
    const live = el('div', { class: 'sa-rec-live', role: 'status', hidden: true });
    const status = el('small', { class: 'sa-help sa-rec-status', 'aria-live': 'polite' });
    const wrap = el('div', { class: 'sa-rec' }, [
      el('div', { class: 'sa-rec-buttons' }, [startBtn, stopBtn]),
      micBox ? el('label', { class: 'sa-check sa-rec-mic-label' }, [micBox, el('span', { text: 'Also record the microphone' })]) : null,
      live, status
    ]);
    const problem = recorderProblem(source);
    if (problem) { startBtn.disabled = true; status.textContent = problem; return wrap; }
    status.textContent = values[inp.id] ? 'Recording again replaces this recording: download it first if you want to keep it.' : 'Nothing is recorded until you press Start, and nothing leaves this device.';

    let s = null; // the running session
    const baseTitle = () => document.title.replace(/^● REC · /, '');
    const warn = e => { e.preventDefault(); e.returnValue = ''; return ''; };
    const api = { stop: discard => stop(discard) };

    function tick() {
      if (!s) return;
      const secs = (Date.now() - s.started) / 1000;
      live.textContent = '● Recording ' + what + ' · ' + L.fmtTime(secs, 0) + ' · press Stop to finish';
      if (secs >= s.max) { s.note = 'Stopped at the ' + L.fmtTime(s.max, 0) + ' limit.'; stop(false); }
    }

    function start() {
      if (s) return;
      let opts = {};
      try { opts = typeof inp.options === 'function' ? inp.options(values) || {} : {}; } catch (e) { opts = {}; }
      const max = Math.max(1, Math.min(Number(opts.maxSeconds) || inp.maxSeconds || 3600, inp.maxSeconds || 3600));
      startBtn.disabled = true;
      status.textContent = source === 'screen' ? 'Choose a screen, window or tab to share…' : 'Asking for the microphone…';
      const md = navigator.mediaDevices, streams = [];
      let micNote = '';
      const clean = opts.clean === false ? { echoCancellation: false, noiseSuppression: false, autoGainControl: false } : true;
      const ask = source === 'screen'
        ? md.getDisplayMedia({ video: opts.frameRate ? { frameRate: { ideal: opts.frameRate } } : true, audio: true }).then(d => {
          streams.push(d);
          if (!micBox || !micBox.checked) return;
          return md.getUserMedia({ audio: true }).then(m => { streams.push(m); }, () => { micNote = 'The microphone was not allowed, so only the screen (and any sound you shared) is recorded.'; });
        })
        : md.getUserMedia({ audio: clean }).then(m => { streams.push(m); });
      ask.then(() => begin(streams, max, micNote), err => {
        streams.forEach(st => st.getTracks().forEach(t => t.stop()));
        startBtn.disabled = false;
        status.textContent = '';
        fail(new L.InputError(startProblem(err, source)));
      });
    }

    function begin(streams, max, micNote) {
      const tracks = [].concat(...streams.map(st => st.getTracks()));
      const videoTracks = tracks.filter(t => t.kind === 'video'), audioTracks = tracks.filter(t => t.kind === 'audio');
      let mix = null, recTracks = videoTracks.slice();
      if (audioTracks.length > 1 && (window.AudioContext || window.webkitAudioContext)) {
        // MediaRecorder keeps only one sound track, so shared sound and the microphone are mixed into one.
        try {
          mix = new (window.AudioContext || window.webkitAudioContext)();
          if (mix.state === 'suspended' && mix.resume) mix.resume();
          const dest = mix.createMediaStreamDestination();
          audioTracks.forEach(t => mix.createMediaStreamSource(new MediaStream([t])).connect(dest));
          recTracks = recTracks.concat(dest.stream.getAudioTracks());
        } catch (e) { mix = null; recTracks = videoTracks.concat(audioTracks.slice(0, 1)); }
      } else recTracks = recTracks.concat(audioTracks.slice(0, 1));
      const stream = streams.length === 1 && !mix ? streams[0] : new MediaStream(recTracks);
      const type = L.recorderType(source === 'screen' ? 'video' : 'audio', t => window.MediaRecorder.isTypeSupported(t));
      let rec;
      try { rec = new window.MediaRecorder(stream, type ? { mimeType: type } : undefined); } catch (e) {
        tracks.forEach(t => t.stop()); if (mix) mix.close();
        startBtn.disabled = false; status.textContent = '';
        fail(new L.InputError('This browser could not start recording (' + (e && e.name || 'error') + '). Try another browser.'));
        return;
      }
      const settings = videoTracks[0] && typeof videoTracks[0].getSettings === 'function' ? videoTracks[0].getSettings() : {};
      s = { rec, tracks, mix, chunks: [], bytes: 0, type, max, started: Date.now(), discard: false, note: micNote, width: settings.width, height: settings.height, hasAudio: audioTracks.length > 0, withMic: source === 'microphone' || streams.length > 1,
        sharedSound: source === 'screen' && streams[0].getTracks().some(t => t.kind === 'audio') };
      rec.ondataavailable = e => {
        if (!s || !e.data || !e.data.size) return;
        s.chunks.push(e.data); s.bytes += e.data.size;
        if (s.bytes > MAX_RECORDING_BYTES) { s.note = 'Stopped at 2 GB, the most this page can hold.'; stop(false); }
      };
      rec.onstop = finish;
      rec.onerror = () => { if (s) s.note = 'The browser reported a recording error; what was recorded before it is kept.'; stop(false); };
      videoTracks.concat(source === 'microphone' ? audioTracks : []).forEach(t => t.addEventListener('ended', () => { if (s) { s.note = s.note || (source === 'screen' ? 'Sharing was stopped, so the recording ended.' : 'The microphone was disconnected, so the recording ended.'); stop(false); } }));
      try { rec.start(1000); } catch (e) { s = null; tracks.forEach(t => t.stop()); if (mix) mix.close(); startBtn.disabled = false; fail(new L.InputError('This browser could not start recording. Try another browser.')); return; }
      recorders.add(api);
      stopBtn.disabled = false;
      live.hidden = false;
      document.title = '● REC · ' + baseTitle();
      window.addEventListener('beforeunload', warn);
      status.textContent = 'Keep this tab open while recording.' + (micNote ? ' ' + micNote : '');
      s.timer = setInterval(tick, 500);
      tick();
    }

    function stop(discard) {
      if (!s) return;
      s.discard = s.discard || !!discard;
      stopBtn.disabled = true;
      try { if (s.rec.state !== 'inactive') { s.rec.stop(); return; } } catch (e) { /* finish below */ }
      finish();
    }

    function finish() {
      const x = s;
      if (!x) return;
      s = null;
      clearInterval(x.timer);
      x.tracks.forEach(t => { try { t.stop(); } catch (e) { /* already stopped */ } });
      if (x.mix && x.mix.close) x.mix.close();
      recorders.delete(api);
      live.hidden = true; live.textContent = '';
      document.title = baseTitle();
      window.removeEventListener('beforeunload', warn);
      stopBtn.disabled = true; startBtn.disabled = false;
      if (x.discard) { status.textContent = ''; return; }
      startBtn.textContent = 'Record again';
      const duration = Math.max(0, (Date.now() - x.started) / 1000);
      const type = (x.rec.mimeType || x.type || (source === 'screen' ? 'video/webm' : 'audio/webm'));
      const blob = new Blob(x.chunks, { type });
      const value = { source, name: source === 'screen' ? 'screen-recording' : 'voice-note', type, size: blob.size, duration, blob, audio: null, audioError: '', width: x.width || null, height: x.height || null, withMic: x.withMic, hasAudio: x.hasAudio, sharedSound: x.sharedSound, note: x.note || '' };
      status.textContent = (x.note ? x.note + ' ' : '') + 'Recording again replaces this recording: download it first if you want to keep it.';
      const ticket = ++decodeId;
      const done = () => { if (ticket === decodeId) { values[inp.id] = value; changed(inp.id); } };
      if (source !== 'microphone' || !blob.size) { done(); return; }
      const rate = Number.isInteger(inp.sampleRate) ? inp.sampleRate : 48000;
      if (duration * rate > L.MAX_AUDIO_SAMPLES) {
        // Decoding would need over 256 MB; the browser could run out of memory, so it is not tried.
        value.audioError = 'this recording is longer than about ' + L.fmt(L.MAX_AUDIO_SAMPLES / rate / 60, 0) + ' minutes, too long to turn into WAV in the browser. Download the original file.';
        done(); return;
      }
      results.setAttribute('aria-busy', 'true');
      blobBytes(blob).then(b => decodeAudioBytes(b.buffer, rate, { name: value.name, type, size: blob.size }))
        .then(a => { value.audio = a; }, e => { value.audioError = e && e.name === 'InputError' ? e.message : 'This browser could not decode its own recording.'; })
        .then(() => { results.removeAttribute('aria-busy'); done(); });
    }

    startBtn.addEventListener('click', start);
    stopBtn.addEventListener('click', () => stop(false));
    return wrap;
  }

  // ---------- files made by compute (result.files) ----------
  // result.files = [{ label, filename, mime, bytes (Uint8Array) | blob (Blob) | wav (audio to save as WAV),
  //   preview: 'audio' | 'video' | 'image', caption }]: each is offered as a Download button with its size,
  // with a player or picture when preview is given. A WAV file is encoded (L.encodeWav) in the page.
  const MAX_EAGER_WAV = 64 * 1024 * 1024;
  let shownUrls = [];
  function renderFiles(list) {
    const wrap = el('div', { class: 'sa-files' });
    list.forEach(f => {
      if (!f || typeof f !== 'object') return;
      const fig = el('figure', { class: 'sa-figure sa-file' });
      const name = String(f.filename || (meta.slug || 'file') + '.bin').replace(/[^A-Za-z0-9._-]+/g, '-');
      const label = String(f.label || 'file');
      const bar = el('div', { class: 'sa-image-actions' });
      const holder = el('div', { class: 'sa-file-preview' });
      fig.append(holder, bar);
      if (f.caption) fig.insertBefore(el('figcaption', { class: 'sa-figcaption', text: String(f.caption) }), bar);
      wrap.appendChild(fig);
      const show = blob => {
        if (f.preview && typeof URL.createObjectURL === 'function') {
          const url = URL.createObjectURL(blob); shownUrls.push(url);
          if (f.preview === 'image') holder.appendChild(el('img', { class: 'sa-file-img', alt: f.alt || label + ' preview', src: url }));
          else if (f.preview === 'audio' || f.preview === 'video') { const p = el(f.preview, { class: 'sa-media-player', controls: true, preload: 'metadata', src: url }); if (f.preview === 'video') p.setAttribute('playsinline', ''); holder.appendChild(p); }
        }
        const btn = el('button', { type: 'button', class: 'sa-btn sa-btn-primary sa-file-download', 'data-bytes': String(blob.size), text: 'Download ' + label + ' (' + L.fileSize(blob.size) + ')', onclick: () => saveBlob(name, blob) });
        bar.textContent = '';
        bar.appendChild(btn);
      };
      try {
        if (f.blob && typeof f.blob.size === 'number') show(f.blob);
        else if (f.bytes && typeof f.bytes.length === 'number') show(new Blob([f.bytes], { type: f.mime || 'application/octet-stream' }));
        else if (f.wav && Array.isArray(f.wav.channels)) {
          const size = L.wavSize(f.wav.channels[0] ? f.wav.channels[0].length : 0, f.wav.channels.length);
          const make = () => show(new Blob([L.encodeWav(f.wav)], { type: 'audio/wav' }));
          if (size <= MAX_EAGER_WAV) make();
          else bar.appendChild(el('button', { type: 'button', class: 'sa-btn sa-btn-primary sa-file-make', text: 'Make the ' + label + ' file (' + L.fileSize(size) + ')', onclick: () => { try { make(); } catch (e) { fail(e); } } }));
        } else bar.appendChild(el('p', { class: 'sa-note', text: 'This file could not be made.' }));
      } catch (e) {
        bar.textContent = '';
        bar.appendChild(el('p', { class: 'sa-note', text: e && e.name === 'InputError' ? e.message : 'The browser could not make this file (it may be out of memory). Try a shorter clip or a smaller size.' }));
        if (!(e && e.name === 'InputError') && window.console) console.error(e);
      }
    });
    results.appendChild(wrap);
  }

  // ---------- results ----------
  let lastResult = null;
  function renderResult(r) {
    results.textContent = '';
    toolbar.textContent = '';
    shownUrls.forEach(u => URL.revokeObjectURL(u)); shownUrls = [];
    lastResult = r;
    if (!r) return;
    if (r.swatch && /^#[0-9a-f]{6}$/i.test(r.swatch)) {
      const sw = el('div', { class: 'sa-swatch', role: 'img', 'aria-label': 'Colour preview ' + r.swatch });
      sw.style.background = r.swatch;
      results.appendChild(sw);
    }
    renderImages(r);
    if (Array.isArray(r.files) && r.files.length) renderFiles(r.files);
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
  /** What compute gets: a deep copy of the inputs, except media, whose large sample data is shared (read-only). */
  function inputValues() {
    const v = {};
    for (const k of Object.keys(values)) {
      const x = values[k];
      if (!mediaIds.has(k) || !x || typeof x !== 'object') { v[k] = clone(x); continue; }
      const m = Object.assign({}, x);
      if (Array.isArray(x.channels)) m.channels = x.channels.slice();
      if (x.audio && typeof x.audio === 'object') m.audio = Object.assign({}, x.audio, Array.isArray(x.audio.channels) ? { channels: x.audio.channels.slice() } : {});
      const g = grabbed.get(k);
      if (g && g.token === x.token) m.frames = g.frames.slice();
      v[k] = m;
    }
    return v;
  }
  const grabKey = g => JSON.stringify([g.input, g.times, g.width, g.height]);
  function run(force) {
    if (spec.button && !force) return;
    const id = ++runId;
    let lastGrab = '';
    const show = r => {
      if (id !== runId) return;
      // A result may ask for video frames (result.grab): show it, grab them, then compute again with them.
      if (r && r.grab && typeof r.grab === 'object') {
        const key = grabKey(r.grab), entry = videos.get(r.grab.input);
        if (key === lastGrab || !entry) { renderResult(r); if (key === lastGrab && window.console) console.error('compute asked again for the frames it was given'); return; }
        lastGrab = key;
        renderResult(r);
        const note = el('p', { class: 'sa-note sa-media-progress', text: 'Reading pictures from the video…' });
        results.insertBefore(note, results.firstChild);
        results.setAttribute('aria-busy', 'true');
        let frames;
        try { frames = grabFrames(r.grab, id, (i, n) => { note.textContent = 'Reading pictures from the video: ' + (i + 1) + ' of ' + n + '…'; }); } catch (e) { frames = Promise.reject(e); }
        frames.then(f => {
          if (id !== runId || !f) return;
          grabbed.set(r.grab.input, { token: entry.token, frames: f });
          note.textContent = 'Working on the pictures…';
          // A moment for the page to show that before compute (a GIF encoder, say) keeps it busy.
          setTimeout(() => { if (id === runId) { results.removeAttribute('aria-busy'); step(); } }, 20);
        }, e => { if (id === runId) { results.removeAttribute('aria-busy'); fail(e); } });
        return;
      }
      renderResult(r);
    };
    function step() {
      try {
        const r = spec.compute(inputValues());
        if (r && typeof r.then === 'function') {
          // Async apps (hashing, image work): ignore results of older runs.
          results.setAttribute('aria-busy', 'true');
          r.then(x => { if (id === runId) { results.removeAttribute('aria-busy'); show(x); } },
                 e => { if (id === runId) { results.removeAttribute('aria-busy'); fail(e); } });
        } else show(r);
      } catch (e) { fail(e); }
    }
    step();
  }

  let timer = null;
  function changed(id) { if (id !== undefined) touch(id); save(); clearTimeout(timer); timer = setTimeout(() => run(false), 120); }

  const handle = { run: () => run(true), getValues: () => values, lastResult: () => lastResult, reset,
    give(id, value) { if (!L.hasOwn(given, id)) return; given[id] = value; values[id] = value; clearTimeout(timer); run(false); } };
  if (opts.ready) opts.ready(handle); // before the first result: a running timer's compute looks for window.SmallRuntime
  run(true);
  return handle;
  }

  window.SmallEmbed = { mount: start, decodeImage };
  // A suite page (window.SmallApps, see suite-collect.js) shows its apps itself; a single app's page shows its one app.
  if (window.SmallApps) return;
  const app = window.SmallApp;
  const mount = document.getElementById('app');
  if (!app || !mount) { if (mount) mount.textContent = 'This app failed to load.'; return; }
  start(app, mount, { ready: h => { window.SmallRuntime = h; } });
})();
