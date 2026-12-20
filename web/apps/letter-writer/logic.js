(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'letter-writer', name: 'Letter Writer', tagline: 'Formal letters for leave, complaint and request',
    features: ['Leave applications for school, college or office, with the number of days worked out', 'Complaint and request letters in a polite, formal tone',
      'Correct layout: address, date, subject, salutation, body, closing', 'Picks the matching closing (Yours obediently, faithfully or sincerely)', 'Copy, print or download as text'] };

  const KINDS = {
    schoolLeave: 'Leave application (school or college)', officeLeave: 'Leave application (office)', complaint: 'Complaint', request: 'Request'
  };
  const clean = s => String(s || '').trim().replace(/[ \t]+/g, ' ');
  const sentence = s => { const t = clean(s); return !t ? '' : /[.!?]$/.test(t) ? t : t + '.'; };
  const cap = s => s.charAt(0).toUpperCase() + s.slice(1);
  const longDate = d => `${d.getUTCDate()} ${L.MONTHS[d.getUTCMonth()]} ${d.getUTCFullYear()}`;

  /** Days from `a` to `b` counting both ends, and how many are Monday to Friday. */
  function leaveDays(a, b) {
    const total = L.daysBetween(a, b) + 1;
    let weekdays = 0;
    for (let i = 0; i < total; i++) { const w = L.addDays(a, i).getUTCDay(); if (w !== 0 && w !== 6) weekdays++; }
    return { total, weekdays };
  }

  /** Wrap long paragraphs at 80 columns so the text reads well when pasted into email or printed. */
  function wrap(text, width) {
    const out = [];
    for (const para of text.split('\n')) {
      let line = '';
      for (const w of para.split(' ').filter(Boolean)) {
        if (line && line.length + 1 + w.length > width) { out.push(line); line = w; } else line = line ? line + ' ' + w : w;
      }
      out.push(line);
    }
    return out.join('\n');
  }

  function write(v) {
    const kind = v.kind;
    if (!KINDS[kind]) L.fail('Choose the kind of letter.');
    const name = clean(v.fromName);
    if (!name) L.fail('Enter your name for the signature.');
    if (name.length > 80) L.fail('The name is too long (over 80 characters).');
    const toLines = String(v.to || '').split(/\r?\n/).map(clean).filter(Boolean);
    if (!toLines.length) L.fail('Enter who the letter is to, for example The Principal on the first line and the school on the next.');
    if (toLines.length > 8) L.fail('Use at most 8 lines for the address.');
    const fromLines = String(v.fromDetails || '').split(/\r?\n/).map(clean).filter(Boolean).slice(0, 6);
    const reason = clean(v.reason).replace(/[.!?]+$/, '');
    if (reason.length < 3) L.fail(kind.endsWith('Leave') ? 'Write the reason for the leave, for example "fever" or "my sister\'s wedding".' : kind === 'complaint' ? 'Write what the complaint is about, for example "the broken street light outside house 12".' : 'Write what you are asking for, for example "a character certificate".');
    if (reason.length > 300) L.fail('Keep the reason short (under 300 characters) and put more in the details box.');
    const details = clean(v.details);
    if (details.length > 3000) L.fail('The details are too long (over 3,000 characters).');
    const date = L.parseDate(v.date, 'Letter date');
    const contact = clean(v.contact);

    let days = null, from, to;
    if (kind.endsWith('Leave')) {
      from = L.parseDate(v.leaveFrom, 'Leave from');
      to = L.parseDate(v.leaveTo || v.leaveFrom, 'Leave to');
      if (to < from) L.fail('The last day of leave must be on or after the first day.');
      days = leaveDays(from, to);
      if (days.total > 366) L.fail('A leave of more than a year needs a different kind of letter; check the dates.');
    }
    const span = days && (days.total === 1 ? `on ${longDate(from)}` : `from ${longDate(from)} to ${longDate(to)} (${days.total} days)`);
    const subject = clean(v.subject) || {
      schoolLeave: days && days.total === 1 ? `Application for leave on ${longDate(from)}` : `Application for ${days ? days.total : ''} days' leave`,
      officeLeave: days && days.total === 1 ? `Leave request for ${longDate(from)}` : `Leave request for ${days ? days.total : ''} days`,
      complaint: `Complaint about ${reason}`, request: `Request for ${reason}`
    }[kind];

    const named = clean(v.toName);
    const salutation = named ? `Dear ${named},` : v.salutation === 'dear' ? 'Dear Sir/Madam,' : v.salutation === 'sir' ? 'Respected Sir,' : v.salutation === 'madam' ? 'Respected Madam,' : 'Respected Sir/Madam,';
    const closing = named ? 'Yours sincerely,' : kind === 'schoolLeave' ? 'Yours obediently,' : 'Yours faithfully,';

    const contactLine = contact ? ` I can be reached at ${contact}.` : '';
    let body;
    if (kind === 'schoolLeave') body = [`With due respect, I state that I will not be able to attend classes ${span} because of ${reason}. ${sentence(details)}`.trim(),
      `Kindly grant me leave for ${days.total === 1 ? 'this day' : 'these days'}. I will make up for the work I miss.`];
    else if (kind === 'officeLeave') body = [`I am writing to request leave ${span} because of ${reason}. ${sentence(details)}`.trim(),
      `I will hand over my pending work before I go.${contactLine} I would be grateful if you could approve this leave.`];
    else if (kind === 'complaint') body = [`I am writing to complain about ${reason}. ${sentence(details)}`.trim(),
      `I request you to look into this matter and take the necessary action at the earliest.${contactLine} I look forward to your reply.`];
    else body = [`I am writing to request ${reason}. ${sentence(details)}`.trim(),
      `I would be grateful if you could consider my request.${contactLine} Thank you for your time.`];
    if (kind === 'schoolLeave' && contact) body[1] += contactLine;

    const toBlock = ['To', ...toLines.map((l, i) => i < toLines.length - 1 ? l.replace(/,?$/, ',') : l.replace(/[.,]?$/, '.'))];
    const letter = [toBlock.join('\n'), `Date: ${longDate(date)}`, `Subject: ${cap(subject)}`, salutation, ...body.map(p => wrap(p, 80)), [closing, name, ...fromLines].join('\n')].join('\n\n');
    return { letter, subject: cap(subject), days, closing, salutation };
  }

  const today = () => L.todayISO();
  const spec = {
    inputs: [
      { id: 'kind', label: 'Letter', type: 'select', value: 'schoolLeave', options: Object.keys(KINDS).map(k => ({ value: k, label: KINDS[k] })) },
      { id: 'to', label: 'To (one line each: title, organisation, city)', type: 'textarea', rows: 3, value: 'The Principal\nGovernment Girls High School\nMultan' },
      { id: 'toName', label: 'Their name, if you know it (optional, e.g. Mr. Ahmed)', type: 'text', value: '' },
      { id: 'salutation', label: 'Greeting', type: 'select', value: 'respected', options: [{ value: 'respected', label: 'Respected Sir/Madam' }, { value: 'sir', label: 'Respected Sir' }, { value: 'madam', label: 'Respected Madam' }, { value: 'dear', label: 'Dear Sir/Madam' }] },
      { id: 'fromName', label: 'Your name', type: 'text', value: 'Ayesha Khan' },
      { id: 'fromDetails', label: 'Your class, roll number, job title or address (optional)', type: 'textarea', rows: 2, value: 'Class 9-B, Roll No. 23' },
      { id: 'date', label: 'Date of the letter', type: 'date', value: today },
      { id: 'leaveFrom', label: 'Leave from (leave letters)', type: 'date', value: '2026-12-18' },
      { id: 'leaveTo', label: 'Leave to (leave letters)', type: 'date', value: '2026-12-21' },
      { id: 'reason', label: 'Reason or topic (e.g. fever / the broken street light / a character certificate)', type: 'text', value: 'high fever', wide: true },
      { id: 'details', label: 'More details (optional)', type: 'textarea', rows: 3, value: 'The doctor has advised me to rest at home.' },
      { id: 'contact', label: 'Phone or email (optional)', type: 'text', value: '' },
      { id: 'subject', label: 'Subject (optional, written for you if empty)', type: 'text', value: '' }
    ],
    compute(v) {
      const r = write(v);
      const items = [{ label: 'Subject', value: r.subject }];
      if (r.days) items.push({ label: 'Days of leave', value: `${r.days.total} (${r.days.weekdays} of them Monday to Friday)` });
      items.push({ label: 'Greeting and closing', value: `${r.salutation} … ${r.closing}` }, { label: 'Words', value: String((r.letter.match(/\S+/g) || []).length) });
      return { items, text: r.letter, filename: 'letter.txt',
        note: 'Read it through and change anything that does not sound like you. Sign above your name if you print it.' };
    }
  };
  return { meta, spec, write, leaveDays };
});
