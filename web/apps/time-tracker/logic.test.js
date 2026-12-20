const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, parseClock, parseDuration } = require('./logic.js');
const log = [
  { date: '2026-12-14', project: 'Website redesign', start: '09:00', end: '12:30', duration: '', note: 'Home page layout' },
  { date: '2026-12-14', project: 'Client calls', start: '14:00', end: '14:45', duration: '', note: 'Weekly check-in' },
  { date: '2026-12-15', project: 'Website redesign', start: '10:15', end: '13:00', duration: '', note: 'Contact form' },
  { date: '2026-12-16', project: 'Accounts', start: '', end: '', duration: '1:30', note: 'Invoices' }];
const base = { log, rates: 'Website redesign = 2500\nClient calls = 2000', round: 'none', from: '', to: '' };

test('defaults by hand: website 3:30 + 2:45 = 6:15, calls 0:45, accounts 1:30, total 8:30', () => {
  const r = spec.compute(base);
  assert.equal(r.items[0].value, '8:30 (8.50 hours)');
  assert.equal(r.items[1].value, '4');
  // 6.25 h x 2,500 = 15,625 plus 0.75 h x 2,000 = 1,500
  assert.equal(r.items[2].value, '17,125.00 (some projects have no rate)');
  assert.deepEqual(r.table.rows, [
    ['Website redesign', '2', '6:15', '6.25', '73.5%', '15,625.00'],
    ['Accounts', '1', '1:30', '1.50', '17.6%', '—'],
    ['Client calls', '1', '0:45', '0.75', '8.8%', '1,500.00']]);
});

test('CSV export lists every entry in date order with minutes, hours and amount', () => {
  const lines = spec.compute(base).text.split('\n');
  assert.equal(lines[0], 'Date,Project,Start,End,Minutes,Hours,Amount,Note');
  assert.equal(lines[1], '2026-12-14,Website redesign,09:00,12:30,210,3.50,8750.00,Home page layout');
  assert.equal(lines[4], '2026-12-16,Accounts,,,90,1.50,,Invoices');
  const odd = spec.compute(Object.assign({}, base, { log: [{ date: '2026-12-14', project: 'A', start: '9:00', end: '10:00', note: '=SUM(A1), "quoted"' }] }));
  assert.equal(odd.text.split('\n')[1], `2026-12-14,A,09:00,10:00,60,1.00,,"'=SUM(A1), ""quoted"""`);
});

test('night work past midnight, 12-hour times, rounding up and the date filter', () => {
  assert.equal(parseClock('5:30 pm', 'x'), 1050);
  assert.equal(parseClock('12 am', 'x'), 0);
  assert.equal(parseDuration('1.25', 'x'), 75);
  const night = spec.compute({ log: [{ date: '2026-12-14', project: 'Deploy', start: '23:15', end: '01:00' }], rates: '', round: 'none' });
  assert.equal(night.items[0].value, '1:45 (1.75 hours)');
  assert.match(night.note, /past midnight/);
  // 10:15 to 13:05 is 170 minutes, rounded up to 180 with 15-minute steps
  const r = spec.compute(Object.assign({}, base, { round: '15', log: [{ date: '2026-12-15', project: 'W', start: '10:15', end: '13:05' }], rates: 'W = 1000' }));
  assert.equal(r.items[0].value, '3:00 (3.00 hours)');
  assert.equal(r.items[2].value, '3,000.00');
  const f = spec.compute(Object.assign({}, base, { from: '2026-12-15', to: '2026-12-16' }));
  assert.equal(f.items[0].value, '4:15 (4.25 hours)');
  assert.equal(f.items[1].value, '2 of 4 (date filter on)');
});

test('overlaps and misspelt rate names are reported in the note', () => {
  const r = spec.compute({ log: [
    { date: '2026-12-14', project: 'A', start: '09:00', end: '11:00' },
    { date: '2026-12-14', project: 'B', start: '10:30', end: '12:00' },
    { date: '2026-12-15', project: 'B', start: '10:30', end: '12:00' }], rates: 'Webiste = 2500', round: 'none' });
  assert.match(r.note, /Overlapping entries \(time counted twice\): rows 1 and 2\./);
  assert.match(r.note, /No entries match the rate for: Webiste/);
  assert.equal(r.items[2].value, 'No rates given');
});

test('refuses bad times, missing data and impossible ranges with a clear message', () => {
  const one = e => Object.assign({}, base, { log: [Object.assign({ date: '2026-12-14', project: 'P', start: '09:00', end: '10:00', duration: '' }, e)] });
  assert.throws(() => spec.compute(one({ end: '25:00' })), /Row 1 end must be at most 23/);
  assert.throws(() => spec.compute(one({ end: '' })), /both a start and an end/);
  assert.throws(() => spec.compute(one({ duration: '1:00' })), /not both/);
  assert.throws(() => spec.compute(one({ end: '09:00' })), /same as the start/);
  assert.throws(() => spec.compute(one({ start: '', end: '', duration: '30:00' })), /more than 24 hours/);
  assert.throws(() => spec.compute(one({ project: '' })), /project name/);
  assert.throws(() => spec.compute(Object.assign({}, base, { rates: 'Website two thousand' })), /Project = rate/);
  assert.throws(() => spec.compute(Object.assign({}, base, { from: '2027-01-01' })), /No entries fall between/);
  assert.throws(() => spec.compute(Object.assign({}, base, { log: [] })), /at least one entry/);
});
