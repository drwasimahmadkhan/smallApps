(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'cover-letter-builder',
    name: 'Cover Letter Builder',
    tagline: 'Structured cover letter from your details',
    features: ['A complete one-page letter: your details, date, employer, subject line, greeting, four short paragraphs and sign-off',
      'Turns your skills and achievements into a clear strengths paragraph and bullet points', 'Checks the length (aim for 250–400 words) and your email address',
      'Copy or download the letter as plain text to paste into an email or a document']
  };
  const SIGNOFFS = ['Yours sincerely', 'Kind regards', 'Yours faithfully', 'Best regards'];
  const str = x => String(x === undefined || x === null ? '' : x).trim();
  const lines = x => String(x === undefined || x === null ? '' : x).split(/\r?\n/).map(s => s.trim().replace(/^[-*•]\s*/, '')).filter(Boolean);

  // L.num also reads 0x/0b/0o forms; only plain decimal numbers are accepted here.
  function num(value, label, opts) {
    const s = String(value === undefined || value === null ? '' : value).trim().replace(/,/g, '');
    if (s !== '' && !/^[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?$/i.test(s)) L.fail(`Enter a valid number for ${label}.`);
    return L.num(value, label, opts);
  }

  /** "a and b", or "a, b, and c" (the last comma keeps skills like "QuickBooks and Excel" readable). */
  function list(items) {
    if (items.length < 3) return items.join(' and ');
    return items.slice(0, -1).join(', ') + ', and ' + items[items.length - 1];
  }
  const sentence = s => { const t = s.trim(); return /[.!?]$/.test(t) ? t : t + '.'; };

  function need(v, id, label, max) {
    const s = str(v[id]);
    if (!s) L.fail(`Fill in ${label}.`);
    if (s.length > max) L.fail(`${label.charAt(0).toUpperCase() + label.slice(1)} is too long (keep it under ${max} characters).`);
    return s;
  }

  function build(v) {
    const name = need(v, 'name', 'your name', 80), company = need(v, 'company', 'the company name', 120), role = need(v, 'role', 'the job title', 120);
    const email = str(v.email), phone = str(v.phone), city = str(v.city).slice(0, 80), manager = str(v.manager).slice(0, 80), source = str(v.source).slice(0, 120);
    if (email && !/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(email)) L.fail('The email address does not look right (like name@example.com).');
    if (phone && !/^\+?[0-9][0-9 ()-]{6,19}$/.test(phone)) L.fail('The phone number should be digits, spaces or dashes, like 0300-1234567 or +92 300 1234567.');
    if (!email && !phone) L.fail('Add an email address or a phone number so they can reach you.');
    const date = str(v.date) ? L.parseDate(v.date, 'Date') : L.parseDate(L.todayISO());
    const years = str(v.years) === '' ? null : num(v.years, 'Years of experience', { min: 0, max: 60 });
    const background = str(v.background).replace(/[.]+$/, '').slice(0, 200);
    const skills = lines(v.skills), wins = lines(v.achievements);
    if (skills.length > 8) L.fail('List at most 8 skills: pick your strongest.');
    if (wins.length > 5) L.fail('List at most 5 achievements: pick your best.');
    if (skills.concat(wins).some(s => s.length > 250)) L.fail('Keep each skill and achievement under 250 characters.');
    const why = str(v.why).slice(0, 1200);
    const signoff = SIGNOFFS.includes(v.signoff) ? v.signoff : L.fail('Choose a sign-off.');

    const yrs = years === null ? '' : years === 0 ? 'As someone starting out' : `With ${L.fmtSmart(years, 1)} year${years === 1 ? '' : 's'} of experience`;
    let p1 = `I am writing to apply for the ${role} position at ${company}` + (source ? `, which I saw advertised on ${source}.` : '.');
    if (yrs || background) p1 += ` ${yrs || 'As'}${background ? (yrs ? ' as ' : ' ') + background : ''}, I am confident I can make a real contribution to your team.`;
    const paras = [p1];
    if (skills.length || wins.length) {
      let p2 = skills.length ? `My main strengths are ${list(skills)}.` : '';
      if (wins.length) p2 += (skills.length ? ' ' : '') + 'Recent results include:\n' + wins.map(w => '- ' + sentence(w)).join('\n');
      paras.push(p2);
    }
    if (why) paras.push(sentence(why));
    paras.push(`I would welcome the chance to discuss how I can help ${company}. Thank you for considering my application. ` +
      `I can be reached ${[phone ? `on ${phone}` : '', email ? `at ${email}` : ''].filter(Boolean).join(' or ')}.`);
    const head = [name, [city, phone, email].filter(Boolean).join(' | '), '', L.longDate(date).replace(/^\w+, /, ''), '', manager || 'The Hiring Manager', company, '',
      `Subject: Application for the post of ${role}`, '', `Dear ${manager || 'Hiring Manager'},`, '', ''].join('\n');
    const letter = head + paras.join('\n\n') + `\n\n${signoff},\n\n${name}`;
    return { letter, paras: paras.length, words: (letter.match(/[\p{L}\p{N}]+(?:['’@.-][\p{L}\p{N}]+)*/gu) || []).length };
  }

  const spec = {
    inputs: [
      { id: 'name', label: 'Your full name', type: 'text', value: 'Ayesha Khan' },
      { id: 'email', label: 'Email', type: 'text', value: 'ayesha.khan@example.com' },
      { id: 'phone', label: 'Phone', type: 'text', value: '0300-1234567' },
      { id: 'city', label: 'City', type: 'text', value: 'Lahore' },
      { id: 'date', label: 'Date (blank for today)', type: 'date', value: '' },
      { id: 'company', label: 'Company', type: 'text', value: 'Sunrise Textiles' },
      { id: 'manager', label: 'Hiring manager\'s name (blank for "Hiring Manager")', type: 'text', value: '' },
      { id: 'role', label: 'Job title', type: 'text', value: 'Accounts Officer' },
      { id: 'source', label: 'Where you saw the job (optional)', type: 'text', value: 'Rozee.pk' },
      { id: 'years', label: 'Years of experience (optional)', type: 'number', value: '3' },
      { id: 'background', label: 'Your current or last role, in a few words', type: 'text', value: 'an accounts assistant at a garments exporter', wide: true, help: 'It follows "With 3 years of experience as ...", so start with a or an.' },
      { id: 'skills', label: 'Key skills (one per line, up to 8)', type: 'textarea', rows: 4, value: 'bank reconciliations\nQuickBooks and Excel\nsales tax returns', help: 'Write them as they would read in a sentence: "My main strengths are ...".' },
      { id: 'achievements', label: 'Achievements (one per line, up to 5)', type: 'textarea', rows: 4, value: 'Cut month-end closing from 10 days to 6\nCleared a backlog of 400 unreconciled entries' },
      { id: 'why', label: 'Why this company? (one or two sentences)', type: 'textarea', rows: 3, value: 'Sunrise Textiles is known for its export growth, and I would like to help keep its accounts accurate as it expands.', wide: true },
      { id: 'signoff', label: 'Sign-off', type: 'select', value: 'Yours sincerely', options: SIGNOFFS }
    ],
    compute(v) {
      const r = build(v);
      const verdict = r.words < 200 ? 'short: add a result or two' : r.words > 450 ? 'long: trim to one page (250–400 words)' : 'a good length';
      return {
        items: [
          { label: 'Words', value: `${r.words} (${verdict})` },
          { label: 'Paragraphs in the body', value: String(r.paras) },
          { label: 'Greeting', value: `Dear ${str(v.manager) || 'Hiring Manager'},` },
          { label: 'Sign-off', value: v.signoff + ',' }
        ],
        text: r.letter, filename: 'cover-letter.txt',
        note: 'A starting point: read it aloud, make each line true and specific to this job, and add the company\'s address if the advert asks for a posted letter.'
      };
    }
  };
  return { meta, spec, build };
});
