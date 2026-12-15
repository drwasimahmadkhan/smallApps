const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
test('component encoding', () => { assert.equal(app.encode('a b&c'), 'a%20b%26c'); });
test('full URL keeps separators', () => { assert.equal(app.encode('https://x.com/a b?q=1', true), 'https://x.com/a%20b?q=1'); });
test('plus as space', () => { assert.equal(app.decode('a+b%2B', true), 'a b+'); assert.equal(app.decode('a+b', false), 'a+b'); });
test('broken sequence', () => { assert.throws(() => app.decode('%E0%A4'), /broken/); });
