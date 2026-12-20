const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const two = (a, b, extra) => Object.assign({ points: [{ name: 'A', lat: a[0], lon: a[1] }, { name: 'B', lat: b[0], lon: b[1] }], unit: 'km', dp: '3' }, extra || {});

test('reference: Vincenty (1975) Flinders Peak to Buninyong is 54,972.271 m at 306° 52\' 05.37"', () => {
  const r = app.spec.compute(two(['37 57 03.72030 S', '144 25 29.52440 E'], ["37°39'10.15610\"S", '143°55′35.38390″E']));
  assert.equal(r.items[0].value, '54.972 km');
  const v = app.vincenty(-(37 + 57 / 60 + 3.7203 / 3600), 144 + 25 / 60 + 29.5244 / 3600, -(37 + 39 / 60 + 10.1561 / 3600), 143 + 55 / 60 + 35.3839 / 3600);
  assert.ok(Math.abs(v.km * 1000 - 54972.271) < 0.002, String(v.km));
  assert.ok(Math.abs(v.bearing - (306 + 52 / 60 + 5.37 / 3600)) < 1e-5, String(v.bearing));
});

test('one degree by hand: equator a·π/180 = 111.319 km (69.171 mi, 60.108 nmi), sphere 6371.0088·π/180 = 111.195 km, meridian 110.574 km', () => {
  const r = app.spec.compute(two(['0', '0'], ['0', '1']));
  assert.equal(r.items[0].value, '111.319 km');
  assert.equal(r.items[3].value, '111.195 km');
  assert.equal(r.items[2].value, '90.0° (E) from A');
  assert.equal(app.spec.compute(two(['0', '0'], ['0', '1'], { unit: 'mi' })).items[0].value, '69.171 miles');
  assert.equal(app.spec.compute(two(['0', '0'], ['0', '1'], { unit: 'nmi' })).items[0].value, '60.108 nautical miles');
  assert.equal(app.spec.compute(two(['0', '0'], ['1', '0'])).items[0].value, '110.574 km');
});

test('routes add up legs; pasted "lat, lon" works; opposite points fall back to the sphere (half the circumference)', () => {
  const r = app.spec.compute({ points: [{ name: 'P', lat: '0, 0' }, { name: 'Q', lat: '0', lon: '1' }, { name: 'S', lat: '0', lon: '2' }], unit: 'km', dp: '3' });
  assert.equal(r.items[0].value, '222.639 km');
  assert.equal(r.items[1].value, '222.639 km');
  assert.equal(r.table.rows.length, 2);
  const far = app.spec.compute(two(['0', '0'], ['0', '180']));
  assert.equal(far.items[0].value, '20,015.114 km'); // π × 6371.0088 = 20,015.114
  assert.match(far.note, /sphere value is shown/);
  assert.equal(app.spec.compute(two(['10', '20'], ['10', '20'])).items[0].value, '0.000 km');
  assert.ok(Math.abs(app.parseCoord("31°31'13\"N", 'lat', 'x') - (31 + 31 / 60 + 13 / 3600)) < 1e-12);
  assert.equal(app.parseCoord('W 74.5', 'lon', 'x'), -74.5);
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => app.spec.compute(two(['91', '0'], ['0', '0'])), /between -90 and 90/);
  assert.throws(() => app.spec.compute(two(['0', '181'], ['0', '0'])), /between -180 and 180/);
  assert.throws(() => app.spec.compute(two(['31 N', '74 N'], ['0', '0'])), /use E or W/);
  assert.throws(() => app.spec.compute(two(['-31 S', '74'], ['0', '0'])), /not both/);
  assert.throws(() => app.spec.compute(two(['31 75 0', '74'], ['0', '0'])), /below 60/);
  assert.throws(() => app.spec.compute(two(['31.5 30', '74'], ['0', '0'])), /whole number/);
  assert.throws(() => app.spec.compute(two(['Lahore', '74'], ['0', '0'])), /not a coordinate/);
  assert.throws(() => app.spec.compute(two(['', '74'], ['0', '0'])), /Enter the latitude of A/);
  assert.throws(() => app.spec.compute({ points: [{ name: 'A', lat: '1', lon: '2' }], unit: 'km', dp: '2' }), /at least two points/);
  assert.throws(() => app.spec.compute(two(['1', '2'], ['3', '4'], { unit: 'parsecs' })), /Choose a valid unit/);
});
