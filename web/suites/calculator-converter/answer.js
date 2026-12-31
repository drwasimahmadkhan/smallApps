// Instant answers for the search box: a conversion or a sum typed the way people say it.
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'), require('../../shared/suite-math.js'), require('./units.js'));
  else root.SuiteAnswer = factory(root.SmallLib, root.SuiteMath, root.SuiteUnits);
})(typeof self !== 'undefined' ? self : this, function (L, M, U) {
  'use strict';
  const { evaluate, show, plain, looksLikeMath } = M;
  /** { kind: 'convert' | 'math', title, value, extra, go } or null. `go` is the page that shows it in full. */
  function answer(text) {
    const s = String(text).trim();
    if (!s || s.length > 200) return null;
    const iso = /^\d{4}-\d{1,2}-\d{1,2}$/.test(s) ? s : '';
    if (iso) {
      try { const d = L.parseDate(iso, 'date'); return { kind: 'date', title: iso, value: L.WEEKDAYS[d.getUTCDay()], extra: '', go: { path: 'dates/day', params: { date: d.toISOString().slice(0, 10) } } }; } catch (e) { return null; }
    }
    const c = U.read(s);
    if (c && c.mismatch) return { kind: 'problem', title: `${c.mismatch[0]} cannot be turned into ${c.mismatch[1].toLowerCase()}.` };
    if (c) {
      try {
        const r = U.convert(c.q, c.x, c.from, c.to);
        return { kind: 'convert', title: c.typed || U.withUnit(L.fmtSmart(r.value, 6), r.from.sym), value: U.withUnit(U.headline(r.target.value), r.target.sym), extra: r.extras.map(e => e.value).filter(t => t !== c.typed).join(' · '),
          go: { path: 'convert/' + c.q, params: { v: c.typed || String(Number(c.x.toPrecision(12))), f: c.from, t: r.target.id } } };
      } catch (e) { if (e.name === 'InputError') return { kind: 'problem', title: e.message }; throw e; }
    }
    const math = s.replace(/^(?:what is|calculate|how much is)\s+/i, '').replace(/[?]+$/, '');
    if (looksLikeMath(math)) {
      try { const x = evaluate(math); return { kind: 'math', title: math.replace(/\s*=\s*$/, ''), value: show(x), extra: '', go: { path: 'calculator', params: { x: math.replace(/\s*=\s*$/, '') } } }; } catch (e) { if (e.name !== 'InputError') throw e; }
    }
    return null;
  }
  return { evaluate, show, plain, answer, looksLikeMath };
});
