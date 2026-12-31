// The page of a suite: navigation, search with instant answers, and forms and results for every tool (see suite-core.js).
// Text from people is only ever set with textContent or as an input's value, never as HTML.
(function () {
  'use strict';
  const L = window.SmallLib, Core = window.SuiteCore, Chart = window.SuiteChart;
  let showWords = false; // amounts also in lakh and crore, for a suite about money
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
    shirt: 'M8.5 4 4 6.5l2 4 2-1V20h8V9.5l2 1 2-4L15.5 4a3.5 3.5 0 0 1-7 0z', car: 'M4 16v-3.5L6 7.5A2 2 0 0 1 7.9 6h8.2A2 2 0 0 1 18 7.5l2 5V16zM4 12.5h16M6 16v2M18 16v2M7.5 14.3h.01M16.5 14.3h.01',
    maths: 'M5 7h6M8 4v6M14 7h5M5.5 15.5l5 4M10.5 15.5l-5 4M14 16h5M14 19h5', shapes: 'M8 4l4.5 8h-9zM17 13.5a3.5 3.5 0 1 0 0 7 3.5 3.5 0 0 0 0-7zM4 15h7v5.5H4zM15.5 4.5H20V9h-4.5z',
    circuit: 'M3 12h4l1.5-4 3 8 3-8 1.5 4h5', screen: 'M4 5h16v11H4zM9 20h6M12 16v4',
    wallet: 'M4 7.5A2.5 2.5 0 0 1 6.5 5H17v3M4 7.5V17a2 2 0 0 0 2 2h13a1 1 0 0 0 1-1V9a1 1 0 0 0-1-1H6a2 2 0 0 1-2-.5zM16 13.5h.01', scales: 'M12 4v16M8 20h8M5 7h14M5 7l-2.5 6a2.7 2.7 0 0 0 5 0zM19 7l-2.5 6a2.7 2.7 0 0 0 5 0z',
    unlink: 'M4 6h9M4 11h7M4 16h5M14.5 15.5l2.5 2.5 4-5', bill: 'M6 3h12v18l-3-2-3 2-3-2-3 2zM9 8h6M9 12h6', bank: 'M4 9l8-5 8 5zM5.5 9v8M10 9v8M14 9v8M18.5 9v8M4 20h16', target: 'M12 20a8 8 0 1 0 0-16 8 8 0 0 0 0 16zM12 15.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM12 12h.01',
    grow: 'M4 19h16M6 15l4-4 3 3 6-7M15 7h4v4', shares: 'M5 20V10M10 20V5M15 20v-8M20 20V8', salary: 'M4 8h16v11H4zM9 8V5h6v3M4 13h16', tag: 'M4 4h8l8 8-8 8-8-8zM8 8h.01', people: 'M9 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM3.5 19c0-3 2.5-5 5.5-5s5.5 2 5.5 5M15.5 5.3a3 3 0 0 1 0 5.4M17 14.3c2 .6 3.5 2.3 3.5 4.7',
    heart: 'M12 20C7 16.5 4 13.5 4 9.7A4.2 4.2 0 0 1 12 7.6a4.2 4.2 0 0 1 8 2.1C20 13.5 17 16.5 12 20z', body: 'M12 7a2 2 0 1 0 0-4 2 2 0 0 0 0 4zM5 9.5l5 1v4L8.5 21M19 9.5l-5 1v4l1.5 6.5M10 14.5h4',
    food: 'M7 4v7M4.5 4v4.5a2.5 2.5 0 0 0 5 0V4M7 11v9M17 20v-6M17 14c-2.2 0-3-1.5-3-4.5S15.5 4 17 4z', drop: 'M12 4c3.5 4.2 5.5 7 5.5 10a5.5 5.5 0 0 1-11 0c0-3 2-5.8 5.5-10zM9.5 14.5a2.5 2.5 0 0 0 2 2.3',
    walk: 'M13 5.5a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3zM12.5 8.5 10 14l3.5 2.5L14.5 21M10 14l-3 7M12.5 8.5 8.5 10.5 7.5 14M12.5 8.5l2.5 3 3 1', dumbbell: 'M7 7v10M17 7v10M4 9.5v5M20 9.5v5M7 12h10',
    moon: 'M19 14.5A7.5 7.5 0 1 1 10.5 4.5a6 6 0 0 0 8.5 10z', desk: 'M4 5h16v10H4zM12 15v4M8.5 19h7M9 10l2 2 4-4', pulse: 'M3 12h4l2-6 4 12 2.5-6H21', pill: 'M5.5 12.5l7-7a4.24 4.24 0 0 1 6 6l-7 7a4.24 4.24 0 0 1-6-6zM9 9l6 6',
    diary: 'M6 4h11a2 2 0 0 1 2 2v14H7a2 2 0 0 1-2-2V5a1 1 0 0 1 1-1zM5 17.5a2 2 0 0 1 2-1.5h12M9 8h6M9 11.5h4', cycle: 'M19.5 9A8 8 0 0 0 5.5 7.5L4 9.5M4 5v4.5h4.5M4.5 15a8 8 0 0 0 14 1.5l1.5-2M20 19v-4.5h-4.5',
    child: 'M12 19.5a7.5 7.5 0 1 0 0-15 7.5 7.5 0 0 0 0 15zM9.5 11h.01M14.5 11h.01M9.5 14.5a3.5 3.5 0 0 0 5 0M12 4.5c0 1.5 1 2 2 1.5',
    home: 'M4 11l8-7 8 7M6 9.5V20h12V9.5M10 20v-5h4v5', search: 'M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14zM16 16l4.5 4.5',
    star: 'M12 4l2.5 5.2 5.6.8-4.1 4 1 5.7-5-2.7-5 2.7 1-5.7-4.1-4 5.6-.8z', swap: 'M7 4v14M3.5 14.5 7 18l3.5-3.5M17 20V6M13.5 9.5 17 6l3.5 3.5', theme: 'M12 4a8 8 0 1 0 8 8 6 6 0 0 1-8-8z', back: 'M20 6H9l-5 6 5 6h11zM12.5 9.5l5 5M17.5 9.5l-5 5',
    pen: 'M4 20l4.5-1L19 8.5a2.1 2.1 0 0 0-3-3L5.5 16zM14.5 7l3 3', lines: 'M5 6h14M5 10h14M5 14h10M5 18h6', gauge: 'M4 17a8 8 0 0 1 16 0M12 17l4-5M3 20h18',
    sparkle: 'M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5 18 18M18 6l-2.5 2.5M8.5 15.5 6 18', case: 'M3 18 7.5 6 12 18M4.8 14h5.4M15 10h6M15 14h6M15 18h4',
    table: 'M4 5h16v14H4zM4 10h16M4 15h16M10 5v14', speaker: 'M4 9h4l5-4v14l-5-4H4zM16.5 9a4 4 0 0 1 0 6M19 6.5a7.5 7.5 0 0 1 0 11', mail: 'M4 6h16v12H4zM4 7l8 6 8-6',
    hash: 'M10 4 8 20M16 4l-2 16M4.5 9h15M4 15h15', puzzle: 'M5 8h4a2 2 0 1 1 4 0h4v4a2 2 0 1 1 0 4v4H5v-4a2 2 0 1 0 0-4z', lock: 'M6 11h12v9H6zM8.5 11V8a3.5 3.5 0 0 1 7 0v3M12 14.5v2.5',
    clock: 'M12 20a8 8 0 1 0 0-16 8 8 0 0 0 0 16zM12 7.5V12l3 2', globe: 'M12 20a8 8 0 1 0 0-16 8 8 0 0 0 0 16zM4 12h16M12 4c2.2 2.2 3.2 4.9 3.2 8s-1 5.8-3.2 8c-2.2-2.2-3.2-4.9-3.2-8s1-5.8 3.2-8z',
    plane: 'M10.5 13.5 4 11l1.5-1.5 7 .5 4-4a1.8 1.8 0 0 1 2.5 2.5l-4 4 .5 7L14 21l-2.5-6.5-3 3V20l-1.5 1-1-3-3-1 1-1.5h2.5z', bag: 'M5 8h14v12H5zM9 8V5.5A1.5 1.5 0 0 1 10.5 4h3A1.5 1.5 0 0 1 15 5.5V8M9 12v4M15 12v4'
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
    return { get: (k, d) => L.own(data, k, d), set(k, v) { if (v === undefined) delete data[k]; else data[k] = v; save(); }, keys: () => Object.keys(data), replace(d) { data = JSON.parse(JSON.stringify(d)); save(); } };
  }

  let copyNote = null;
  function copy(text, button) {
    if (!/^(Copied|Press Ctrl)/.test(button.textContent)) button.setAttribute('data-text', button.textContent);
    const done = ok => { const old = button.textContent; clearTimeout(copyNote); button.textContent = ok ? 'Copied' : 'Press Ctrl+C'; copyNote = setTimeout(() => { button.textContent = button.getAttribute('data-text') || (old === 'Copied' || old === 'Press Ctrl+C' ? 'Copy' : old); }, 1400); };
    const byHand = () => { const t = el('textarea', { class: 'su-sr' }); t.value = text; document.body.appendChild(t); t.select(); let ok = false; try { ok = document.execCommand('copy'); } catch (e) { /* not allowed */ } t.remove(); button.focus(); done(ok); };
    if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(text).then(() => done(true), byHand); else byHand();
  }

  // ---------- form fields ----------
  let nextId = 0;
  /** One labelled input. onchange(value) runs on every edit. Returns { node, input, setLabel(text), show(bool), set(value) }. */
  function field(input, value, onchange) {
    const id = 'su' + (++nextId), opts = (input.options || []).map(o => (typeof o === 'object' ? o : { value: o, label: String(o) }));
    const name = el('span', { text: input.label }), words = input.say || showWords && input.type === 'number' ? el('small', { class: 'su-words' }) : null;
    const label = el('label', { for: id, id: id + 'l', class: 'su-label' }, [name, words]);
    // Beside a long amount: 1000000 is "10 lakh", and "10 lakh" is 1,000,000.
    const say = v => { if (!words) return; if (input.say) { words.textContent = input.say(String(v)); return; } const read = Core.readAmount(v), n = Number(String(read).replace(/,/g, '')); words.textContent = !Number.isFinite(n) || String(v).trim() === '' ? '' : /[a-z]/i.test(String(v)) ? L.fmtSmart(n) : Core.inWords(n); };
    let control, set;
    const segmented = input.type === 'select' && opts.length <= 4 && opts.length > 1 && opts.reduce((n, o) => n + o.label.length, 0) <= 18;
    const wide = input.wide || input.type === 'rows' || input.type === 'textarea' || input.type === 'select' && opts.some(o => o.label.length > 24); // long choices get the whole line, so they are not cut
    if (segmented) { // nothing is chosen while the value is '', so a person has to choose
      control = el('div', { class: 'su-seg', role: 'radiogroup', 'aria-labelledby': id + 'l' }, opts.map(o => el('label', null, [
        el('input', { type: 'radio', name: id, value: o.value, checked: String(o.value) === String(value), onchange: () => onchange(o.value) }), el('span', { text: o.label })])));
      label.removeAttribute('for');
      set = v => control.querySelectorAll('input').forEach(r => { r.checked = r.value === String(v); });
    } else if (input.type === 'select') {
      control = el('select', { id, onchange: e => onchange(e.target.value) }, (value === '' && !opts.some(o => o.value === '') ? [el('option', { value: '', text: 'Choose', disabled: true, hidden: true })] : []).concat(opts.map(o => el('option', { value: o.value, text: o.label }))));
      set = v => { control.value = v; };
    } else if (input.type === 'checkbox') {
      control = el('input', { id, type: 'checkbox', onchange: e => onchange(e.target.checked) });
      set = v => { control.checked = !!v; };
    } else if (input.type === 'textarea') {
      control = el('textarea', { id, rows: input.rows || 6, placeholder: input.placeholder, spellcheck: 'false', oninput: e => onchange(e.target.value) });
      set = v => { control.value = v; };
    } else if (input.type === 'file') {
      // A text file is read here and handed over as its text, as on the single app's page; it is not kept on the device.
      control = el('input', { id, type: 'file', accept: input.accept || null, onchange: e => {
        const f = e.target.files && e.target.files[0];
        if (!f) return;
        const reader = new FileReader();
        // binary: the file's bytes (a Uint8Array), as on the single app's page.
        reader.onload = () => onchange(input.binary ? new Uint8Array(reader.result) : String(reader.result));
        if (input.binary) reader.readAsArrayBuffer(f); else reader.readAsText(f);
      } });
      set = () => {};
    } else if (input.type === 'rows') {
      control = rowsField(input, value, onchange, id);
      label.removeAttribute('for');
      set = () => {};
    } else {
      control = el('input', { id, type: ['date', 'time', 'datetime-local', 'color'].includes(input.type) ? input.type : 'text', inputmode: input.type === 'number' ? 'decimal' : null, placeholder: input.placeholder, autocomplete: 'off', oninput: e => { say(e.target.value); onchange(e.target.value); } });
      set = v => { control.value = v; say(v); };
    }
    set(value);
    const help = input.help ? el('small', { class: 'su-help', id: id + 'h', text: input.help }) : null;
    if (help && !segmented) control.setAttribute('aria-describedby', id + 'h');
    const node = el('div', { class: 'su-field su-field-' + input.type + (wide ? ' su-wide' : '') },
      input.type === 'checkbox' ? [el('div', { class: 'su-check' }, [control, label]), help] : [label, control, input.now ? el('button', { type: 'button', class: 'su-link', text: input.now, onclick: () => { const v = nowText(); control.value = v; onchange(v); } }) : null, help]);
    return { node, input: control, set, setLabel: t => { name.textContent = t; }, show: on => { node.hidden = !on; } };
  }

  /** This moment on this device's clock, as a date and time box takes it: 2026-12-26T18:05. */
  const nowText = () => { const d = new Date(), p = n => String(n).padStart(2, '0'); return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`; };

  /** A list of rows. A log (input.recent) takes new rows at the top and shows only the newest ones until "Show all" is pressed. */
  function rowsField(input, rows, onchange, id) {
    const wrap = el('div', { class: 'su-rows', role: 'group', 'aria-labelledby': id + 'l' });
    const name = input.rowName || 'row';
    let all = !input.recent;
    function draw() {
      wrap.textContent = '';
      const table = el('table', null, [el('thead', null, [el('tr', null, input.columns.map(c => el('th', { text: c.label })).concat(el('th', null, [el('span', { class: 'su-sr', text: 'Remove' })])))])]);
      const body = el('tbody');
      rows.slice(0, all ? rows.length : input.recent).forEach((row, i) => {
        body.appendChild(el('tr', null, input.columns.map(c => {
          let box;
          if (c.type === 'select') {
            box = el('select', { 'aria-label': `${c.label}, ${name} ${i + 1}`, onchange: e => { row[c.id] = e.target.value; onchange(rows); } }, (c.options || []).map(o => el('option', { value: typeof o === 'object' ? o.value : o, text: typeof o === 'object' ? o.label : o })));
          } else box = el('input', { list: c.suggest ? id + c.id : null, type: c.type === 'date' || c.type === 'time' ? c.type : 'text', inputmode: c.type === 'number' ? 'decimal' : null, 'aria-label': `${c.label}, ${name} ${i + 1}`, placeholder: c.placeholder, autocomplete: 'off', oninput: e => { row[c.id] = e.target.value; onchange(rows); } });
          box.value = row[c.id] === undefined ? '' : row[c.id];
          return el('td', { 'data-label': c.label, class: c.type === 'number' ? 'su-num' : c.type === 'select' && (c.options || []).some(o => String(o.label || o).length > 12) ? 'su-long' : null }, [box]);
        }).concat(el('td', { class: 'su-remove' }, [el('button', { type: 'button', class: 'su-x', 'aria-label': `Remove ${name} ${i + 1}`, title: 'Remove', text: '×', onclick: () => {
          rows.splice(i, 1); draw(); onchange(rows);
          const left = wrap.querySelectorAll('.su-x'); (left[Math.min(i, left.length - 1)] || wrap.querySelector('.su-add')).focus();
        } })]))));
      });
      table.appendChild(body);
      const add = el('button', { type: 'button', class: 'su-btn su-add', text: `Add ${/^[aeiou]/i.test(name) ? 'an' : 'a'} ${name}`, onclick: () => {
        const r = {}; input.columns.forEach(c => { r[c.id] = typeof c.value === 'function' ? c.value() : c.value !== undefined ? c.value : c.type === 'select' && c.options ? (typeof c.options[0] === 'object' ? c.options[0].value : c.options[0]) : ''; });
        if (input.recent) rows.unshift(r); else rows.push(r);
        draw(); onchange(rows);
        const made = wrap.querySelector(input.recent ? 'tbody tr' : 'tbody tr:last-child'), box = made && ([...made.querySelectorAll('input')].find(x => !x.value) || made.querySelector('input')); if (box) box.focus();
      } });
      input.columns.filter(c => c.suggest).forEach(c => wrap.appendChild(el('datalist', { id: id + c.id }, c.suggest.map(x => el('option', { value: x })))));
      wrap.append(...(input.recent ? [add] : []), ...(rows.length ? [table] : []), ...(input.recent ? [] : [add]));
      if (!all && rows.length > input.recent) wrap.appendChild(el('button', { type: 'button', class: 'su-link', text: `Show all ${rows.length}`, onclick: () => { all = true; draw(); } }));
    }
    draw();
    return wrap;
  }

  // ---------- results ----------
  /** Saves text as a file the way the single apps do. */
  function saveText(name, text, mime) {
    const url = URL.createObjectURL(new Blob([text], { type: (mime || 'text/plain') + ';charset=utf-8' })), a = el('a', { href: url, download: String(name).replace(/[^\w.-]+/g, '-') });
    document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  /** The text of a result; with a file name, it can also be copied on its own or saved as that file. */
  const textOut = (r, mono) => [el('pre', { class: mono ? 'su-pre su-mono' : 'su-pre', text: r.text }), r.filename ? el('div', { class: 'su-textbtns' }, [
    el('button', { type: 'button', class: 'su-btn', text: 'Copy the text', onclick: e => copy(r.text, e.currentTarget) }),
    el('button', { type: 'button', class: 'su-btn', text: 'Download ' + r.filename, onclick: () => saveText(r.filename, r.text, r.mime) })]) : null];
  const asText = r => (r.items || []).map(i => `${i.label}: ${i.value}`).concat(r.text ? ['', r.text] : []).join('\n');
  const tableText = t => [t.columns].concat(t.rows).map(r => r.map(c => String(c === undefined || c === null ? '' : c).replace(/[\t\r\n]+/g, ' ')).join('\t')).join('\n');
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
  /** In a suite about money, 1,334,666.80 is shown as 1,334,667 and 500.00 as 500; the tables keep every paisa. */
  function roundMoney(r) {
    const tidy = v => String(v).replace(/(\d[\d,]*)\.(\d\d)(?![\d%])/g, (m, whole, part) => { const n = Number(whole.replace(/,/g, '') + '.' + part); return part === '00' ? whole : n >= 10000 ? L.fmt(n, 0) : m; });
    return Object.assign({}, r, { items: (r.items || []).map(i => Object.assign({}, i, { value: tidy(i.value) })) });
  }
  /**
   * Draws a result into `box`. compact: the main answer and two more lines, the rest behind "Details" (kept open if it was).
   * chart, split, scale: a drawing (suite-chart.js); open: 'bars' or 'table' stays outside Details; copyTable: a button for the whole table.
   * mono: the text is a laid-out document (columns lined up with spaces), shown in a fixed-width font that scrolls rather than wraps.
   */
  function drawResult(box, r, o) {
    const items = r.items || [], open = !!(box.querySelector('details') || {}).open;
    box.textContent = '';
    const main = r.highlightFirst === false && !items.some(i => i.highlight) ? null : items.find(i => i.highlight) || items[0];
    const rest = items.filter(i => i !== main), few = o.compact ? rest.slice(0, 2) : rest, more = o.compact ? rest.slice(2) : [];
    // "Rs 1,334,666.80" is also said as "13.35 lakh".
    const amount = showWords && main ? /^(?:Rs )?([−-]?)([\d,]+(?:\.\d+)?)$/.exec(String(main.value)) : null, words = amount ? Core.inWords(Number(amount[2].replace(/,/g, '')) * (amount[1] ? -1 : 1)) : '';
    if (r.swatch && /^#[0-9a-f]{6}$/i.test(r.swatch)) { const sw = el('div', { class: 'su-swatch', role: 'img', 'aria-label': 'Colour preview ' + r.swatch }); sw.style.background = r.swatch; box.appendChild(sw); }
    if (main) box.appendChild(el('div', { class: 'su-main' + (String(main.value).length > 26 ? ' su-long' : String(main.value).length > 14 ? ' su-mid' : '') }, [el('span', { text: main.label }), el('strong', { text: main.value }), words ? el('small', { text: words }) : null]));
    const drawing = Chart ? [o.split && r.bars ? Chart.split(r.bars, o.split) : null, o.scale && r.scale ? Chart.scale(r.scale) : null, o.chart && (r.plot || r.table) ? Chart.lines(o.chart, r.plot || r.table) : null, o.open === 'bars' && r.bars ? bars(r.bars) : null, o.open === 'table' && r.table ? table(r.table) : null].filter(Boolean) : [];
    // A picture the app drew (a QR code, a barcode), as on the single app's page: an image, which runs no script; svgDownload adds its own button.
    if (typeof r.svg === 'string' && r.svg) box.append(...[el('img', { class: 'su-svg', alt: r.svgAlt || 'Picture', src: 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(r.svg) }),
      r.svgDownload ? el('div', { class: 'su-textbtns' }, [el('button', { type: 'button', class: 'su-btn', text: 'Download ' + (r.svgFilename || 'picture.svg'), onclick: () => saveText(r.svgFilename || 'picture.svg', r.svg, 'image/svg+xml') })]) : null].filter(Boolean));
    if (r.text && o.lead === 'text') textOut(r, o.mono).forEach(n => { if (n) box.appendChild(n); });
    if (few.length) box.appendChild(dl(few));
    drawing.forEach(d => box.appendChild(d));
    const extra = [more.length ? dl(more) : null, r.bars && r.bars.length && !o.split && o.open !== 'bars' ? bars(r.bars) : null, r.table && (r.table.rows || []).length && o.open !== 'table' ? table(r.table) : null, ...(r.text && o.lead !== 'text' ? textOut(r, o.mono) : []), o.compact && r.note ? el('p', { class: 'su-note', text: r.note }) : null].filter(Boolean);
    if (extra.length) { const d = el('details', { class: 'su-more' }, [el('summary', { text: 'Details' })].concat(extra)); d.open = open; box.appendChild(d); }
    if (!o.compact && r.note) box.appendChild(el('p', { class: 'su-note', text: r.note }));
    if (!o.compact && !o.bare) box.appendChild(el('div', { class: 'su-copies' }, [el('button', { type: 'button', class: 'su-btn su-copy', text: 'Copy', onclick: e => copy(asText(r), e.currentTarget) }), o.copyTable && r.table ? el('button', { type: 'button', class: 'su-btn su-copy', text: 'Copy the table', onclick: e => copy(asText(r) + '\n\n' + tableText(r.table), e.currentTarget) }) : null]));
  }
  function drawProblem(box, message, quiet) { box.textContent = ''; box.appendChild(el('p', { class: quiet ? 'su-empty' : 'su-problem', role: 'status', text: message })); }

  // ---------- a tool made of apps ----------
  const sameKind = (a, b) => typeof a === typeof b && Array.isArray(a) === Array.isArray(b);
  /** A kept value without what cannot be a row (damaged storage, or a copy edited by hand). */
  const sound = v => (Array.isArray(v) ? v.filter(r => r && typeof r === 'object' && !Array.isArray(r)) : v);
  /** What a person entered once for the whole suite: every key of config.profile, kept or at its example value. */
  function readProfile(store, profile) {
    const kept = store.get('me', {}), me = {}, mine = started(store, profile);
    Object.keys(profile || {}).forEach(k => { const d = Core.defaultOf(profile[k]), v = L.own(kept || {}, k); me[k] = v !== undefined && sameKind(v, d) ? sound(v) : mine ? blankOf(profile, k) : d; });
    return me;
  }
  /** The same with amounts in words as digits, for sums. */
  const readFacts = (store, profile) => Core.plain(Object.keys(profile || {}).map(k => Object.assign({}, profile[k], { id: k })), readProfile(store, profile));
  const blankOf = (profile, k) => Core.defaultOf(Object.assign({}, profile[k], { value: profile[k].blank }));
  /** Facts about the person, unlike a price or a tax rate, whose starting value stays when the examples go (blank is the value). */
  const isMine = (profile, k) => profile[k].blank !== profile[k].value;
  /** True once a person entered a fact of their own. From then on no example is mixed into their figures. */
  function started(store, profile) { const kept = store.get('me', {}) || {}; return Object.keys(profile || {}).some(k => isMine(profile, k) && sameKind(L.own(kept, k), Core.defaultOf(profile[k]))); }
  /** Rows that came in a link (from an answer in the search box), as text in the columns this list has; anything else is left out. */
  function linkRows(input, json, otherwise) {
    let list; try { list = JSON.parse(json); } catch (e) { return otherwise; }
    if (!Array.isArray(list)) return otherwise;
    return list.slice(0, 50).filter(r => r && typeof r === 'object').map(r => { const out = {}; input.columns.forEach(c => { out[c.id] = String(L.own(r, c.id, '')).slice(0, 200); }); return out; });
  }
  /** The values of one tab, as kept on this device, over the defaults: { shared, parts: [{ part, inputs, own }], me }. */
  function readTab(store, profile, tool, tab, params) {
    const saved = store.get('v:' + tool.id + '/' + tab.id, {}) || {}, typed = readProfile(store, profile), me = readFacts(store, profile); // the boxes keep what was typed
    const fill = (inputs, kept) => {
      const v = Core.defaults(inputs, me);
      inputs.forEach(i => { const k = i.me ? typed[i.me] : L.own(kept || {}, i.id); if (k !== undefined && sameKind(k, v[i.id])) v[i.id] = sound(k); if (params && L.hasOwn(params, i.id)) v[i.id] = i.type === 'rows' ? linkRows(i, params[i.id], v[i.id]) : params[i.id]; });
      return v;
    };
    const sharedList = Core.sharedInputs(tab, app);
    return { me, sharedList, shared: fill(sharedList, saved.shared), parts: tab.parts.map(part => { const inputs = Core.ownInputs(part, tab, app, me); return { part, inputs, own: fill(inputs, (saved.parts || {})[Core.partKey(part)]) }; }) };
  }

  function toolPage(ctx, tool, tab, params) {
    const { store } = ctx, key = 'v:' + tool.id + '/' + tab.id;
    const state = readTab(store, ctx.profile, tool, tab, params), { me, sharedList, shared } = state;
    const parts = state.parts.map(p => Object.assign(p, { spec: p.part.app ? app(p.part.app).spec : {} }));
    const mineChanged = new Set(); // keys of the profile edited on this page; a value that came from a link is not one
    // Only what differs from the default is kept, so a default such as today's date stays fresh.
    const changed = (inputs, v) => { const d = Core.defaults(inputs, me), out = {}; inputs.forEach(i => { if (!i.me && i.type !== 'file' && !i.noSave && JSON.stringify(v[i.id]) !== JSON.stringify(d[i.id])) out[i.id] = v[i.id]; }); return out; };
    function save() {
      const out = { shared: changed(sharedList, shared), parts: {} };
      parts.forEach(p => { const c = changed(p.inputs, p.own); if (Object.keys(c).length) out.parts[Core.partKey(p.part)] = c; });
      if (mineChanged.size) { const all = Object.assign({}, store.get('me', {})); sharedList.concat(...parts.map(p => p.inputs)).forEach(i => { if (i.me && mineChanged.has(i.me)) all[i.me] = sharedList.includes(i) ? shared[i.id] : parts.find(p => p.inputs.includes(i)).own[i.id]; }); store.set('me', all); }
      store.set(key, Object.keys(out.shared).length || Object.keys(out.parts).length ? out : undefined);
    }
    /** Notes an edit; one of the suite's own facts is then known to the other parts of this page too. */
    function edited(i, v) {
      if (!i.me) return;
      const before = parts.map(p => Core.defaults(p.inputs, me));
      if (!begun && isMine(ctx.profile, i.me)) {
        // The first own figure: this page is now theirs as it stands, and examples from other pages no longer count.
        begun = true;
        Object.keys(ctx.profile).filter(k => isMine(ctx.profile, k)).forEach(k => { if (personal.includes(k)) mineChanged.add(k); else me[k] = blankOf(ctx.profile, k); });
        if (banner) banner.hidden = true;
      }
      mineChanged.add(i.me); me[i.me] = Core.plain([i], { [i.id]: v })[i.id];
      // A box that only repeats one of the facts follows it, until it is changed by hand.
      parts.forEach((p, n) => (p.fields || []).forEach(({ i: x, f }) => { const d = x.fromMe ? Core.defaultOf(x, me) : null; if (d !== null && p.own[x.id] === before[n][x.id] && d !== p.own[x.id]) { p.own[x.id] = d; f.set(d); } }));
    }
    const personal = sharedList.concat(...parts.map(p => p.inputs)).filter(i => i.me).map(i => i.me);
    let banner = null, begun = started(store, ctx.profile);
    const examples = i => !!i.log && !begun;
    const many = tab.parts.length > 1 || sharedList.length > 0;

    const drawing = part => ({ compact: many, lead: part.lead || '', chart: part.chart, split: part.split, scale: part.scale, open: part.open, copyTable: part.copyTable, mono: part.mono });
    function run(p, pressed) {
      if (p.spec.button && !pressed) return;
      p.last = null;
      const ticket = p.ticket = (p.ticket || 0) + 1;
      const fail = e => {
        if (e.name !== 'InputError') { if (window.console) console.error(e); }
        drawProblem(p.box, e.name === 'InputError' ? e.message : 'Something went wrong with these numbers. Please check them.', e.quiet);
      };
      const done = r => { p.last = r; if (showWords) p.last = roundMoney(p.last); drawResult(p.box, p.last, drawing(p.part)); };
      try {
        const r = Core.compute(p.part, tab, app, shared, p.own, me);
        // An app that works in the background (WebCrypto, reading a picture) gives a promise; only the newest answer is drawn,
        // and the last one stays in view until then, so typing does not make it flicker.
        if (r && typeof r.then === 'function') {
          if (!p.box.firstChild) drawProblem(p.box, 'Working…', true);
          r.then(x => { if (ticket === p.ticket) { done(x); if (p.copy) p.copy.hidden = false; } }, e => { if (ticket === p.ticket) fail(e); });
        } else done(r);
      } catch (e) { fail(e); }
      if (p.copy) p.copy.hidden = !p.last;
    }
    const problem = el('p', { class: 'su-problem', role: 'status', hidden: true });
    function runAll() {
      let bad = '';
      if (tab.check) try { tab.check(Core.plain(sharedList, shared), me); } catch (e) { if (e.name !== 'InputError') throw e; bad = e.message; }
      problem.textContent = bad; problem.hidden = !bad;
      if (cards) cards.classList.toggle('su-dim', !!bad);
      if (clockwork) clockwork.draw(bad); else if (!bad) parts.forEach(p => run(p, false));
    }
    let timer = null;
    const later = fn => { clearTimeout(timer); timer = setTimeout(() => { save(); fn(); }, 90); };

    /** The form of one part; fields that do not matter for the chosen values are hidden, and labels follow the choice. */
    function form(p) {
      const fields = p.inputs.map(i => ({ i, f: field(i, examples(i) ? [] : p.own[i.id], v => { p.own[i.id] = v; edited(i, v); tidy(); if (clockwork) clockwork.changed(); later(() => (i.me || clockwork ? runAll() : run(p, false))); }) }));
      p.fields = fields;
      function tidy() { const labels = p.part.labels ? p.part.labels(p.own) : {}; fields.forEach(({ i, f }) => { f.show(Core.shown(p.part, i.id, p.own)); f.setLabel(L.own(labels, i.id, i.label)); }); }
      tidy();
      const kids = fields.map(x => x.f.node);
      if (p.part.intro) kids.unshift(el('p', { class: 'su-intro su-wide', text: p.part.intro }));
      return el('form', { class: 'su-form', novalidate: true, onsubmit: e => { e.preventDefault(); save(); run(p, true); } }, kids.concat(p.spec.button ? el('button', { type: 'submit', class: 'su-btn su-go su-wide', text: p.spec.button }) : []));
    }

    const page = el('div', { class: 'su-tool' });
    // The rows of a log are never mixed with examples: the list starts empty, and the example is only shown as a result.
    const logs = sharedList.concat(...parts.map(p => p.inputs)).filter(examples);
    if (logs.length) page.appendChild(banner = el('div', { class: 'su-banner' }, [el('p', { text: `This is an example. It goes away when you add your first ${logs[0].rowName || 'row'}.` })]));
    else if (tab.personal && !begun) {
      banner = el('div', { class: 'su-banner' }, [el('p', { text: 'These are example figures, to show how it works.' }), el('button', { type: 'button', class: 'su-btn su-go', text: 'Enter my own', onclick: () => ctx.startMine(tool.id + '/' + tab.id) })]);
      page.appendChild(banner);
    }
    if (tab.about) page.appendChild(el('p', { class: 'su-about', text: tab.about }));
    let cards = null, clockwork = null;
    if (tab.live) {
      const key = tab.live.key || 'running';
      clockwork = ctx.clock.board(tool.id + '/' + tab.id, tab.live, parts, (p, on) => Core.compute(p.part, tab, app, shared, p.own, me, { [key]: on }));
      const sharedForm = sharedList.length ? [el('form', { class: 'su-form', novalidate: true, onsubmit: e => e.preventDefault() }, sharedList.map(i => field(i, shared[i.id], v => { shared[i.id] = v; edited(i, v); clockwork.changed(); later(runAll); }).node))] : [];
      page.appendChild(el('div', { class: 'su-two' }, [clockwork.node, el('section', { class: 'su-card su-settings' }, [el('h2', { text: 'Settings' })].concat(sharedForm, parts.filter(p => p.inputs.length).map(form), problem))]));
    } else if (many) {
      const sharedForm = el('form', { class: 'su-form su-shared' + (sharedList.some(i => i.type === 'rows') ? ' su-roomy' : ''), novalidate: true, onsubmit: e => e.preventDefault() }, sharedList.map(i => field(i, examples(i) ? [] : shared[i.id], v => { shared[i.id] = v; edited(i, v); later(runAll); }).node));
      const board = tab.side ? el('div', { class: 'su-board' }) : page; // side: the answers beside the form on a wide screen
      if (tab.side) page.appendChild(board);
      board.appendChild(el('section', { class: 'su-card' }, [sharedForm, problem]));
      cards = el('div', { class: 'su-cards' }, parts.map(p => {
        p.box = el('div', { class: 'su-result', 'aria-live': 'polite' });
        p.copy = el('button', { type: 'button', class: 'su-link', text: 'Copy', 'aria-label': 'Copy: ' + p.part.name, onclick: e => copy(p.part.name + '\n' + asText(p.last), e.currentTarget) });
        return el('section', { class: 'su-card' }, [el('div', { class: 'su-cardhead' }, [el('h2', { text: p.part.name }), p.copy]), p.box, p.inputs.length ? el('details', { class: 'su-adjust', open: !!p.part.showOptions }, [el('summary', { text: 'Options' }), form(p)]) : null]);
      }));
      board.appendChild(cards);
    } else {
      const p = parts[0];
      p.box = el('div', { class: 'su-result', 'aria-live': 'polite' });
      if (p.spec.button) p.box.appendChild(el('p', { class: 'su-empty', text: `Press ${p.spec.button} to see the result here.` }));
      page.appendChild(el('div', { class: 'su-two' }, [el('section', { class: 'su-card' }, [form(p)]), el('section', { class: 'su-card su-stick' }, [el('h2', { class: 'su-sr', text: 'Result' }), p.box])]));
    }
    // What a person entered about themselves is theirs, so clearing it takes a second press.
    const RESET = personal.length ? 'Clear what is entered here' : 'Start again with the example values', reset = el('button', { type: 'button', class: 'su-link', text: RESET, onclick: () => {
      if (personal.length && started(store, ctx.profile) && reset.textContent === RESET) { reset.textContent = 'Press again to clear it'; setTimeout(() => { reset.textContent = RESET; }, 4000); return; }
      clearTimeout(timer); store.set(key, undefined);
      if (personal.length && store.get('me')) { const all = Object.assign({}, store.get('me')), own = started(store, ctx.profile); personal.forEach(k => { all[k] = own ? blankOf(ctx.profile, k) : undefined; }); store.set('me', all); }
      ctx.go(tool.id + '/' + tab.id, null, true);
    } });
    page.appendChild(el('p', { class: 'su-foot' }, [reset]));
    runAll();
    if (tab.tick && !tab.live) ctx.tick(runAll); // a clock or a countdown: shown again each time its app asks
    return page;
  }

  // ---------- the whole page ----------
  /**
   * config: { meta, tools, groups, examples, screens: { id: (ctx, params, sub) => node }, answer(text, me), bar: [tool ids],
   *   profile: { key: input with `blank` }, top(ctx): a node for the first page, also: [{ name, words, href, note }] in other suites,
   *   icons: { name: path }, drawings of the suite's own (one already here keeps its drawing) }
   */
  function start(config) {
    const { meta, tools } = config, mount = document.getElementById('app');
    Object.keys(config.icons || {}).forEach(k => { if (!L.hasOwn(ICONS, k)) ICONS[k] = config.icons[k]; });
    showWords = !!meta.words;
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
    /** Swaps the examples for empty boxes (the names of usual costs stay, as a reminder) and opens the page again. */
    function startMine(path) { const all = Object.assign({}, store.get('me')); Object.keys(config.profile || {}).filter(k => isMine(config.profile, k)).forEach(k => { all[k] = blankOf(config.profile, k); }); store.set('me', all); go(path, null, true); }
    /** The result of one part as things are kept now, for a summary elsewhere: { result } or { problem }. */
    function resultOf(path, part) {
      const [id, sub] = path.split('/'), tool = byId(id), tab = tool.tabs.find(t => t.id === sub), s = readTab(store, config.profile, tool, tab), p = s.parts.find(x => Core.partKey(x.part) === part);
      try { if (tab.check) tab.check(Core.plain(s.sharedList, s.shared), s.me); return { result: roundMoney(Core.compute(p.part, tab, app, s.shared, p.own, s.me)) }; } catch (e) { if (e.name !== 'InputError') throw e; return { problem: e.message }; }
    }
    let pageTitle = '', pagePath = '';
    // A result about money is shown rounded (roundMoney); a timer needs none of that.
    const clock = window.SuiteTimer ? window.SuiteTimer.create({ el, dl, table, plan: (box, r) => { drawResult(box, r, { bare: true }); }, problem: (box, e) => { if (e.name !== 'InputError' && window.console) console.error(e); drawProblem(box, e.name === 'InputError' ? e.message : 'Something went wrong with these numbers. Please check them.', e.quiet); },
      open: path => go(path), title: () => pageTitle, path: () => pagePath }) : null;
    // An app that ticks (a clock, a countdown) asks to be worked out again through SmallRuntime.run(): the timers above step,
    // and the page now shown runs again when its tab says tick.
    let ticking = null;
    if (clock || tools.some(t => (t.tabs || []).some(x => x.tick))) { const boards = window.SmallRuntime; window.SmallRuntime = { run() { if (boards) boards.run(); if (ticking) ticking(); } }; }
    const ctx = { store, el, icon, field, copy, drawProblem, go, main, clock, tick: fn => { ticking = fn; }, facts: () => readFacts(store, config.profile), startMine, resultOf, href, profile: config.profile, started: () => started(store, config.profile) };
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
      const fav = favourites().map(byId), top = config.top ? config.top(ctx) : null;
      return el('div', { class: 'su-home' }, [
        el('div', { class: 'su-hero' }, [el('h1', { tabindex: '-1', text: meta.name }), el('p', { text: 'Type a question above, or pick a tool. Try:' }),
          el('div', { class: 'su-chips' }, config.examples.map(x => el('button', { type: 'button', class: 'su-chip', text: x, onclick: () => ask(x) })))]), top,
        fav.length ? el('section', null, [el('h2', { text: 'Favourites' }), el('div', { class: 'su-tiles' }, fav.map(tile))]) : null
      ].concat(config.groups.map(g => el('section', null, [el('h2', { text: g }), el('div', { class: 'su-tiles' }, tools.filter(t => t.group === g).map(tile))])), config.profile ? backup() : null));
    }

    /** Everything kept here as a file, and back. A browser that is cleared forgets it all, and a health record or a budget grows for years. */
    function backup() {
      const note = el('p', { class: 'su-note', role: 'status' });
      const save = el('button', { type: 'button', class: 'su-btn', text: 'Save a copy of my data', onclick: () => {
        const data = {}; store.keys().forEach(k => { data[k] = store.get(k); });
        const url = URL.createObjectURL(new Blob([JSON.stringify({ suite: meta.id, saved: L.todayISO(), data })], { type: 'application/json' })), a = el('a', { href: url, download: `${meta.id}-${L.todayISO()}.json` });
        document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(url), 1000);
        note.textContent = 'Saved as a file on this device. Anyone who has the file can read it.';
      } });
      const pick = el('input', { type: 'file', accept: '.json,application/json', class: 'su-sr', tabindex: '-1', 'aria-hidden': 'true', onchange: () => {
        const f = pick.files[0]; pick.value = '';
        if (!f) return;
        if (f.size > 5e6) { note.textContent = 'This file is too large to be a copy made here.'; return; }
        const reader = new FileReader();
        reader.onload = () => {
          let d = null; try { d = JSON.parse(reader.result); } catch (e) { /* said below */ }
          if (!d || d.suite !== meta.id || !d.data || typeof d.data !== 'object' || Array.isArray(d.data)) { note.textContent = `This is not a copy of ${meta.name} data.`; return; }
          note.textContent = `A copy from ${/^\d{4}-\d\d-\d\d$/.test(d.saved) ? d.saved : 'an unknown day'}. It takes the place of what is here now.`;
          note.append(' ', el('button', { type: 'button', class: 'su-link', text: 'Use this copy', onclick: () => { store.replace(d.data); location.hash = '#/'; show(); } }));
        };
        reader.readAsText(f);
      } });
      return el('section', { class: 'su-backup' }, [el('h2', { text: 'My data' }), el('p', { class: 'su-note', text: 'What you enter is kept in this browser only. Save a copy now and then, or to move to another device.' }), el('div', { class: 'su-copies' }, [save, el('button', { type: 'button', class: 'su-btn', text: 'Bring back a copy', onclick: () => pick.click() }), pick]), note]);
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
      main.textContent = ''; ticking = null;
      if (!t) { main.appendChild(home()); pagePath = ''; document.title = pageTitle = meta.name + ' · smallApps'; } else {
        main.appendChild(toolHead(t));
        pagePath = t.id; document.title = pageTitle = t.name + ' · ' + meta.name;
        if (t.screen) main.appendChild(config.screens[t.screen](ctx, r.params, r.sub));
        else {
          const tab = t.tabs.find(x => x.id === r.sub) || t.tabs[0];
          pagePath = t.id + '/' + tab.id;
          if (t.tabs.length > 1) main.appendChild(el('nav', { class: 'su-tabs', 'aria-label': t.name }, t.tabs.map(x => el('a', { href: href(t.id + '/' + x.id), 'aria-current': x === tab ? 'page' : null, text: x.name }))));
          main.appendChild(toolPage(ctx, t, tab, r.params));
          const cur = main.querySelector('.su-tabs [aria-current]'); if (cur && cur.scrollIntoView && !first) cur.scrollIntoView({ block: 'nearest', inline: 'center' });
        }
        // Values from a link are now in the form; without them in the address, a reload keeps later edits.
        if (Object.keys(r.params).length) history.replaceState(null, '', href(r.id + (r.sub ? '/' + r.sub : '')));
      }
      if (clock) clock.outside();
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
      const a = config.answer(text, readFacts(store, config.profile)), hits = Core.search(tools, text);
      const words = text.toLowerCase().split(/\s+/), also = (config.also || []).filter(x => words.every(w => (x.name + ' ' + x.words).toLowerCase().split(/\s+/).some(k => k.startsWith(w)))).slice(0, 3);
      const copied = el('small', { class: 'su-tapcopy', text: 'Copy' }); // an answer with no page of its own is copied instead
      if (a && a.kind === 'problem') found.appendChild(el('p', { class: 'su-none', text: a.title }));
      else if (a) found.appendChild(el('div', { id: 'su-o0', class: 'su-answer', role: 'option', 'aria-selected': 'false', onclick: () => { if (a.go) open(a.go.path, a.go.params); else copy(a.value, copied); } }, [el('span', { text: a.title }), el('strong', { text: a.value }), a.extra ? el('small', { text: a.extra }) : null, a.go ? null : copied]));
      hits.forEach((h, i) => found.appendChild(el('div', { id: 'su-o' + (i + 1), class: 'su-hit', role: 'option', 'aria-selected': 'false', onclick: () => open(h.path) }, [icon(h.tool.icon), el('b', { text: h.name }), el('span', { text: h.tab ? h.tool.name : h.tool.blurb })])));
      also.forEach((x, i) => found.appendChild(el('div', { id: 'su-a' + i, class: 'su-hit', role: 'option', 'aria-selected': 'false', onclick: () => { close(); location.href = x.href; } }, [icon('swap'), el('b', { text: x.name }), el('span', { text: x.note })])));
      if (!a && !hits.length && !also.length) found.appendChild(el('p', { class: 'su-none', text: config.none || 'Nothing found. Try a sum like 12 * 8, a conversion like 5 kg to lb, or a word like tiles.' }));
      select([...found.querySelectorAll('[role=option]')], 0);
      found.hidden = false; search.setAttribute('aria-expanded', 'true');
    }
    function ask(text) { search.value = text; search.focus(); look(); }

    const navLink = t => el('a', { href: href(t.id), 'data-id': t.id }, [icon(t.icon), el('span', { text: t.name })]);
    const bar = (config.bar || []).map(byId).filter(Boolean);
    mount.textContent = '';
    mount.append(
      el('a', { class: 'su-skip', href: '#su-page', text: 'Skip to the tool', onclick: e => { e.preventDefault(); const h = main.querySelector('h1'); if (h) h.focus(); } }),
      el('nav', { class: 'su-nav', 'aria-label': 'Tools' }, [el('a', { class: 'su-brand', href: href(''), 'data-id': '' }, [icon(meta.icon || 'calculator'), el('span', { text: meta.name })])]
        .concat(config.groups.map(g => el('div', null, [el('h2', { text: g })].concat(tools.filter(t => t.group === g).map(navLink)))), el('div', { class: 'su-navfoot' }, [themeButton].concat((meta.others || []).map(o => el('a', { href: o.href, text: o.name })), el('a', { href: meta.back || '../../../index.html', text: 'All smallApps' }))))),
      el('div', { class: 'su-body' }, [el('div', { class: 'su-top' }, [el('div', { class: 'su-searchbox' }, [icon('search'), search, found]), clock ? clock.pill : null]), main,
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
