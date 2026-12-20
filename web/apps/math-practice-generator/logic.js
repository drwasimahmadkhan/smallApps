(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'math-practice-generator', name: 'Math Practice Generator', tagline: 'Random arithmetic worksheets with answers',
    features: ['Addition, subtraction, multiplication, division or a mix', 'Choose how many questions and the number range', 'Subtraction without negative answers and division with whole answers, for young learners', 'Answer key on a separate part of the sheet', 'Worksheet number: the same number always gives the same sheet'] };

  const OPS = { add: '+', sub: '−', mul: '×', div: '÷', mixed: '' };
  const OP_LABELS = { add: 'Addition', sub: 'Subtraction', mul: 'Multiplication', div: 'Division', mixed: 'Mixed (all four)' };

  /** One question for op with operands from lo..hi. */
  function question(op, lo, hi, rand, allowNegative) {
    const pick = () => L.randInt(rand, lo, hi);
    if (op === 'mixed') op = ['add', 'sub', 'mul', 'div'][L.randInt(rand, 0, 3)];
    let a = pick(), b = pick(), ans;
    if (op === 'add') ans = a + b;
    else if (op === 'sub') { if (!allowNegative && b > a) [a, b] = [b, a]; ans = a - b; }
    else if (op === 'mul') ans = a * b;
    else {
      // Whole-number division: pick the divisor and the answer, then build the dividend.
      const nonZero = () => { let x; do { x = pick(); } while (x === 0); return x; };
      b = nonZero(); ans = pick(); a = b * ans;
    }
    return { a, b, op: OPS[op], ans };
  }

  function generate(op, count, lo, hi, seed, allowNegative) {
    const rand = L.rng(seed), seen = new Set(), out = [];
    while (out.length < count) {
      let q, tries = 0;
      do { q = question(op, lo, hi, rand, allowNegative); tries++; } while (seen.has(q.a + q.op + q.b) && tries < 30);
      seen.add(q.a + q.op + q.b); out.push(q);
    }
    return out;
  }

  const fmtN = n => (n < 0 ? '(' + L.fmt(n, 0) + ')' : L.fmt(n, 0));

  const spec = {
    inputs: [
      { id: 'op', label: 'Questions', type: 'select', value: 'add', options: Object.keys(OP_LABELS).map(k => ({ value: k, label: OP_LABELS[k] })) },
      { id: 'count', label: 'How many questions', type: 'number', value: '20' },
      { id: 'min', label: 'Smallest number', type: 'number', value: '1' },
      { id: 'max', label: 'Largest number', type: 'number', value: '20' },
      { id: 'negative', label: 'Allow negative answers in subtraction', type: 'checkbox', value: false },
      { id: 'seed', label: 'Worksheet number', type: 'number', value: '1', help: 'Change it for a new sheet; the same number always gives the same questions.' }
    ],
    compute(v) {
      const op = v.op || 'add';
      L.choice(OP_LABELS, op, 'kind of question');
      const count = L.num(v.count, 'How many questions', { integer: true, min: 1, max: 100 });
      const lo = L.num(v.min, 'Smallest number', { integer: true, min: -10000, max: 10000 });
      const hi = L.num(v.max, 'Largest number', { integer: true, min: -10000, max: 10000 });
      if (hi < lo) L.fail('The largest number must be at least the smallest number.');
      if ((op === 'div' || op === 'mixed') && lo === 0 && hi === 0) L.fail('Division needs a range with a number other than 0.');
      const seed = L.num(v.seed, 'Worksheet number', { integer: true, min: 1, max: 999999 });
      const allowNeg = v.negative === true || v.negative === 'true';
      const qs = generate(op, count, lo, hi, seed, allowNeg);
      const w = String(count).length;
      const lineQ = (q, i) => `${String(i + 1).padStart(w)})  ${fmtN(q.a)} ${q.op} ${fmtN(q.b)} = `;
      const text = `${OP_LABELS[op]} worksheet ${seed}   Name: ______________   Score: ____ / ${count}\n\n` +
        qs.map((q, i) => lineQ(q, i) + '______').join('\n') +
        '\n\n----- Answers -----\n' + qs.map((q, i) => lineQ(q, i) + L.fmt(q.ans, 0)).join('\n');
      return {
        items: [{ label: 'Questions', value: `${count} × ${OP_LABELS[op].toLowerCase()}` }, { label: 'Numbers from', value: `${L.fmt(lo, 0)} to ${L.fmt(hi, 0)}` }, { label: 'Worksheet number', value: String(seed) }],
        text,
        table: { caption: 'Answer key', columns: ['#', 'Question', 'Answer'], rows: qs.map((q, i) => [i + 1, `${fmtN(q.a)} ${q.op} ${fmtN(q.b)}`, L.fmt(q.ans, 0)]) },
        note: op === 'div' || op === 'mixed' ? 'Division questions always have whole-number answers: the divisor and the answer come from your range, so the number being divided can be bigger than the largest number.' : ''
      };
    }
  };
  return { meta, spec, generate, question };
});
