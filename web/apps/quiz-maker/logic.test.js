const test = require('node:test');
const assert = require('node:assert/strict');
const { spec, parseQuiz, encode, decode, readAnswers } = require('./logic.js');
const base = {};
for (const i of spec.inputs) base[i.id] = i.value;
const run = o => spec.compute(Object.assign({}, base, o));
const codeOf = r => r.text.split('\n')[1];

test('reads the author format: question, options a) b) ..., * marks the right one (before or after)', () => {
  const qs = parseQuiz('1. Capital of Pakistan?\na) Lahore\n*b) Islamabad\nc) Karachi\n\nQ2: Urdu "کتاب" means?\nA) Book *\nB) Pen');
  assert.equal(qs.length, 2);
  assert.deepEqual(qs[0], { q: 'Capital of Pakistan?', options: ['Lahore', 'Islamabad', 'Karachi'], answer: 1 });
  assert.deepEqual(qs[1], { q: 'Urdu "کتاب" means?', options: ['Book', 'Pen'], answer: 0 });
});

test('writing the sample quiz gives 3 questions, an answer key b, c, b and a code that round-trips', () => {
  const r = run({});
  assert.equal(r.items[0].value, '3');
  assert.deepEqual(r.table.rows.map(x => x[2]), ['b) Islamabad', 'c) Carbon dioxide', 'b) 56']);
  assert.match(r.text, /----- Question paper -----/);
  assert.doesNotMatch(r.text.split('----- Question paper -----')[1], /\*/); // the paper shows no answers
  const back = decode(codeOf(r));
  assert.equal(back.title, 'General knowledge – Class 5');
  assert.deepEqual(back.qs.map(q => q.answer), [1, 2, 1]);
  // the right answer is not stored as plain text index: code text never contains "answer"
  assert.doesNotMatch(codeOf(r), /answer/i);
});

test('taking: hides answers until finished, then scores by hand (b - b = 2 of 3, 66.7%, Q2 to review)', () => {
  const code = codeOf(run({}));
  const during = run({ mode: 'take', code, answers: '1b 2c', finished: false });
  assert.equal(during.items[1].value, '2 of 3');
  assert.equal(during.items[2].value, 'Answer question 3, then tick "I have finished"');
  assert.equal(during.table, undefined);
  const done = run({ mode: 'take', code, answers: 'b - b', finished: true });
  assert.equal(done.items[0].value, '2 / 3 (66.7%)');
  assert.equal(done.items[2].value, 'Q2');
  assert.deepEqual(done.table.rows[1].slice(2), ['(skipped)', 'c) Carbon dioxide', '✗']);
  const full = run({ mode: 'take', code: 'Here is the quiz: ' + code + ' good luck', answers: 'bcb', finished: true });
  assert.equal(full.items[0].value, '3 / 3 (100%)');
  assert.equal(full.items[2].value, 'Nothing: all correct!');
  const wrapped = code.slice(0, 50) + '\n' + code.slice(50, 120) + ' \n' + code.slice(120); // a chat app broke the line
  assert.equal(run({ mode: 'take', code: wrapped, answers: 'bcb', finished: true }).items[0].value, '3 / 3 (100%)');
});

test('answers are read in several styles and checked against each question', () => {
  const qs = parseQuiz('A?\na) x\n*b) y\nB?\n*a) x\nb) y\nc) z');
  assert.deepEqual(readAnswers('1b 2c', qs), [1, 2]);
  assert.deepEqual(readAnswers('B, ?', qs), [1, null]);
  assert.throws(() => readAnswers('c a', qs), /only options a to b/);
  assert.throws(() => readAnswers('a b c', qs), /3 answers but the quiz has 2/);
  assert.throws(() => readAnswers('x', qs), /not an option letter/);
});

test('refuses broken quizzes with the question named', () => {
  assert.throws(() => run({ quiz: '' }), /at least one question/);
  assert.throws(() => run({ quiz: 'Q?\na) x\nb) y' }), /no right answer/);
  assert.throws(() => run({ quiz: 'Q?\n*a) x\n*b) y' }), /2 options marked/);
  assert.throws(() => run({ quiz: 'Q?\n*a) only' }), /at least 2 options/);
  assert.throws(() => run({ quiz: 'Q?\n*a) x\nc) y' }), /expected option b/);
  assert.throws(() => run({ quiz: 'Q?\n*a) x\nb) ' }), /empty/);
  assert.throws(() => run({ mode: 'sell' }), /Choose a valid mode/);
});

test('refuses missing, foreign or damaged codes', () => {
  const code = encode('', parseQuiz('Q?\n*a) x\nb) y'));
  assert.throws(() => run({ mode: 'take', code: '' }), /starts with QZ1-/);
  assert.throws(() => run({ mode: 'take', code: code.slice(0, 20) }), /damaged or cut short/);
  assert.throws(() => run({ mode: 'take', code: code.replace(/.$/, c => (c === 'a' ? 'b' : 'a')) }), /damaged/);
  assert.throws(() => run({ mode: 'take', code: 'QZ1-' + Buffer.from('{"q":5}').toString('base64') + '.0' }), /damaged|valid quiz/);
});
