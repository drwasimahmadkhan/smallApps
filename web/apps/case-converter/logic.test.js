const test = require('node:test');
const assert = require('node:assert/strict');
const { convert } = require('./logic.js');
test('title keeps small words', () => { assert.equal(convert('the lord of the rings', 'title'), 'The Lord of the Rings'); });
test('sentence case', () => { assert.equal(convert('HELLO THERE. i am here!\nnew line', 'sentence'), 'Hello there. I am here!\nNew line'); });
test('code cases', () => {
  assert.equal(convert('Hello world-example', 'camel'), 'helloWorldExample');
  assert.equal(convert('helloWorldExample', 'snake'), 'hello_world_example');
  assert.equal(convert('Hello World', 'kebab'), 'hello-world');
  assert.equal(convert('max retry count', 'constant'), 'MAX_RETRY_COUNT');
  assert.equal(convert('my class', 'pascal'), 'MyClass');
});
test('toggle and upper', () => { assert.equal(convert('aB', 'toggle'), 'Ab'); assert.equal(convert('ab', 'upper'), 'AB'); });
test('title case capitalises the last word and keeps acronyms', () => {
  assert.equal(convert('what is it for', 'title', true), 'What Is It For');
  assert.equal(convert('a report on NASA and the PDF format', 'title', true), 'A Report on NASA and the PDF Format');
  assert.equal(convert('a report on NASA', 'title', false), 'A Report on Nasa');
  assert.equal(convert('WE MET AT NASA. it was fun', 'sentence', false), 'We met at nasa. It was fun');
});
test('all-capital text is converted even with "keep acronyms" on (the default)', () => {
  assert.equal(convert('THE LORD OF THE RINGS', 'title', true), 'The Lord of the Rings');
  assert.equal(convert('HELLO THERE. HOW ARE YOU', 'sentence', true), 'Hello there. How are you');
  // a run of 3+ capital words is shouting, but a lone NASA in normal text is kept
  assert.equal(convert('PLEASE READ THIS NOW about NASA', 'sentence', true), 'Please read this now about NASA');
  assert.equal(convert('a NASA and PDF guide', 'title', true), 'A NASA and PDF Guide');
});
test('sentence case makes a lone i a capital I but leaves i.e. and other words alone', () => {
  assert.equal(convert("i think i'm right, i.e., it works", 'sentence', false), "I think I'm right, i.e., it works");
  assert.equal(convert('taxi to wifi', 'sentence', false), 'Taxi to wifi');
});
test('a long text is converted quickly (no slow-down on big inputs)', () => {
  const t = 'the quick brown fox. '.repeat(20000);
  const start = Date.now();
  const out = convert(t, 'title', true);
  assert.ok(Date.now() - start < 3000);
  assert.equal(out.slice(0, 42), 'The Quick Brown Fox. The Quick Brown Fox. ');
});
test('compute counts and rejects unknown modes', () => {
  const { spec } = require('./logic.js');
  const r = spec.compute({ text: 'the quick brown fox jumps over the lazy dog. it was a sunny day.', mode: 'title', acronyms: true });
  assert.equal(r.text, 'The Quick Brown Fox Jumps Over the Lazy Dog. It Was a Sunny Day.');
  assert.equal(r.items[1].value, '14');
  assert.throws(() => spec.compute({ text: 'x', mode: 'zigzag' }), /Choose a case/);
});
