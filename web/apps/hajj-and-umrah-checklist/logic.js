(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'hajj-and-umrah-checklist', name: 'Hajj & Umrah Checklist', tagline: 'Packing and ritual checklist',
    features: ['Documents, packing and ritual steps for Umrah, and for Hajj Tamattu, Ifrad or Qiran', 'Steps for men and for women (ihram clothes, talbiyah, raml, hair cutting)',
      'Enter the date of 8 Dhul Hijjah and every Hajj day gets its calendar date', 'Tick off items by number and see what is left',
      'Ritual order as given in the Saudi Ministry of Hajj and Umrah pilgrim guide and Pakistan\u2019s Ministry of Religious Affairs Hajj guide'] };

  const TRIPS = { umrah: 'Umrah', tamattu: 'Hajj Tamattu (Umrah first, then Hajj)', ifrad: 'Hajj Ifrad (Hajj only)', qiran: 'Hajj Qiran (Umrah and Hajj in one ihram)' };
  const WHO = { man: 'Man', woman: 'Woman' };
  const PARTS = { all: 'Everything', documents: 'Documents', packing: 'Packing', rituals: 'Ritual steps' };

  function documents(hajj) {
    return [
      ['Passport', 'Valid for at least 6 months after you return'],
      [hajj ? 'Hajj visa and Nusuk / scheme papers' : 'Umrah visa (e-visa printout)', 'Keep a photo of it on your phone too'],
      ['CNIC', 'And photocopies of passport, visa and CNIC kept apart from the originals'],
      ['Meningitis (ACYW) vaccination certificate', 'Saudi Arabia requires it for pilgrims; check the Saudi Ministry of Health\u2019s current requirements before you travel'],
      ['Polio vaccination certificate', 'Asked of travellers leaving Pakistan; get it from a government vaccination centre'],
      ['Return air ticket and hotel or package details', 'Printed and on your phone'],
      ['Group leader\u2019s and hotel\u2019s phone numbers on a card', 'With your name, hotel and group number, in your pocket at all times'],
      ['Saudi riyals and a debit card that works abroad', 'Tell your bank you are travelling']
    ];
  }
  function packing(hajj, man) {
    const p = man
      ? [['Ihram: two plain white unstitched sheets, plus a spare set', 'One wrapped round the waist, one over the shoulders'], ['Ihram belt with pockets', 'Holds money and documents']]
      : [['Loose, modest everyday clothes and scarves for ihram', 'No special colour needed; do not wear a niqab or gloves while in ihram'], ['Hair clips and safety pins', 'To keep the scarf in place']];
    p.push(['Sandals that leave the top of the foot uncovered', man ? 'Men in ihram must not cover the top of the foot' : 'Comfortable and easy to slip off at mosque doors'],
      ['Unscented soap, shampoo, deodorant and lip balm', 'Perfume and scented products are not allowed once you are in ihram'],
      ['Comfortable walking shoes and socks', 'For days when you are not in ihram'],
      ['Personal medicines with the prescription', 'Enough for the whole trip, plus ORS sachets, plasters and pain relief'],
      ['Small bag for your shoes', 'To carry them inside the mosque'],
      ['Refillable water bottle and an umbrella', 'An umbrella is allowed in ihram and helps in the heat'],
      ['Phone, charger, power bank and a plug adapter', 'Saudi sockets are mostly the three-pin UK type'],
      ['Small dua book or pocket Quran and prayer mat', 'Lightweight']);
    if (hajj) p.push(['Light sleeping mat and small bag for pebbles', 'For the night at Muzdalifah and the stoning at Mina'], ['Nail clipper and small scissors', 'Cut nails before ihram; scissors for cutting hair after']);
    return p;
  }
  function umrahSteps(man, label) {
    return [
      [label + ': make the intention and enter ihram at or before the miqat', 'From Pakistan by air the miqat is Yalamlam: put on ihram before the flight and make the intention before the plane passes it'],
      ['Say the talbiyah often', man ? 'Aloud for men, from the intention until you start tawaf' : 'Quietly for women, from the intention until you start tawaf'],
      ['Tawaf: 7 rounds of the Kaaba, anticlockwise, starting at the Black Stone line', man ? 'Men keep the right shoulder uncovered (idtiba) and walk briskly (raml) in the first 3 rounds' : 'Walk at a normal pace; stay with your group'],
      ['Pray 2 rakat behind Maqam Ibrahim (or anywhere in the mosque) and drink Zamzam', ''],
      ['Sa\u2019i: 7 laps between Safa and Marwah, starting at Safa and ending at Marwah', man ? 'Men walk quickly between the green lights' : 'Women walk at a normal pace throughout'],
      [man ? 'Shave the head (halq) or cut the hair short all over (taqsir)' : 'Cut a fingertip length from the end of the hair (taqsir)', 'This completes the Umrah; ihram restrictions end']
    ];
  }
  /** Hajj days as [day of Dhul Hijjah, step, note]. */
  function hajjSteps(trip, man) {
    const s = [];
    const hairStep = man ? 'Shave the head or cut the hair short' : 'Cut a fingertip length of hair';
    if (trip === 'tamattu') {
      s.push(...umrahSteps(man, 'Umrah').map(x => [null, x[0], x[1]]));
      s.push([8, 'Put on ihram for Hajj where you stay in Makkah, make the intention and go to Mina', 'Pray Zuhr, Asr, Maghrib, Isha and the next Fajr in Mina']);
    } else {
      s.push([null, (trip === 'qiran' ? 'Make the intention for Umrah and Hajj together' : 'Make the intention for Hajj only') + ' and enter ihram at or before the miqat', 'From Pakistan by air the miqat is Yalamlam; stay in ihram until the 10th']);
      s.push([null, 'Tawaf al-Qudum (arrival tawaf) on reaching Makkah', 'You may do the Sa\u2019i of Hajj after it; then it is not repeated after Tawaf al-Ifadah']);
      s.push([8, 'Go to Mina in your ihram', 'Pray Zuhr, Asr, Maghrib, Isha and the next Fajr in Mina']);
    }
    s.push([9, 'Day of Arafah: be at Arafat from after midday until sunset', 'Standing at Arafat is the essential pillar of Hajj; make dua and do not leave before sunset']);
    s.push([9, 'After sunset go to Muzdalifah: pray Maghrib and Isha together and spend the night', 'Pick up small pebbles for the stoning']);
    s.push([10, 'Stone Jamrat al-Aqabah (the big pillar) with 7 pebbles', 'Stop the talbiyah when you start']);
    if (trip !== 'ifrad') s.push([10, 'Sacrifice (hady), or make sure your group or bank coupon has done it', 'Required for Tamattu and Qiran']);
    s.push([10, hairStep, 'After this you may change out of ihram; the last restriction (marital relations) ends after Tawaf al-Ifadah']);
    s.push([10, trip === 'tamattu' ? 'Tawaf al-Ifadah and the Sa\u2019i of Hajj' : 'Tawaf al-Ifadah (and the Sa\u2019i of Hajj if you did not do it after Tawaf al-Qudum)', 'Can also be done on the following days']);
    s.push([11, 'Stay in Mina; after midday stone all three pillars, 7 pebbles each', 'Small, middle, then big']);
    s.push([12, 'Stone all three pillars again after midday', 'You may leave Mina before sunset, or stay and stone again on the 13th']);
    s.push([null, 'Tawaf al-Wada (farewell tawaf) just before you leave Makkah', '']);
    return s;
  }

  /** "1, 3-5" -> Set of item numbers, each 1..max. */
  function ticked(text, max) {
    const out = new Set();
    for (const part of String(text || '').split(/[,\s]+/).filter(Boolean)) {
      const m = /^(\d+)(?:-(\d+))?$/.exec(part);
      if (!m) L.fail(`"${part}" is not an item number. Type numbers from the list, like 1, 2, 5-7.`);
      const a = L.num(m[1], 'item number', { integer: true, min: 1 }), b = m[2] ? L.num(m[2], 'item number', { integer: true, min: 1 }) : a;
      if (b < a) L.fail(`"${part}": write the smaller number first, like 5-7.`);
      if (b > max) L.fail(`The list has only ${max} items, so there is no item ${b}.`);
      for (let i = a; i <= b; i++) out.add(i);
    }
    return out;
  }

  const spec = {
    inputs: [
      { id: 'trip', label: 'Trip', type: 'select', value: 'tamattu', options: Object.keys(TRIPS).map(k => ({ value: k, label: TRIPS[k] })) },
      { id: 'who', label: 'Checklist for', type: 'select', value: 'man', options: Object.keys(WHO).map(k => ({ value: k, label: WHO[k] })) },
      { id: 'part', label: 'Show', type: 'select', value: 'all', options: Object.keys(PARTS).map(k => ({ value: k, label: PARTS[k] })) },
      { id: 'day8', label: 'Date of 8 Dhul Hijjah (Hajj only, optional)', type: 'date', value: '2027-05-14', help: 'As announced by Saudi Arabia; the Hajj days get calendar dates from it.' },
      { id: 'done', label: 'Done (item numbers, like 1-5, 8)', type: 'text', value: '' }
    ],
    compute(v) {
      L.choice(TRIPS, v.trip, 'trip'); L.choice(WHO, v.who, 'traveller'); L.choice(PARTS, v.part, 'section');
      const hajj = v.trip !== 'umrah', man = v.who === 'man';
      let day8 = null;
      if (hajj && String(v.day8 || '').trim()) day8 = L.parseDate(v.day8, 'date of 8 Dhul Hijjah', { minYear: 2000, maxYear: 2200 });
      const when = d => (d === null ? '' : `${d} Dhul Hijjah` + (day8 ? ` (${L.longDate(L.addDays(day8, d - 8)).replace(/ \d{4}$/, '')})` : ''));
      const rows = [];
      if (v.part === 'all' || v.part === 'documents') documents(hajj).forEach(x => rows.push(['Documents', x[0], x[1], '']));
      if (v.part === 'all' || v.part === 'packing') packing(hajj, man).forEach(x => rows.push(['Packing', x[0], x[1], '']));
      if (v.part === 'all' || v.part === 'rituals') {
        if (hajj) hajjSteps(v.trip, man).forEach(x => rows.push(['Ritual', x[1], x[2], when(x[0])]));
        else umrahSteps(man, 'Umrah').forEach(x => rows.push(['Ritual', x[0], x[1], '']));
      }
      const done = ticked(v.done, rows.length);
      const left = rows.map((r, i) => [i + 1, r]).filter(([n]) => !done.has(n));
      const rituals = rows.filter(r => r[0] === 'Ritual').length;
      return {
        items: [
          { label: 'Next', value: left.length ? `${left[0][0]}. ${left[0][1][1]}` : 'All done. May Allah accept it.' },
          { label: 'Progress', value: `${done.size} of ${rows.length} done` },
          { label: 'Ritual steps', value: rituals ? `${rituals} for ${TRIPS[v.trip]}` : 'Not shown' },
          { label: 'Hajj days', value: !hajj ? 'Umrah has no fixed days' : day8 ? `${L.longDate(day8)} to ${L.longDate(L.addDays(day8, 4))}` : 'Enter the date of 8 Dhul Hijjah to see dates' }
        ],
        bars: [{ label: 'Done', value: done.size, max: rows.length, display: `${done.size}/${rows.length}` }],
        table: { caption: TRIPS[v.trip] + ' checklist', columns: ['#', 'Part', 'Item or step', 'Notes', 'Day', 'Done'], rows: rows.map((r, i) => [i + 1, r[0], r[1], r[2], r[3], done.has(i + 1) ? 'Yes' : '']) },
        note: 'The order of the rites follows the Saudi Ministry of Hajj and Umrah pilgrim guide (Nusuk) and the Hajj guide of Pakistan\u2019s Ministry of Religious Affairs. Details differ between schools of fiqh, so follow your group\u2019s scholar, and check visa and health rules on the official websites before you travel.'
      };
    }
  };
  return { meta, spec, hajjSteps, umrahSteps };
});
