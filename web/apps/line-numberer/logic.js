(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'line-numberer', name: 'Line Numberer', tagline: 'Add line numbers to any text',
    features: ['Choose start number and step', 'Separators like ". " or ") " or a tab', 'Pad numbers so text lines up', 'Skip blank lines option'] };
  function number(text, o) {
    const ls = L.lines(String(text).replace(/\n$/, ''));
    const count = o.skipBlank ? ls.filter(l => l.trim()).length : ls.length;
    const last = o.start + (count - 1) * o.step;
    // The widest label is at one end of the sequence; a minus sign counts towards the width.
    const width = o.pad ? Math.max(String(o.start).length, String(last).length) : 0;
    let n = o.start;
    return ls.map(l => {
      if (o.skipBlank && !l.trim()) return l;
      const s = String(n).padStart(width, o.padChar || ' ');
      n += o.step;
      return s + o.sep + l;
    }).join('\n');
  }
  const SEPS = { dot: '. ', paren: ') ', colon: ': ', tab: '\t', space: ' ', pipe: ' | ' };
  const spec = {
    inputs: [
      { id: 'text', label: 'Text', type: 'textarea', value: 'Buy milk\nCall the bank\n\nPay electricity bill' },
      { id: 'start', label: 'Start at', type: 'number', value: '1' },
      { id: 'step', label: 'Step', type: 'number', value: '1' },
      { id: 'sep', label: 'After the number', type: 'select', value: 'dot', options: [{ value: 'dot', label: '1. ' }, { value: 'paren', label: '1) ' }, { value: 'colon', label: '1: ' }, { value: 'pipe', label: '1 | ' }, { value: 'tab', label: 'Tab' }, { value: 'space', label: 'Space' }] },
      { id: 'pad', label: 'Line up numbers (pad with spaces)', type: 'checkbox', value: true },
      { id: 'skipBlank', label: 'Do not number blank lines', type: 'checkbox', value: true }
    ],
    compute(v) {
      if (!String(v.text === undefined || v.text === null ? '' : v.text).trim()) L.fail('Paste some text.');
      if (L.lines(v.text).length > 200000) L.fail('That is more than 200,000 lines: number it in parts.');
      const o = { start: L.num(v.start, 'Start', { integer: true, min: -1e9, max: 1e9 }), step: L.num(v.step, 'Step', { integer: true, min: -1e6, max: 1e6 }), sep: L.choice(SEPS, v.sep === undefined || v.sep === '' ? 'dot' : v.sep, 'separator'), pad: v.pad, skipBlank: v.skipBlank };
      if (o.step === 0) L.fail('Step cannot be 0.');
      const out = number(v.text, o);
      const numbered = L.lines(String(v.text).replace(/\n$/, '')).filter(l => !o.skipBlank || l.trim()).length;
      return { items: [{ label: 'Lines', value: String(L.lines(out).length) }, { label: 'Numbered', value: String(numbered) }, { label: 'Last number', value: String(o.start + (numbered - 1) * o.step) }], text: out, filename: 'numbered.txt' };
    }
  };
  return { meta, spec, number };
});
