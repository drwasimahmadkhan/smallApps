(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'weekly-review-template',
    name: 'Weekly Review Template',
    tagline: 'Guided weekly reflection questions',
    features: ['Six guiding questions: wins, what got stuck, lessons, thanks, next week\'s top three and what to drop',
      'Rate five parts of life from 1 to 10 (work or study, health, family and friends, money, growth) and see the weakest',
      'The week worked out for you: Monday to Sunday with its ISO week number',
      'Your answers become a tidy Markdown review to copy or download and keep',
      'Your current answers stay in this browser until you reset them for next week']
  };
  const QUESTIONS = [
    ['wins', 'What went well this week?', 'Wins, big or small. One per line.'],
    ['stuck', 'What did not go well, or got stuck?', 'No blame: just what happened. One per line.'],
    ['lessons', 'What did I learn?', 'About work, people or myself.'],
    ['thanks', 'Who helped me, and whom should I thank?', 'A name and what they did.'],
    ['next', 'Top three priorities for next week', 'The three things that would make next week a success.'],
    ['drop', 'What will I stop, delegate or say no to?', 'Room for the priorities above.']
  ];
  const AREAS = [['rWork', 'Work or study'], ['rHealth', 'Health'], ['rFamily', 'Family and friends'], ['rMoney', 'Money'], ['rGrowth', 'Growth and faith']];
  const SHORT_DAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
  const SHORT_MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const dShort = d => `${SHORT_DAYS[d.getUTCDay()]} ${d.getUTCDate()} ${SHORT_MONTHS[d.getUTCMonth()]} ${d.getUTCFullYear()}`;
  const str = x => String(x === undefined || x === null ? '' : x);

  /** ISO 8601 week number and week-year of a UTC date. */
  function isoWeek(d) {
    const thu = L.addDays(d, 3 - ((d.getUTCDay() + 6) % 7)); // Thursday of the same Monday-to-Sunday week
    const y = thu.getUTCFullYear();
    return { week: 1 + Math.floor(L.daysBetween(L.utcDate(y, 0, 1), thu) / 7), year: y };
  }
  /** Lines of an answer: trimmed, blank lines dropped, a leading "-", "*" or "1." removed. */
  const linesOf = s => str(s).split(/\r?\n/).map(x => x.trim().replace(/^(?:[-*•]|\d+[.)])\s*/, '').trim()).filter(Boolean);

  const spec = {
    inputs: [{ id: 'weekOf', label: 'Any day of the week you are reviewing', type: 'date', value: () => L.todayISO() }]
      .concat(QUESTIONS.map(([id, label, help]) => ({ id, label, type: 'textarea', rows: 4, value: '', help, spellcheck: true })))
      .concat(AREAS.map(([id, label]) => ({ id, label: `${label}: how did it go? (1 to 10)`, type: 'number', value: '', placeholder: '7' }))),
    compute(v) {
      const day = L.parseDate(v.weekOf, 'the week', { minYear: 2000, maxYear: 2100 });
      const mon = L.addDays(day, -((day.getUTCDay() + 6) % 7)), sun = L.addDays(mon, 6);
      const wk = isoWeek(mon);
      const answers = QUESTIONS.map(([id, q]) => {
        const t = str(v[id]);
        if (t.length > 5000) L.fail(`Keep the answer to "${q}" under 5,000 characters.`);
        return { id, q, lines: linesOf(t) };
      });
      const ratings = AREAS.map(([id, label]) => {
        const raw = str(v[id]).trim();
        return { label, value: raw ? L.num(raw, `the ${label.toLowerCase()} rating`, { min: 1, max: 10, integer: true }) : null };
      });
      const rated = ratings.filter(r => r.value !== null);
      const answered = answers.filter(a => a.lines.length).length;
      const next = answers.find(a => a.id === 'next').lines;
      const title = `Weekly review: week ${wk.week}, ${dShort(mon)} to ${dShort(sun)}`;
      const items = [
        { label: `Week ${wk.week} of ${wk.year}`, value: `${dShort(mon)} to ${dShort(sun)}` },
        { label: 'Questions answered', value: `${answered} of ${QUESTIONS.length}` },
        { label: 'Average rating', value: rated.length ? `${L.fmtSmart(L.sum(rated.map(r => r.value)) / rated.length, 1)} / 10 over ${rated.length} area${rated.length === 1 ? '' : 's'}` : 'Not rated yet' }
      ];
      if (rated.length) {
        const low = Math.min(...rated.map(r => r.value));
        items.push({ label: 'Needs the most care', value: rated.filter(r => r.value === low).map(r => r.label).join(', ') + ` (${low}/10)` });
      }
      items.push({ label: 'Priorities for next week', value: next.length > 3 ? `${next.length} listed: choose the top three` : next.length ? next.join('; ') : 'Not set yet', highlight: next.length > 3 });
      const md = [`# ${title}`, ''];
      for (const a of answers) md.push(`## ${a.q}`, '', ...(a.lines.length ? a.lines.map((x, i) => (a.id === 'next' ? `${i + 1}. ${x}` : `- ${x}`)) : ['- (no answer)']), '');
      if (rated.length) {
        md.push('## Ratings', '', ...ratings.map(r => `- ${r.label}: ${r.value === null ? 'not rated' : r.value + '/10'}`), '');
      }
      return {
        items,
        bars: rated.map(r => ({ label: r.label, value: r.value, max: 10, display: `${r.value}/10` })),
        text: md.join('\n').trimEnd() + '\n',
        filename: `weekly-review-${L.formatDate(mon)}.md`, mime: 'text/markdown',
        note: 'Your answers are kept in this browser until you press Reset. Download each week\'s review to keep a history; nothing is uploaded.'
      };
    }
  };
  return { meta, spec, isoWeek, linesOf };
});
