const test = require('node:test');
const assert = require('node:assert/strict');
const { spec } = require('./logic.js');
const base = { type: 'city', days: '3', people: '1', weather: 'mild', rain: false, laundry: false, abroad: false, baby: false, extras: '' };
const run = o => spec.compute(Object.assign({}, base, o));
const qty = (r, name) => { const row = r.table.rows.find(x => x[1] === name); return row ? row[2] : null; };

test('defaults by hand: 3-day city trip has 28 lines and 37 pieces; 3 days of clothes plus a spare', () => {
  const r = run({});
  assert.deepEqual(r.items.map(i => i.value), ['City or family visit, 3 days, mild', '3 days', '28', '37']);
  assert.equal(qty(r, 'Underwear'), '4');
  assert.equal(qty(r, 'Shirts or kurtas'), '3');
  assert.equal(qty(r, 'Trousers or shalwars'), '2');
  assert.equal(qty(r, 'Sweater or hoodie'), '1');
  assert.equal(qty(r, 'Passport with visa'), null);
  assert.match(r.text, /\nCLOTHES\n\[ \] 4 x Underwear\n/);
});

test('10-day beach trip for 2 with washing: clothes for 5 days, multiplied by 2 people', () => {
  const r = run({ type: 'beach', days: '10', people: '2', weather: 'hot', laundry: true });
  assert.equal(r.items[1].value, '5 days (washing on the way)');
  assert.equal(qty(r, 'Underwear'), '12');        // (5 + 1) x 2
  assert.equal(qty(r, 'Socks (pairs)'), '6');      // ceil(5 / 2) x 2
  assert.equal(qty(r, 'Swimwear'), '4');
  assert.equal(qty(r, 'Sunscreen SPF 30+ (bottles)'), '1');
  assert.equal(qty(r, 'ORS sachets'), '5');        // 10 days / 2
  assert.equal(qty(r, 'Paracetamol (strips)'), '2');
  assert.equal(qty(r, 'Sweater or hoodie'), null);
});

test('cold mountains, Umrah and a baby add the right gear', () => {
  const m = run({ type: 'mountains', days: '7', weather: 'cold', rain: true });
  assert.equal(qty(m, 'Thermal inner wear (sets)'), '3');
  assert.equal(qty(m, 'Sweater or hoodie'), '2');
  assert.equal(qty(m, 'Energy snacks (one pack per day)'), '7');
  assert.equal(qty(m, 'Rain jacket or umbrella'), '1');
  const u = run({ type: 'umrah', days: '14', weather: 'hot' });
  assert.equal(qty(u, 'Passport with visa'), '1');
  assert.match(u.note, /Umrah counts as travel abroad/);
  const b = run({ days: '4', baby: true, extras: 'Quran\n\n  Pillow  ' });
  assert.equal(qty(b, 'Diapers'), '24');
  assert.equal(qty(b, 'Baby clothes (sets)'), '8');
  assert.equal(qty(b, 'Pillow'), '1');
  assert.match(b.text, /YOUR EXTRAS\n\[ \] Quran\n\[ \] Pillow$/);
});

test('long trips without washing cap clothes at 14 days and say so', () => {
  const r = run({ days: '30' });
  assert.equal(r.items[1].value, '14 days');
  assert.equal(qty(r, 'Underwear'), '15');
  assert.match(r.note, /14 days at most/);
  assert.equal(qty(run({ days: '1' }), 'Razor or shaving kit'), null);
});

test('refuses bad lengths, group sizes and choices with a clear message', () => {
  assert.throws(() => run({ days: '0' }), /at least 1/);
  assert.throws(() => run({ days: '2.5' }), /whole number/);
  assert.throws(() => run({ days: '400' }), /at most 90/);
  assert.throws(() => run({ people: 'two' }), /valid number for people travelling/);
  assert.throws(() => run({ type: 'moon' }), /Choose a valid trip type/);
  assert.throws(() => run({ weather: '__proto__' }), /Choose a valid weather/);
});
