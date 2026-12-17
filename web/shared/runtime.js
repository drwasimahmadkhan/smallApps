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
  // Image inputs hold decoded pixels (megabytes), so they are never saved either.
  const noSaveIds = new Set((spec.inputs || []).filter(i => i.noSave || i.type === 'image').map(i => i.id));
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
    decodeId++; // an image still being read is dropped, not put back after the reset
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

  // ---------- images ----------
  // Pixels are decoded and encoded with a canvas, which every current browser has.
  // Where there is none (very old browsers, or test DOMs) images are explained, never a crash.
  const MAX_FILE_BYTES = 60 * 1024 * 1024;
  let decodeId = 0;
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
    if (!list.length && r.svg === undefined) return;
    const wrap = el('div', { class: 'sa-images' + (list.length > 1 ? ' sa-images-many' : '') });
    const done = list.map(im => { const x = renderImage(im); wrap.appendChild(x.node); return x.encoded; });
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
    renderImages(r);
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
