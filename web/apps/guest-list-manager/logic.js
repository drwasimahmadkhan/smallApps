(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'guest-list-manager', name: 'Guest List Manager', tagline: 'Guests with headcount and dietary needs',
    features: ['Families or single guests with adults and children counted separately', 'Confirmed, expected and declined headcount from RSVPs', 'Dietary needs tallied for the caterer', 'Tables needed and who has not replied yet', 'Headcount by group, such as bride\u2019s and groom\u2019s side']
  };

  const RSVP = { yes: 'Coming', maybe: 'Maybe', pending: 'No reply yet', no: 'Not coming' };
  function blank(x) { return x === undefined || x === null || String(x).trim() === ''; }

  /** "2 veg, 1 nut allergy, halal" -> [{ tag, count }]; a need with no number covers the whole party. */
  function parseDiet(text, size, who) {
    return String(text || '').split(/[,;]+/).map(s => s.trim()).filter(Boolean).map(part => {
      const m = /^(\d+)\s*(?:x\s+)?(.+)$/i.exec(part);
      const tag = (m ? m[2] : part).trim().toLowerCase();
      if (!m) return { tag, count: size };
      const count = L.num(m[1], `the number with "${tag}" for ${who}`, { min: 1, max: 1000, integer: true });
      if (count > size) L.fail(`${who}: ${count} people with "${tag}" but the party is only ${size}.`);
      return { tag, count };
    });
  }

  const spec = {
    inputs: [
      { id: 'guests', label: 'Guests', type: 'rows', rowName: 'guest', columns: [
        { id: 'name', label: 'Guest or family', placeholder: 'Khan family' },
        { id: 'group', label: 'Group', placeholder: 'Bride\u2019s side' },
        { id: 'adults', label: 'Adults', type: 'number', value: '1' },
        { id: 'kids', label: 'Children', type: 'number', value: '0' },
        { id: 'rsvp', label: 'RSVP', type: 'select', value: 'pending', options: Object.keys(RSVP).map(k => ({ value: k, label: RSVP[k] })) },
        { id: 'diet', label: 'Dietary needs', placeholder: '2 veg, 1 nut allergy' }],
        value: [
          { name: 'Khan family', group: 'Bride\u2019s side', adults: '2', kids: '2', rsvp: 'yes', diet: '1 diabetic' },
          { name: 'Ahmed family', group: 'Groom\u2019s side', adults: '4', kids: '1', rsvp: 'maybe', diet: 'veg' },
          { name: 'Sana and Imran', group: 'Friends', adults: '2', kids: '0', rsvp: 'yes', diet: '' },
          { name: 'Dr. Rizvi', group: 'Groom\u2019s side', adults: '2', kids: '0', rsvp: 'pending', diet: '1 gluten-free' },
          { name: 'Chaudhry family', group: 'Bride\u2019s side', adults: '5', kids: '3', rsvp: 'yes', diet: '2 veg, 1 nut allergy' },
          { name: 'Office colleagues', group: 'Friends', adults: '6', kids: '0', rsvp: 'no', diet: '' }] },
      { id: 'chance', label: 'Chance a "maybe" or no-reply guest comes (%)', type: 'number', value: '50' },
      { id: 'seats', label: 'Seats per table', type: 'number', value: '10' },
      { id: 'kidSeats', label: 'Children need their own seats', type: 'checkbox', value: true }
    ],
    compute(v) {
      const chance = L.num(blank(v.chance) ? '50' : v.chance, 'the chance a maybe comes', { min: 0, max: 100 });
      const seats = L.num(v.seats, 'seats per table', { min: 1, max: 100, integer: true });
      const kidSeats = v.kidSeats === true || v.kidSeats === 'true' || v.kidSeats === 'on';
      const rows = (v.guests || []).filter(r => !blank(r.name) || !blank(r.diet));
      if (!rows.length) L.fail('Add at least one guest or family.');
      if (rows.length > 3000) L.fail('Enter at most 3,000 guest rows.');
      const seen = new Set();
      const parties = rows.map((r, i) => {
        const name = String(r.name || '').trim();
        if (!name) L.fail(`Guest row ${i + 1} needs a name.`);
        if (seen.has(name.toLowerCase())) L.fail(`"${name}" is on the list twice. Put each family on one row.`);
        seen.add(name.toLowerCase());
        const adults = L.num(blank(r.adults) ? '0' : r.adults, `adults for ${name}`, { min: 0, max: 500, integer: true });
        const kids = L.num(blank(r.kids) ? '0' : r.kids, `children for ${name}`, { min: 0, max: 500, integer: true });
        if (adults + kids === 0) L.fail(`${name} has no adults or children. Enter at least one person.`);
        const rsvp = L.choice(RSVP, blank(r.rsvp) ? 'pending' : String(r.rsvp), `RSVP for ${name}`);
        return { name, group: String(r.group || '').trim() || 'No group', adults, kids, size: adults + kids, rsvp, diet: parseDiet(r.diet, adults + kids, name) };
      });
      const heads = list => L.sum(list.map(p => p.size));
      const yes = parties.filter(p => p.rsvp === RSVP.yes), unsure = parties.filter(p => p.rsvp === RSVP.maybe || p.rsvp === RSVP.pending), no = parties.filter(p => p.rsvp === RSVP.no);
      const seatCount = list => L.sum(list.map(p => kidSeats ? p.size : p.adults));
      const expected = Math.ceil(heads(yes) + heads(unsure) * chance / 100 - 1e-9);
      const expectedSeats = Math.ceil(seatCount(yes) + seatCount(unsure) * chance / 100 - 1e-9);
      const waiting = parties.filter(p => p.rsvp === RSVP.pending);
      const items = [
        { label: 'Invited', value: `${heads(parties)} people in ${parties.length} part${parties.length === 1 ? 'y' : 'ies'} (${L.sum(parties.map(p => p.adults))} adults, ${L.sum(parties.map(p => p.kids))} children)` },
        { label: 'Confirmed coming', value: `${heads(yes)} (${L.sum(yes.map(p => p.adults))} adults, ${L.sum(yes.map(p => p.kids))} children)` },
        { label: `Expected (confirmed + ${L.fmtSmart(chance)}% of ${heads(unsure)} unsure)`, value: String(expected) },
        { label: 'Not coming', value: String(heads(no)) },
        { label: `Tables of ${seats}`, value: `${Math.ceil(expectedSeats / seats)} for ${expectedSeats} expected seats; ${Math.ceil(seatCount(yes.concat(unsure)) / seats)} if everyone unsure comes` },
        { label: 'Waiting for a reply', value: waiting.length ? waiting.map(p => p.name).join(', ') : 'Nobody' }
      ];
      const diet = new Map();
      for (const p of parties) {
        if (p.rsvp === RSVP.no) continue;
        for (const d of p.diet) {
          if (!diet.has(d.tag)) diet.set(d.tag, { yes: 0, maybe: 0, who: [] });
          const e = diet.get(d.tag);
          if (p.rsvp === RSVP.yes) e.yes += d.count; else e.maybe += d.count;
          e.who.push(`${p.name} (${d.count})`);
        }
      }
      const groups = new Map();
      for (const p of parties) if (p.rsvp !== RSVP.no) groups.set(p.group, (groups.get(p.group) || 0) + (p.rsvp === RSVP.yes ? p.size : p.size * chance / 100));
      return {
        items,
        bars: [...groups].map(([g, n]) => ({ label: g, value: L.round(n, 1), display: `${L.fmtSmart(L.round(n, 1))} expected` })),
        table: { caption: 'Dietary needs for the caterer', columns: ['Need', 'Confirmed', 'Up to (if unsure guests come)', 'Guests'],
          rows: diet.size ? [...diet].sort((a, b) => b[1].yes - a[1].yes || a[0].localeCompare(b[0])).map(([t, e]) => [t.charAt(0).toUpperCase() + t.slice(1), String(e.yes), String(e.yes + e.maybe), e.who.join(', ')])
            : [['None recorded', '0', '0', '—']] },
        note: 'In "Dietary needs", a number counts that many people ("2 veg"); a need without a number covers the whole party. Expected numbers are rounded up so you never cater short.'
      };
    }
  };
  return { meta, spec, parseDiet };
});
