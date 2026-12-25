// Instant answers for the search box: a conversion or a sum typed the way people say it.
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'), slug => require('../../apps/' + slug + '/logic.js'), require('./units.js'));
  else root.SuiteAnswer = factory(root.SmallLib, slug => root.SmallApps[slug], root.SuiteUnits);
})(typeof self !== 'undefined' ? self : this, function (L, app, U) {
  'use strict';
  const sci = () => app('scientific-calculator');
  const GROUPED = /(^|[^\d.,])(\d{1,3}(?:,\d{2,3})*,\d{3})(?![\d,])/g;

  function balanced(s) { let d = 0; for (const c of s) { if (c === '(') d++; if (c === ')' && --d < 0) return false; } return d === 0; }

  /**
   * Works out an expression the way a pocket calculator and a shopkeeper do: 2500 + 10% is 2750, 20% off 5000 is 4000,
   * 15% of 2,400 is 360. Everything else goes to the scientific calculator (trig, powers, roots, factorials).
   */
  function evaluate(text, deg) {
    let s = String(text).trim().replace(/[−–]/g, '-').replace(/[×✕]/g, '*').replace(/÷/g, '/').replace(/=\s*$/, '').trim();
    // 1,250 is a grouped number, but in max(1,250) the comma separates two values.
    if (!/[a-z]\w*\s*\(/i.test(s)) s = s.replace(GROUPED, (m, before, n) => before + n.replace(/,/g, ''));
    let m = /^(.+?)\s*%\s*off\s+(.+)$/i.exec(s);
    if (m) return evaluate(m[2], deg) * (1 - evaluate(m[1], deg) / 100);
    m = /^(.+?)\s*%\s*of\s+(.+)$/i.exec(s);
    if (m && balanced(m[1]) && balanced(m[2])) return evaluate(m[1], deg) / 100 * evaluate(m[2], deg);
    m = /^(.*[\w).%!])\s*([+-])\s*(\d+(?:\.\d+)?|\.\d+)\s*%$/.exec(s);
    if (m && balanced(m[1])) {
      const base = evaluate(m[1], deg), part = base * Number(m[3]) / 100;
      return m[2] === '+' ? base + part : base - part;
    }
    return sci().evaluate(s, { deg: deg !== false });
  }
  /** A result as shown (grouped, 12 figures) and as typed back into the calculator (plain digits). */
  const show = x => sci().fmtNum(x, 12);
  const plain = x => String(Number(x.toPrecision(14)));

  /** True for text that is a sum rather than a word: it needs a digit or constant, and an operator, function or percent. */
  function looksLikeMath(s) { return /\d|\bpi\b/i.test(s) && (/[+*/^%!√×÷−()]|\d\s*-\s*[\d(.]/.test(s)); }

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
