const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');

const defaults = Object.fromEntries(app.spec.inputs.map(i => [i.id, i.value]));
const run = (schema, data, extra) => app.spec.compute({ schema: JSON.stringify(schema), data: JSON.stringify(data), formats: true, limit: '100', ...extra });

test('sample: age 31.5 is not an integer and the tags repeat', () => {
  const r = app.spec.compute(defaults);
  assert.equal(r.items[0].value, 'Not valid: 2 problems');
  assert.deepEqual(r.table.rows, [
    ['/age', 'must be integer, but is number'],
    ['/tags', 'items 0 and 1 are the same; items must be unique']
  ]);
  const ok = app.spec.compute({ ...defaults, data: '{"name":"Ali","age":30,"email":"ali@example.pk"}' });
  assert.equal(ok.items[0].value, 'Valid: the JSON matches the schema');
  assert.equal(ok.table, undefined);
});

test('required, minimum, format, enum and additionalProperties are each reported', () => {
  const r = app.spec.compute({ ...defaults, data: '{"age":-1,"email":"nope","city":"Quetta","extra":1}' });
  assert.deepEqual(r.table.rows, [
    ['/', 'is missing the required property "name"'],
    ['/age', 'must be at least 0 (got -1)'],
    ['/email', 'is not a valid email (got "nope")'],
    ['/city', 'must be one of "Karachi", "Lahore", "Islamabad", "Other" (got "Quetta")'],
    ['/', 'has the property "extra", which is not allowed']
  ]);
});

test('$ref, exclusiveMinimum and maxItems on an array', () => {
  const schema = { definitions: { pos: { type: 'number', exclusiveMinimum: 0 } }, type: 'array', items: { $ref: '#/definitions/pos' }, maxItems: 3 };
  const r = run(schema, [1, 0, -2, 4]);
  assert.deepEqual(r.table.rows, [
    ['/', 'must have at most 3 items (has 4)'],
    ['/1', 'must be more than 0 (got 0)'],
    ['/2', 'must be more than 0 (got -2)']
  ]);
});

test('multipleOf with decimals, formats, oneOf and tuples', () => {
  const v = (s, d) => app.validate(s, d, { formats: true }).errors.length;
  assert.equal(v({ multipleOf: 0.1 }, 0.3), 0);
  assert.equal(v({ multipleOf: 0.1 }, 0.35), 1);
  assert.equal(v({ format: 'date' }, '2026-02-29'), 1);
  assert.equal(v({ format: 'date' }, '2028-02-29'), 0);
  assert.equal(v({ format: 'date-time' }, '2026-12-16T10:00:00+05:00'), 0);
  assert.equal(v({ format: 'ipv4' }, '192.168.1.256'), 1);
  assert.equal(v({ oneOf: [{ type: 'integer' }, { type: 'number' }] }, 5), 1);
  assert.equal(v({ prefixItems: [{ type: 'string' }, { type: 'integer' }], items: false }, ['a', 1, 2]), 1);
  assert.equal(v({ minLength: 2 }, '😀'), 1);
});

test('keywords it does not check (such as a typo) are listed, not silently skipped', () => {
  const r = run({ type: 'object', properties: { n: { type: 'integer', minimun: 5 } }, dependentRequired: {} }, { n: 1 });
  assert.equal(r.items[0].value, 'Valid: the JSON matches the schema');
  assert.equal(r.items[2].value, 'dependentRequired, minimun');
});

test('refuses broken input with a friendly message', () => {
  assert.throws(() => app.spec.compute({ ...defaults, data: '{\n  "a": 1,\n  "b": }' }), /not valid JSON at line 3, column 8 \(unexpected "}"\)/);
  assert.throws(() => app.spec.compute({ ...defaults, data: '[1, 2' }), /line 1, column 6 \(the text ends too early\)/);
  assert.throws(() => app.spec.compute({ ...defaults, data: "{'a': 1}" }), /line 1, column 2/);
  assert.throws(() => app.spec.compute({ ...defaults, schema: '' }), /Paste the schema/);
  assert.throws(() => run({ type: 'text' }, 'x'), /"text" is not a JSON Schema type/);
  assert.throws(() => run({ $ref: '#/definitions/missing' }, 1), /points to nothing/);
  assert.throws(() => run({ pattern: '(' }, 'x'), /not a valid regular expression/);
  assert.throws(() => app.spec.compute({ ...defaults, limit: 'ten' }), /whole number/);
});
