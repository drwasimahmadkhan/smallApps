// The part of a suite that needs no page: how a tool is put together from existing apps, and how tools are found.
//
// A suite merges many single apps into a few tools. A tool has tabs; a tab has parts; each part is one app whose tested
// `compute` does the work. Inputs that several parts need (the size of a room, a list of appliances) are written once in
// `shared`, and each part's `from(shared, own)` hands them over under the app's own names and units.
//   tool: { id, name, icon, group, blurb, words, tabs: [tab] }
//   tab:  { id, name, shared: [input], check(shared), parts: [part] }
//   part: { app, name, from(shared, own), hide: [ids], fix: { id: value }, own: { id: { label, help, value } }, when: { id: v => shown }, labels(v), short: { id: { value: name } } }
//         (short: the choices of that input lose their explanation in brackets, or get the name given here)
//   input: a normal input, or { use: 'app-slug/input-id', ...changes } to borrow one from an app.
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
  const defaultOf = i => { const d = typeof i.value === 'function' ? i.value() : i.value; return d === undefined ? (i.type === 'checkbox' ? false : i.type === 'rows' ? [] : '') : i.type === 'rows' ? JSON.parse(JSON.stringify(d)) : d; };
  const defaults = inputs => { const v = {}; inputs.forEach(i => { v[i.id] = defaultOf(i); }); return v; };

  /** The inputs a part still has to ask for: the app's own ones, less those handed over, fixed or hidden. */
  function ownInputs(part, tab, app) {
    const given = part.from ? Object.keys(part.from(defaults(sharedInputs(tab, app)), defaults(app(part.app).spec.inputs))) : [];
    const gone = new Set(given.concat(part.hide || [], Object.keys(part.fix || {})));
    return app(part.app).spec.inputs.filter(i => !gone.has(i.id)).map(i => Object.assign({}, i, L.own(part.own || {}, i.id, {}),
      L.hasOwn(part.short || {}, i.id) ? { options: i.options.map(o => ({ value: o.value, label: part.short[i.id][o.value] || o.label.replace(/\s*[(,].*$/, '') })) } : {}));
  }
  /** Whether an input matters for the values chosen now (a circle has no width). */
  const shown = (part, id, own) => { const w = L.own(part.when || {}, id); return !w || !!w(own); };

  /** The app's result for these values. Inputs that do not matter now are passed blank (or at their default for a choice). */
  function compute(part, tab, app, shared, own) {
    const spec = app(part.app).spec, v = defaults(spec.inputs);
    ownInputs(part, tab, app).forEach(i => {
      if (shown(part, i.id, own)) { if (own[i.id] !== undefined) v[i.id] = own[i.id]; }
      else if (i.type !== 'select' && i.type !== 'checkbox') v[i.id] = i.type === 'rows' ? [] : '';
    });
    if (part.check) part.check(shared, own);
    return spec.compute(Object.assign(v, part.fix || {}, part.from ? part.from(shared, own) : {}));
  }

  /** Every app a suite is made of, each once, in the order the tools use them. */
  function appsOf(tools, extra) {
    const out = new Set(extra || []);
    tools.forEach(t => (t.apps || []).forEach(a => out.add(a)));
    tools.forEach(t => (t.tabs || []).forEach(tab => {
      (tab.shared || []).forEach(i => i.use && out.add(i.use.split('/')[0]));
      tab.parts.forEach(p => out.add(p.app));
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

  return { borrow, sharedInputs, ownInputs, defaults, defaultOf, shown, compute, appsOf, search };
});
