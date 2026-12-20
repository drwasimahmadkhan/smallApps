const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const run = o => app.spec.compute(Object.assign({ press: '', find: '', group: 'editing' }, o));

test('look up by number, code and nickname (values from the UI Events key tables)', () => {
  app.clear();
  let r = run({ find: '13' });
  assert.deepEqual(r.table.rows.map(x => x[1]), ['Enter', 'NumpadEnter']);
  assert.equal(r.items[0].value, 'code Enter · keyCode 13');
  r = run({ find: 'KeyA' });
  assert.equal(r.items[0].label, '"a" (letters)');
  assert.equal(r.items[0].value, 'code KeyA · keyCode 65');
  assert.equal(run({ find: 'esc' }).items[0].value, 'code Escape · keyCode 27');
  assert.deepEqual(app.lookup('-').map(k => k[1]), ['Minus', 'NumpadSubtract']);
  assert.deepEqual(app.lookup('173').map(k => k[1]), ['Minus'], 'Firefox keyCode for minus');
  assert.equal(app.lookup('F5')[0][2], 116);
});

test('a captured key press shows key, code, keyCode, location and modifiers', () => {
  app.clear();
  app.record({ key: 'Enter', code: 'NumpadEnter', keyCode: 13, which: 13, location: 3, shiftKey: false, ctrlKey: true, altKey: false, metaKey: false, repeat: false });
  const r = run({});
  assert.equal(r.items[0].value, '"Enter"');
  assert.equal(r.items[1].value, '"NumpadEnter"');
  assert.equal(r.items[2].value, '13 / 13');
  assert.equal(r.items[3].value, '3 (number pad)');
  assert.equal(r.items[4].value, 'Ctrl');
  assert.match(r.text, /if \(event\.key === "Enter" && event\.ctrlKey\)/);
  app.record({ key: ' ', code: 'Space', keyCode: 32, which: 32, location: 0 });
  assert.equal(run({}).items[0].value, '" " (a space)');
  app.record({ key: 'ShiftLeft', code: 'ShiftLeft', keyCode: 16, which: 16, location: 1, shiftKey: true });
  assert.match(run({}).text, /event\.code === "ShiftLeft"\)/, 'a modifier key is tested by code alone');
});

test('the newest action wins: typing a lookup after a key press shows the lookup, clearing it shows the key again', () => {
  app.clear();
  app.record({ key: 'a', code: 'KeyA', keyCode: 65, which: 65, location: 0 });
  assert.equal(run({}).items[0].value, '"a"');
  assert.equal(run({ find: 'Tab' }).items[0].value, 'code Tab · keyCode 9');
  assert.equal(run({ find: '' }).items[0].value, '"a"');
  app.clear();
  assert.equal(run({}).items[0].label, 'Waiting');
});

test('reference table lists the chosen group', () => {
  app.clear();
  const r = run({ group: 'function' });
  assert.equal(r.table.rows.length, 12);
  assert.deepEqual(r.table.rows[0].slice(0, 3), ['"F1"', 'F1', '112']);
  assert.equal(run({ group: 'letters' }).table.rows.length, 26);
  assert.equal(run({ group: 'punctuation' }).table.rows.find(x => x[1] === 'Semicolon')[2], '186 (Firefox 59)');
});

test('bad input is refused with a friendly message', () => {
  app.clear();
  assert.throws(() => run({ find: 'banana' }), /No key matches "banana"/);
  assert.throws(() => run({ find: '999' }), /between 1 and 255/);
  assert.throws(() => run({ find: '200' }), /No key on a standard keyboard has keyCode 200/);
  assert.throws(() => run({ group: 'emoji' }), /Choose a valid key group/);
});
