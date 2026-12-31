// Instant answers for the Writing Desk: "125000 in words", "sos in morse", "rot13 hello", "anagram listen silent".
// Each answer comes from the tested compute of the single app that does it.
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/suite-core.js'), slug => require('../../apps/' + slug + '/logic.js'));
  else root.SuiteAnswer = factory(root.SuiteCore, slug => root.SmallApps[slug]);
})(typeof self !== 'undefined' ? self : this, function (Core, app) {
  'use strict';
  /** The app's result for its own defaults with `v` over them. */
  const run = (slug, v) => app(slug).spec.compute(Object.assign(Core.defaults(app(slug).spec.inputs), v));
  const item = (r, re) => { const i = r.items.find(x => re.test(x.label)); return i ? String(i.value) : ''; };
  const say = (title, value, extra, path, params) => ({ kind: 'text', title, value, extra: extra || '', go: path ? { path, params } : null });
  const CASES = { upper: ['upper case', 'uppercase', 'caps', 'capitals', 'capital letters'], lower: ['lower case', 'lowercase', 'small letters'], title: ['title case'], sentence: ['sentence case'],
    camel: ['camel case', 'camelcase'], pascal: ['pascal case'], snake: ['snake case'], kebab: ['kebab case'], constant: ['constant case'] };
  const CASE = Object.values(CASES).flat().sort((a, b) => b.length - a.length).map(w => w.replace(' ', '\\s+')).join('|');

  // Each rule: a pattern over the whole text (case ignored) and what to answer. The first that matches answers.
  const RULES = [
    // 125000 in words, 1.5 lakh in words, in words 2,500
    [/^(?:(.+?)\s+in\s+(english\s+)?words|(?:in\s+words|words\s+for)\s+(.+))$/i, m => {
      const typed = (m[1] || m[3]).replace(/^(?:rs\.?|pkr)\s*/i, ''), amount = Core.readAmount(typed);
      if (!/\d/.test(typed)) return null;
      const en = run('number-to-words', { amount }), ur = run('number-to-urdu-words', { amount });
      return say(typed + ' in words', en.items[0].value, ur.items[0].value, 'numbers/words', { amount: typed });
    }],
    // 125000 in urdu, urdu words 5000
    [/^(?:(.+?)\s+in\s+urdu(?:\s+words)?|urdu\s+(?:words\s+)?(?:for\s+)?(.+))$/i, m => {
      const typed = (m[1] || m[2]).replace(/^(?:rs\.?|pkr)\s*/i, '');
      if (!/\d/.test(typed)) return null;
      const r = run('number-to-urdu-words', { amount: Core.readAmount(typed) });
      return say(typed + ' in Urdu', r.items[0].value, item(r, /^In English/), 'numbers/words', { amount: typed });
    }],
    // sos in morse, morse hello, ... --- ...
    [/^(?:(.+?)\s+(?:in|to)\s+morse(?:\s+code)?|morse(?:\s+code)?\s+(?:for\s+)?(.+)|([.\-\s/]*[.\-][.\-\s/]*))$/i, m => {
      const msg = (m[1] || m[2] || m[3]).trim(), r = run('morse-code-translator', { text: msg });
      return say(msg, r.items[0].value, item(r, /^Direction/), 'codes/codes', { message: msg });
    }],
    [/^(?:(.+?)\s+in\s+braille|braille\s+(?:for\s+)?(.+))$/i, m => {
      const msg = (m[1] || m[2]).trim(), r = run('braille-translator', { text: msg });
      return say(msg, r.items[0].value, '', 'codes/codes', { message: msg });
    }],
    // rot13 hello, caesar 5 hello, atbash hello
    [/^(rot ?13|rot ?47|atbash|caesar)(?:\s+(?:shift\s+)?(-?\d{1,2})(?=\s))?\s+(.+)$/i, m => {
      const cipher = m[1].toLowerCase().replace(' ', ''), r = run('rot13-caesar-cipher', { text: m[3], cipher, shift: m[2] || '3', mode: 'encode' });
      return say(`${m[1]}: ${m[3]}`, r.items[0].value, cipher === 'caesar' ? `Shift ${m[2] || 3}` : '', null);
    }],
    // anagram listen silent; are listen and silent anagrams
    [/^(?:anagrams?\s+(?:of\s+)?(\S+)\s+(?:and\s+)?(.+)|(?:are|is)\s+(.+?)\s+and\s+(.+?)\s+(?:an\s+)?anagrams?)$/i, m => {
      const word = m[1] || m[3], other = m[2] || m[4], r = run('anagram-finder', { word, others: other });
      return say(`${word} and ${other}`, r.table.rows[0][1], '', 'games/anagram', { word, others: other });
    }],
    // is racecar a palindrome; palindrome never odd or even
    [/^(?:is\s+(.+?)\s+a\s+palindrome|palindrome\s+(.+))$/i, m => {
      const t = m[1] || m[2], r = run('palindrome-checker', { text: t });
      return say(t, r.items[0].value, item(r, /^Longest/) ? 'Longest palindrome inside: ' + item(r, /^Longest/) : '', 'games/palindrome', { text: t });
    }],
    [/^(?:acronym|abbreviation|short form)\s+(?:for\s+|of\s+)?(.+)$/i, m => {
      const r = run('acronym-generator', { phrases: m[1] });
      return say(m[1], r.text, item(r, /^With dots/), 'games/acronym', { phrases: m[1] });
    }],
    [/^(?:hashtags?|tags)\s+(?:for\s+)?(.+)$/i, m => {
      const r = run('hashtag-generator', { keywords: m[1], singles: true });
      return say(m[1], r.text, '', 'social/hashtags', { keywords: m[1], singles: true });
    }],
    [/^emojis?\s+(?:for\s+)?(.+)$/i, m => {
      const r = run('emoji-picker', { q: m[1] });
      return say(`Emoji for ${m[1]}`, r.text.split(' ').slice(0, 12).join(' '), item(r, /^Found/), 'social/emoji', { q: m[1] });
    }],
    [/^reverse\s+(.+)$/i, m => say(`${m[1]} backwards`, run('text-reverser', { text: m[1] }).text, '', null)],
    // uppercase hello world; title case hello world; hello world in title case
    [new RegExp(`^(?:(${CASE})\\s+(.+)|(.+?)\\s+(?:in|to|into)\\s+(${CASE}))$`, 'i'), m => {
      const how = (m[1] || m[4]).toLowerCase().replace(/\s+/g, ' '), t = m[2] || m[3], mode = Object.keys(CASES).find(k => CASES[k].includes(how));
      return say(`${t}: ${how}`, run('case-converter', { text: t, mode }).text, '', null);
    }]
  ];

  /** { kind, title, value, extra, go } or null, as shown under the search box. go: the page that shows it in full; without it, a tap copies it. */
  function answer(typed) {
    const s = String(typed).trim().replace(/[?]+$/, '');
    if (!s || s.length > 200) return null;
    for (const [re, make] of RULES) {
      const m = re.exec(s);
      if (!m) continue;
      try { const a = make(m); if (a) return a; } catch (e) { if (e.name !== 'InputError') throw e; return { kind: 'problem', title: e.message }; }
    }
    return null;
  }
  return { answer };
});
