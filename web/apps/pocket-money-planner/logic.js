(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'pocket-money-planner', name: 'Pocket Money Planner', tagline: 'Weekly allowance plan with saving goals for kids',
    features: ['Split each week\'s allowance into save, give (sadqa) and spend', 'Saving goals reached one after another, with the week and date for each', 'Counts money already saved', 'Yearly totals to talk through with your child']
  };

  const NUM_RE = /^[-+]?(\d[\d,]*\.?\d*|\.\d+)$/;
  function dec(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim();
    if (s !== '' && !NUM_RE.test(s)) L.fail(`Enter a valid number for ${label}.`);
    return L.num(s, label, opts);
  }
  const MAX_WEEKS = 52 * 20;

  /**
   * Plan in whole paisa (1/100) so rounding never hides a rupee.
   * The first allowance is given on `start`; allowance k (k = 1, 2, ...) on start + 7(k-1) days.
   * Goals are bought in order once savings cover them; savings then drop by the goal's cost.
   */
  function plan(o) {
    const allowC = Math.round(o.allowance * 100);
    const saveC = Math.round(allowC * o.savePct / 100);
    const giveC = Math.round(allowC * o.givePct / 100);
    const spendC = allowC - saveC - giveC;
    const haveC = Math.round(o.saved * 100);
    let cum = 0;
    const goals = o.goals.map(g => {
      cum += Math.round(g.cost * 100);
      let k;
      if (cum <= haveC) k = 0;
      else if (saveC === 0) k = Infinity;
      else k = Math.ceil((cum - haveC) / saveC);
      const ok = k <= MAX_WEEKS;
      return { name: g.name, cost: g.cost, week: k, date: !ok ? null : k === 0 ? o.start : L.addDays(o.start, 7 * (k - 1)), left: ok ? (haveC + k * saveC - cum) / 100 : null };
    });
    return { save: saveC / 100, give: giveC / 100, spend: spendC / 100, goals };
  }

  const spec = {
    inputs: [
      { id: 'allowance', label: 'Weekly allowance', type: 'number', value: '500' },
      { id: 'save', label: 'Save (% of allowance)', type: 'number', value: '40' },
      { id: 'give', label: 'Give / sadqa (% of allowance)', type: 'number', value: '10' },
      { id: 'saved', label: 'Already saved', type: 'number', value: '0' },
      { id: 'start', label: 'First allowance on', type: 'date', value: '2026-01-05' },
      { id: 'goals', label: 'Saving goals (in order)', type: 'rows', rowName: 'goal', columns: [
        { id: 'name', label: 'Goal', placeholder: 'Cycle' }, { id: 'cost', label: 'Cost', type: 'number' }],
        value: [{ name: 'Cycle', cost: '3000' }, { name: 'Cricket bat', cost: '2000' }] }
    ],
    compute(v) {
      const allowance = dec(v.allowance, 'Weekly allowance', { positive: true, max: 1e7 });
      const savePct = dec(v.save === '' ? '0' : v.save, 'Save percent', { min: 0, max: 100 });
      const givePct = dec(v.give === '' ? '0' : v.give, 'Give percent', { min: 0, max: 100 });
      if (savePct + givePct > 100) L.fail('Save and give together cannot be more than 100% of the allowance.');
      const saved = dec(v.saved === '' ? '0' : v.saved, 'Already saved', { min: 0, max: 1e9 });
      const start = L.parseDate(v.start, 'First allowance date');
      const rows = (v.goals || []).filter(g => String(g.name || '').trim() !== '' || String(g.cost === undefined ? '' : g.cost).trim() !== '');
      if (rows.length > 50) L.fail('Enter at most 50 goals.');
      const goals = rows.map((g, i) => {
        const name = String(g.name || '').trim() || `Goal ${i + 1}`;
        return { name, cost: dec(g.cost, `${name} cost`, { positive: true, max: 1e9 }) };
      });
      const p = plan({ allowance, savePct, givePct, saved, start, goals });
      const items = [
        { label: 'Save each week', value: L.fmtSmart(p.save, 2) },
        { label: 'Give / sadqa each week', value: L.fmtSmart(p.give, 2) },
        { label: 'Spend each week', value: L.fmtSmart(p.spend, 2) },
        { label: 'In a year (52 weeks)', value: `save ${L.fmtSmart(p.save * 52, 2)}, give ${L.fmtSmart(p.give * 52, 2)}, spend ${L.fmtSmart(p.spend * 52, 2)}` }
      ];
      if (goals.length) {
        const last = p.goals[p.goals.length - 1];
        items.splice(1, 0, { label: 'All goals reached', value: last.date ? `${L.longDate(last.date)} (week ${last.week || 'now'})` : p.save === 0 ? 'Never: saving is 0%' : 'More than 20 years away' });
      }
      return {
        items,
        table: goals.length ? {
          caption: 'Goals, bought one after another from savings',
          columns: ['Goal', 'Cost', 'Reached on allowance week', 'Date', 'Savings left after buying'],
          rows: p.goals.map(g => [g.name, L.fmtSmart(g.cost, 2), g.week === 0 ? 'Already saved' : g.date ? String(g.week) : '—', g.date ? L.formatDate(g.date) : (p.save === 0 ? 'never at 0% saving' : 'over 20 years'), g.left === null ? '—' : L.fmtSmart(g.left, 2)])
        } : undefined,
        note: goals.length ? undefined : 'Add a saving goal to see when your child can buy it.'
      };
    }
  };
  return { meta, spec, plan };
});
