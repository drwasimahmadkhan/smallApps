// Instant answers for the Family Organiser: "girl names meaning light", "iron 2 dots", "birthday 1990-12-25",
// "secret santa Ali, Sara, Bilal", "rent receipt 45000", "3000 watts in amps", "recipe karahi".
// Each answer comes from the tested compute of the single app that does it.
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/suite-core.js'), slug => require('../../apps/' + slug + '/logic.js'));
  else root.SuiteAnswer = factory(root.SuiteCore, slug => root.SmallApps[slug]);
})(typeof self !== 'undefined' ? self : this, function (Core, app) {
  'use strict';
  /** The app's result for its own defaults with `v` over them. */
  const run = (slug, v) => app(slug).spec.compute(Object.assign(Core.defaults(app(slug).spec.inputs), v));
  const item = (r, re) => { const i = r.items.find(x => re.test(x.label)); return i ? String(i.value) : ''; };
  const say = (title, value, extra, path, params) => ({ kind: 'text', title, value, extra: extra || '', go: path ? { path, params } : null });
  const MONTHS = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'];
  const pad = n => String(n).padStart(2, '0');
  /** "1990-12-25", "25/12/1990", "25 dec 1990", "12-25" or "25 december" as the birthday list takes it: YYYY-MM-DD or MM-DD. */
  function birthday(s) {
    let m = /^(\d{4})-(\d{1,2})-(\d{1,2})$/.exec(s);
    if (m) return `${m[1]}-${pad(m[2])}-${pad(m[3])}`;
    if ((m = /^(\d{1,2})[/.](\d{1,2})[/.](\d{4})$/.exec(s))) return `${m[3]}-${pad(m[2])}-${pad(m[1])}`; // day first, as in Pakistan
    if ((m = /^(\d{1,2})\s+([a-z]{3,9})\.?(?:,?\s+(\d{4}))?$/i.exec(s)) || (m = /^([a-z]{3,9})\.?\s+(\d{1,2})(?:,?\s+(\d{4}))?$/i.exec(s))) {
      const [day, word] = /^\d/.test(m[1]) ? [m[1], m[2]] : [m[2], m[1]], month = MONTHS.indexOf(word.slice(0, 3).toLowerCase());
      if (month < 0) return null;
      return (m[3] ? m[3] + '-' : '') + pad(month + 1) + '-' + pad(day);
    }
    if ((m = /^(\d{1,2})-(\d{1,2})$/.exec(s))) return `${pad(m[1])}-${pad(m[2])}`;
    return null;
  }

  // Each rule: a pattern over the whole text (case ignored) and what to answer. The first that matches answers.
  const RULES = [
    // girl names meaning light, baby names noor, names starting with a, meaning of the name zara
    [/^(?:(boy|girl|baby)s?['’]?\s+)?(?:baby\s+)?names?\s+(?:(?:that\s+)?(?:meaning|means|for|like)\s+)?(.+)$|^(?:the\s+)?meaning\s+of\s+(?:the\s+name\s+)?(.+)$/i, m => {
      const q = (m[2] || m[3]).trim(), gender = { boy: 'b', girl: 'g' }[(m[1] || '').toLowerCase()] || 'all';
      const start = /^(?:starting|beginning)\s+with\s+([a-z])$/i.exec(q), v = start ? { q: '', letter: start[1].toUpperCase(), gender } : { q, gender };
      const r = run('baby-name-finder', v), found = item(r, /^Names found/);
      if (/^0\b/.test(found)) return say(`Names for “${q}”`, 'None found', 'Try a shorter word or another spelling', 'kids/names', v);
      return say(`Names ${start ? 'starting with ' + v.letter : `for “${q}”`}: ${found.replace(/ \(.*/, '')} found`, `${r.items[1].label}: ${r.items[1].value}`, item(r, /^Origin and use/), 'kids/names', v);
    }],
    // iron 2 dots, laundry square with a circle, wash symbol triangle cross
    [/^(?:(?:laundry|washing|wash|clothes|care)\s+(?:symbols?|labels?|signs?)?\s*|(?:symbol|label)\s+)(.+)$|^((?:iron|tub|triangle|tumble|bleach|dry\s+clean)\b.*)$/i, m => {
      const q = (m[1] || m[2]).trim(), found = app('laundry-symbol-guide').search(q);
      if (!found.length) return say(`Laundry symbol “${q}”`, 'No symbol matches', 'Try fewer words, like “2 dots” or “cross”', 'kitchen/laundry', { q });
      return say(found[0][1], found[0][2], found.length > 1 ? `${found.length} symbols match` : found[0][0], 'kitchen/laundry', { q });
    }],
    // birthday 1990-12-25, born 25 dec 1990, next birthday 12-25
    [/^(?:next\s+)?(?:birthday|born(?:\s+on)?|date\s+of\s+birth|dob|salgirah)\s+(.+)$/i, m => {
      const born = birthday(m[1].trim());
      if (!born) return null;
      const r = run('birthday-reminder-list', { people: [{ name: 'This birthday', born }], within: '366' }), row = r.table.rows[0];
      return say(`Birthday ${born}`, /^\d/.test(row[3]) ? `In ${row[3]}` : row[3].charAt(0).toUpperCase() + row[3].slice(1), `${row[2]}, ${row[1]}` + (row[4] !== '—' ? `, turns ${row[4]}` : ''), null);
    }],
    // secret santa Ali, Sara, Bilal; gift exchange Ali Sara Bilal
    [/^(?:secret\s+(?:santa|gift)s?|gift\s+(?:exchange|draw|swap))\s+(?:for\s+)?(.+)$/i, m => {
      const list = m[1].split(/\s*(?:,|;|\band\b|\s)\s*/i).filter(Boolean), people = list.join('\n');
      const r = run('secret-gift-exchange', { people, apart: '' });
      return say(`Secret gift draw: ${list.length} people`, r.table.rows.map(x => `${x[0]} → ${x[1]}`).join(', '), 'Opens the draw, with a slip for each person', 'dates/exchange', { people, apart: '' });
    }],
    // rent receipt 45000, receipt for rent 45k
    [/^(?:rent\s+)?receipts?\s+(?:for\s+)?(?:rent\s+)?(?:of\s+)?(?:rs\.?\s*)?(\d[\d,.]*\s*(?:k|thousand|lakh|lac)?)$/i, m => {
      const rent = Core.readAmount(m[1].trim()), r = run('rent-receipt-generator', { rent });
      return say('Rent receipt', item(r, /^Rent each month/), 'Opens the receipt to fill in and print', 'rent/receipt', { rent: m[1].trim() });
    }],
    // 3000 watts in amps, 1.5 kw to amps
    [/^(\d[\d,]*(?:\.\d+)?)\s*(w|watts?|kw|kilowatts?)\s+(?:in|to)\s+(?:amps?|amperes?|a)$/i, m => {
      const watts = String(Number(m[1].replace(/,/g, '')) * (/^k/i.test(m[2]) ? 1000 : 1));
      const r = run('electricity-load-planner', { list: [{ name: 'Load', watts, qty: '1', kind: 'plain', need: 'must' }] }), at = /\(([\d.,]+ A)\)/.exec(item(r, /^Everything on at once/));
      return at ? say(`${m[1]} ${m[2]} at 230 V`, at[1], 'Current drawn on a 230 V supply', 'bills/load', null) : null;
    }],
    // recipe karahi, cook with eggs, tomatoes: your own recipes are on the page, so the answer opens it with the search filled in
    [/^(?:recipes?\s+(?:for\s+)?|how\s+to\s+(?:make|cook)\s+)(?!with\s)(.+)$|^(?:cook|recipes?)\s+with\s+(.+)$/i, m => {
      const v = m[2] ? { have: m[2].trim() } : { search: m[1].trim() };
      return say(m[2] ? 'Recipes with what you have' : 'Search your recipes', m[2] ? v.have : v.search, 'Opens your recipe box with this filled in', 'kitchen/recipes', v);
    }]
  ];

  /** { kind, title, value, extra, go } or null, as shown under the search box. go: the page that shows it in full; without it, a tap copies it. */
  function answer(typed) {
    const s = String(typed).trim().replace(/[?]+$/, '');
    if (!s || s.length > 200) return null;
    for (const [re, make] of RULES) {
      const m = re.exec(s);
      if (!m) continue;
      try { const a = make(m); if (a) return a; } catch (e) { if (e.name !== 'InputError') throw e; return { kind: 'problem', title: e.message }; }
    }
    return null;
  }
  return { answer, birthday };
});
