(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'moving-checklist', name: 'Moving Checklist', tagline: 'Tasks before and after moving house',
    features: ['About 30 tasks from 8 weeks before to a month after moving day, each with its own date',
      'Only the tasks that fit you: renting, children changing school, a car, pets, a move to another city',
      'Mark tasks done by number (like 1, 2, 5-8) and see what is overdue, due this week and next',
      'Local touches: packers and movers, Mazda or Shehzore truck, meter readings, tenant registration, CNIC address',
      'Download the list as CSV or copy it as text']
  };

  // n: fixed task number (stays the same whatever options are ticked), d: days from moving day, when: option it needs.
  const TASKS = [
    { n: 1, d: -56, t: 'Set a moving budget and decide: packers and movers, or do it yourself' },
    { n: 2, d: -49, t: 'Get quotes from 2 or 3 packers and movers; ask what is insured and what costs extra (lift, floors, packing)' },
    { n: 3, d: -42, t: 'Give the landlord written notice (check the notice period in your rent agreement)', when: 'renting' },
    { n: 4, d: -42, t: 'Ask the school for a leaving certificate and records; apply to the new school', when: 'kids' },
    { n: 5, d: -35, t: 'Sort belongings: sell, give away or throw out what you will not move' },
    { n: 6, d: -28, t: 'Book the movers or truck (Mazda, Shehzore); get the date, price and what is included in writing' },
    { n: 7, d: -28, t: 'Collect boxes, tape, bubble wrap and markers' },
    { n: 8, d: -21, t: 'Check electricity, gas and water at the new home: connection, meter and no unpaid old bills' },
    { n: 9, d: -21, t: 'Ask your internet or cable provider to shift or close the connection' },
    { n: 10, d: -21, t: 'Plan the trip to the new city: tickets or route, where to stay the first night', when: 'newCity' },
    { n: 11, d: -14, t: 'Start packing the rooms you use least; label each box with its room and contents' },
    { n: 12, d: -14, t: 'Plan how pets will travel and find a vet near the new home', when: 'pets' },
    { n: 13, d: -14, t: 'Plan moving the car (drive it or book a carrier); keep the registration book and token tax papers with you', when: 'car' },
    { n: 14, d: -10, t: 'Update your address with your bank, employer, mobile network and regular deliveries' },
    { n: 15, d: -7, t: 'Ask for final bills or disconnection at the old home (electricity, gas, water, internet)' },
    { n: 16, d: -7, t: 'Confirm the movers: time, both addresses, a location pin and a phone number' },
    { n: 17, d: -3, t: 'Pack an essentials bag: documents, medicines, chargers, clothes, toiletries, kettle and cups' },
    { n: 18, d: -2, t: 'Empty, defrost and clean the fridge; drain the washing machine' },
    { n: 19, d: -1, t: 'Keep cash, jewellery and important documents with you, not on the truck' },
    { n: 20, d: 0, t: 'Photograph the meter readings at the old and new home' },
    { n: 21, d: 0, t: 'Hand over the keys; photograph the old home and agree the security deposit return in writing', when: 'renting' },
    { n: 22, d: 0, t: 'Count the boxes and check for damage before the movers leave' },
    { n: 23, d: 1, t: 'Check the new home: locks (change them if you can), water tank, gas leaks, switches and fans' },
    { n: 24, d: 3, t: 'Make sure the tenancy is registered with the local police where required (in Punjab and Islamabad the landlord must register tenants)', when: 'renting' },
    { n: 25, d: 7, t: 'Unpack the kitchen and bedrooms first' },
    { n: 26, d: 7, t: 'Save the numbers of the nearest hospital, pharmacy and police station' },
    { n: 27, d: 7, t: 'Settle the children at the new school; give them the new address and emergency contacts', when: 'kids' },
    { n: 28, d: 14, t: 'Update the present address on your CNIC at NADRA if you want it on your card', when: 'newCity' },
    { n: 29, d: 14, t: 'Check the first bills at the new home are in your name and the readings match your photos' },
    { n: 30, d: 30, t: 'Follow up on the security deposit from the old landlord', when: 'renting' }
  ];
  const OPTIONS = { renting: 'Renting (old or new home)', kids: 'Children changing school', car: 'Moving a car', pets: 'Pets', newCity: 'Moving to another city' };

  function whenText(d) {
    if (d === 0) return 'Moving day';
    const a = Math.abs(d), side = d < 0 ? 'before' : 'after';
    if (a % 7 === 0) return `${a / 7} week${a === 7 ? '' : 's'} ${side}`;
    return `${a} day${a === 1 ? '' : 's'} ${side}`;
  }

  /** "1, 3, 5-8" -> Set of task numbers. */
  function doneSet(text) {
    const out = new Set();
    const s = String(text || '').trim();
    if (!s) return out;
    for (const part of s.split(/[,\s]+/).filter(Boolean)) {
      const m = /^(\d+)(?:-(\d+))?$/.exec(part);
      if (!m) L.fail(`"${part}" in the done list is not a task number. Use numbers like 1, 4, 6-9.`);
      const a = +m[1], b = m[2] ? +m[2] : a;
      if (b < a) L.fail(`"${part}" in the done list runs backwards. Write it as ${b}-${a}.`);
      if (a < 1 || b > TASKS.length) L.fail(`Task numbers go from 1 to ${TASKS.length}; "${part}" is outside that.`);
      for (let i = a; i <= b; i++) out.add(i);
    }
    return out;
  }

  const spec = {
    inputs: [
      { id: 'move', label: 'Moving day', type: 'date', value: () => L.formatDate(L.addDays(L.parseDate(L.todayISO()), 30)) },
      { id: 'today', label: 'Today', type: 'date', value: () => L.todayISO() },
      { id: 'renting', label: OPTIONS.renting, type: 'checkbox', value: true },
      { id: 'kids', label: OPTIONS.kids, type: 'checkbox', value: false },
      { id: 'car', label: OPTIONS.car, type: 'checkbox', value: false },
      { id: 'pets', label: OPTIONS.pets, type: 'checkbox', value: false },
      { id: 'newCity', label: OPTIONS.newCity, type: 'checkbox', value: false },
      { id: 'done', label: 'Tasks done (numbers, like 1, 2, 5-8)', type: 'text', value: '', wide: true }
    ],
    compute(v) {
      const move = L.parseDate(v.move, 'moving day', { minYear: 1900, maxYear: 2200 });
      const today = L.parseDate(v.today, 'today', { minYear: 1900, maxYear: 2200 });
      const away = L.daysBetween(today, move);
      if (away > 730) L.fail('Moving day is more than 2 years away. Choose a date within 2 years.');
      if (away < -365) L.fail('Moving day was more than a year ago. Choose a later moving day.');
      const done = doneSet(v.done);
      const list = TASKS.filter(t => !t.when || v[t.when]).map(t => {
        const date = L.addDays(move, t.d);
        const left = L.daysBetween(today, date);
        const status = done.has(t.n) ? 'Done' : left < 0 ? 'Overdue' : left <= 6 ? 'This week' : 'Later';
        return Object.assign({}, t, { date, left, status });
      });
      const count = s => list.filter(t => t.status === s).length;
      const open = list.filter(t => t.status !== 'Done');
      const next = open[0];
      const moveText = away > 0 ? `in ${away} day${away === 1 ? '' : 's'} (${L.longDate(move)})` : away === 0 ? `today (${L.longDate(move)})` : `${-away} day${away === -1 ? '' : 's'} ago (${L.longDate(move)})`;
      const nextText = next ? `#${next.n} ${next.t} (${next.status === 'Overdue' ? 'overdue since ' : 'by '}${L.longDate(next.date)})` : 'Nothing left. Enjoy your new home!';
      return {
        items: [
          { label: 'Moving day', value: moveText },
          { label: 'Done', value: `${count('Done')} of ${list.length} tasks` },
          { label: 'Overdue', value: String(count('Overdue')) },
          { label: 'Due this week', value: String(count('This week')) },
          { label: 'Next task', value: nextText }
        ],
        bars: [{ label: 'Progress', value: count('Done'), max: list.length, display: `${Math.round(count('Done') / list.length * 100)}%` }],
        table: {
          caption: 'Your moving checklist',
          columns: ['#', 'When', 'Date', 'Task', 'Status'],
          rows: list.map(t => [t.n, whenText(t.d), L.formatDate(t.date), t.t, t.status])
        },
        text: list.map(t => `[${t.status === 'Done' ? 'x' : ' '}] ${t.n}. ${L.formatDate(t.date)}  ${t.t}`).join('\n'),
        filename: `moving-checklist-${L.formatDate(move)}.txt`,
        note: 'Tick the options that fit you; task numbers stay the same, so your done list still works. Rules such as tenant registration differ by city: check locally.'
      };
    }
  };
  return { meta, spec, TASKS, whenText, doneSet };
});
