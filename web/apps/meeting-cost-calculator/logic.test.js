const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const defaults = {};
app.spec.inputs.forEach(i => { defaults[i.id] = JSON.parse(JSON.stringify(i.value)); });

test('defaults by hand: 3 x 2,000 + 880,000 / 176 = 11,000 an hour; 45 minutes = 8,250', () => {
  const r = app.spec.compute(defaults);
  assert.equal(r.items[0].value, '8,250.00');
  assert.equal(r.items[1].value, '183.33'); // 11,000 / 60
  assert.equal(r.items[2].value, '11,000.00');
  assert.equal(r.items[3].value, '4');
  assert.equal(r.items[4].value, '3'); // 4 people x 0.75 h
  assert.equal(r.items[5].value, '33,000.00');
  assert.equal(r.items[6].value, '396,000.00');
  assert.deepEqual(r.table.rows[1], ['Manager', 1, '5,000.00', '3,750.00']);
  assert.deepEqual(r.bars.map(b => b.label), ['After 5 min', 'After 15 min', 'After 30 min', 'After 45 min']);
});

test('yearly pay and employer overhead', () => {
  // 1,200,000 a year = 100,000 a month = 568.18 an hour at 176 h; +25% = 710.23.
  assert.ok(Math.abs(app.hourly(1200000, 'year', 176) - 568.1818) < 1e-3);
  const r = app.spec.compute({ ...defaults, people: [{ role: 'Analyst', count: '2', pay: '1,200,000', per: 'year' }], minutes: '60', overhead: '25', repeats: '' });
  assert.equal(r.items[0].value, '1,420.45'); // 2 x 710.227
  assert.equal(r.items[5].label, 'Each month (1 time)');
});

test('blank rows are skipped and zero people refused', () => {
  const r = app.spec.compute({ ...defaults, people: [{ role: '', count: '', pay: '', per: 'hour' }, { role: 'Consultant', count: '', pay: '6000', per: 'hour' }], minutes: '90' });
  assert.equal(r.items[0].value, '9,000.00'); // 1 person x 6,000 x 1.5 h
  assert.throws(() => app.spec.compute({ ...defaults, people: [{ role: 'Ghost', count: '0', pay: '100', per: 'hour' }] }), /at least one person to the meeting/);
});

test('refuses bad input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...defaults, minutes: '0' }), /greater than 0/);
  assert.throws(() => app.spec.compute({ ...defaults, minutes: 'long' }), /valid number for Meeting length/);
  assert.throws(() => app.spec.compute({ ...defaults, people: [] }), /at least one person/);
  assert.throws(() => app.spec.compute({ ...defaults, people: [{ role: 'Dev', count: '2.5', pay: '100', per: 'hour' }] }), /whole number/);
  assert.throws(() => app.spec.compute({ ...defaults, people: [{ role: 'Dev', count: '1', pay: 'abc', per: 'hour' }] }), /valid number for Dev pay/);
  assert.throws(() => app.spec.compute({ ...defaults, people: [{ role: 'Dev', count: '1', pay: '10', per: 'week' }] }), /hour, month or year/);
  assert.throws(() => app.spec.compute({ ...defaults, hours: '0' }), /at least 1/);
});

test('live running cost: 11,000 an hour, started 10:00, now 10:12:30 = 12.5 minutes = 2,291.67', () => {
  const r = app.spec.compute({ ...defaults, started: '10:00', nowSeconds: 10 * 3600 + 12 * 60 + 30 });
  assert.equal(r.items[0].label, 'Cost so far (12:30 elapsed)');
  assert.equal(r.items[0].value, '2,291.67'); // 183.333 x 12.5
  assert.equal(r.items[1].value, '8,250.00'); // the planned meeting cost follows
  assert.equal(app.elapsedSeconds(23 * 60 + 50, 10 * 60), 20 * 60); // started 23:50, now 00:10
  assert.throws(() => app.spec.compute({ ...defaults, started: '11:00', nowSeconds: 10 * 3600 }), /later than the time now/);
  assert.throws(() => app.spec.compute({ ...defaults, started: '9.30', nowSeconds: 10 * 3600 }), /like 14:30/);
});
