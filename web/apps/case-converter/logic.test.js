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
