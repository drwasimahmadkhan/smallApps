(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'hotel-cost-comparator', name: 'Hotel Cost Comparator', tagline: 'Compare nightly cost with taxes',
    features: ['Nights worked out from check-in and check-out dates', 'Adds each hotel\'s tax rate, nightly fees and one-time fees (cleaning, booking)',
      'Adds breakfast for every guest when it is not included', 'Real total, cost per night and per person, ranked from cheapest, and flags when the lowest advertised rate is not the cheapest stay'] };

  const str = x => String(x === undefined || x === null ? '' : x).trim();

  function readHotels(rows) {
    if (rows.length > 30) L.fail('Compare at most 30 hotels at a time.');
    const out = [];
    rows.forEach((r, i) => {
      if (['hotel', 'rate', 'tax', 'fee', 'once'].every(k => !str(r[k]))) return;
      const name = str(r.hotel) || `Hotel ${i + 1}`;
      if (name.length > 60) L.fail(`Row ${i + 1}: keep the hotel name under 60 characters.`);
      const opt = (val, label, max) => (str(val) ? L.num(val, `${name} ${label}`, { min: 0, max }) : 0);
      const bf = r.breakfast === undefined || r.breakfast === '' ? 'no' : r.breakfast;
      if (bf !== 'yes' && bf !== 'no') L.fail(`${name}: choose whether breakfast is included.`);
      out.push({ name, rate: L.num(r.rate, `${name} nightly rate`, { min: 0, max: 1e8 }), tax: opt(r.tax, 'tax %', 100),
        fee: opt(r.fee, 'fees per night', 1e7), once: opt(r.once, 'one-time fees', 1e8), breakfast: bf === 'yes' });
    });
    return out;
  }

  function cost(h, nights, rooms, guests, bfCost) {
    const room = h.rate * nights * rooms;
    const tax = room * h.tax / 100;
    const fees = h.fee * nights * rooms + h.once;
    const breakfast = h.breakfast ? 0 : bfCost * guests * nights;
    return { room, tax, fees, breakfast, total: room + tax + fees + breakfast };
  }

  const spec = {
    inputs: [
      { id: 'checkIn', label: 'Check-in', type: 'date', value: '2026-12-24' },
      { id: 'checkOut', label: 'Check-out', type: 'date', value: '2026-12-27' },
      { id: 'guests', label: 'Guests', type: 'number', value: '2' },
      { id: 'rooms', label: 'Rooms', type: 'number', value: '1' },
      { id: 'breakfast', label: 'Breakfast cost per person per day, when not included', type: 'number', value: '1,000', help: 'Your own estimate for eating out.' },
      { id: 'hotels', label: 'Hotels (rates per room per night)', type: 'rows', rowName: 'hotel', wide: true, columns: [
        { id: 'hotel', label: 'Hotel', placeholder: 'Hotel name' },
        { id: 'rate', label: 'Nightly rate', type: 'number' },
        { id: 'tax', label: 'Tax % on the rate', type: 'number', value: '16' },
        { id: 'fee', label: 'Fees per night', type: 'number', value: '0' },
        { id: 'once', label: 'One-time fees', type: 'number', value: '0' },
        { id: 'breakfast', label: 'Breakfast included?', type: 'select', value: 'no', options: [{ value: 'no', label: 'No' }, { value: 'yes', label: 'Yes' }] }],
        value: [
          { hotel: 'Hill View Hotel', rate: '12,000', tax: '16', fee: '0', once: '0', breakfast: 'yes' },
          { hotel: 'Mall Road Inn', rate: '8,800', tax: '16', fee: '500', once: '1,000', breakfast: 'no' },
          { hotel: 'Pine Guest House', rate: '9,000', tax: '0', fee: '0', once: '2,000', breakfast: 'no' }] },
      { id: 'currency', label: 'Currency label', type: 'text', value: 'Rs' }
    ],
    compute(v) {
      const inD = L.parseDate(v.checkIn, 'check-in'), outD = L.parseDate(v.checkOut, 'check-out');
      const nights = L.daysBetween(inD, outD);
      if (nights < 1) L.fail('Check-out must be at least one day after check-in.');
      if (nights > 90) L.fail('Compare stays of up to 90 nights.');
      const guests = L.num(v.guests, 'guests', { integer: true, min: 1, max: 100 });
      const rooms = L.num(v.rooms, 'rooms', { integer: true, min: 1, max: 50 });
      if (rooms > guests) L.fail('There are more rooms than guests: check both numbers.');
      const bfCost = str(v.breakfast) ? L.num(v.breakfast, 'breakfast cost', { min: 0, max: 1e6 }) : 0;
      const cur = str(v.currency);
      if (cur.length > 5) L.fail('Keep the currency label to 5 characters or fewer.');
      const m = n => (cur ? cur + ' ' : '') + L.fmt(n, 0);
      const hotels = readHotels(Array.isArray(v.hotels) ? v.hotels : []);
      if (!hotels.length) L.fail('Add at least one hotel with its nightly rate.');
      const rows = hotels.map(h => Object.assign({ h }, cost(h, nights, rooms, guests, bfCost))).sort((a, b) => a.total - b.total);
      const best = rows[0];
      const lowestRate = hotels.slice().sort((a, b) => a.rate - b.rate)[0];
      const items = [
        { label: 'Cheapest stay', value: `${best.h.name}: ${m(best.total)}` },
        { label: 'Stay', value: `${nights} night${nights === 1 ? '' : 's'}, ${guests} guest${guests === 1 ? '' : 's'}, ${rooms} room${rooms === 1 ? '' : 's'}` },
        { label: 'Cheapest per night / per person per night', value: `${m(best.total / nights)} / ${m(best.total / nights / guests)}` }
      ];
      if (rows.length > 1) items.push({ label: 'Most expensive', value: `${rows[rows.length - 1].h.name}: ${m(rows[rows.length - 1].total - best.total)} more` });
      if (lowestRate !== best.h && rows.length > 1) items.push({ label: 'Watch out', value: `${lowestRate.name} has the lowest advertised rate but costs ${m(rows.find(r => r.h === lowestRate).total - best.total)} more in total` });
      return {
        items,
        bars: rows.map(r => ({ label: r.h.name, value: r.total, display: m(r.total) })),
        table: { caption: 'Real cost of each stay, cheapest first', columns: ['Hotel', 'Room', 'Tax', 'Fees', 'Breakfast', 'Total', 'Per night', 'More than cheapest'],
          rows: rows.map(r => [r.h.name, m(r.room), m(r.tax), m(r.fees), r.h.breakfast ? 'Included' : m(r.breakfast), m(r.total), m(r.total / nights), r === best ? '—' : m(r.total - best.total)]) },
        note: 'Tax is charged on the room rate; type fees as the hotel shows them. Hotel tax differs by province and city (16% is only an example): use the rate on each booking. Totals are rounded to whole units.'
      };
    }
  };
  return { meta, spec, cost, readHotels };
});
