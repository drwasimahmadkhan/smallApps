(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'flashcards',
    name: 'Flashcards',
    tagline: 'Make decks and study with spaced repetition',
    features: ['Write a deck as front | back lines, one card per line (any language)', 'Leitner spaced repetition: a card you know waits 1, 2, 4, 8, 16, then 32 days; a card you forget comes back tomorrow',
      'Shows the cards due today, fronts first, with a tick box to reveal the backs', 'Log a session in one line, like 2026-12-17: 1y 2n 5y (y = knew it, n = forgot); the app gives you the line to fill in',
      'A limit on new cards per day, and a table of every card with its box and next review date']
  };

  const INTERVALS = [1, 2, 4, 8, 16, 32];
  const MAX_CARDS = 1000;

  function parseDeck(text) {
    const cards = [];
    L.lines(text).forEach((raw, i) => {
      const line = raw.trim();
      if (!line || line.startsWith('#')) return;
      const k = line.indexOf('|');
      if (k < 0) L.fail(`Line ${i + 1} ("${line.slice(0, 40)}") needs a | between the front and the back.`);
      const front = line.slice(0, k).trim(), back = line.slice(k + 1).trim();
      if (!front || !back) L.fail(`Line ${i + 1}: the card needs both a front and a back.`);
      if (front.length > 300 || back.length > 500) L.fail(`Line ${i + 1}: the front (300 characters) or back (500) is too long.`);
      cards.push({ front, back });
    });
    if (cards.length > MAX_CARDS) L.fail(`At most ${MAX_CARDS} cards in one deck.`);
    return cards;
  }

  /** Review log lines "YYYY-MM-DD: 1y 2n 3?" -> [{date, card (0-based), knew}] in date order (order kept within a day). */
  function parseLog(text, cardCount, today) {
    const out = [];
    L.lines(text).forEach((raw, i) => {
      const line = raw.trim();
      if (!line || line.startsWith('#')) return;
      const m = /^(\d{4}-\d{2}-\d{2})\s*:?\s*(.*)$/.exec(line);
      if (!m) L.fail(`Log line ${i + 1} should start with a date, like 2026-12-17: 1y 2n.`);
      const date = L.parseDate(m[1], `the date on log line ${i + 1}`, { minYear: 2000, maxYear: 2200 });
      if (date > today) L.fail(`Log line ${i + 1} is dated ${m[1]}, after today (${L.formatDate(today)}).`);
      const toks = m[2].split(/[\s,;]+/).filter(Boolean);
      toks.forEach(t => {
        const k = /^(\d+)([yn+\-✓✗?])$/i.exec(t);
        if (!k) L.fail(`Log line ${i + 1}: "${t}" should be a card number then y or n, like 3y or 3n.`);
        const card = Number(k[1]);
        if (card < 1 || card > cardCount) L.fail(`Log line ${i + 1}: there is no card ${card} (the deck has ${cardCount}).`);
        const c = k[2].toLowerCase();
        if (c === '?') return; // copied from the template but not answered yet
        out.push({ date, card: card - 1, knew: c === 'y' || c === '+' || c === '✓', line: i });
      });
    });
    return out.sort((a, b) => a.date - b.date || a.line - b.line);
  }

  /** Replay the log: each card's box (1-6, 0 = new), last review and next due date. */
  function schedule(cardCount, log) {
    const st = Array.from({ length: cardCount }, () => ({ box: 0, last: null, due: null, reviews: 0, lapses: 0, first: null }));
    for (const r of log) {
      const s = st[r.card];
      s.box = r.knew ? Math.min(s.box + 1, INTERVALS.length) : 1;
      if (!r.knew) s.lapses++;
      s.reviews++;
      s.last = r.date;
      if (!s.first) s.first = r.date;
      s.due = L.addDays(r.date, INTERVALS[s.box - 1]);
    }
    return st;
  }

  function defaultLog() {
    const t = L.parseDate(L.todayISO());
    const d = n => L.formatDate(L.addDays(t, -n));
    return `${d(3)}: 1y 2y 3n 4y\n${d(2)}: 1y 3n\n${d(1)}: 3y 5y 6n`;
  }

  const SAMPLE = ['Capital of Pakistan | Islamabad', 'Chemical formula of water | H₂O', 'Speed of light | about 3 × 10⁸ m/s', 'Year Pakistan became independent | 1947',
    'Largest province of Pakistan by area | Balochistan', 'What plants need for photosynthesis | sunlight, water and carbon dioxide', 'Plural of "child" | children', '7 × 8 | 56'].join('\n');

  const spec = {
    inputs: [
      { id: 'today', label: 'Today', type: 'date', value: () => L.todayISO() },
      { id: 'show', label: 'Show the backs (answers) of today\'s cards', type: 'checkbox', value: false },
      { id: 'newPerDay', label: 'New cards per day', type: 'number', value: '5' },
      { id: 'log', label: 'Review log (date: card number then y or n)', type: 'textarea', rows: 4, wide: true, value: defaultLog,
        help: 'After a session, add one line like 2026-12-17: 1y 2n 5y (y = I knew it, n = I forgot). Copy the line the app suggests and replace each ? with y or n.' },
      { id: 'deck', label: 'Deck (front | back, one card per line)', type: 'textarea', rows: 4, wide: true, value: SAMPLE,
        help: 'Cards are numbered in order, 1, 2, 3 (blank lines do not count; the table shows each number). Add new cards at the end so the numbers in your log stay right.' }
    ],
    compute(v) {
      const today = L.parseDate(v.today, 'today\'s date', { minYear: 2000, maxYear: 2200 });
      const perDay = L.num(v.newPerDay, 'New cards per day', { integer: true, min: 0, max: 100 });
      const cards = parseDeck(v.deck);
      if (!cards.length) L.fail('Add some cards to the deck, one per line, like: Capital of Pakistan | Islamabad.');
      const log = parseLog(v.log, cards.length, today);
      const st = schedule(cards.length, log);
      const newToday = st.filter(s => s.first && s.first.getTime() === today.getTime()).length;
      const dueOld = st.map((s, i) => ({ s, i })).filter(({ s }) => s.due && s.due <= today).sort((a, b) => a.s.due - b.s.due || a.i - b.i);
      const unseen = st.map((s, i) => ({ s, i })).filter(({ s }) => !s.last);
      const fresh = unseen.slice(0, Math.max(0, perDay - newToday));
      const due = dueOld.concat(fresh);
      const learned = st.filter(s => s.box >= 4).length;
      const recent = log.filter(r => L.daysBetween(r.date, today) < 7);
      const accuracy = recent.length ? `${L.fmtSmart(L.round(recent.filter(r => r.knew).length / recent.length * 100, 0))}% of ${recent.length} reviews` : 'No reviews in the last 7 days';
      const later = st.filter(s => s.due && s.due > today).map(s => s.due).sort((a, b) => a - b)[0];
      const template = due.length ? `${L.formatDate(today)}: ${due.map(({ i }) => `${i + 1}?`).join(' ')}` : '';
      const overdue = s => (s.due && s.due < today ? ` (overdue ${L.daysBetween(s.due, today)} day${L.daysBetween(s.due, today) === 1 ? '' : 's'})` : '');
      const text = due.length
        ? `Cards to study today (${due.length}):\n` + due.map(({ s, i }) => `${String(i + 1).padStart(3)}. ${cards[i].front}${v.show ? '  →  ' + cards[i].back : ''}${s.last ? overdue(s) : '  (new)'}`).join('\n') +
          `\n\nWhen you finish, add this line to the review log and replace each ? with y or n:\n${template}`
        : `Nothing due today. ${later ? 'Next review: ' + L.longDate(later) + '.' : 'Add new cards or raise the new cards per day.'}`;
      const status = s => (!s.last ? 'New' : s.due <= today ? 'Due' : `In ${L.daysBetween(today, s.due)} day${L.daysBetween(today, s.due) === 1 ? '' : 's'}`);
      return {
        items: [
          { label: 'Due today', value: `${due.length} card${due.length === 1 ? '' : 's'} (${dueOld.length} review${dueOld.length === 1 ? '' : 's'}, ${fresh.length} new)` },
          { label: 'Learned (box 4 or higher: 8+ days between reviews)', value: `${learned} of ${cards.length}` },
          { label: 'Not started yet', value: String(unseen.length - fresh.length) },
          { label: 'Last 7 days', value: accuracy }
        ],
        text,
        bars: INTERVALS.map((d, b) => ({ label: `Box ${b + 1} (${d} day${d === 1 ? '' : 's'})`, value: st.filter(s => s.box === b + 1).length, max: cards.length, display: String(st.filter(s => s.box === b + 1).length) }))
          .concat([{ label: 'New', value: unseen.length, max: cards.length, display: String(unseen.length) }]),
        table: { caption: 'All cards', columns: ['#', 'Front', 'Box', 'Reviews', 'Forgotten', 'Last reviewed', 'Next review', 'Status'],
          rows: st.map((s, i) => [i + 1, cards[i].front, s.box || '—', s.reviews, s.lapses, s.last ? L.formatDate(s.last) : '—', s.due ? L.formatDate(s.due) : '—', status(s)]) },
        note: 'Say the answer out loud or write it before you reveal the back, then mark y only if you got it right.'
      };
    }
  };
  return { meta, spec, parseDeck, parseLog, schedule, INTERVALS };
});
