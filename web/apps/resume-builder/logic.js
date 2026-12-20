(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'resume-builder', name: 'Resume Builder', tagline: 'Clean one-page resume exported to print',
    features: ['Contact line, summary, experience, education, skills, languages and certificates', 'Jobs sorted newest first, with dates lined up on the right',
      'Total experience worked out (overlapping jobs counted once) and gaps of 6 months or more pointed out', 'Checks it fits on one page',
      'Download as plain text, or as an HTML page to open and print (or save as PDF)'] };

  const WIDTH = 78;
  const PAGE_LINES = 56; // about 56 lines of 10-point text fit on one A4 or Letter page with margins
  const FORMATS = { text: 'Plain text', html: 'HTML page (open, then print or save as PDF)' };
  const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const str = x => String(x === undefined || x === null ? '' : x).trim().replace(/\s+/g, ' ');
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  /** A month as a count (year * 12 + month index) from "2021-03", "03/2021", "Mar 2021" or "March 2021". */
  function parseMonth(s, label) {
    const t = str(s).toLowerCase();
    let y, m;
    let x = /^(\d{4})-(\d{1,2})$/.exec(t);
    if (x) { y = +x[1]; m = +x[2]; }
    else if ((x = /^(\d{1,2})\/(\d{4})$/.exec(t))) { y = +x[2]; m = +x[1]; }
    else if ((x = /^([a-z]{3,9})\.? (\d{4})$/.exec(t))) {
      m = MON.findIndex(n => x[1].startsWith(n.toLowerCase()) && L.MONTHS[MON.indexOf(n)].toLowerCase().startsWith(x[1])) + 1;
      y = +x[2];
      if (!m) L.fail(`${L.sentence(label)}: "${s}" is not a month name.`);
    } else L.fail(`${L.sentence(label)}: write a month like 2021-03, 03/2021 or Mar 2021.`);
    if (m < 1 || m > 12) L.fail(`${L.sentence(label)}: the month must be 1 to 12.`);
    if (y < 1950 || y > 2100) L.fail(`${L.sentence(label)}: the year must be between 1950 and 2100.`);
    return y * 12 + (m - 1);
  }
  const monthText = n => `${MON[n % 12]} ${Math.floor(n / 12)}`;

  /** Period "Mar 2021 - present" (also "to", en or em dash) into [start, end] months, end included. */
  function parsePeriod(s, label, now) {
    const parts = str(s).split(/\s+(?:-|–|—|to)\s+/i);
    if (parts.length !== 2) L.fail(`${L.sentence(label)}: write the dates as start - end, like 2021-03 - present.`);
    const start = parseMonth(parts[0], label);
    const current = /^(present|now|current|till date|to date)$/i.test(parts[1].trim());
    const end = current ? now : parseMonth(parts[1], label);
    if (start > now) L.fail(`${L.sentence(label)}: the start is in the future.`);
    if (end > now) L.fail(`${L.sentence(label)}: the end is in the future; write "present" for a job you still do.`);
    if (end < start) L.fail(`${L.sentence(label)}: the end is before the start.`);
    return { start, end, current };
  }

  /** Total months worked (overlaps counted once, both end months included) and gaps of 6+ months. */
  function experience(periods) {
    const sorted = periods.map(p => [p.start, p.end]).sort((a, b) => a[0] - b[0]);
    const merged = [];
    for (const [s, e] of sorted) {
      const last = merged[merged.length - 1];
      if (last && s <= last[1] + 1) last[1] = Math.max(last[1], e); else merged.push([s, e]);
    }
    const months = L.sum(merged.map(([s, e]) => e - s + 1));
    const gaps = [];
    for (let i = 1; i < merged.length; i++) {
      const g = merged[i][0] - merged[i - 1][1] - 1;
      if (g >= 6) gaps.push({ from: merged[i - 1][1] + 1, to: merged[i][0] - 1, months: g });
    }
    return { months, gaps };
  }
  const yearsText = m => { const y = Math.floor(m / 12), r = m % 12; return [y ? `${y} year${y === 1 ? '' : 's'}` : '', r ? `${r} month${r === 1 ? '' : 's'}` : ''].filter(Boolean).join(' ') || '0 months'; };

  /** Job blocks: "Role | Company | dates [| City]" then "- achievement" lines. */
  function parseJobs(text, now) {
    const jobs = [];
    String(text === undefined || text === null ? '' : text).split(/\r?\n/).forEach((raw, i) => {
      const line = raw.trim();
      if (!line) return;
      if (/^[-*•]/.test(line)) {
        if (!jobs.length) L.fail(`Experience line ${i + 1}: a point needs a job line above it ("Role | Company | 2021-03 - present").`);
        const b = line.replace(/^[-*•]\s*/, '').replace(/\s+/g, ' ');
        if (b.length > 220) L.fail(`Experience line ${i + 1}: keep each point under 220 characters.`);
        if (b) jobs[jobs.length - 1].points.push(b);
        return;
      }
      const f = line.split('|').map(s => s.trim());
      if (f.length < 3 || f.length > 4 || !f[0] || !f[1]) L.fail(`Experience line ${i + 1}: write "Role | Company | 2021-03 - present" (city optional at the end), then points starting with -.`);
      if (f[0].length > 80 || f[1].length > 80) L.fail(`Experience line ${i + 1}: keep the role and company under 80 characters each.`);
      jobs.push(Object.assign({ role: f[0], company: f[1], city: f[3] || '', points: [], order: jobs.length }, parsePeriod(f[2], `experience line ${i + 1}`, now)));
    });
    if (jobs.length > 10) L.fail('List at most 10 jobs; older ones can be summed up in one line.');
    jobs.forEach(j => { if (j.points.length > 6) L.fail(`${j.role} at ${j.company}: keep it to the 6 strongest points.`); });
    return jobs.sort((a, b) => b.end - a.end || b.start - a.start || a.order - b.order);
  }

  function parseEducation(text) {
    const out = [];
    String(text === undefined || text === null ? '' : text).split(/\r?\n/).forEach((raw, i) => {
      const line = raw.trim().replace(/^[-*•]\s*/, '');
      if (!line) return;
      const f = line.split('|').map(s => s.trim());
      if (f.length < 3 || f.length > 4 || !f[0] || !f[1]) L.fail(`Education line ${i + 1}: write "Degree | Institute | Year" (grade optional at the end).`);
      if (!/^\d{4}$/.test(f[2]) && !/^(\d{4}) ?[-–] ?(\d{4}|present)$/i.test(f[2]) && !/^expected \d{4}$/i.test(f[2])) L.fail(`Education line ${i + 1}: the year should be like 2019, 2017-2021 or expected 2027.`);
      out.push({ degree: f[0].slice(0, 100), school: f[1].slice(0, 100), year: f[2], grade: (f[3] || '').slice(0, 40) });
    });
    if (out.length > 6) L.fail('List at most 6 qualifications.');
    return out;
  }

  const list = x => String(x === undefined || x === null ? '' : x).split(/[,\n]+/).map(s => s.trim()).filter(Boolean);

  function wrap(text, width) {
    const out = [];
    let line = '';
    for (let w of text.split(' ').filter(Boolean)) {
      while (w.length > width) { if (line) { out.push(line); line = ''; } out.push(w.slice(0, width)); w = w.slice(width); }
      if (!w) continue;
      if (!line) line = w; else if (line.length + 1 + w.length <= width) line += ' ' + w; else { out.push(line); line = w; }
    }
    if (line) out.push(line);
    return out;
  }
  /** Left text and right text on one line WIDTH wide; the left wraps if they do not fit. */
  function lr(left, right) {
    const room = WIDTH - right.length - 2;
    const ls = wrap(left, room);
    ls[0] = ls[0].padEnd(WIDTH - right.length) + right;
    return ls;
  }

  function build(v) {
    const name = str(v.name);
    if (!name) L.fail('Write your name.');
    if (name.length > 60) L.fail('Keep your name under 60 characters.');
    const email = str(v.email), phone = str(v.phone), city = str(v.city).slice(0, 60), link = str(v.link).slice(0, 100), headline = str(v.headline).slice(0, 100);
    if (email && !/^[^\s@<>"]+@[^\s@<>"]+\.[a-z]{2,}$/i.test(email)) L.fail('The email address does not look right (like name@example.com).');
    if (phone && !/^\+?[0-9(][0-9 ()-]{6,19}$/.test(phone)) L.fail('The phone number should be digits, spaces or dashes, like 0300-1234567.');
    if (!email && !phone) L.fail('Add an email address or a phone number.');
    L.choice(FORMATS, v.format, 'format');
    const asOf = L.parseDate(v.asOf, 'the "as of" date', { minYear: 1950, maxYear: 2100 });
    const now = asOf.getUTCFullYear() * 12 + asOf.getUTCMonth();
    const summary = str(v.summary);
    if (summary.length > 700) L.fail('Keep the summary under 700 characters (3 or 4 lines).');
    const jobs = parseJobs(v.jobs, now), edu = parseEducation(v.education);
    const skills = list(v.skills), langs = list(v.languages), certs = String(v.certs || '').split(/\r?\n/).map(s => str(s).replace(/^[-*•]\s*/, '')).filter(Boolean);
    if (skills.length > 20) L.fail('List at most 20 skills: pick the ones this job asks for.');
    if (certs.length > 8) L.fail('List at most 8 certificates.');
    if ([...skills, ...langs, ...certs].some(s => s.length > 100)) L.fail('Keep each skill, language and certificate under 100 characters.');
    const exp = experience(jobs);
    const contact = [city, phone, email, link].filter(Boolean).join(' | ');
    const period = j => `${monthText(j.start)} - ${j.current ? 'Present' : monthText(j.end)}`;

    const t = [name.toUpperCase()];
    if (headline) t.push(headline);
    t.push(...wrap(contact, WIDTH));
    const section = h => t.push('', h.toUpperCase(), '-'.repeat(h.length));
    if (summary) { section('Summary'); t.push(...wrap(summary, WIDTH)); }
    if (jobs.length) {
      section('Experience');
      jobs.forEach((j, i) => {
        if (i) t.push('');
        t.push(...lr(`${j.role}, ${j.company}${j.city ? ', ' + j.city : ''}`, period(j)));
        for (const p of j.points) wrap(p, WIDTH - 2).forEach((l, k) => t.push((k ? '  ' : '- ') + l));
      });
    }
    if (edu.length) { section('Education'); edu.forEach(e => t.push(...lr(`${e.degree}, ${e.school}${e.grade ? ' (' + e.grade + ')' : ''}`, e.year))); }
    if (skills.length) { section('Skills'); t.push(...wrap(skills.join(', '), WIDTH)); }
    if (langs.length) { section('Languages'); t.push(...wrap(langs.join(', '), WIDTH)); }
    if (certs.length) { section('Certificates'); certs.forEach(c => wrap(c, WIDTH - 2).forEach((l, k) => t.push((k ? '  ' : '- ') + l))); }

    const h = ['<!DOCTYPE html>', '<html><head><meta charset="utf-8"><title>' + esc(name) + ' - Resume</title>',
      '<style>@page{size:A4;margin:14mm}body{font-family:Arial,Helvetica,sans-serif;font-size:10.5pt;line-height:1.35;color:#222;max-width:180mm;margin:0 auto}h1{font-size:20pt;margin:0}' +
      '.sub{color:#555;margin:2px 0 8px}h2{font-size:11pt;text-transform:uppercase;letter-spacing:.05em;border-bottom:1px solid #999;margin:12px 0 4px}' +
      '.row{display:flex;justify-content:space-between;gap:12px;font-weight:bold;margin-top:6px}.row span:last-child{font-weight:normal;white-space:nowrap}ul{margin:2px 0 0 18px;padding:0}p{margin:2px 0}</style></head><body>',
      `<h1>${esc(name)}</h1>`, headline ? `<div class="sub">${esc(headline)}</div>` : '', `<div class="sub">${esc(contact)}</div>`];
    if (summary) h.push('<h2>Summary</h2>', `<p>${esc(summary)}</p>`);
    if (jobs.length) {
      h.push('<h2>Experience</h2>');
      for (const j of jobs) {
        h.push(`<div class="row"><span>${esc(j.role)}, ${esc(j.company)}${j.city ? ', ' + esc(j.city) : ''}</span><span>${esc(period(j))}</span></div>`);
        if (j.points.length) h.push('<ul>' + j.points.map(p => `<li>${esc(p)}</li>`).join('') + '</ul>');
      }
    }
    if (edu.length) { h.push('<h2>Education</h2>'); edu.forEach(e => h.push(`<div class="row"><span>${esc(e.degree)}, ${esc(e.school)}${e.grade ? ' (' + esc(e.grade) + ')' : ''}</span><span>${esc(e.year)}</span></div>`)); }
    if (skills.length) h.push('<h2>Skills</h2>', `<p>${esc(skills.join(', '))}</p>`);
    if (langs.length) h.push('<h2>Languages</h2>', `<p>${esc(langs.join(', '))}</p>`);
    if (certs.length) h.push('<h2>Certificates</h2>', '<ul>' + certs.map(c => `<li>${esc(c)}</li>`).join('') + '</ul>');
    h.push('</body></html>');
    return { text: t.join('\n'), html: h.filter(Boolean).join('\n') + '\n', exp, jobs, lines: t.length };
  }

  const spec = {
    inputs: [
      { id: 'name', label: 'Full name', type: 'text', value: 'Ayesha Khan' },
      { id: 'headline', label: 'Headline (the job you want)', type: 'text', value: 'Accountant | ACCA part-qualified' },
      { id: 'email', label: 'Email', type: 'text', value: 'ayesha.khan@example.com' },
      { id: 'phone', label: 'Phone', type: 'text', value: '0300-1234567' },
      { id: 'city', label: 'City', type: 'text', value: 'Lahore' },
      { id: 'link', label: 'LinkedIn or website (optional)', type: 'text', value: 'linkedin.com/in/ayeshakhan' },
      { id: 'summary', label: 'Summary (3 or 4 lines)', type: 'textarea', rows: 3, wide: true, value: 'Accountant in textile exports. Closes the books on time, keeps bank and tax records clean and explains the numbers plainly to managers.' },
      { id: 'jobs', label: 'Experience: "Role | Company | start - end | City", then points starting with -', type: 'textarea', rows: 8, wide: true,
        value: 'Accounts Officer | Sunrise Textiles | 2022-07 - present | Lahore\n- Cut month-end closing from 10 days to 6\n- Filed monthly sales tax returns with no penalties\nAccounts Assistant | Indus Garments | 2019-08 - 2022-06 | Lahore\n- Reconciled 4 bank accounts every month\n- Cleared a backlog of 400 unmatched entries',
        help: 'Dates like 2021-03, 03/2021 or Mar 2021; "present" for your current job.' },
      { id: 'education', label: 'Education: "Degree | Institute | Year | Grade"', type: 'textarea', rows: 3, wide: true, value: 'B.Com (Hons) | University of the Punjab | 2019 | CGPA 3.4\nACCA (8 papers passed) | ACCA | 2017-present' },
      { id: 'skills', label: 'Skills (comma separated)', type: 'textarea', rows: 2, value: 'Excel (pivot tables, XLOOKUP), QuickBooks, SAP Business One, Sales tax returns, Bank reconciliation' },
      { id: 'languages', label: 'Languages', type: 'text', value: 'English, Urdu, Punjabi' },
      { id: 'certs', label: 'Certificates (one per line, optional)', type: 'textarea', rows: 2, value: '' },
      { id: 'asOf', label: 'Count "present" up to', type: 'date', value: () => L.todayISO() },
      { id: 'format', label: 'Download as', type: 'select', value: 'text', options: Object.keys(FORMATS).map(k => ({ value: k, label: FORMATS[k] })) }
    ],
    compute(v) {
      const r = build(v);
      const html = v.format === 'html';
      return {
        items: [
          { label: 'Total experience', value: r.jobs.length ? yearsText(r.exp.months) + ' (overlapping jobs counted once)' : 'No jobs listed' },
          { label: 'Gaps of 6 months or more', value: r.exp.gaps.length ? r.exp.gaps.map(g => `${monthText(g.from)} to ${monthText(g.to)} (${g.months} months)`).join('; ') + ': be ready to explain' : 'None' },
          { label: 'Length', value: `${r.lines} lines: ` + (r.lines <= PAGE_LINES ? 'fits on one page' : `about ${r.lines - PAGE_LINES} lines too long for one page; trim the oldest points`) },
          { label: 'Words', value: String((r.text.match(/[\p{L}\p{N}]+(?:['’.+-][\p{L}\p{N}]+)*/gu) || []).length) }
        ],
        text: html ? r.html : r.text,
        filename: html ? 'resume.html' : 'resume.txt', mime: html ? 'text/html' : 'text/plain',
        note: html ? 'Download the HTML page, open it in your browser and print it (choose "Save as PDF" to make a PDF). The box above shows its code.'
          : 'Print from here, or download the text. For a formatted page, choose "HTML page" under Download as.'
      };
    }
  };
  return { meta, spec, parseMonth, parsePeriod, experience, parseJobs, build, yearsText };
});
