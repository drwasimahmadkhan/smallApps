const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, build } = require('./logic.js');
const base = {};
spec.inputs.forEach(i => { base[i.id] = i.value; });
base.date = '2026-12-16';

test('the letter has every part in order', () => {
  const t = build(base).letter.split('\n');
  assert.equal(t[0], 'Ayesha Khan');
  assert.equal(t[1], 'Lahore | 0300-1234567 | ayesha.khan@example.com');
  assert.equal(t[3], '16 December 2026');
  assert.deepEqual(t.slice(5, 7), ['The Hiring Manager', 'Sunrise Textiles']);
  assert.equal(t[8], 'Subject: Application for the post of Accounts Officer');
  assert.equal(t[10], 'Dear Hiring Manager,');
  assert.deepEqual(t.slice(-3), ['Yours sincerely,', '', 'Ayesha Khan']);
});

test('opening, strengths and achievements read as sentences', () => {
  const l = build(base).letter;
  assert.ok(l.includes('I am writing to apply for the Accounts Officer position at Sunrise Textiles, which I saw advertised on Rozee.pk. With 3 years of experience as an accounts assistant at a garments exporter, I am confident'));
  assert.ok(l.includes('My main strengths are bank reconciliations, QuickBooks and Excel, and sales tax returns. Recent results include:\n- Cut month-end closing from 10 days to 6.\n- Cleared a backlog'));
  assert.ok(l.endsWith('I can be reached on 0300-1234567 or at ayesha.khan@example.com.\n\nYours sincerely,\n\nAyesha Khan'));
});

test('a named manager, no source, one skill and email only', () => {
  const r = build({ ...base, manager: 'Imran Ali', source: '', phone: '', skills: 'payroll', achievements: '', years: '1', signoff: 'Kind regards' });
  assert.ok(r.letter.includes('\nImran Ali\nSunrise Textiles\n'));
  assert.ok(r.letter.includes('Dear Imran Ali,'));
  assert.ok(r.letter.includes('at Sunrise Textiles. With 1 year of experience'));
  assert.ok(r.letter.includes('My main strengths are payroll.\n'));
  assert.ok(r.letter.includes('I can be reached at ayesha.khan@example.com.'));
  assert.equal(r.paras, 4);
});

test('word count and length advice', () => {
  const r = spec.compute(base);
  assert.equal(r.items[1].value, '4');
  assert.match(r.items[0].value, /^\d+ \(short: add a result or two\)$/);
  assert.equal(r.items[2].value, 'Dear Hiring Manager,');
});

test('refuses missing details and bad contact details with friendly messages', () => {
  assert.throws(() => build({ ...base, name: ' ' }), /Fill in your name/);
  assert.throws(() => build({ ...base, company: '' }), /Fill in the company name/);
  assert.throws(() => build({ ...base, email: 'ayesha@', phone: '' }), /email address does not look right/);
  assert.throws(() => build({ ...base, phone: 'call me' }), /phone number should be digits/);
  assert.throws(() => build({ ...base, email: '', phone: '' }), /email address or a phone number/);
  assert.throws(() => build({ ...base, years: 'three' }), /valid number for Years of experience/);
  assert.throws(() => build({ ...base, years: '-2' }), /at least 0/);
  assert.throws(() => build({ ...base, date: '2026-13-01' }), /valid date|real calendar date/);
});
