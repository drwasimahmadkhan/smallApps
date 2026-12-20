(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'kids-reward-chart', name: 'Kids Reward Chart', tagline: 'Stars and rewards for good habits',
    features: ['Stars per habit, counted each time it is done', 'Several children on one chart', 'Rewards each child can have now and how many stars to the next one', 'Keeps track of stars already spent']
  };

  function blank(x) { return x === undefined || x === null || String(x).trim() === ''; }

  /** "Ali 10, Hira: 5" -> Map(lower name -> stars). */
  function parseUsed(text, names) {
    const used = new Map();
    const parts = String(text || '').split(/[,;\n]+/).map(s => s.trim()).filter(Boolean);
    for (const p of parts) {
      const m = /^(.+?)(?:\s*[:=]\s*|\s+)([^\s:=]+)$/.exec(p);
      if (!m) L.fail(`Write stars used as a name and a number, like "Ali 10". "${p}" is not clear.`);
      const who = names.get(m[1].trim().toLowerCase());
      if (!who) L.fail(`"${m[1].trim()}" (stars used) is not in the children list.`);
      if (used.has(who)) L.fail(`${who} is listed twice in stars used.`);
      used.set(who, L.num(m[2], `stars used by ${who}`, { min: 0, max: 100000, integer: true }));
    }
    return used;
  }

  const spec = {
    inputs: [
      { id: 'children', label: 'Children (comma separated)', type: 'text', value: 'Ali, Hira', wide: true },
      { id: 'log', label: 'Good habits done', type: 'rows', rowName: 'habit', columns: [
        { id: 'child', label: 'Child', placeholder: 'Ali' },
        { id: 'habit', label: 'Habit', placeholder: 'Brushed teeth' },
        { id: 'stars', label: 'Stars each time', type: 'number', value: '1' },
        { id: 'times', label: 'Times done', type: 'number' }],
        value: [
          { child: 'Ali', habit: 'Brushed teeth', stars: '1', times: '14' },
          { child: 'Ali', habit: 'Finished homework', stars: '2', times: '5' },
          { child: 'Ali', habit: 'Read for 15 minutes', stars: '1', times: '6' },
          { child: 'Hira', habit: 'Brushed teeth', stars: '1', times: '12' },
          { child: 'Hira', habit: 'Tidied room', stars: '2', times: '4' },
          { child: 'Hira', habit: 'Helped lay the table', stars: '1', times: '7' }] },
      { id: 'rewards', label: 'Rewards', type: 'rows', rowName: 'reward', columns: [
        { id: 'name', label: 'Reward', placeholder: 'Ice cream' },
        { id: 'cost', label: 'Stars needed', type: 'number' }],
        value: [{ name: 'Ice cream', cost: '10' }, { name: 'Extra cartoon time', cost: '15' }, { name: 'Trip to the park', cost: '25' }, { name: 'New story book', cost: '40' }] },
      { id: 'used', label: 'Stars already spent on rewards (e.g. Ali 10, Hira 0)', type: 'text', value: 'Ali 10', wide: true }
    ],
    compute(v) {
      const kids = String(v.children || '').split(',').map(s => s.trim()).filter(Boolean);
      if (!kids.length) L.fail('Enter at least one child.');
      if (kids.length > 20) L.fail('Enter at most 20 children.');
      if (new Set(kids.map(k => k.toLowerCase())).size !== kids.length) L.fail('Each child needs a different name.');
      const names = new Map(kids.map(k => [k.toLowerCase(), k]));
      const earned = new Map(kids.map(k => [k, 0]));
      const habitStars = new Map();
      const rows = (v.log || []).filter(r => ['child', 'habit', 'times'].some(k => !blank(r[k])));
      if (rows.length > 1000) L.fail('Enter at most 1,000 habit rows.');
      rows.forEach((r, i) => {
        const n = i + 1;
        const who = names.get(String(r.child || '').trim().toLowerCase());
        if (!who) L.fail(`Habit row ${n}: "${String(r.child || '').trim()}" is not in the children list.`);
        const habit = String(r.habit || '').trim() || `Habit ${n}`;
        const stars = L.num(blank(r.stars) ? '1' : r.stars, `stars each time on habit row ${n}`, { min: 1, max: 100, integer: true });
        const times = L.num(blank(r.times) ? '0' : r.times, `times done on habit row ${n}`, { min: 0, max: 1000, integer: true });
        earned.set(who, earned.get(who) + stars * times);
        habitStars.set(habit, (habitStars.get(habit) || 0) + stars * times);
      });
      const rewards = (v.rewards || []).filter(r => !blank(r.name) || !blank(r.cost)).map((r, i) => {
        const name = String(r.name || '').trim() || `Reward ${i + 1}`;
        return { name, cost: L.num(r.cost, `stars needed for ${name}`, { min: 1, max: 100000, integer: true }) };
      }).sort((a, b) => a.cost - b.cost || a.name.localeCompare(b.name));
      if (!rewards.length) L.fail('Add at least one reward and how many stars it needs.');
      const used = parseUsed(v.used, names);
      const items = [], table = [], bars = [];
      for (const k of kids) {
        const e = earned.get(k), u = used.get(k) || 0;
        if (u > e) L.fail(`${k} has spent ${u} stars but has only earned ${e}. Please check stars spent.`);
        const bal = e - u;
        const can = rewards.filter(r => r.cost <= bal);
        const next = rewards.find(r => r.cost > bal);
        const nextText = next ? `${next.name} (${next.cost - bal} more star${next.cost - bal === 1 ? '' : 's'})` : 'Can have every reward';
        items.push({ label: k, value: `${bal} star${bal === 1 ? '' : 's'} to spend` + (can.length ? `; can have ${can[can.length - 1].name} now` : '') + `; next: ${nextText}` });
        table.push([k, String(e), String(u), String(bal), can.length ? can.map(r => r.name).join(', ') : 'Nothing yet', nextText]);
        bars.push({ label: k, value: bal, display: `${bal} ★` });
      }
      const top = [...habitStars].sort((a, b) => b[1] - a[1])[0];
      items.push({ label: 'Stars earned by everyone', value: String(L.sum([...earned.values()])) });
      items.push({ label: 'Habit that earned the most stars', value: top && top[1] > 0 ? `${top[0]} (${top[1]})` : '—' });
      return { items, bars, table: { caption: 'Star balance and rewards', columns: ['Child', 'Earned', 'Spent', 'Balance', 'Can have now', 'Next reward'], rows: table },
        note: 'When a child gets a reward, add its stars to "stars already spent". Your chart is kept only in this browser.' };
    }
  };
  return { meta, spec, parseUsed };
});
