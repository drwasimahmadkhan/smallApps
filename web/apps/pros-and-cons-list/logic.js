(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'pros-and-cons-list', name: 'Pros and Cons List', tagline: 'Weigh a decision with scored pros and cons',
    features: ['Score each pro and con from 1 to 10 for how much it matters', 'Totals, net score and the share of weight on each side', 'A verdict with a "close call" margin you choose', 'Strongest pro and con, and the list sorted by weight'] };

  const blank = x => x === undefined || x === null || String(x).trim() === '';
  const INT = /^\s*\d+\s*$/;
  function weight(value, label) {
    if (blank(value)) L.fail(`Enter a weight from 1 to 10 for ${label}.`);
    if (!INT.test(String(value))) L.fail(`Weight for ${label} must be a whole number from 1 to 10.`);
    return L.num(value, `Weight for ${label}`, { min: 1, max: 10, integer: true });
  }

  /** items: [{side:'pro'|'con', text, weight}] -> totals and verdict. margin is a percentage of all weight. */
  function weigh(items, margin) {
    const pros = items.filter(i => i.side === 'pro'), cons = items.filter(i => i.side === 'con');
    const p = pros.reduce((a, i) => a + i.weight, 0), c = cons.reduce((a, i) => a + i.weight, 0);
    const total = p + c;
    const lead = total ? (p - c) / total * 100 : 0; // points of the total weight by which pros beat cons
    let verdict;
    if (!pros.length || !cons.length) verdict = !pros.length ? 'Only cons listed: leans no' : 'Only pros listed: leans yes';
    else if (Math.abs(lead) <= margin + 1e-9) verdict = 'Close call';
    else verdict = lead > 0 ? 'Leans yes (pros outweigh cons)' : 'Leans no (cons outweigh pros)';
    return { pros: p, cons: c, total, net: p - c, proShare: total ? p / total * 100 : 0, lead, verdict };
  }

  const spec = {
    inputs: [
      { id: 'decision', label: 'Decision', type: 'text', value: 'Take the job offer in Lahore', wide: true },
      { id: 'items', label: 'Pros and cons', type: 'rows', rowName: 'point', wide: true, columns: [
        { id: 'side', label: 'Side', type: 'select', options: [{ value: 'pro', label: 'Pro' }, { value: 'con', label: 'Con' }], value: 'pro' },
        { id: 'text', label: 'Point', placeholder: 'Higher salary' },
        { id: 'weight', label: 'Weight 1 to 10', type: 'number', placeholder: '5' }],
        value: [
          { side: 'pro', text: 'Higher salary', weight: '8' }, { side: 'pro', text: 'Better career growth', weight: '5' }, { side: 'pro', text: 'Bigger city', weight: '3' },
          { side: 'con', text: 'Away from family', weight: '7' }, { side: 'con', text: 'Higher rent', weight: '4' }] },
      { id: 'margin', label: 'Call it close if pros and cons are within (% of total weight)', type: 'number', value: '10' }
    ],
    compute(v) {
      const rows = (v.items || []).map((r, i) => Object.assign({ row: i + 1 }, r)).filter(r => !blank(r.text) || !blank(r.weight));
      if (!rows.length) L.fail('Add at least one pro or con.');
      if (rows.length > 100) L.fail('Use at most 100 points.');
      const items = rows.map(r => {
        const side = String(r.side || 'pro');
        if (side !== 'pro' && side !== 'con') L.fail(`Row ${r.row}: choose Pro or Con.`);
        const text = blank(r.text) ? `point ${r.row}` : String(r.text).trim();
        return { side, text, weight: weight(r.weight, `row ${r.row} (${text})`), row: r.row };
      });
      const ms = String(v.margin === undefined || v.margin === null ? '' : v.margin).trim();
      if (ms !== '' && !/^\d*\.?\d*$/.test(ms)) L.fail('Enter a valid number for the close-call margin (like 10).');
      const margin = ms === '' ? 0 : L.num(ms, 'Close-call margin', { min: 0, max: 50 });
      const w = weigh(items, margin);
      const best = side => items.filter(i => i.side === side).sort((a, b) => b.weight - a.weight || a.row - b.row)[0];
      const bp = best('pro'), bc = best('con');
      const title = blank(v.decision) ? 'Decision' : String(v.decision).trim();
      const sorted = items.slice().sort((a, b) => b.weight - a.weight || a.row - b.row);
      return {
        items: [
          { label: 'Verdict', value: w.verdict },
          { label: 'Pros total', value: `${w.pros} from ${items.filter(i => i.side === 'pro').length} point(s)` },
          { label: 'Cons total', value: `${w.cons} from ${items.filter(i => i.side === 'con').length} point(s)` },
          { label: 'Net score (pros minus cons)', value: (w.net > 0 ? '+' : '') + w.net },
          { label: 'Share of weight on the pro side', value: L.pct(w.proShare, 1) },
          { label: 'Strongest pro', value: bp ? `${bp.text} (${bp.weight})` : 'None listed' },
          { label: 'Strongest con', value: bc ? `${bc.text} (${bc.weight})` : 'None listed' }
        ],
        bars: [{ label: 'Pros', value: w.pros, display: String(w.pros) }, { label: 'Cons', value: w.cons, display: String(w.cons) }],
        table: { caption: title, columns: ['Side', 'Point', 'Weight'], rows: sorted.map(i => [i.side === 'pro' ? 'Pro' : 'Con', i.text, i.weight]) },
        note: `"Close call" means the gap between the two sides is no more than ${L.fmtSmart(margin, 2)}% of all the weight. The score only adds up what you put in: if one point would settle it on its own, give it a 10 and think about it first.`
      };
    }
  };
  return { meta, spec, weigh };
});
