const test = require('node:test');
const assert = require('node:assert/strict');
const { tokenize, format, spec } = require('./logic.js');
const O = { case: 'upper', indent: '2' };

test('defaults: clauses, lists, AND, BETWEEN and JOIN laid out (worked by hand)', () => {
  const d = {}; spec.inputs.forEach(i => { d[i.id] = i.value; });
  const r = spec.compute(d);
  assert.equal(r.text, [
    'SELECT', '  o.id,', '  c.name,', '  SUM(o.total) AS total', 'FROM', '  orders o', '  LEFT JOIN customers c ON c.id = o.customer_id',
    'WHERE', "  o.status = 'paid'", "  AND o.created_at BETWEEN '2026-01-01' AND '2026-06-30'", 'GROUP BY', '  o.id,', '  c.name',
    'HAVING', '  SUM(o.total) > 5000', 'ORDER BY', '  total DESC', 'LIMIT 10;', ''].join('\n'));
  assert.equal(r.items[0].value, '1');
});
test('subquery and CASE are indented; signs stay attached', () => {
  const t = format("select a, case when a > 0 then 'pos' else 'neg' end as s from t where id in (select id from u where v = -1)", O).text;
  assert.equal(t, "SELECT\n  a,\n  CASE\n    WHEN a > 0 THEN 'pos'\n    ELSE 'neg'\n  END AS s\nFROM\n  t\nWHERE\n  id IN (\n    SELECT\n      id\n    FROM\n      u\n    WHERE\n      v = -1\n  )\n");
});
test('nothing but spacing and keyword case changes', () => {
  const sql = "SELECT  \"Order\".id, `user`.name ,[my col], 'it''s -- not a comment' /* keep me */ FROM \"Order\" -- note\nWHERE x<>1 AND y::text = 'a';\nDELETE FROM t WHERE a=-2";
  const out = format(sql, { case: 'lower', indent: '4' }).text;
  const words = s => tokenize(s).map(t => t.type === 'word' ? t.text.toLowerCase() : t.text);
  assert.deepEqual(words(out), words(sql));
  assert.ok(out.includes("'it''s -- not a comment'"));
  assert.ok(out.includes('/* keep me */'));
  assert.ok(out.includes('-- note\n'));
  assert.equal(format(sql, O).statements, 2);
});
test('identifiers after a dot and quoted names keep their case; tabs and lower case work', () => {
  assert.equal(format('SELECT t.order, "select" FROM t', { case: 'lower', indent: 'tab' }).text, 'select\n\tt.order,\n\t"select"\nfrom\n\tt\n');
  assert.equal(format('select count(*) from t', { case: 'keep', indent: '2' }).text, 'select\n  count(*)\nfrom\n  t\n');
});
test('refuses broken SQL with friendly messages', () => {
  assert.throws(() => format("SELECT 'abc FROM t", O), /Line 1: this text in quotes is never closed/);
  assert.throws(() => format('SELECT (a FROM t', O), /never closed \(1 missing "\)"\)/);
  assert.throws(() => format('SELECT a) FROM t', O), /with no matching "\("/);
  assert.throws(() => format('SELECT 1 /* oops', O), /comment is never closed/);
  assert.throws(() => spec.compute({ sql: '   ', case: 'upper', indent: '2' }), /Paste a SQL query/);
  assert.throws(() => spec.compute({ sql: 'select 1', case: 'title', indent: '2' }), /Choose how to write keywords/);
});
test('Postgres dollar-quoted bodies are kept exactly', () => {
  const body = '$fn$ select  1 ; $fn$';
  const out = format('create function f() returns int as ' + body + ' language sql;', O).text;
  assert.ok(out.includes(body));
  assert.equal(format('select $1, $2', O).text, 'SELECT\n  $1,\n  $2\n');
});
