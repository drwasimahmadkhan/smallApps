const test = require('node:test');
const assert = require('node:assert/strict');
const { spec } = require('./logic.js');
const run = (value, from, to) => spec.compute({ value, from, to });

test('defaults: a 1.5 ton AC = 18,000 BTU/h = 5.2752793 kW of cooling', () => {
  const r = run('1.5', 'ton', 'btuh');
  assert.deepEqual(r.items[0], { label: 'BTU per hour', value: '18,000' });
  assert.equal(r.items[1].value, '5.2752793 kWh (units)');
});
test('horsepower: 1 hp = 745.69987 W; 1 PS = 735.49875 W; 100 kW = 134.10221 hp', () => {
  assert.equal(run('1', 'hp', 'w').items[0].value, '745.69987');
  assert.equal(run('1', 'ps', 'w').items[0].value, '735.49875');
  assert.equal(run('100', 'kw', 'hp').items[0].value, '134.10221');
});
test('2 kW runs for an hour using 2 units; 1 MW = 1,000 kW', () => {
  assert.equal(run('2', 'kw', 'w').items[1].value, '2 kWh (units)');
  assert.equal(run('1', 'mw', 'kw').items[0].value, '1,000');
});
test('rejects negative, text, overflow and unknown units', () => {
  assert.throws(() => run('-1', 'kw', 'w'), /at least 0/);
  assert.throws(() => run('strong', 'kw', 'w'), /valid number/);
  assert.throws(() => run('1e306', 'mw', 'btuh'), /too large/);
  assert.throws(() => run('1', 'kw', 'gw'), /convert to/);
});
test('re-audit by hand: 1 AC ton = 12,000 BTU/h exactly = 3.5168528 kW (IT BTU = 1055.05585262 J)', () => {
  const r = run('1', 'ton', 'btuh');
  assert.equal(r.items[0].value, '12,000');
  assert.equal(r.table.rows.find(x => x[0] === 'Kilowatts')[1], '3.5168528');
  assert.match(r.note, /AC ton is cooling output/);
  assert.equal(run('1', 'kw', 'w').note, '');
});
test('re-audit: a 1 HP pump motor plate (746 W) is 0.746 kW; 1 kW = 860.42 kcal/h', () => {
  assert.equal(run('1', 'ehp', 'kw').items[0].value, '0.746');
  assert.equal(run('1', 'kw', 'kcalh').items[0].value, '860.42065');
  assert.throws(() => run('1', 'toString', 'kw'), /Choose a valid unit to convert from/);
  assert.throws(() => run('', 'kw', 'w'), /valid number/);
});
