// Sums the way people type them, for the search box and the calculator of a suite. Needs the scientific-calculator app.
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(slug => require('../apps/' + slug + '/logic.js'));
  else root.SuiteMath = factory(slug => root.SmallApps[slug]);
})(typeof self !== 'undefined' ? self : this, function (app) {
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
  return { evaluate, show, plain, looksLikeMath };
});
