const test = require('node:test');
const assert = require('node:assert/strict');
const T = require('./tools.js');
const A = require('./answer.js');
const Core = require('../../shared/suite-core.js');
const app = slug => require('../../apps/' + slug + '/logic.js');
const facts = more => { const me = {}; Object.keys(T.PROFILE).forEach(k => { me[k] = Core.defaultOf(T.PROFILE[k]); }); return Object.assign(me, more); };
const parts = [];
for (const tool of T.tools) for (const tab of tool.tabs) for (const part of tab.parts) parts.push({ tool, tab, part, name: `${tool.id}/${tab.id}/${Core.partKey(part)}` });
const find = name => { const p = parts.find(x => x.name === name); assert.ok(p, name); return p; };
/** The part's result as the page works it out, with what is typed once in `me`. */
function run(name, shared, own, more) {
  const p = find(name), me = facts(more), list = Core.sharedInputs(p.tab, app), s = Core.defaults(list, me);
  list.forEach(i => { if (i.me) s[i.id] = me[i.me]; });
  Object.assign(s, shared);
  const inputs = Core.ownInputs(p.part, p.tab, app, me), o = Core.defaults(inputs, me);
  inputs.forEach(i => { if (i.me) o[i.id] = me[i.me]; });
  if (p.tab.check) p.tab.check(Core.plain(list, s), me);
  return Core.compute(p.part, p.tab, app, s, Object.assign(o, own), me);
}
const item = (r, label) => { const i = r.items.find(x => (label instanceof RegExp ? label.test(x.label) : x.label === label)); assert.ok(i, `no ${label} in ${r.items.map(x => x.label)}`); return i.value; };
const refuses = (fn, re) => assert.throws(fn, e => e.name === 'InputError' && re.test(e.message));

test('every Text & Writing app is here, once, and in no other suite', () => {
  const here = Core.appsOf(T.tools), others = new Set(['money', 'calculator-converter'].flatMap(id => Core.appsOf(require(`../${id}/tools.js`).tools)));
  const all = require('../../../catalog/ideas.json').ideas.filter(i => i.platform === 'web' && i.category === 'Text & Writing').map(i => i.slug);
  assert.equal(all.length, 45); assert.equal(here.length, 45);
  assert.deepEqual(all.filter(s => !here.includes(s)), []);
  assert.deepEqual(here.filter(s => others.has(s)), []);
  assert.equal(T.tools.length, 12);
});

test('every option of every app can still be set: each input is asked for or comes from a shared box', () => {
  for (const p of parts) {
    assert.equal(p.part.fix, undefined, p.name); assert.equal(p.part.hide, undefined, p.name);
    const me = facts(), asked = new Set(Core.ownInputs(p.part, p.tab, app, me).map(i => i.id));
    const given = Object.keys(p.part.from ? p.part.from(Core.defaults(Core.sharedInputs(p.tab, app), me), {}, me) : {});
    for (const i of app(p.part.app).spec.inputs) assert.ok(asked.has(i.id) || given.includes(i.id), `${p.name}: ${i.id}`);
  }
});

test('every part gives an answer for the example, and says once what to type when the text is empty', () => {
  for (const p of parts) assert.ok(run(p.name).items.length > 0, p.name);
  const onText = parts.filter(p => (p.tab.shared || []).some(i => i.me === 'text'));
  assert.equal(onText.length, 21);
  for (const p of onText) refuses(() => run(p.name, null, null, { text: '  \n ' }), /^Type or paste your text in the box first\.$/);
  refuses(() => run('codes/codes/morse-code-translator', { message: '' }), /Type a message first/);
});

test('one text box feeds every tool under Your text', () => {
  const text = 'pear\napple\nfig\napple', more = { text };
  assert.equal(item(run('count/counts/word-counter', null, null, more), 'Words'), '4');
  assert.equal(item(run('count/counts/word-counter', null, null, more), 'Lines'), '4');
  assert.equal(run('change/case/case-converter', null, { mode: 'upper' }, more).text, 'PEAR\nAPPLE\nFIG\nAPPLE');
  assert.equal(run('change/sort/sort-lines', null, null, more).text, 'apple\napple\nfig\npear');
  assert.equal(run('clean/duplicates/remove-duplicate-lines', null, null, more).text, 'pear\napple\nfig');
  assert.equal(run('change/reverse/text-reverser', null, null, more).text, 'elppa\ngif\nelppa\nraep');
  assert.equal(run('change/number/line-numberer', null, null, more).text, '1. pear\n2. apple\n3. fig\n4. apple');
  assert.equal(run('change/wrap/bulk-text-prefix-suffix', null, null, more).text, "'pear', 'apple', 'fig', 'apple'");
  assert.equal(run('clean/replace/find-and-replace', null, { pairs: 'apple => plum' }, more).text, 'pear\nplum\nfig\nplum');
  assert.equal(item(run('social/post/character-counter-for-social', null, null, more), /^X \(Twitter\) post/), '20 / 280: 260 left'); // 4 + 5 + 3 + 5 letters and 3 line breaks
  assert.equal(item(run('speak/aloud/speech-timer-estimator', null, null, more), 'Words'), '4');
  // The shared text is the example until something is typed, and the parts of one tab agree on it.
  assert.equal(item(run('count/counts/word-counter'), 'Words'), item(run('analyse/words/word-frequency-counter'), 'Words counted'));
});

test('one box of rows makes both a lined-up table and CSV', () => {
  assert.equal(run('columns/table/text-to-columns-splitter', { text: 'a\tb\n1\t2' }).text, 'a,b\n1,2');
  const t = run('columns/table/plain-text-table-formatter', { text: 'a\tb\n1\t2' });
  assert.equal(item(t, 'Rows'), '2'); assert.equal(item(t, 'Columns'), '2');
});

test('one message in Morse, Braille and a cipher; an amount in English and Urdu words', () => {
  assert.equal(item(run('codes/codes/morse-code-translator', { message: 'SOS' }), 'Morse code'), '... --- ...');
  assert.equal(item(run('codes/codes/morse-code-translator', { message: '... --- ...' }), 'Text'), 'SOS');
  assert.equal(item(run('codes/codes/braille-translator', { message: 'SOS' }), 'Braille'), '⠠⠠⠎⠕⠎'); // a capital word, then s o s
  assert.equal(item(run('codes/codes/rot13-caesar-cipher', { message: 'SOS' }), 'Result'), 'VRV');    // each letter 3 on
  assert.equal(item(run('codes/codes/rot13-caesar-cipher', { message: 'SOS' }, { cipher: 'rot13' }), 'Result'), 'FBF');
  assert.equal(item(run('numbers/words/number-to-words', { amount: '1.5 lakh' }), 'In words'), 'Rupees One Lakh Fifty Thousand Only');
  assert.equal(item(run('numbers/words/number-to-urdu-words', { amount: '1.5 lakh' }), 'Urdu words'), 'ایک لاکھ پچاس ہزار روپے');
  assert.equal(item(run('numbers/words/number-to-words', { amount: '2 crore' }, { style: 'plain' }), 'In words'), 'Two Crore');
});

test('details typed once go into the letter, the cover letter and the CV; one list into both draws', () => {
  const more = { name: 'Bilal Ahmed', email: 'bilal@example.com', phone: '0321-7654321', city: 'Karachi' };
  assert.match(run('documents/cover/cover-letter-builder', null, null, more).text, /^Bilal Ahmed\nKarachi \| 0321-7654321 \| bilal@example\.com\n/);
  assert.match(run('documents/resume/resume-builder', null, null, more).text, /^BILAL AHMED\n.*\nKarachi \| 0321-7654321 \| bilal@example\.com/);
  assert.match(run('documents/letter/letter-writer', null, null, more).text, /\nBilal Ahmed\b/);
  assert.match(item(run('draw/pick/name-picker', null, null, { list: 'Ali\nSara\nZoya' }), 'People in the draw'), /^3\b/);
  assert.equal(item(run('draw/shuffle/list-randomizer', null, null, { list: 'Ali\nSara\nZoya' }), 'Items shuffled'), '3');
});

test('a hidden field never matters: the file is only read when Check is set to the opened file', () => {
  const plain = run('clean/hidden/whitespace-visualizer', null, { source: 'text', file: 'a\tb  \r\n' });
  assert.deepEqual(plain, run('clean/hidden/whitespace-visualizer', null, { source: 'text', file: '' }));
  const file = run('clean/hidden/whitespace-visualizer', null, { source: 'file', file: 'a\tb  \r\n' });
  assert.match(item(file, 'Line endings'), /CRLF/); assert.equal(item(file, 'Tabs'), '1');
});

test('the typing test times from the first key typed in the suite too', () => {
  const t = app('typing-speed-test'), real = t.clock.now;
  let now = 1000;
  t.clock.now = () => now;
  try {
    t.resetForTest();
    run('speak/typing/typing-speed-test', null, { typed: 'L' });
    now = 7000;
    // Two whole words and their spaces, 13 characters, in 6 seconds: 13 / 5 / 0.1 minutes = 26 words a minute.
    assert.equal(item(run('speak/typing/typing-speed-test', null, { typed: 'Lahore wakes ' }), 'Speed so far'), '26 WPM');
    // Seconds typed by hand: both words are judged, 'Lahore ' and 'wakes' are 12 characters, 12 / 5 / 0.5 minutes = 4.8.
    assert.equal(item(run('speak/typing/typing-speed-test', null, { typed: 'Lahore wakes', seconds: '30' }), 'Your speed'), '5 WPM');
  } finally { t.clock.now = real; t.resetForTest(); }
});

test('the search box answers short requests from the apps themselves', () => {
  const a = q => A.answer(q);
  assert.equal(a('125000 in words').value, 'Rupees One Lakh Twenty-Five Thousand Only'); assert.equal(a('125000 in words').extra, 'ایک لاکھ پچیس ہزار روپے');
  assert.deepEqual(a('1.5 lakh in words').go, { path: 'numbers/words', params: { amount: '1.5 lakh' } });
  assert.equal(a('2500 in urdu').value, 'دو ہزار پانچ سو روپے');
  assert.equal(a('sos in morse').value, '... --- ...'); assert.equal(a('... --- ...').value, 'SOS');
  assert.equal(a('hello in braille').value, '⠓⠑⠇⠇⠕');
  assert.equal(a('rot13 hello').value, 'uryyb'); assert.equal(a('caesar 5 hello').value, 'mjqqt'); assert.equal(a('atbash abc').value, 'zyx');
  assert.equal(a('anagram listen silent').value, 'Yes'); assert.equal(a('are listen and lists anagrams').value, 'No');
  assert.equal(a('is racecar a palindrome?').value, 'Yes, a palindrome');
  assert.equal(a('acronym portable document format').value, 'PDF');
  assert.equal(a('uppercase hello world').value, 'HELLO WORLD'); assert.equal(a('hello world in title case').value, 'Hello World'); assert.equal(a('snake case Hello World').value, 'hello_world');
  assert.equal(a('reverse hello').value, 'olleh'); assert.equal(a('reverse hello').go, null); // copied, as it has no page of its own
  assert.match(a('hashtags street food').value, /^#StreetFood\b/);
  assert.match(a('emoji heart').value, /❤️/);
  for (const q of ['', 'resume', 'hello in words', 'word count', 'x'.repeat(201)]) assert.equal(a(q), null, q);
  // Every page an answer opens is a real tab, and every value it fills is a field there.
  for (const q of ['125000 in words', 'sos in morse', 'hello in braille', 'anagram listen silent', 'palindrome level', 'acronym state of the art', 'hashtags food', 'emoji cat']) {
    const { path, params } = a(q).go, [id, tab] = path.split('/'), t = T.tools.find(x => x.id === id).tabs.find(x => x.id === tab), me = facts();
    const ids = Core.sharedInputs(t, app).map(i => i.id).concat(...t.parts.map(p => Core.ownInputs(p, t, app, me).map(i => i.id)));
    for (const k of Object.keys(params)) assert.ok(ids.includes(k), `${q}: ${k}`);
  }
});

test('tools are found by what people call them', () => {
  const first = q => Core.search(T.tools, q)[0].path;
  assert.equal(first('cv'), 'documents/resume'); assert.equal(first('morse'), 'codes/codes'); assert.equal(first('word count'), 'count');
  assert.equal(first('uppercase'), 'change/case'); assert.equal(first('invisible'), 'clean/hidden'); assert.equal(first('hashtag'), 'social/hashtags');
  assert.equal(first('leave application'), 'documents/letter'); assert.equal(first('raffle'), 'draw'); assert.equal(first('cheque'), 'numbers');
});
