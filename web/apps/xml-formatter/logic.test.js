const test = require('node:test');
const assert = require('node:assert/strict');
const { parse, format, spec } = require('./logic.js');
const P = { mode: 'pretty', indent: '2', comments: true };

test('defaults pretty-print, keeping text and mixed content exactly', () => {
  const d = {}; spec.inputs.forEach(i => { d[i.id] = i.value; });
  const r = spec.compute(d);
  assert.equal(r.text, '<?xml version="1.0" encoding="UTF-8"?>\n<invoice id="INV-1042" currency="PKR">\n  <customer>\n    <name>Ayesha Khan</name>\n    <city>Lahore</city>\n  </customer>\n  <items>\n    <item sku="T-01" qty="2">Chai &amp; biscuits</item>\n    <item sku="S-07" qty="4"/>\n  </items>\n  <note>Deliver <b>after</b> 5 pm</note>\n</invoice>\n');
  // elements: invoice, customer, name, city, items, item, item, note, b = 9; attributes: id, currency, sku, qty, sku, qty = 6
  assert.equal(r.items[2].value, '9');
  assert.equal(r.items[3].value, '6');
  assert.equal(r.items[4].value, '3'); // invoice > customer > name, invoice > items > item, invoice > note > b
});
test('minify drops only whitespace between tags', () => {
  assert.equal(format('<a>\n  <b x="1">hi there</b>\n  <!-- c -->\n</a>', { ...P, mode: 'minify' }).text, '<a><b x="1">hi there</b><!-- c --></a>');
  assert.equal(format('<a>\n  <b/>\n  <!-- c -->\n</a>', { ...P, mode: 'minify', comments: false }).text, '<a><b/></a>');
});
test('tabs, CDATA and xml:space="preserve" kept', () => {
  assert.equal(format('<a><b><![CDATA[x < y]]></b></a>', { ...P, indent: 'tab' }).text, '<a>\n\t<b><![CDATA[x < y]]></b>\n</a>\n');
  assert.equal(format('<a><pre xml:space="preserve">\n  keep  </pre></a>', P).text, '<a>\n  <pre xml:space="preserve">\n  keep  </pre>\n</a>\n');
});
test('errors give line and column', () => {
  assert.throws(() => parse('<a>\n  <b></c>\n</a>'), /Line 2, column 6: closing tag <\/c> does not match <b> opened on line 2/);
  assert.throws(() => parse('<a x=1/>'), /Line 1, column 6: the value of "x" must be in quotes/);
  assert.throws(() => parse('<a>Fish & chips</a>'), /Line 1, column 9: "&" must be written as &amp;/);
  assert.throws(() => parse('<a>&nbsp;</a>'), /&nbsp; is not defined/);
  assert.throws(() => parse('<a/><b/>'), /only one root element/);
  assert.throws(() => parse('<a x="1" x="2"/>'), /appears twice/);
  assert.throws(() => parse('<a>'), /<a> is never closed/);
  assert.throws(() => parse('  <?xml version="1.0"?><a/>'), /must be the very first thing/);
});
test('refuses empty input and bad mode', () => {
  assert.throws(() => spec.compute({ xml: '  ', mode: 'pretty', indent: '2', comments: true }), /Paste some XML/);
  assert.throws(() => spec.compute({ xml: '<a/>', mode: 'zip', indent: '2', comments: true }), /pretty-print or minify/);
  assert.throws(() => spec.compute({ xml: 'just text', mode: 'pretty', indent: '2', comments: true }), /outside the root element/);
});
