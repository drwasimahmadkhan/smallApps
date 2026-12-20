const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, placeholders, fill, parseValues } = require('./logic.js');
const run = o => spec.compute(Object.assign({ subject: '', body: '', values: '', csv: '' }, o));

test('fills subject and body; names match across case, spaces and underscores', () => {
  const r = run({ subject: 'Invoice {{Invoice No}}', body: 'Dear {{first_name}},\nPay Rs {{amount}} by {{due date}}.',
    values: 'first name = Sara\ninvoice_no = INV-7\namount = 1,200\ndue-date = Friday' });
  assert.equal(r.text, 'Subject: Invoice INV-7\n\nDear Sara,\nPay Rs 1,200 by Friday.');
  assert.equal(r.items[0].value, '1');
  assert.equal(r.items[2].value, 'Invoice INV-7');
  assert.equal(r.items[3].value, 'none');
});

test('defaults are used only when a value is missing or blank; unused values are listed', () => {
  const r = run({ body: 'Dear {{name|Customer}}, from {{shop|our shop}}', values: 'shop = Khan Traders\ncity = Lahore\nname =' });
  assert.equal(r.text, 'Dear Customer, from Khan Traders');
  assert.equal(r.items[3].value, 'city');
  assert.deepEqual(r.table.rows, [['name', 'Customer (default)'], ['shop', 'Khan Traders']]);
});

test('mail merge: one email per CSV row, To: from the email column, shared values fill the rest', () => {
  const r = run({ subject: 'Hello {{name}}', body: 'Hi {{name}}, your balance is Rs {{amount}}. {{sender}}', values: 'sender = Ayesha',
    csv: 'Email,Name,Amount\nali@example.com,Ali,500\nsara@example.com,"Sara, Jr.",1,000' });
  assert.equal(r.items[0].value, '2');
  assert.equal(r.text.split('\n\n----------\n\n')[0], 'To: ali@example.com\nSubject: Hello Ali\n\nHi Ali, your balance is Rs 500. Ayesha');
  assert.deepEqual(r.table.rows[1], [2, 'sara@example.com', 'Hello Sara, Jr.']);
  assert.equal(r.items[3].value, 'none'); // email column is not "unused"
});

test('placeholder and value parsing', () => {
  assert.deepEqual([...placeholders('{{a}} {{ b | x y }} {{A}}').keys()], ['a', 'b']);
  assert.equal(parseValues('time: 10:30\n# comment\nurl = a=b').get('time').value, '10:30');
  assert.equal(parseValues('url = a=b').get('url').value, 'a=b');
  assert.equal(fill('No placeholders here', new Map(), ''), 'No placeholders here');
});

test('refuses missing values, empty templates and broken lines with friendly messages', () => {
  assert.throws(() => run({ body: 'Dear {{name}}, pay {{amount}}' }), /no value for \{\{name\}\}, \{\{amount\}\}/);
  assert.throws(() => run({ body: 'Hi {{name}}', csv: 'name\n""' }), /header row and at least one recipient/);
  assert.throws(() => run({ body: 'Hi {{name}}', csv: 'name,x\nAli,1\n,2' }), /Recipient row 2: no value for \{\{name\}\}/);
  assert.throws(() => run({ body: '  ' }), /Write the email template/);
  assert.throws(() => run({ body: 'Hi {{ }}' }), /no name/);
  assert.throws(() => run({ body: 'Hi', values: 'just text' }), /Value line 1/);
});
