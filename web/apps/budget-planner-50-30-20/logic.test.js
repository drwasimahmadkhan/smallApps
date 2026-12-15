const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
test('50/30/20 split', () => { assert.deepEqual(app.split(1000, 50, 30, 20), { needs: 500, wants: 300, savings: 200 }); });
test('percentages must total 100', () => { assert.throws(() => app.split(1000, 50, 30, 30), /add up to 100/); });
test('comparison with actual spending', () => {
  const r = app.spec.compute({ income: '1000', needs: '50', wants: '30', savings: '20', actualNeeds: '600', actualWants: '200' });
  assert.equal(r.items[3].value, 'Over by 100'); assert.equal(r.items[4].value, 'Under by 100'); assert.equal(r.items[5].value, '200');
});
