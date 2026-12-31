const test = require('node:test');
const assert = require('node:assert/strict');
const U = require('./units.js');
const A = require('./answer.js');
const T = require('./tools.js');
const Core = require('../../shared/suite-core.js');
const L = require('../../shared/lib.js');
const app = slug => require('../../apps/' + slug + '/logic.js');
const near = (a, b, tol) => assert.ok(Math.abs(a - b) <= (tol || 1e-9) * Math.max(1, Math.abs(b)), `${a} is not ${b}`);
const to = (q, x, from, unit, opts) => U.convert(q, x, from, unit, opts).target.value;
const say = text => { const a = A.answer(text); return a && (a.kind === 'problem' ? '! ' + a.title : a.value); };

test('conversions worked out by hand, one or more for every quantity', () => {
  near(to('length', 5, 'ft', 'cm'), 152.4);                 // 5 x 30.48
  near(to('area', 1, 'kanal', 'sqft'), 4500);               // 20 marla x 225
  near(to('area', 1, 'kanal', 'sqft', { marla: '272.25' }), 5445);
  near(to('weight', 1, 'maund40', 'kg'), 40);
  near(to('weight', 12, 'tola', 'g'), 139.9656456, 1e-8);   // 12 x 11.6638038
  near(to('volume', 2, 'galuk', 'l'), 9.09218);
  near(to('temperature', -40, 'f', 'c'), -40);
  near(to('temperature', 98.6, 'f', 'c'), 37);
  near(to('speed', 90, 'kmh', 'ms'), 25);
  near(to('time', 1, 'wk', 'h'), 168);
  near(to('data', 100, 'Mb', 'MB'), 12.5);                  // 8 bits in a byte
  near(to('data', 1, 'GiB', 'MiB'), 1024);
  near(to('pressure', 1, 'atm', 'kpa'), 101.325);
  near(to('energy', 1, 'kwh', 'kj'), 3600);
  near(to('power', 1, 'ton', 'btuh'), 12000);
  near(to('fuel', 5, 'l100', 'kmpl'), 20);                  // 100 / 5
  near(to('angle', 180, 'deg', 'rad'), Math.PI);
  near(to('frequency', 3000, 'rpm', 'hz'), 50);
  assert.equal(U.QUANTITIES.length, 14);
});

test('every unit goes to every other unit and back', () => {
  for (const q of U.QUANTITIES) for (const u of U.units(q.id)) {
    const there = U.convert(q.id, 7, u.id);
    assert.notEqual(there.target.id, u.id, `${q.id} ${u.id} has another unit as its usual partner`);
    for (const r of there.rows) near(to(q.id, r.value, r.id, u.id), 7, 1e-7);
  }
});

test('a typed name means one unit only within a quantity', () => {
  for (const q of U.QUANTITIES) for (const u of U.units(q.id)) for (const name of u.names) {
    const hits = U.findUnits(name).filter(h => h.q === q.id);
    assert.deepEqual(hits.map(h => h.u), [u.id], `${q.id}: "${name}"`);
  }
  assert.deepEqual(U.findUnits('Mb')[0], { q: 'data', u: 'Mb' });
  assert.deepEqual(U.findUnits('MB')[0], { q: 'data', u: 'MB' });
  assert.deepEqual(U.findUnits('metres')[0], { q: 'length', u: 'm' });
  assert.deepEqual(U.findUnits('constructor'), []);
});

test('the search box answers conversions the way people type them', () => {
  assert.equal(say('5 ft 8 in to cm'), '172.72 cm');        // 68 x 2.54
  assert.equal(say(`5'8" in cm`), '172.72 cm');
  assert.equal(say("5'8 to cm"), '172.72 cm');
  assert.equal(say('5 in in cm'), '12.7 cm');
  assert.equal(say('10 marla in sq ft'), '2,250 sq ft');
  assert.equal(say('2 kanal 5 marla to sq ft'), '10,125 sq ft'); // 45 x 225
  assert.equal(say('100 F to C'), '37.7778 °C');            // 68 x 5/9
  assert.equal(say('1 1/2 cups to ml'), '375 ml');
  assert.equal(say('½ kg to g'), '500 g');
  assert.equal(say('1,25,000 sq ft to acre'), '2.8696 acre'); // 125,000 / 43,560 = 2.86961
  assert.equal(say('12 km/l to L/100km'), '8.3333 L/100 km');
  assert.equal(say('2 h 30 min to min'), '150 min');
  assert.equal(say('5 m2 to sq ft'), '53.8196 sq ft');      // 5 x 10.7639104
  assert.equal(say('8 oz to g'), '226.7962 g');             // 8 x 28.349523
  assert.equal(say('8 oz to ml'), '236.5882 ml');           // fluid ounces: 8 x 29.5735
  assert.equal(say('convert 72 kg to lb?'), '158.7328 lb'); // 72 / 0.45359237
  assert.equal(say('1 tola'), '11.6638 g');                 // no "to": the usual partner
  assert.equal(say('90 deg to grad'), '100 grad');
  assert.equal(say('0.25 turn to deg'), '90°');
});

test('conversions that make no sense say why, and other words are left to the list of tools', () => {
  assert.equal(say('5 kg to cm'), '! Weight cannot be turned into length.');
  assert.equal(say('-5 kg to g'), '! The weight must be at least 0.');
  assert.match(say('-300 c to f'), /below absolute zero/);
  for (const t of ['', 'bmi', 'paint', 'iphone 15', '5 ft + 3', '2 cm 5 ft to m', '1/0', 'constructor', '5 zorks to cm']) assert.equal(A.answer(t), null, t);
  assert.throws(() => U.convert('length', 'abc', 'm'), /valid number for the length/i);
  assert.throws(() => U.convert('length', '1', 'parsec'), /Choose a unit/);
  assert.throws(() => U.convert('area', '1', 'marla', 'sqft', { marla: '5' }), /Choose a marla size/);
  assert.throws(() => U.convert('fuel', '0', 'kmpl'), /greater than 0/);
});

test('sums: percent works as on a pocket calculator', () => {
  const e = s => A.evaluate(s);
  near(e('2500 + 10%'), 2750); near(e('2500 - 10%'), 2250);
  near(e('100 + 200 + 10%'), 330);                          // 300 and a tenth of it
  near(e('(100 + 200) - 50%'), 150);
  near(e('15% of 2,400'), 360); near(e('20% off 5000'), 4000);
  near(e('50 × 10%'), 5); near(e('10%'), 0.1);
  near(e('200 + 10% + 10%'), 242);                          // 220, then a tenth more
  near(e('1,25,000 ÷ 5'), 25000);
  near(e('max(1,250)'), 250);                               // here the comma separates two values
  near(e('2 + 3 × 4'), 14); near(e('-2^2'), -4); near(e('sin(30)'), 0.5);
  near(A.evaluate('sin(pi÷2)', false), 1);
  assert.throws(() => e('5 +'), /ends too early/); assert.throws(() => e('1/0'), /divide by zero/); assert.throws(() => e(''), /Type an expression/);
  assert.equal(A.plain(0.1 + 0.2), '0.3'); assert.equal(A.show(1234567.5), '1,234,567.5');
});

test('a date typed in the search box gives its weekday', () => {
  assert.equal(say('1947-08-14'), 'Thursday');
  assert.equal(A.answer('1947-08-14').go.path, 'dates/day');
  assert.equal(A.answer('2026-02-30'), null);
});

// ---------- the merged tools ----------
const parts = [];
for (const tool of T.tools) for (const tab of tool.tabs || []) for (const part of tab.parts) parts.push({ tool, tab, part, name: `${tool.id}/${tab.id}/${part.app}` });
const run = (p, shared, own) => Core.compute(p.part, p.tab, app, Object.assign(Core.defaults(Core.sharedInputs(p.tab, app)), shared), Object.assign(Core.defaults(Core.ownInputs(p.part, p.tab, app)), own));
const find = name => parts.find(p => p.name === name);
const item = (r, label) => { const i = r.items.find(x => x.label === label); assert.ok(i, `no "${label}" in ${r.items.map(x => x.label)}`); return i.value; };

test('no app of the Converters & Calculators category was left out', () => {
  const used = new Set(Core.appsOf(T.tools));
  const all = require('../../../catalog/ideas.json').ideas.filter(i => i.platform === 'web' && i.category === 'Converters & Calculators');
  assert.equal(all.length, 45);
  assert.deepEqual(all.filter(i => !used.has(i.slug)).map(i => i.slug), []);
  assert.ok(T.tools.length <= 16, 'a suite stays a short list');
});

test('every part gives an answer for its example values', () => {
  for (const p of parts) { const r = run(p); assert.ok(r.items.length > 0, p.name); }
  assert.equal(new Set(T.tools.map(t => t.id)).size, T.tools.length);
  assert.deepEqual([...new Set(T.tools.map(t => t.group))], T.GROUPS);
});

test('a hidden field never matters: the app gives the same answer with it filled in, for every choice', () => {
  let checked = 0;
  for (const p of parts.filter(x => x.part.when)) {
    const inputs = Core.ownInputs(p.part, p.tab, app), choices = inputs.filter(i => (i.type === 'select' || i.type === 'checkbox') && inputs.length <= 12 && !/^d\d$|^mult$|^tol$|^temp$/.test(i.id));
    let sets = [{}];
    for (const c of choices.slice(0, 3)) sets = sets.flatMap(s => (c.type === 'checkbox' ? [true, false] : c.options.map(o => o.value)).map(v => Object.assign({}, s, { [c.id]: v })));
    for (const s of sets) {
      const own = Object.assign(Core.defaults(inputs), s), hidden = inputs.filter(i => !Core.shown(p.part, i.id, own));
      let mine, single;
      try { mine = run(p, {}, s).items; } catch (e) { assert.equal(e.name, 'InputError', p.name); mine = e.message; }
      try { single = app(p.part.app).spec.compute(own).items; } catch (e) { single = e.message; }
      if (p.part.app === 'clothing-size-converter' || typeof single === 'string') continue; // sizes that do not exist in that system
      if (hidden.length) { assert.deepEqual(mine, single, `${p.name} ${JSON.stringify(s)}`); checked++; }
    }
  }
  assert.ok(checked > 60, String(checked));
});

test('the room planner hands one set of measurements to all five sums', () => {
  // 14 x 12 ft, 10 ft high, one door (1.9 m²) and one window (1.5 m²).
  const w = T.roomWalls({ unit: 'ft', l: '14', w: '12', h: '10', doors: '1', windows: '1' }, { thick: '9' });
  near(Number(w.length), 55);                               // 2 x (14 + 12) + 4 corners x 0.75 ft
  assert.equal(w.height, '10');
  near(Number(w.openings), 36.5973, 1e-5);                  // 3.4 m² / 0.09290304
  assert.match(item(run(find('room/room/tile-calculator')), 'Area'), /168\.0 sq ft/); // 14 x 12
  // Walls 520 sq ft = 48.31 m², less 3.4 = 44.9 m².
  assert.match(item(run(find('room/room/paint-calculator')), 'Area to paint'), /^44\.9 m²/);
  // A 4 in floor: 168 / 3 = 56 cft.
  assert.match(item(run(find('room/room/concrete-calculator')), 'Concrete volume'), /^56\.00 cft/);
  // The same room in metres gives the same answers.
  const m = { unit: 'm', l: String(14 * 0.3048), w: String(12 * 0.3048), h: String(10 * 0.3048) };
  for (const p of parts.filter(x => x.tool.id === 'room')) assert.deepEqual(run(p, m).items[0], run(p).items[0], p.name);
});

test('the power planner uses one list for the bill, the UPS and solar', () => {
  const list = [{ name: 'Fan', watts: '80', qty: '2', day: '5', night: '5', ups: 'yes' }, { name: 'Iron', watts: '1000', qty: '1', day: '0.5', night: '0', ups: 'no' }, { name: '', watts: '', qty: '1', day: '0', night: '0', ups: 'no' }];
  assert.equal(T.upsWatts(list), 160);
  // 160 W x 10 h + 1000 W x 0.5 h = 2.1 kWh a day, 63 units in 30 days, Rs 3,780 at Rs 60.
  const bill = run(find('power/electricity/electricity-cost-of-appliance'), { list });
  assert.equal(item(bill, 'Cost per month'), 'Rs 3,780'); assert.match(item(bill, 'Units per month'), /^63\.0 kWh/);
  assert.match(item(run(find('power/electricity/solar-panel-calculator'), { list }), 'Daily use'), /^2\.10 kWh/);
  assert.deepEqual(run(find('power/electricity/ups-backup-calculator'), { list }).items[0], app('ups-backup-calculator').spec.compute({ load: '160', volts: '12', ah: '100', count: '1', type: 'tubular', eff: '85' }).items[0]);
  assert.throws(() => run(find('power/electricity/ups-backup-calculator'), { list: [list[1]] }), /Set "On UPS" to Yes/);
});

test('one date, or one pair of dates, feeds both answers', () => {
  const day = { date: '2028-02-29' };
  assert.equal(item(run(find('dates/day/date-to-day-finder'), day), 'Day of the week'), 'Tuesday');
  assert.equal(run(find('dates/day/leap-year-checker'), day).items[0].value, 'Leap year');
  // Monday 7 to Friday 18 December 2026: 11 days apart, 10 working days counting both ends.
  const two = { a: '2026-12-07', b: '2026-12-18' };
  assert.equal(item(run(find('dates/between/date-difference-calculator'), two), 'Total days'), '11');
  assert.equal(item(run(find('dates/between/working-days-calculator'), two, { holidays: '' }), 'Working days'), '10');
});

test('a screen: its shape is worked out from the pixels', () => {
  assert.equal(T.ratioOf('1920', '1080'), '16:9'); assert.equal(T.ratioOf('1366', '768'), '683:384'); assert.equal(T.ratioOf('2879', '1213'), '2.3735'); assert.equal(T.ratioOf('', '5'), '');
  assert.match(item(run(find('screen/screen/screen-size-calculator'), { w: '1920', h: '1080', diag: '55', unit: 'in' }), 'Width'), /^47\.94 in/); // 55 x 16 / sqrt(337)
});

test('wrong measurements are refused once, in plain words', () => {
  const room = T.tools.find(t => t.id === 'room').tabs[0], ok = { unit: 'ft', l: '14', w: '12', h: '10', doors: '1', windows: '1' };
  room.check(ok); room.check(Object.assign({}, ok, { doors: '', windows: '' }));
  const bad = (change, re) => assert.throws(() => room.check(Object.assign({}, ok, change)), e => e.name === 'InputError' && re.test(e.message));
  bad({ l: '' }, /valid number for the length/i); bad({ w: '0' }, /width must be greater than 0/); bad({ h: 'ten' }, /wall height/); bad({ doors: '40' }, /take up all the wall area/); bad({ doors: '1.5' }, /whole number/);
  const power = T.tools.find(t => t.id === 'power').tabs[0], row = { name: 'Fan', watts: '80', qty: '1', day: '20', night: '8', ups: 'no' };
  assert.throws(() => power.check({ list: [] }), /Add at least one appliance/);
  assert.throws(() => power.check({ list: [row] }), /hours of Fan add up to more than 24/);
  assert.throws(() => power.check({ list: [Object.assign({}, row, { watts: 'x' })] }), /watts of Fan/);
});

test('tools are found by what people call them', () => {
  const first = q => (Core.search(T.tools, q)[0] || {}).path;
  assert.equal(first('paint'), 'room'); assert.equal(first('tiles'), 'room'); assert.equal(first('GST'), 'percent/tax'); assert.equal(first('leap year'), 'dates/day');
  assert.equal(first('age'), 'dates/age'); assert.equal(first('marla'), 'convert'); assert.equal(first('hypotenuse'), 'shapes/triangle'); assert.equal(first('ups'), 'power');
  assert.deepEqual(Core.search(T.tools, 'zzz'), []); assert.deepEqual(Core.search(T.tools, ' ( '), []);
});
