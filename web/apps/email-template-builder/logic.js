(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'email-template-builder', name: 'Email Template Builder', tagline: 'Fill reusable email templates with variables',
    features: ['Write {{name}} placeholders in the subject and body, with optional defaults like {{name|Sir/Madam}}', 'Fill them from "name = value" lines',
      'Or paste a CSV of recipients to get one email per row (mail merge)', 'Stops and names any placeholder that has no value, so nothing goes out half-filled'] };

  const PH = /\{\{\s*([^{}|]*?)\s*(?:\|\s*([^{}]*?)\s*)?\}\}/g;
  /** Placeholder names match loosely: {{First Name}}, {{first_name}} and a CSV column "first-name" are the same. */
  const key = s => String(s).toLowerCase().replace(/[\s_-]+/g, '');

  function placeholders(text) {
    const out = new Map();
    for (const m of String(text).matchAll(PH)) {
      if (!key(m[1])) L.fail('A placeholder {{ }} has no name inside it.');
      if (!out.has(key(m[1]))) out.set(key(m[1]), { name: m[1], fallback: m[2] });
      else if (m[2] !== undefined && out.get(key(m[1])).fallback === undefined) out.get(key(m[1])).fallback = m[2];
    }
    return out;
  }

  function parseValues(text) {
    const vals = new Map();
    L.lines(text).forEach((line, i) => {
      if (!line.trim() || line.trim().startsWith('#')) return;
      const eq = line.indexOf('='), col = line.indexOf(':');
      const k = eq >= 0 ? eq : col;
      if (k < 0) L.fail(`Value line ${i + 1}: write it as  name = value`);
      const name = line.slice(0, k).trim();
      if (!key(name)) L.fail(`Value line ${i + 1}: the name before "=" is empty.`);
      vals.set(key(name), { name, value: line.slice(k + 1).trim() });
    });
    return vals;
  }

  /** Fills one template; throws naming every placeholder with no value and no default. */
  function fill(text, vals, where) {
    const missing = new Set();
    const out = String(text).replace(PH, (m, name, fb) => {
      const v = vals.get(key(name));
      if (v !== undefined && v.value !== '') return v.value;
      if (fb !== undefined) return fb;
      missing.add(name.trim());
      return m;
    });
    if (missing.size) L.fail(`${where}no value for ${[...missing].map(n => '{{' + n + '}}').join(', ')}. Add it as  ${[...missing][0]} = ...  or give a default like {{${[...missing][0]}|...}}.`);
    return out;
  }

  const spec = {
    inputs: [
      { id: 'subject', label: 'Subject template', type: 'text', wide: true, value: 'Invoice {{invoice no}} due on {{due date}}' },
      { id: 'body', label: 'Email template', type: 'textarea', rows: 9, wide: true,
        value: 'Dear {{name|Customer}},\n\nThis is a reminder that invoice {{invoice no}} for Rs {{amount}} is due on {{due date}}.\n\nYou can pay by bank transfer or reply to this email if you have any questions.\n\nRegards,\n{{sender}}' },
      { id: 'values', label: 'Values (one per line: name = value)', type: 'textarea', rows: 5,
        value: 'name = Mr. Bilal Ahmed\ninvoice no = INV-1042\namount = 45,000\ndue date = 20 December 2026\nsender = Ayesha, Khan Traders' },
      { id: 'csv', label: 'Mail merge: CSV of recipients with a header row (optional, overrides the values above)', type: 'textarea', rows: 4, value: '', placeholder: 'email,name,invoice no,amount\nali@example.com,Ali,INV-1,5000' }
    ],
    compute(v) {
      const subject = String(v.subject || ''), body = String(v.body || '');
      if (!body.trim()) L.fail('Write the email template first.');
      if (body.length + subject.length > 200000) L.fail('Keep the template under 200,000 characters.');
      const phs = placeholders(subject + '\n' + body);
      const shared = parseValues(v.values || '');
      let rows = [null];
      let headers = [];
      if (String(v.csv || '').trim()) {
        const t = L.parseCSV(String(v.csv).trim()).filter(r => r.some(c => c.trim() !== ''));
        if (t.length < 2) L.fail('The CSV needs a header row and at least one recipient row.');
        if (t.length > 1001) L.fail('Use at most 1,000 recipient rows.');
        headers = t[0].map(h => h.trim());
        if (headers.some(h => !key(h))) L.fail('Every CSV column needs a name in the header row.');
        rows = t.slice(1);
      }
      const emailCol = headers.findIndex(h => /^(e-?mail|email address|to)$/i.test(h));
      const emails = rows.map((r, i) => {
        const vals = new Map(shared);
        if (r) headers.forEach((h, j) => { if (r[j] !== undefined && r[j].trim() !== '') vals.set(key(h), { name: h, value: r[j].trim() }); });
        const where = r ? `Recipient row ${i + 1}: ` : '';
        return { to: r && emailCol >= 0 ? (r[emailCol] || '').trim() : '', subject: fill(subject, vals, where), body: fill(body, vals, where) };
      });
      const known = new Set([...shared.keys(), ...headers.map(key)]);
      const unused = [...known].filter(k => !phs.has(k) && !(emailCol >= 0 && k === key(headers[emailCol])));
      const nameOf = k => (shared.get(k) || {}).name || headers.find(h => key(h) === k) || k;
      const text = emails.map(e => (e.to ? 'To: ' + e.to + '\n' : '') + (subject.trim() ? 'Subject: ' + e.subject + '\n\n' : '') + e.body).join('\n\n----------\n\n');
      return {
        items: [
          { label: 'Emails', value: String(emails.length) },
          { label: 'Placeholders', value: phs.size ? [...phs.values()].map(p => p.name).join(', ') : 'none' },
          { label: 'First subject', value: emails[0].subject || '(no subject)' },
          { label: 'Values not used', value: unused.length ? unused.map(nameOf).join(', ') : 'none' }
        ],
        text, filename: emails.length > 1 ? 'emails.txt' : 'email.txt',
        table: rows[0] !== null
          ? { caption: 'One email per recipient', columns: ['#', 'To', 'Subject'], rows: emails.map((e, i) => [i + 1, e.to || '—', e.subject]) }
          : { caption: 'Placeholders', columns: ['Placeholder', 'Filled with'], rows: [...phs.entries()].map(([k, p]) => [p.name, shared.has(k) && shared.get(k).value !== '' ? shared.get(k).value : (p.fallback !== undefined ? p.fallback + ' (default)' : '')]) }
      };
    }
  };
  return { meta, spec, placeholders, parseValues, fill };
});
