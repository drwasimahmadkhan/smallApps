// The two screens of this suite that are more than a form: the calculator and the unit converter. Starts the page.
(function () {
  'use strict';
  const L = window.SmallLib, U = window.SuiteUnits, A = window.SuiteAnswer, T = window.SuiteTools, { el, icon, start } = window.SuiteUI;

  // ---------- calculator ----------
  const MAX_TAPE = 100;
  function calculator(ctx, params) {
    const { store } = ctx;
    const kept = store.get('calc', {}), state = { text: typeof kept.text === 'string' ? kept.text : '', deg: kept.deg !== false, tape: Array.isArray(kept.tape) ? kept.tape.filter(t => t && typeof t.x === 'string' && typeof t.r === 'string').slice(0, MAX_TAPE) : [], done: false };
    const save = () => store.set('calc', { text: state.text, deg: state.deg, tape: state.tape });
    if (typeof params.x === 'string') state.text = params.x.slice(0, 200);

    const input = el('input', { type: 'text', class: 'su-calc-in', 'aria-label': 'Sum', autocomplete: 'off', autocapitalize: 'off', spellcheck: 'false', placeholder: '0',
      oninput: () => { state.text = input.value; state.done = false; preview(); save(); }, onkeydown: e => { if (e.key === 'Enter' || e.key === '=') { e.preventDefault(); equals(); } else if (e.key === 'Escape') { e.preventDefault(); clear(); } } });
    // On a phone the keys below are the keyboard, so the system one stays down.
    if (window.matchMedia && window.matchMedia('(pointer: coarse)').matches) input.setAttribute('inputmode', 'none');
    const out = el('output', { class: 'su-calc-out', 'aria-live': 'polite' });
    const work = () => A.evaluate(state.text, state.deg);

    function preview() {
      out.className = 'su-calc-out'; out.textContent = '';
      if (!state.text.trim() || /^-?[\d.,]+$/.test(state.text.trim())) return;
      try { out.textContent = '= ' + A.show(work()); } catch (e) { if (e.name !== 'InputError') throw e; /* still typing */ }
    }
    function set(text, at) { state.text = text; input.value = text; if (at !== undefined && input.setSelectionRange) try { input.setSelectionRange(at, at); } catch (e) { /* not focused */ } preview(); save(); }
    /** Puts text where the cursor is. After "=", a digit starts a new sum and an operator carries on from the result. */
    function type(s) {
      if (state.done && !/^[+\-−×÷*/^%!)]/.test(s)) { state.done = false; set(s, s.length); return; }
      state.done = false;
      const a = input.selectionStart === null ? state.text.length : input.selectionStart, b = input.selectionEnd === null ? a : input.selectionEnd;
      set(state.text.slice(0, a) + s + state.text.slice(b), a + s.length);
    }
    function back() {
      state.done = false;
      const a = input.selectionStart, b = input.selectionEnd;
      if (a !== b) { set(state.text.slice(0, a) + state.text.slice(b), a); return; }
      const word = /[a-z]+\($/i.exec(state.text.slice(0, a)), n = word ? word[0].length : 1; // sin( goes as one
      if (a > 0) set(state.text.slice(0, a - n) + state.text.slice(a), a - n);
    }
    function clear() { state.done = false; set('', 0); }
    function equals() {
      if (!state.text.trim()) return;
      try {
        const x = work(), sum = state.text.trim(), plain = A.plain(x);
        if (!state.tape.length || state.tape[0].x !== sum) state.tape.unshift({ x: sum, r: plain });
        state.tape.length = Math.min(state.tape.length, MAX_TAPE);
        set(plain, plain.length); state.done = true;
        out.textContent = sum + ' =';
        drawTape();
      } catch (e) {
        if (e.name !== 'InputError') throw e;
        out.className = 'su-calc-out su-bad'; out.textContent = e.message;
      }
    }

    const key = (label, act, cls, name) => el('button', { type: 'button', class: 'su-key' + (cls ? ' ' + cls : ''), 'aria-label': name, text: label, onpointerdown: e => e.preventDefault(), onclick: typeof act === 'function' ? act : () => type(act) });
    const op = (s, name) => key(s, s, 'su-op', name);
    const pad = el('div', { class: 'su-pad' }, [key('C', clear, 'su-fn', 'Clear'), key('(', '(', 'su-fn', 'Open bracket'), key(')', ')', 'su-fn', 'Close bracket'), op('÷', 'Divide'),
      key('7', '7'), key('8', '8'), key('9', '9'), op('×', 'Times'), key('4', '4'), key('5', '5'), key('6', '6'), op('−', 'Minus'), key('1', '1'), key('2', '2'), key('3', '3'), op('+', 'Plus'),
      key('0', '0'), key('.', '.', '', 'Point'), key('%', '%', '', 'Percent'), key('=', equals, 'su-eq', 'Equals')]);
    const sci = el('div', { class: 'su-pad su-sci' }, [key('sin', 'sin('), key('cos', 'cos('), key('tan', 'tan('), key('√', 'sqrt(', '', 'Square root'), key('sin⁻¹', 'asin(', '', 'Inverse sine'), key('cos⁻¹', 'acos(', '', 'Inverse cosine'), key('tan⁻¹', 'atan(', '', 'Inverse tangent'), key('∛', 'cbrt(', '', 'Cube root'),
      key('ln', 'ln('), key('log', 'log('), key('x²', '^2', '', 'Squared'), key('xʸ', '^', '', 'To the power of'), key('π', 'pi', '', 'Pi'), key('e', 'e'), key('n!', '!', '', 'Factorial'), key('1/x', () => { if (state.text.trim()) set(`1÷(${state.text})`); }, '', 'One over')]);
    const angle = ctx.field({ type: 'select', label: 'Angles in', options: [{ value: 'deg', label: 'Degrees' }, { value: 'rad', label: 'Radians' }] }, state.deg ? 'deg' : 'rad', v => { state.deg = v === 'deg'; save(); preview(); });

    const tape = el('ol', { class: 'su-tape' });
    const wipe = el('button', { type: 'button', class: 'su-link', text: 'Clear history', onclick: () => { state.tape = []; save(); drawTape(); } });
    function drawTape() {
      tape.textContent = '';
      wipe.hidden = !state.tape.length;
      if (!state.tape.length) tape.appendChild(el('li', { class: 'su-empty', text: 'Your sums will be listed here. Press one to use its answer.' }));
      state.tape.forEach(t => tape.appendChild(el('li', null, [el('button', { type: 'button', title: 'Use this answer', onpointerdown: e => e.preventDefault(), onclick: () => { if (state.done) { state.done = false; set('', 0); } type(t.r.startsWith('-') && state.text ? `(${t.r})` : t.r); } }, [el('span', { text: t.x }), el('b', { text: A.show(Number(t.r)) })])])));
    }
    input.value = state.text; preview(); drawTape();
    if (typeof params.x === 'string') save();
    return el('div', { class: 'su-two su-calc' }, [
      el('section', { class: 'su-card' }, [el('div', { class: 'su-screen' }, [input, out, el('button', { type: 'button', class: 'su-back', 'aria-label': 'Delete the last character', onpointerdown: e => e.preventDefault(), onclick: back }, [icon('back')])]), pad,
        el('details', { class: 'su-more', open: window.innerWidth >= 700 }, [el('summary', { text: 'Scientific' }), angle.node, sci])]),
      el('section', { class: 'su-card su-stick' }, [el('h2', { text: 'History' }), tape, wipe])]);
  }

  // ---------- converter ----------
  function converter(ctx, params, sub) {
    const { store } = ctx, all = store.get('convert', {});
    const q = U.QUANTITIES.find(x => x.id === (sub || store.get('quantity'))) || U.QUANTITIES[0];
    const mine = L.own(all, q.id, {}), has = id => U.units(q.id).some(u => u.id === id);
    const state = { v: typeof params.v === 'string' ? params.v : typeof mine.v === 'string' ? mine.v : '1', f: has(params.f) ? params.f : has(mine.f) ? mine.f : q.pair[0], t: has(params.t) ? params.t : has(mine.t) ? mine.t : q.pair[1], marla: U.MARLA_SIZES.some(m => m.value === mine.marla) ? mine.marla : '225' };
    function save() { store.set('convert', Object.assign({}, store.get('convert', {}), { [q.id]: q.marla ? state : { v: state.v, f: state.f, t: state.t } })); store.set('quantity', q.id); }

    const options = U.units(q.id).map(u => ({ value: u.id, label: /°/.test(u.sym) || u.sym.toLowerCase() === u.label.toLowerCase() ? `${u.label}${/°/.test(u.sym) ? ' (' + u.sym + ')' : ''}` : `${u.label} (${u.sym})` }));
    const pick = (label, id) => el('select', { 'aria-label': label, onchange: e => { settle(); const was = state[id]; state[id] = e.target.value; if (state.f === state.t) { state[id === 'f' ? 't' : 'f'] = was; } draw(); } }, options.map(o => el('option', { value: o.value, text: o.label })));
    const value = el('input', { type: 'text', class: 'su-value', 'aria-label': 'Amount', autocomplete: 'off', inputmode: ['length', 'weight', 'time'].includes(q.id) ? 'text' : 'decimal', oninput: () => { state.v = value.value; draw(true); } });
    const from = pick('From', 'f'), to = pick('To', 't'), answer = el('output', { class: 'su-value', 'aria-live': 'polite' }), extras = el('p', { class: 'su-extras' }), list = el('div', { class: 'su-units' });
    const problem = el('p', { class: 'su-problem', role: 'status', hidden: true });
    const copyBtn = el('button', { type: 'button', class: 'su-btn su-copy', text: 'Copy', onclick: () => ctx.copy(answer.textContent, copyBtn) });

    /** The number to convert. "5 ft 8 in" typed into the box works too, and sets the unit to feet. */
    function amount() {
      if (/[a-z'"µ°²³½¼¾⅓⅔⅛/]/i.test(state.v)) { const m = U.readMeasure(state.v).find(x => x.q === q.id); if (m) { state.f = m.u; if (state.t === m.u) state.t = q.pair[0] === m.u ? q.pair[1] : q.pair[0]; return m.x; } }
      return state.v;
    }
    /** Turns "5 ft 8 in" in the box into a plain number, so that choosing another unit or swapping has an effect. */
    function settle() { const x = amount(); if (typeof x === 'number') state.v = String(Number(x.toPrecision(10))); }
    function draw(typing) {
      let r;
      try {
        const x = amount();
        r = U.convert(q.id, x, state.f, state.t, { marla: state.marla });
      } catch (e) {
        if (e.name !== 'InputError') throw e;
        answer.textContent = '—'; extras.textContent = ''; list.classList.add('su-dim');
        problem.textContent = state.v.trim() ? e.message : 'Type an amount to convert.'; problem.hidden = false; save();
        return;
      }
      if (!typing) value.value = state.v;
      problem.hidden = true; list.classList.remove('su-dim');
      from.value = state.f; to.value = state.t;
      answer.textContent = U.headline(r.target.value);
      extras.textContent = r.extras.map(e => `${e.label}: ${e.value}`).join('  ·  ');
      const focus = list.contains(document.activeElement) ? document.activeElement.getAttribute('data-u') : '';
      list.textContent = '';
      r.rows.forEach(row => list.appendChild(el('button', { type: 'button', 'data-u': row.id, 'aria-pressed': String(row.id === state.t), title: 'Convert to this unit', onclick: () => { if (row.id === state.f) return; state.t = row.id; draw(); } }, [el('span', { text: row.label }), el('b', { text: row.text })])));
      if (focus) { const b = list.querySelector(`[data-u="${focus}"]`); if (b) b.focus(); }
      save();
    }
    const marla = q.marla ? ctx.field({ type: 'select', label: 'Size of one marla', options: U.MARLA_SIZES }, state.marla, v => { state.marla = v; draw(); }).node : null;
    const box = el('div', null, [
      el('nav', { class: 'su-tabs', 'aria-label': 'What to convert' }, U.QUANTITIES.map(x => el('a', { href: '#/convert/' + x.id, 'aria-current': x.id === q.id ? 'page' : null, text: x.name }))),
      el('section', { class: 'su-card su-convert' }, [
        el('div', { class: 'su-pair' }, [el('div', { class: 'su-side' }, [value, from]),
          el('button', { type: 'button', class: 'su-swap', 'aria-label': 'Swap the two units', title: 'Swap', onclick: () => { settle(); [state.f, state.t] = [state.t, state.f]; draw(); } }, [icon('swap')]),
          el('div', { class: 'su-side su-to' }, [answer, to])]), problem, extras, marla, copyBtn]),
      el('section', { class: 'su-card' }, [el('h2', { text: 'In every unit' }), list])]);
    value.value = state.v;
    draw(true);
    const cur = box.querySelector('.su-tabs [aria-current]'); setTimeout(() => { if (cur && cur.isConnected && cur.scrollIntoView) cur.scrollIntoView({ block: 'nearest', inline: 'center' }); }, 0);
    return box;
  }

  const short = { convert: 'Convert', percent: 'Percent', room: 'Room' };
  T.tools.forEach(t => { if (short[t.id]) t.short = short[t.id]; });
  window.Suite = start({ meta: T.meta, tools: T.tools, groups: T.GROUPS, examples: T.EXAMPLES, answer: A.answer, screens: { calculator, convert: converter }, bar: ['calculator', 'convert', 'percent', 'room'], hint: 'Type a sum, 5 ft to cm, or a tool' });
})();
