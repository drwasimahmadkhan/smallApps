const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, cost } = require('./logic.js');
const hotels = [
  { hotel: 'Hill View Hotel', rate: '12,000', tax: '16', fee: '0', once: '0', breakfast: 'yes' },
  { hotel: 'Mall Road Inn', rate: '8,800', tax: '16', fee: '500', once: '1,000', breakfast: 'no' },
  { hotel: 'Pine Guest House', rate: '9,000', tax: '0', fee: '0', once: '2,000', breakfast: 'no' }];
const base = { checkIn: '2026-12-24', checkOut: '2026-12-27', guests: '2', rooms: '1', breakfast: '1,000', hotels, currency: 'Rs' };
const run = o => spec.compute(Object.assign({}, base, o));

test('defaults by hand for 3 nights: Pine 27,000 + 2,000 + 6,000 breakfast = 35,000 is cheapest', () => {
  const r = run({});
  assert.deepEqual(r.items.map(i => i.value), ['Pine Guest House: Rs 35,000', '3 nights, 2 guests, 1 room', 'Rs 11,667 / Rs 5,833',
    'Hill View Hotel: Rs 6,760 more', 'Mall Road Inn has the lowest advertised rate but costs Rs 4,124 more in total']);
});

test('table: Mall Road 26,400 room + 4,224 tax + 2,500 fees + 6,000 breakfast = 39,124; Hill View 36,000 + 5,760 = 41,760', () => {
  const rows = run({}).table.rows;
  assert.deepEqual(rows[1], ['Mall Road Inn', 'Rs 26,400', 'Rs 4,224', 'Rs 2,500', 'Rs 6,000', 'Rs 39,124', 'Rs 13,041', 'Rs 4,124']);
  assert.deepEqual(rows[2], ['Hill View Hotel', 'Rs 36,000', 'Rs 5,760', 'Rs 0', 'Included', 'Rs 41,760', 'Rs 13,920', 'Rs 6,760']);
  assert.equal(rows[0][7], '—');
});

test('two rooms double room charges and nightly fees but not one-time fees; free breakfast cost', () => {
  const c = cost({ rate: 10000, tax: 10, fee: 200, once: 500, breakfast: false }, 2, 2, 4, 0);
  assert.deepEqual(c, { room: 40000, tax: 4000, fees: 1300, breakfast: 0, total: 45300 });
  const one = run({ hotels: [hotels[0]], checkOut: '2026-12-25', currency: '' });
  assert.equal(one.items[0].value, 'Hill View Hotel: 13,920');
  assert.equal(one.items.length, 3);
});

test('refuses bad dates, counts and rates with a clear message', () => {
  assert.throws(() => run({ checkOut: '2026-12-24' }), /at least one day after check-in/);
  assert.throws(() => run({ checkOut: '2027-06-01' }), /up to 90 nights/);
  assert.throws(() => run({ guests: '0' }), /at least 1/);
  assert.throws(() => run({ rooms: '3' }), /more rooms than guests/);
  assert.throws(() => run({ hotels: [{ hotel: 'X', rate: 'cheap' }] }), /valid number for X nightly rate/);
  assert.throws(() => run({ hotels: [{ hotel: 'X', rate: '100', tax: '120' }] }), /at most 100/);
  assert.throws(() => run({ hotels: [] }), /at least one hotel/);
});
