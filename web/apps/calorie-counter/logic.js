(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'calorie-counter', name: 'Calorie Counter', tagline: 'Log foods and calories per day',
    features: ['Log each food with servings and calories; kept in this browser only', 'Leave calories blank for common foods (roti, rice, daal, egg, banana and more) to use a typical value',
      'Total, remaining and over-goal for any day', 'Daily totals and average across your log'] };

  // Typical values per serving (USDA FoodData Central and common Pakistani portion sizes). Approximate: home recipes vary.
  const FOODS = {
    'roti': [120, '1 medium chapati, about 40 g'], 'chapati': [120, '1 medium, about 40 g'], 'paratha': [260, '1 plain, with oil'], 'naan': [262, '1 piece, about 90 g'],
    'rice': [205, '1 cup cooked white rice'], 'daal': [230, '1 cup cooked lentils, no tarka'], 'boiled egg': [78, '1 large'], 'egg': [78, '1 large, boiled'],
    'fried egg': [90, '1 large'], 'chicken breast': [165, '100 g cooked, no skin'], 'milk': [149, '1 cup whole milk'], 'yoghurt': [149, '1 cup whole-milk yoghurt'],
    'banana': [105, '1 medium'], 'apple': [95, '1 medium'], 'orange': [62, '1 medium'], 'date': [66, '1 medjool date'], 'sugar': [16, '1 teaspoon'],
    'oil': [120, '1 tablespoon'], 'ghee': [112, '1 tablespoon'], 'butter': [102, '1 tablespoon']
  };

  const spec = {
    inputs: [
      { id: 'rows', label: 'Food log', type: 'rows', rowName: 'food', wide: true, columns: [
        { id: 'date', label: 'Date', type: 'date' }, { id: 'food', label: 'Food', placeholder: 'roti' },
        { id: 'qty', label: 'Servings', type: 'number', value: '1' }, { id: 'kcal', label: 'kcal per serving (blank = typical)', type: 'number' }],
        value: [{ date: '2026-12-10', food: 'Paratha', qty: '1', kcal: '' }, { date: '2026-12-10', food: 'Egg', qty: '2', kcal: '' },
          { date: '2026-12-10', food: 'Chicken karahi', qty: '1', kcal: '450' }, { date: '2026-12-10', food: 'Roti', qty: '2', kcal: '' }] },
      { id: 'goal', label: 'Daily calorie goal (kcal)', type: 'number', value: '2000' },
      { id: 'day', label: 'Day to show (blank = latest in the log)', type: 'date', value: '' }
    ],
    compute(v) {
      const goal = L.num(v.goal, 'Daily calorie goal', { min: 500, max: 10000 });
      const blank = x => String(x === undefined || x === null ? '' : x).trim() === '';
      const log = [];
      (v.rows || []).forEach((r, i) => {
        const n = i + 1;
        if (blank(r.food) && blank(r.kcal)) return;
        const date = L.parseDate(r.date, `the date on row ${n}`, { minYear: 2000, maxYear: 2200 });
        const food = String(r.food || '').trim();
        if (!food) L.fail(`Row ${n}: enter what you ate.`);
        const qty = blank(r.qty) ? 1 : L.num(r.qty, `the servings on row ${n}`, { positive: true, max: 50 });
        let kcal, typical = '';
        if (blank(r.kcal)) {
          const hit = L.own(FOODS, food.toLowerCase().replace(/s$/, '')) || L.own(FOODS, food.toLowerCase());
          if (!hit) L.fail(`Row ${n}: enter the calories for "${food}". Typical values are built in only for: ${Object.keys(FOODS).join(', ')}.`);
          kcal = hit[0]; typical = hit[1];
        } else kcal = L.num(r.kcal, `the calories on row ${n}`, { min: 0, max: 5000 });
        log.push({ date: L.formatDate(date), food, qty, kcal, typical, total: qty * kcal });
      });
      if (!log.length) L.fail('Add at least one food with a date.');
      const totals = new Map();
      log.forEach(e => totals.set(e.date, (totals.get(e.date) || 0) + e.total));
      const dates = [...totals.keys()].sort();
      const day = blank(v.day) ? dates[dates.length - 1] : L.formatDate(L.parseDate(v.day, 'Day to show'));
      const eaten = totals.get(day) || 0;
      const left = goal - eaten;
      const avg = L.sum([...totals.values()]) / totals.size;
      const within = dates.filter(d => totals.get(d) <= goal).length;
      const today = log.filter(e => e.date === day);
      return {
        items: [
          { label: `Eaten on ${day}`, value: L.fmt(eaten, 0) + ' kcal', highlight: true },
          { label: left >= 0 ? 'Left for the day' : 'Over the goal by', value: L.fmt(Math.abs(left), 0) + ' kcal' },
          { label: 'Share of goal', value: L.pct(eaten / goal * 100, 0) },
          { label: `Average over ${dates.length} logged day${dates.length === 1 ? '' : 's'}`, value: L.fmt(avg, 0) + ' kcal' },
          { label: 'Days at or under goal', value: `${within} of ${dates.length}` }
        ],
        table: { caption: `Foods on ${day}`, columns: ['Food', 'Servings', 'kcal each', 'kcal'],
          rows: today.length ? today.map(e => [e.food + (e.typical ? ` (typical: ${e.typical})` : ''), L.fmtSmart(e.qty, 2), L.fmt(e.kcal, 0), L.fmt(e.total, 0)]) : [['Nothing logged on this day', '', '', '0']] },
        bars: dates.slice(-14).map(d => ({ label: d.slice(5), value: totals.get(d), display: L.fmt(totals.get(d), 0) })),
        text: dates.map(d => `${d}  ${L.fmt(totals.get(d), 0).padStart(6)} kcal  ${totals.get(d) > goal ? 'over' : 'ok'}`).join('\n'),
        note: 'Built-in values are typical portions and only a guide: home cooking with more oil or ghee can add a lot. For a daily goal that suits you, see the BMR and calorie calculator.'
      };
    }
  };
  return { meta, spec, FOODS };
});
