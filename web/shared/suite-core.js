// The part of a suite that needs no page: how a tool is put together from existing apps, and how tools are found.
//
// A suite merges many single apps into a few tools. A tool has tabs; a tab has parts; each part is one app whose tested
// `compute` does the work. Inputs that several parts need (the size of a room, a list of appliances) are written once in
// `shared`, and each part's `from(shared, own)` hands them over under the app's own names and units.
//   tool: { id, name, icon, group, blurb, words, tabs: [tab] }
//   tab:  { id, name, shared: [input], check(shared), parts: [part] }
//   part: { app, name, from(shared, own, me), hide: [ids], fix: { id: value }, own: { id: { label, help, value } }, when: { id: v => shown }, labels(v), short: { id: { value: name } } }
//         (short: the choices of that input lose their explanation in brackets, or get the name given here)
//         also: id (when one app is used twice in a tab), ask: [input] (questions of our own, for `from`), after(result, shared, own, me),
//         sum(shared, own, me) instead of `app` for a small sum no app does, need(shared, own, me): what is still missing, said quietly,
//         and chart / split / scale / open / mono: how the result is drawn (see drawResult in suite.js)
//         log: { id, to, any: [columns], first }: the list `id` goes to the app's input `to`, oldest row first, without rows whose
//         columns `any` are all empty; `first` says what to add while there is none ("a reading")
//   tab.tick: a clock or a countdown. Each time an app of the page asks to be worked out again (SmallRuntime.run), it is.
//   tab.live: a timer. The apps in it have a Start tick box (its id is `key`); the page shows one Start button and a ring for each part.
//         showOptions: its Options shown open at first
//   input: a normal input, or { use: 'app-slug/input-id', ...changes } to borrow one from an app.
//         me: 'key' makes it one of the things a person enters once for the whole suite (their income, their debts);
//         fromMe(me) starts it with something worked out from those. read(text) turns what was typed into the app's figure ("5'9" -> 175.3 cm)
//         and say(text) repeats it beside the box. log: a list that grows day by day; recent: how many of its rows are shown at first.
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('./lib.js'));
  else root.SuiteCore = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  function borrow(input, app) {
    if (!input.use) return input;
    const [slug, id] = input.use.split('/');
    const src = app(slug).spec.inputs.find(i => i.id === id);
    if (!src) throw new Error('No input ' + input.use);
    const out = Object.assign({}, src, input);
    delete out.use;
    return out;
  }
  const sharedInputs = (tab, app) => (tab.shared || []).map(i => borrow(i, app));
  const partKey = part => part.id || part.app;

  // ---------- amounts in words: 10 lakh, 1.5 crore, 50k ----------
  const SCALE = { k: 1e3, thousand: 1e3, hazar: 1e3, hazaar: 1e3, lakh: 1e5, lakhs: 1e5, lac: 1e5, lacs: 1e5, crore: 1e7, crores: 1e7, cr: 1e7, million: 1e6, mn: 1e6, arab: 1e9, billion: 1e9, bn: 1e9 };
  const PAIR = '(\\d[\\d,]*(?:\\.\\d+)?|\\.\\d+)\\s*(' + Object.keys(SCALE).sort((a, b) => b.length - a.length).join('|') + ')\\b';
  /** "1 crore 25 lakh" -> "12500000" and "Rs 5,000" -> "5,000". Any other text is returned as it is. */
  function readAmount(text) {
    const s = String(text === undefined || text === null ? '' : text).trim().replace(/^(?:rs\.?|pkr)\s*(?=[\d.])/i, '');
    if (!/[a-z]/i.test(s)) return s === '' || typeof text !== 'string' ? text : s;
    const re = new RegExp('^' + PAIR + '\\s*(?:and\\s+)?', 'i');
    let rest = s, total = 0, last = Infinity;
    while (rest) {
      const m = re.exec(rest);
      if (!m) break;
      const size = SCALE[m[2].toLowerCase()];
      if (size >= last) return text; // "5 lakh 2 crore" is not a number
      total += Number(m[1].replace(/,/g, '')) * size; last = size; rest = rest.slice(m[0].length);
    }
    if (last === Infinity) return text;
    if (rest) { const n = /^\d[\d,]*$/.test(rest) ? Number(rest.replace(/,/g, '')) : NaN; if (!(n < last)) return text; total += n; }
    return String(Number(total.toPrecision(15)));
  }
  /** 1,250,000 -> "12.5 lakh", 23,000,000 -> "2.3 crore"; '' below one lakh, where the digits are easy to read. */
  function inWords(n) {
    const a = Math.abs(n), sign = n < 0 ? '−' : '';
    if (!(a >= 1e5) || a >= 1e13) return '';
    // 99.996 lakh would round to "100 lakh", which is one crore.
    return a >= 99.995e5 ? sign + L.fmtSmart(a / 1e7, 2) + ' crore' : sign + L.fmtSmart(a / 1e5, 2) + ' lakh';
  }
  /** The values with amounts in words turned into digits, in number fields and number columns only. */
  function plain(inputs, values) {
    const out = Object.assign({}, values);
    inputs.forEach(i => {
      if (i.read) out[i.id] = i.read(values[i.id]);
      else if (i.type === 'number') out[i.id] = readAmount(values[i.id]);
      else if (i.type === 'rows' && Array.isArray(values[i.id])) out[i.id] = values[i.id].map(r => { const c = Object.assign({}, r); i.columns.forEach(k => { if (k.type === 'number' && L.hasOwn(c, k.id)) c[k.id] = readAmount(c[k.id]); }); return c; });
    });
    return out;
  }

  const defaultOf = (i, me) => {
    if (i.fromMe && me) { const v = i.fromMe(me); if (v !== undefined && v !== null && v !== '') return v; }
    const d = typeof i.value === 'function' ? i.value() : i.value;
    return d === undefined ? (i.type === 'checkbox' ? false : i.type === 'rows' ? [] : '') : i.type === 'rows' ? JSON.parse(JSON.stringify(d)) : d;
  };
  const defaults = (inputs, me) => { const v = {}; inputs.forEach(i => { v[i.id] = defaultOf(i, me); }); return v; };

  /** The inputs a part still has to ask for: the app's own ones, less those handed over, fixed or hidden. */
  function ownInputs(part, tab, app, me) {
    const ask = part.ask || [];
    if (!part.app) return ask;
    const inputs = app(part.app).spec.inputs;
    const given = part.from ? Object.keys(part.from(defaults(sharedInputs(tab, app), me), Object.assign(defaults(inputs), defaults(ask, me)), me || {})) : [];
    const gone = new Set(given.concat(part.log ? part.log.to : [], part.hide || [], Object.keys(part.fix || {})));
    return ask.concat(inputs.filter(i => !gone.has(i.id)).map(i => Object.assign({}, i, L.own(part.own || {}, i.id, {}),
      L.hasOwn(part.short || {}, i.id) ? { options: i.options.map(o => ({ value: o.value, label: part.short[i.id][o.value] || o.label.replace(/\s*[(,].*$/, '') })) } : {})));
  }
  /** Whether an input matters for the values chosen now (a circle has no width). */
  const shown = (part, id, own) => { const w = L.own(part.when || {}, id); return !w || !!w(own); };

  /** The app's result for these values. Inputs that do not matter now are passed blank (or at their default for a choice). */
  function compute(part, tab, app, sharedTyped, ownTyped, me, live) {
    const mine = ownInputs(part, tab, app, me), shared = plain(sharedInputs(tab, app), sharedTyped), own = plain(mine, ownTyped);
    let list = null;
    const filled = r => part.log.any.some(k => String(r[k] === undefined || r[k] === null ? '' : r[k]).trim() !== '');
    if (part.log) { const all = own[part.log.id] || shared[part.log.id] || []; list = all.map((row, i) => ({ row, i })).filter(x => filled(x.row)); if ((mine.concat(sharedInputs(tab, app)).find(i => i.id === part.log.id) || {}).recent) list.reverse(); }
    const missing = list && !list.length ? `Add ${part.log.first} to see this.` : part.need ? part.need(shared, own, me || {}) : '';
    if (missing) { const e = new L.InputError(missing); e.quiet = true; throw e; } // nothing is wrong, something is still to be entered
    if (part.check) part.check(shared, own, me || {});
    if (part.sum) return part.sum(shared, own, me || {});
    const spec = app(part.app).spec, v = defaults(spec.inputs);
    mine.forEach(i => {
      if (shown(part, i.id, own)) { if (own[i.id] !== undefined) v[i.id] = own[i.id]; }
      else if (i.type !== 'select' && i.type !== 'checkbox') v[i.id] = i.type === 'rows' ? [] : '';
    });
    (part.ask || []).forEach(i => { delete v[i.id]; });
    Object.assign(v, part.fix || {}, part.from ? part.from(shared, own, me || {}) : {}, list ? { [part.log.to]: list.map(x => x.row) } : {}, live || {});
    let r;
    try { r = spec.compute(v); } catch (e) {
      // "Row 2" of the app is the second row it was given; the person counts from the top of the page.
      if (list && e.name === 'InputError') e.message = e.message.replace(/\b(row )(\d+)/gi, (all, word, n) => (list[n - 1] ? word + (list[n - 1].i + 1) : all));
      throw e;
    }
    return part.after ? part.after(r, shared, own, me || {}) : r;
  }

  /** Every app a suite is made of, each once, in the order the tools use them. */
  function appsOf(tools, extra) {
    const out = new Set(extra || []);
    tools.forEach(t => (t.apps || []).forEach(a => out.add(a)));
    tools.forEach(t => (t.tabs || []).forEach(tab => {
      (tab.shared || []).forEach(i => i.use && out.add(i.use.split('/')[0]));
      tab.parts.forEach(p => p.app && out.add(p.app));
    }));
    return [...out];
  }

  /** Tools and tabs that match what was typed, best first: [{ tool, tab, name, path }]. Every word must match somewhere. */
  function search(tools, text) {
    const words = String(text).toLowerCase().split(/[^\p{L}\p{N}]+/u).filter(Boolean);
    if (!words.length) return [];
    const hits = [];
    const score = (name, all) => {
      let s = 0;
      for (const w of words) {
        const n = name.toLowerCase(), i = n.indexOf(w);
        if (i === 0) s += 10; else if (i > 0 && !/[\p{L}\p{N}]/u.test(n[i - 1])) s += 8; else if (new RegExp('(^|[^\\p{L}\\p{N}])' + w, 'u').test(all)) s += 4; else return 0;
      }
      return s;
    };
    for (const t of tools) {
      const own = score(t.name, (t.name + ' ' + t.blurb + ' ' + (t.words || '')).toLowerCase());
      if (own) hits.push({ s: own + 1, tool: t, name: t.name, path: t.id });
      if (t.tabs && t.tabs.length > 1) for (const tab of t.tabs) {
        const s = score(tab.name, (tab.name + ' ' + (tab.words || '')).toLowerCase());
        if (s) hits.push({ s, tool: t, tab, name: tab.name, path: t.id + '/' + tab.id });
      }
    }
    return hits.sort((a, b) => b.s - a.s).slice(0, 8);
  }

  return { borrow, sharedInputs, ownInputs, defaults, defaultOf, shown, partKey, compute, plain, readAmount, inWords, appsOf, search };
});
