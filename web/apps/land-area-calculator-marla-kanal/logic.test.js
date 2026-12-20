const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, kanalMarlaSarsai } = require('./logic.js');
const area = (value, from, marla) => spec.compute({ mode: 'area', value, from, marla: marla || '225' });
const plot = (len, wid, plotUnit, marla) => spec.compute({ mode: 'plot', len, wid, plotUnit, marla: marla || '225' });

test('10 marla (225) is half a kanal = 2,250 sq ft = 250 sq yd', () => {
  const r = area('10', 'marla');
  assert.equal(r.items[2].value, '0.5');
  assert.equal(r.items[3].value, '2,250');
  assert.equal(r.items[4].value, '250');
});
test('plots: 30 x 75 ft = 10 marla; 35 x 70 ft = 2,450 sq ft = 10 marla 8 sarsai; 10 x 15 gaz = 6 marla', () => {
  assert.equal(plot('30', '75', 'ft').items[0].value, '10');
  const r = plot('35', '70', 'ft');
  assert.equal(r.items[0].value, '10.8889');
  assert.equal(r.items[1].value, '0 kanal 10 marla 8 sarsai'); // 2450 / 25 sq ft per sarsai = 98
  assert.equal(plot('10', '15', 'yd').items[0].value, '6'); // 150 gaz x 9 = 1,350 sq ft
});
test('revenue system: 8 kanal at 272.25 = 1 acre = 43,560 sq ft = 4,840 sq yd', () => {
  const r = area('8', 'kanal', '272.25');
  assert.ok(r.table.rows.some(x => x[0].startsWith('Acre (8') && x[1] === '1'));
  assert.equal(r.items[3].value, '43,560');
  assert.equal(area('1', 'acre', '272.25').items[1].value, '8 kanal 0 marla 0 sarsai');
  assert.equal(kanalMarlaSarsai(25.5), '1 kanal 5 marla 4.5 sarsai');
});
test('rejects negative, text, zero plot sides and unknown choices', () => {
  assert.throws(() => area('-1', 'marla'), /at least 0/);
  assert.throws(() => area('ten', 'marla'), /valid number/);
  assert.throws(() => plot('0', '70', 'ft'), /at least 0.1/);
  assert.throws(() => area('1', 'marla', '300'), /marla size/);
  assert.throws(() => plot('30', '70', 'karam'), /feet, yards or metres/);
  assert.throws(() => plot('30', '70', 'constructor'), /feet, yards or metres/); // re-audit: was NaN
  assert.throws(() => area('1', 'bigha'), /convert from/);
});
test('re-audit: 1 kanal is 4,500 sq ft (500 gaz, 418.06 m²) at 225 and 5,445 sq ft (605 gaz) at 272.25; 20 x 20 m plot', () => {
  const k = area('1', 'kanal');
  assert.equal(k.items[3].value, '4,500');
  assert.equal(k.items[4].value, '500');
  assert.equal(k.items[5].value, '418.06'); // 4500 / 10.7639
  assert.equal(area('1', 'kanal', '272.25').items[4].value, '605');
  // 400 m² = 4,305.56 sq ft = 19.1358 marla of 225
  assert.equal(plot('20', '20', 'm').items[0].value, '19.1358');
});
