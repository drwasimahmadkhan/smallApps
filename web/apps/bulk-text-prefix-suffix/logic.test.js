const test = require('node:test');
const assert = require('node:assert/strict');
const { apply } = require('./logic.js');
test('sql list with escaping', () => { assert.equal(apply("a\nO'Brien\n\n", { prefix: '', suffix: '', quote: 'single', join: true, joinWith: ', ', trim: true, skipBlank: true }), "'a', 'O''Brien'"); });
test('prefix suffix per line', () => { assert.equal(apply('x\ny', { prefix: '- ', suffix: ';', quote: 'none', join: false }), '- x;\n- y;'); });
