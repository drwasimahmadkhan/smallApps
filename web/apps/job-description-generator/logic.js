(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'job-description-generator', name: 'Job Description Generator', tagline: 'Structured job posts',
    features: ['A complete post: about the company, the role, what you will do, what you need, benefits and how to apply', 'Monthly salary range in rupees with the yearly figure worked out',
      'Counts the days the advert stays open', 'Flags wording that puts good people off (salesman, young, he, age limits) and suggests a fix', 'Copy or download as text for Rozee, LinkedIn or a newspaper ad'] };

  const TYPES = { full: 'Full-time', part: 'Part-time', contract: 'Contract', intern: 'Internship' };
  const MODES = { onsite: 'On-site', hybrid: 'Hybrid', remote: 'Remote' };
  // Wording that narrows the pool of applicants or reads as biased, with a plainer choice.
  const WORDING = [
    [/\bsales(?:man|men)\b/i, 'salesperson'], [/\b(?:chair|fore)m[ae]n\b/i, 'chair, supervisor'], [/\bmanpower\b/i, 'staff, team'],
    [/\b(?:he|him|his)\b/i, 'you, or they'], [/\b(?:young|youthful)\b/i, 'leave age out; describe the skill instead'],
    [/\bage (?:limit|between|below|under|up ?to|not more than)\b|\bunder \d\d years\b/i, 'leave out age limits unless the law requires them'],
    [/\b(?:male|female|males|females) only\b/i, 'open to all, unless the job truly needs it (and say why)'],
    [/\bnative (?:english|urdu) speakers?\b/i, 'fluent in English or Urdu'], [/\b(?:rock ?star|ninja|guru)\b/i, 'skilled or experienced'],
    [/\bguys\b/i, 'everyone, team'], [/\bgood looking|smart looking|pleasant personality\b/i, 'professional manner']
  ];
  const str = x => String(x === undefined || x === null ? '' : x).trim();
  const list = (x, name, max) => {
    const out = String(x === undefined || x === null ? '' : x).split(/\r?\n/).map(s => s.trim().replace(/^([-*•]|\d+[.)])\s*/, '').replace(/\s+/g, ' ')).filter(Boolean);
    if (out.length > max) L.fail(`${name}: keep it to ${max} points or fewer.`);
    out.forEach((p, i) => { if (p.length > 200) L.fail(`${name}, point ${i + 1}: keep each point under 200 characters.`); });
    return out;
  };

  function money(v, label) {
    if (str(v) === '') return null;
    return L.num(v, label, { min: 0, max: 1e8 });
  }

  /** Words or phrases to rethink, each with a suggestion; a phrase is listed once. */
  function wordingCheck(text) {
    const found = [];
    for (const [re, fix] of WORDING) {
      const m = re.exec(text);
      if (m) found.push({ phrase: m[0], fix });
    }
    return found;
  }

  function build(v) {
    const title = str(v.title), company = str(v.company);
    if (!title) L.fail('Fill in the job title.');
    if (!company) L.fail('Fill in the company name.');
    if (title.length > 100 || company.length > 100) L.fail('Keep the job title and company name under 100 characters each.');
    const city = str(v.city).slice(0, 60);
    const type = L.choice(TYPES, v.type, 'job type'), mode = L.choice(MODES, v.mode, 'work mode');
    const lo = money(v.salaryMin, 'Lowest monthly salary'), hi = money(v.salaryMax, 'Highest monthly salary');
    if (lo !== null && hi !== null && lo > hi) L.fail('The lowest salary is more than the highest. Swap them.');
    const exp = str(v.experience) === '' ? null : L.num(v.experience, 'Years of experience', { min: 0, max: 40 });
    const about = str(v.about);
    if (about.length > 800) L.fail('Keep "about the company" under 800 characters.');
    const duties = list(v.duties, 'What you will do', 12), needs = list(v.needs, 'What you need', 12);
    const nice = list(v.nice, 'Nice to have', 8), perks = list(v.perks, 'Benefits', 10);
    if (!duties.length) L.fail('Add at least one point under "What you will do".');
    if (!needs.length) L.fail('Add at least one point under "What you need".');
    const email = str(v.email);
    if (!email) L.fail('Add the email address where people should apply.');
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(email)) L.fail('The email address does not look right (like jobs@example.com).');
    const posted = L.parseDate(v.posted, 'the posting date');
    const deadline = str(v.deadline) ? L.parseDate(v.deadline, 'the closing date') : null;
    const open = deadline ? L.daysBetween(posted, deadline) : null;
    if (open !== null && open < 0) L.fail('The closing date is before the posting date.');

    const rs = n => 'Rs ' + L.fmtLakh(n, 0);
    let salary = 'Not stated';
    if (lo !== null && hi !== null) salary = lo === hi ? `${rs(lo)} a month` : `${rs(lo)} to ${rs(hi)} a month`;
    else if (lo !== null) salary = `From ${rs(lo)} a month`;
    else if (hi !== null) salary = `Up to ${rs(hi)} a month`;
    let yearly = '';
    if (lo !== null && hi !== null) yearly = lo === hi ? rs(lo * 12) : `${rs(lo * 12)} to ${rs(hi * 12)}`;
    else if (lo !== null || hi !== null) yearly = rs((lo === null ? hi : lo) * 12);

    const bullets = a => a.map(x => '- ' + x).join('\n');
    const parts = [`${title.toUpperCase()}`, `${company}${city ? ' | ' + city : ''} | ${type} | ${mode}`, ''];
    if (about) parts.push('About us', about, '');
    parts.push('What you will do', bullets(duties), '', 'What you need');
    const need = needs.slice();
    if (exp !== null && exp > 0) need.unshift(`${L.fmtSmart(exp, 1)}+ year${exp === 1 ? '' : 's'} of relevant experience`);
    parts.push(bullets(need), '');
    if (nice.length) parts.push('Nice to have', bullets(nice), '');
    parts.push(`Salary: ${salary}`);
    if (perks.length) parts.push('', 'What we offer', bullets(perks));
    parts.push('', `How to apply: email your CV to ${email} with "${title}" in the subject line` + (deadline ? ` by ${L.longDate(deadline)}.` : '.'));
    const post = parts.join('\n');
    return { post, salary, yearly, open, deadline, words: (post.match(/[\p{L}\p{N}]+(?:['’.-][\p{L}\p{N}]+)*/gu) || []).length, flags: wordingCheck(post) };
  }

  const spec = {
    inputs: [
      { id: 'title', label: 'Job title', type: 'text', value: 'Accounts Officer' },
      { id: 'company', label: 'Company', type: 'text', value: 'Sunrise Textiles' },
      { id: 'city', label: 'City', type: 'text', value: 'Faisalabad' },
      { id: 'type', label: 'Job type', type: 'select', value: 'full', options: Object.keys(TYPES).map(k => ({ value: k, label: TYPES[k] })) },
      { id: 'mode', label: 'Where', type: 'select', value: 'onsite', options: Object.keys(MODES).map(k => ({ value: k, label: MODES[k] })) },
      { id: 'salaryMin', label: 'Lowest monthly salary (Rs, optional)', type: 'number', value: '80,000' },
      { id: 'salaryMax', label: 'Highest monthly salary (Rs, optional)', type: 'number', value: '1,20,000' },
      { id: 'experience', label: 'Years of experience needed (optional)', type: 'number', value: '2' },
      { id: 'about', label: 'About the company (2 or 3 sentences)', type: 'textarea', rows: 3, wide: true, value: 'Sunrise Textiles makes home textiles for export, with 400 staff in Faisalabad.' },
      { id: 'duties', label: 'What you will do (one per line)', type: 'textarea', rows: 4, value: 'Record daily sales and purchases\nReconcile bank accounts every month\nPrepare sales tax returns with our consultant' },
      { id: 'needs', label: 'What you need (one per line)', type: 'textarea', rows: 4, value: 'B.Com or ACCA part-qualified\nGood with Excel and QuickBooks' },
      { id: 'nice', label: 'Nice to have (optional)', type: 'textarea', rows: 2, value: 'Experience in a manufacturing company' },
      { id: 'perks', label: 'Benefits (optional)', type: 'textarea', rows: 3, value: 'EOBI and health insurance\nAnnual increment\nPick and drop' },
      { id: 'email', label: 'Apply by email to', type: 'text', value: 'careers@sunrise.example' },
      { id: 'posted', label: 'Posting date', type: 'date', value: () => L.todayISO() },
      { id: 'deadline', label: 'Closing date (optional)', type: 'date', value: () => L.formatDate(L.addDays(L.parseDate(L.todayISO()), 21)) }
    ],
    compute(v) {
      const j = build(v);
      return {
        items: [
          { label: 'Salary', value: j.salary },
          { label: 'Yearly', value: j.yearly || 'Not stated' },
          { label: 'Advert open', value: j.open === null ? 'No closing date' : j.open === 0 ? 'Closes the same day it is posted' : `${j.open} day${j.open === 1 ? '' : 's'} (closes ${L.longDate(j.deadline)})` },
          { label: 'Length', value: `${j.words} words` + (j.words > 450 ? ' (long: most people skim, try to cut)' : '') },
          { label: 'Wording check', value: j.flags.length ? `${j.flags.length} phrase${j.flags.length === 1 ? '' : 's'} to rethink (see table)` : 'Nothing flagged' }
        ],
        text: j.post, filename: 'job-description.txt',
        table: j.flags.length ? { caption: 'Wording to rethink', columns: ['Found', 'Try instead'], rows: j.flags.map(f => [f.phrase, f.fix]) } : undefined,
        note: 'The wording check looks for common phrases only. Read the post once more for anything that would put a good candidate off.'
      };
    }
  };
  return { meta, spec, build, wordingCheck };
});
