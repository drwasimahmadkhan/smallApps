(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'attendance-percentage-calculator', name: 'Attendance Percentage Calculator', tagline: 'Classes needed to reach required attendance',
    features: ['Current attendance percentage', 'Classes to attend in a row to reach 75% (or any requirement)', 'How many classes you can still miss safely', 'With the classes left this term: how many you must attend and the best you can reach'] };

  // Percentages are handled in hundredths (75.5% = 7550 of 10000) so every comparison is exact.
  function scaled(pct) { return Math.round(pct * 100); }

  /** Smallest number of further classes, all attended, that brings attended/held up to pct. Infinity if impossible. */
  function toReach(held, attended, pct) {
    const R = scaled(pct);
    const need = R * held - 10000 * attended;
    if (need <= 0) return 0;
    if (R >= 10000) return Infinity;
    return Math.ceil(need / (10000 - R));
  }

  /** Largest number of further classes that can be missed while attended/held stays at or above pct. */
  function canMiss(held, attended, pct) {
    const R = scaled(pct);
    const spare = 10000 * attended - R * held;
    return spare <= 0 ? 0 : Math.floor(spare / R);
  }

  /** With `left` classes still to come: how many of them must be attended (may exceed left). */
  function mustAttend(held, attended, left, pct) {
    const R = scaled(pct);
    return Math.max(0, Math.ceil((R * (held + left) - 10000 * attended) / 10000));
  }

  function plural(n, word) { return L.fmt(n, 0) + ' ' + word + (n === 1 ? '' : 'es'); }

  const spec = {
    inputs: [
      { id: 'held', label: 'Classes held so far', type: 'number', value: '40' },
      { id: 'attended', label: 'Classes you attended', type: 'number', value: '26' },
      { id: 'required', label: 'Required attendance (%)', type: 'number', value: '75', help: 'Many universities and boards require 75% to sit the exam; check your own rule.' },
      { id: 'left', label: 'Classes left this term (optional)', type: 'number', value: '20' }
    ],
    compute(v) {
      const held = L.num(v.held, 'Classes held', { integer: true, min: 0, max: 10000 });
      const attended = L.num(v.attended, 'Classes attended', { integer: true, min: 0, max: 10000 });
      if (attended > held) L.fail('Classes attended cannot be more than classes held.');
      const pct = L.num(v.required, 'Required attendance', { positive: true, max: 100 });
      if (scaled(pct) !== pct * 100 && Math.abs(scaled(pct) - pct * 100) > 1e-6) L.fail('Required attendance can have at most 2 decimal places.');
      const leftText = v.left === undefined || v.left === null ? '' : String(v.left).trim();
      const left = leftText === '' ? null : L.num(leftText, 'Classes left', { integer: true, min: 0, max: 10000 });
      if (held === 0 && left === null) L.fail('No classes have been held yet. Enter the classes left this term to plan ahead.');
      const cur = held ? attended / held * 100 : null;
      const ok = scaled(pct) * held <= 10000 * attended;
      const items = [{ label: 'Current attendance', value: cur === null ? 'No classes yet' : L.pct(cur, 2) + ` (${attended} of ${held})` }];
      if (held > 0) {
        if (ok) {
          const miss = canMiss(held, attended, pct);
          items.push({ label: 'Status', value: 'At or above ' + L.fmtSmart(pct, 2) + '%' });
          items.push({ label: 'You can miss in a row', value: plural(miss, 'class') + ' and stay at ' + L.fmtSmart(pct, 2) + '% or more' });
        } else {
          const n = toReach(held, attended, pct);
          items.push({ label: 'Status', value: 'Below ' + L.fmtSmart(pct, 2) + '%' });
          items.push({ label: 'Attend in a row to reach ' + L.fmtSmart(pct, 2) + '%', value: n === Infinity ? 'Not possible: you have already missed a class' : plural(n, 'class') + ` (then ${L.pct((attended + n) / (held + n) * 100, 2)})` });
        }
      }
      if (left !== null) {
        const need = mustAttend(held, attended, left, pct), endHeld = held + left;
        if (endHeld === 0) L.fail('Enter at least one class held or left.');
        const best = (attended + left) / endHeld * 100;
        items.push({ label: `Of the ${L.fmt(left, 0)} classes left, attend at least`, value: need > left ? `Not enough classes left: even attending all ${L.fmt(left, 0)} ends at ${L.pct(best, 2)}` : L.fmt(need, 0) + ` (you can miss ${L.fmt(left - need, 0)})` });
        items.push({ label: 'Best possible by the end of term', value: L.pct(best, 2) });
      }
      return {
        items,
        bars: [{ label: 'Current', value: cur === null ? 0 : cur, max: 100, display: cur === null ? '—' : L.pct(cur, 1) }, { label: 'Required', value: pct, max: 100, display: L.pct(pct, 1) }],
        note: 'Classes are counted as whole sessions. A lab or double period that counts twice should be entered as two classes.'
      };
    }
  };
  return { meta, spec, toReach, canMiss, mustAttend };
});
