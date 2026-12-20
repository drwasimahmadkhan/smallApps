(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'visa-document-checklist', name: 'Visa Document Checklist', tagline: 'Common visa documents checklist',
    features: ['Checklist built from the purpose of travel and your work or study situation', 'Checks that your passport stays valid 6 months past your return date',
      'Extra papers for sponsors, children and earlier visits', 'Tick off what you have by number and see what is still missing', 'Written for Pakistani passport holders (CNIC, FRC, FBR returns, Protector stamp)'] };

  const PURPOSES = { tourist: 'Tourism / holiday', family: 'Visiting family or friends', business: 'Business meeting or conference', student: 'Study', work: 'Work / employment', umrah: 'Umrah', transit: 'Transit through the country' };
  const JOBS = { employed: 'Salaried job', business: 'Own business / self-employed', student: 'Student', retired: 'Retired', home: 'Not working / homemaker', child: 'Child under 18' };

  // [document, why or what to check]
  const ALWAYS = [
    ['Passport (original)', 'Valid at least 6 months after you come back, with 2 or more blank pages'],
    ['Old passports', 'Bring them if they hold earlier visas'],
    ['Visa application form', 'Filled online or on paper, signed, with the appointment confirmation'],
    ['Photographs', 'Recent, white background; most embassies want 35 x 45 mm (check the size asked)'],
    ['CNIC copy', 'Front and back of your national ID card (for a child, the parents\u2019 CNICs)'],
    ['Polio vaccination certificate', 'Many countries ask travellers from Pakistan for one; get it from the government vaccination centre']
  ];
  const SHORT_STAY = [
    ['Return flight reservation', 'A reservation is usually enough; do not buy the ticket before the visa'],
    ['Accommodation proof', 'Hotel bookings for every night, or the host\u2019s invitation'],
    ['Travel medical insurance', 'Covering the whole stay (Schengen asks for at least EUR 30,000 of cover)'],
    ['Bank statement, last 6 months', 'Stamped by the bank, showing enough money for the trip'],
    ['Cover letter', 'Who you are, where and why you are going, dates, who pays, and that you will return']
  ];
  const BY_PURPOSE = {
    tourist: [['Day-by-day itinerary', 'Places and dates matching your hotel bookings']],
    family: [['Invitation letter from your host', 'With their address and the dates of your stay'], ['Host\u2019s passport or residence permit copy', 'Shows they live there legally'], ['Proof of relationship', 'FRC (Family Registration Certificate from NADRA) or birth/marriage certificate']],
    business: [['Invitation from the company you will visit', 'On letterhead, naming you, the dates and who pays'], ['Letter from your own company', 'Says you are travelling on its business'], ['Conference registration', 'If you are going to an event']],
    student: [['Admission letter', 'CAS, I-20, CoE or offer letter from the university'], ['Fee payment receipt', 'Proof the first fee or deposit is paid'], ['Academic documents', 'Degrees, transcripts and certificates, attested by HEC/IBCC where asked'], ['English test result', 'IELTS, PTE or TOEFL if the course asks for it'], ['Proof of funds', 'Bank statement or scholarship letter covering fees and living costs']],
    work: [['Job offer or employment contract', 'Signed by the employer'], ['Work permit or visa approval', 'Issued by the destination country'], ['Educational and experience certificates', 'Attested where asked'], ['Medical fitness report', 'From an approved centre (for Gulf jobs, a GAMCA-approved one)'], ['Protector of Emigrants stamp', 'From the Bureau of Emigration before you leave Pakistan for work']],
    umrah: [['Booking through an approved Umrah operator', 'Hotel and transport package'], ['Meningitis (ACYW) vaccination certificate', 'Saudi Arabia asks for it for Umrah'], ['Return ticket', 'Booked through your operator']],
    transit: [['Onward ticket', 'Showing you leave within the transit time'], ['Visa for your final destination', 'If that country needs one']]
  };
  const BY_JOB = {
    employed: [['Employment letter / NOC', 'From your employer: job title, salary, leave approved, and that you will return'], ['Salary slips, last 3 to 6 months', 'Matching the salary credits in your bank statement'], ['Income tax returns (FBR), last 2 years', 'Printouts from IRIS']],
    business: [['Business registration', 'NTN certificate, chamber of commerce membership or SECP papers'], ['Company bank statement, last 6 months', 'Stamped by the bank'], ['Income tax returns (FBR), last 2 years', 'Printouts from IRIS']],
    student: [['Letter from your school or university', 'Confirms you are enrolled and on leave for these dates'], ['Student ID card copy', '']],
    retired: [['Pension proof', 'Pension book or bank statement showing pension credits']],
    home: [['Spouse or family sponsor\u2019s papers', 'Their job letter or business papers and bank statement'], ['Marriage certificate (Nikah nama) or FRC', 'Shows the relationship to the sponsor']],
    child: [['Birth certificate / B-form (CRC)', 'From NADRA'], ['Parents\u2019 passports and CNIC copies', ''], ['School letter', 'If the trip falls in term time']]
  };
  const SPONSOR = [['Sponsor letter', 'Says who pays and their relationship to you'], ['Sponsor\u2019s bank statement and income proof', 'Last 6 months'], ['Sponsor\u2019s ID or passport copy', '']];
  const CHILD_ALONE = [['Consent letter (NOC) from the parent not travelling', 'Signed, with a copy of that parent\u2019s CNIC or passport']];
  const VISITED = [['Copies of earlier visas and entry/exit stamps', 'A good travel record helps']];

  function checklist(purpose, job, opts) {
    const list = ALWAYS.slice();
    if (purpose !== 'work' && purpose !== 'student') list.push(...(purpose === 'umrah' || purpose === 'transit' ? SHORT_STAY.filter(d => d[0] !== 'Return flight reservation' && d[0] !== 'Cover letter') : SHORT_STAY));
    list.push(...BY_PURPOSE[purpose], ...BY_JOB[job]);
    if (opts.sponsor) list.push(...SPONSOR);
    if (job === 'child' && opts.oneParent) list.push(...CHILD_ALONE);
    if (opts.visited) list.push(...VISITED);
    const seen = new Set();
    return list.filter(d => (seen.has(d[0]) ? false : seen.add(d[0])));
  }

  /** "1, 3-5, 9" -> Set of numbers, each 1..max. */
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
      { id: 'purpose', label: 'Purpose of travel', type: 'select', value: 'tourist', options: Object.keys(PURPOSES).map(k => ({ value: k, label: PURPOSES[k] })) },
      { id: 'job', label: 'You are', type: 'select', value: 'employed', options: Object.keys(JOBS).map(k => ({ value: k, label: JOBS[k] })) },
      { id: 'travel', label: 'Travel date', type: 'date', value: '2027-06-10' },
      { id: 'back', label: 'Return date', type: 'date', value: '2027-06-24' },
      { id: 'expiry', label: 'Passport expiry date', type: 'date', value: '2027-11-30' },
      { id: 'sponsor', label: 'Someone else is paying for the trip', type: 'checkbox', value: false },
      { id: 'oneParent', label: 'Child travelling without both parents', type: 'checkbox', value: false },
      { id: 'visited', label: 'I have had visas before', type: 'checkbox', value: true },
      { id: 'have', label: 'Items you already have (numbers, like 1, 3, 5-7)', type: 'text', value: '1, 4, 5', wide: true }
    ],
    compute(v) {
      L.choice(PURPOSES, v.purpose, 'purpose of travel');
      L.choice(JOBS, v.job, 'work or study situation');
      const purpose = v.purpose, job = v.job;
      const travel = L.parseDate(v.travel, 'travel date', { minYear: 1900, maxYear: 2200 });
      const back = L.parseDate(v.back, 'return date', { minYear: 1900, maxYear: 2200 });
      const expiry = L.parseDate(v.expiry, 'passport expiry date', { minYear: 1900, maxYear: 2200 });
      if (back < travel) L.fail('The return date is before the travel date.');
      const on = x => x === true || x === 'true' || x === 'on';
      if (on(v.oneParent) && job !== 'child') L.fail('"Child travelling without both parents" applies only when "You are" is set to Child under 18.');
      const list = checklist(purpose, job, { sponsor: on(v.sponsor), oneParent: on(v.oneParent), visited: on(v.visited) });
      const have = ticked(v.have, list.length);
      const needBy = L.addMonths(back, 6);
      const days = L.daysBetween(travel, back) + 1;
      let passport;
      if (expiry < travel) passport = `EXPIRED before you travel (${L.formatDate(expiry)}). Renew it first.`;
      else if (expiry < needBy) { const short = L.daysBetween(expiry, needBy); passport = `Renew first: it must be valid to at least ${L.formatDate(needBy)}, ${short} day${short === 1 ? '' : 's'} after it expires.`; }
      else passport = `OK: valid to ${L.formatDate(expiry)}, beyond ${L.formatDate(needBy)} (6 months after return).`;
      const missing = list.map((d, i) => i + 1).filter(n => !have.has(n));
      const warnings = [];
      if (['tourist', 'family', 'business', 'umrah', 'transit'].includes(purpose) && days > 90) warnings.push(`Your stay is ${days} days; short-stay visas (like Schengen) usually allow at most 90 days.`);
      return {
        items: [
          { label: 'Ready', value: `${have.size} of ${list.length} documents`, highlight: true },
          { label: 'Passport', value: passport },
          { label: 'Trip length', value: `${days} day${days === 1 ? '' : 's'} (${L.formatDate(travel)} to ${L.formatDate(back)})` },
          { label: 'Still to get', value: missing.length ? missing.join(', ') : 'nothing, you have every item on this list' }
        ].concat(warnings.map(w => ({ label: 'Check', value: w }))),
        table: { caption: `${PURPOSES[purpose]} · ${JOBS[job]}`, columns: ['No.', 'Document', 'Notes', 'Status'],
          rows: list.map((d, i) => [i + 1, d[0], d[1], have.has(i + 1) ? 'Ready' : 'To get']) },
        note: 'These are the documents most embassies commonly ask for. Every country and visa type has its own list and it changes: always check the embassy or visa centre website (VFS, TLS, Gerry\u2019s) before you apply.'
      };
    }
  };
  return { meta, spec, checklist, ticked };
});
