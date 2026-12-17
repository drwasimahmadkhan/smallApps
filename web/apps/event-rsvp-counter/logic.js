(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'event-rsvp-counter', name: 'Event RSVP Counter', tagline: 'Track guests and responses for an event',
    features: ['Paste replies as they come (from WhatsApp or SMS): "Name: yes 3", "Name - no", "Name, maybe"', 'Understands yes / no / maybe, and haan, nahi, shayad',
      'Headcount for yes, maybe, no and not replied, with who has not replied yet', 'Expected turnout from your own maybe and no-show rates, checked against the venue size',
      'Flags replies from people not on the list and parties bigger than invited'] };

  const YES = ['yes', 'y', 'coming', 'attending', 'confirmed', 'confirm', 'haan', 'han', 'ji', 'jee', 'ok', 'okay', 'inshallah', 'insha allah', '✓', '👍'];
  const NO = ['no', 'n', 'not coming', 'nahi', 'nahin', 'cannot', "can't", 'cant', 'sorry', 'declined', 'regret', '✗', '❌'];
  const MAYBE = ['maybe', 'perhaps', 'shayad', 'not sure', 'tentative', 'might', '?'];
  const LABEL = { yes: 'Coming', maybe: 'Maybe', no: 'Not coming', none: 'No reply yet' };
  const blank = x => x === undefined || x === null || String(x).trim() === '';
  const pl = (n, one, many) => `${n} ${n === 1 ? one : many}`;
  const key = s => s.toLowerCase().replace(/\s+/g, ' ').trim();

  function parseInvited(text) {
    const out = [], seen = new Map();
    L.lines(text).forEach((raw, i) => {
      const s = raw.trim();
      if (!s) return;
      const m = /^(.*?)(?:\s*[(,]\s*(\d+)\s*\)?)?$/.exec(s);
      const name = m[1].trim();
      if (!name) L.fail(`Invite line ${i + 1} has no name.`);
      const seats = m[2] ? L.num(m[2], `the party size for ${name}`, { integer: true, min: 1, max: 500 }) : 1;
      if (seen.has(key(name))) L.fail(`"${name}" is on the invite list twice.`);
      seen.set(key(name), out.length);
      out.push({ name, seats, reply: 'none', heads: 0, line: 0 });
    });
    return out;
  }

  function answerOf(word) {
    const w = key(word).replace(/[.!]+$/, '');
    const starts = list => list.some(x => w === x || w.startsWith(x + ' '));
    if (starts(MAYBE)) return 'maybe';
    if (starts(NO)) return 'no';
    if (starts(YES)) return 'yes';
    return null;
  }

  function parseReply(raw, i) {
    // split at the first colon if there is one, else at " - ", else at the last comma
    const m = /^([^:]+?)\s*:\s*(.+)$/.exec(raw) || /^(.+?)\s+[-–]\s+(.+)$/.exec(raw) || /^(.+),\s*(.+)$/.exec(raw);
    if (!m) L.fail(`Reply line ${i + 1}: write it as "Name: yes 3", "Name - no" or "Name, maybe".`);
    const name = m[1].trim(), rest = m[2].trim();
    const num = /([+]?)(\d+)\s*(?:people|persons|guests|log|afraad)?\s*$/i.exec(rest);
    const word = num ? rest.slice(0, num.index).trim() : rest;
    const ans = answerOf(word);
    if (!ans) L.fail(`Reply line ${i + 1}: "${word}" is not yes, no or maybe.`);
    let count = null, plus = false;
    if (num) { count = L.num(num[2], `the number on reply line ${i + 1}`, { integer: true, min: 0, max: 500 }); plus = num[1] === '+'; }
    return { name, ans, count, plus };
  }

  const spec = {
    inputs: [
      { id: 'invited', label: 'Invited (one per line; party size in brackets)', type: 'textarea', rows: 7,
        value: 'Khan family (4)\nAhmed family (5)\nSana and Imran (2)\nDr. Rizvi (2)\nChaudhry family (6)\nBilal\nAyesha' },
      { id: 'replies', label: 'Replies (one per line: name, then yes / no / maybe and how many)', type: 'textarea', rows: 7,
        value: 'Khan family: yes\nAhmed family - maybe 3\nSana and Imran: haan 2\nBilal: no\nChaudhry family: yes 5\nAyesha: yes +1\nUncle Javed: yes 2' },
      { id: 'capacity', label: 'Venue capacity (optional)', type: 'number', value: '20' },
      { id: 'maybePct', label: 'Share of "maybe" guests who come (%)', type: 'number', value: '50' },
      { id: 'noShowPct', label: 'Share of "yes" guests who do not turn up (%)', type: 'number', value: '10' }
    ],
    compute(v) {
      const guests = parseInvited(v.invited);
      if (guests.length > 2000) L.fail('Use at most 2,000 invite lines.');
      const capacity = blank(v.capacity) ? null : L.num(v.capacity, 'Venue capacity', { integer: true, min: 1, max: 100000 });
      const maybePct = L.num(v.maybePct, 'Share of maybe guests', { min: 0, max: 100 });
      const noShowPct = L.num(v.noShowPct, 'Share of no-shows', { min: 0, max: 100 });
      const byKey = new Map(guests.map((g, i) => [key(g.name), i]));
      const extra = [], warnings = [];
      let changed = 0, lines = 0;
      L.lines(v.replies).forEach((raw, i) => {
        if (!raw.trim()) return;
        lines++;
        const r = parseReply(raw.trim(), i);
        let g;
        if (byKey.has(key(r.name))) g = guests[byKey.get(key(r.name))];
        else {
          const found = extra.find(x => key(x.name) === key(r.name));
          g = found || { name: r.name, seats: 0, reply: 'none', heads: 0, extra: true };
          if (!found) extra.push(g);
        }
        if (g.reply !== 'none') changed++;
        g.reply = r.ans;
        const base = g.extra ? 1 : g.seats;
        g.heads = r.ans === 'no' ? 0 : r.count === null ? base : r.plus ? 1 + r.count : r.count;
        if (r.ans === 'yes' && g.heads === 0) L.fail(`Reply line ${i + 1}: "yes" with 0 people. Write "no" instead.`);
      });
      if (lines > 4000) L.fail('Use at most 4,000 reply lines.');
      const all = guests.concat(extra);
      for (const g of guests) if (g.reply !== 'no' && g.heads > g.seats) warnings.push(`${g.name}: ${g.heads} coming but ${g.seats} invited`);
      for (const g of extra) warnings.push(`${g.name}: replied but is not on the invite list (check the spelling)`);
      const sum = (ans, f) => L.sum(all.filter(g => g.reply === ans).map(f));
      const yesHeads = sum('yes', g => g.heads), maybeHeads = sum('maybe', g => g.heads);
      const waiting = guests.filter(g => g.reply === 'none');
      const waitSeats = L.sum(waiting.map(g => g.seats));
      const expected = Math.round(yesHeads * (1 - noShowPct / 100) + maybeHeads * maybePct / 100);
      const most = yesHeads + maybeHeads + waitSeats;
      const replied = guests.length - waiting.length;
      const items = [
        { label: 'Expected turnout', value: `about ${pl(expected, 'person', 'people')}`, highlight: true },
        { label: 'Coming', value: `${pl(yesHeads, 'person', 'people')} (${pl(all.filter(g => g.reply === 'yes').length, 'reply', 'replies')})` },
        { label: 'Maybe', value: `${pl(maybeHeads, 'person', 'people')} (${pl(all.filter(g => g.reply === 'maybe').length, 'reply', 'replies')})` },
        { label: 'Not coming', value: `${pl(all.filter(g => g.reply === 'no').length, 'reply', 'replies')} (${pl(sum('no', g => g.seats), 'invited seat', 'invited seats')})` },
        { label: 'No reply yet', value: waiting.length ? `${waiting.length} (${pl(waitSeats, 'seat', 'seats')}): ${waiting.map(g => g.name).join(', ')}` : 'everyone has replied' },
        { label: 'Reply rate', value: guests.length ? `${replied} of ${guests.length} invites (${L.pct(replied / guests.length * 100, 0)})` : 'no invite list' },
        { label: 'Most who could come', value: `${most} (every yes, maybe and unanswered seat)` }
      ];
      if (capacity !== null) items.push({ label: 'Venue', value: expected > capacity ? `OVER by ${expected - capacity} on the expected count` : most > capacity ? `fits the expected count (${capacity - expected} spare), but ${most - capacity} too many if everyone comes` : `fits everyone who could come (${capacity - most} spare)` });
      if (changed) items.push({ label: 'Changed answers', value: `${changed} (the later line counts)` });
      if (warnings.length) items.push({ label: 'Check', value: warnings.join('; ') });
      const order = { yes: 0, maybe: 1, none: 2, no: 3 };
      return {
        items,
        table: { caption: 'Guests', columns: ['Name', 'Invited', 'Reply', 'Coming'],
          rows: all.slice().sort((a, b) => order[a.reply] - order[b.reply]).map(g => [g.name, g.extra ? 'not listed' : g.seats, LABEL[g.reply], g.reply === 'yes' || g.reply === 'maybe' ? g.heads : g.reply === 'none' ? '?' : 0]) },
        note: '"Name: yes 3" means 3 people in all; "yes +1" means the person and one more; a reply without a number counts the invited party size. Expected turnout uses your maybe and no-show rates, so it is an estimate.'
      };
    }
  };
  return { meta, spec, parseReply, parseInvited };
});
