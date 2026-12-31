// Which tools the Writing Desk has, which existing apps each one merges, and what a person types only once (PROFILE).
// See shared/suite-core.js for how a tool is put together.
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'), require('../../shared/suite-core.js'), slug => require('../../apps/' + slug + '/logic.js'));
  else root.SuiteTools = factory(root.SmallLib, root.SuiteCore, slug => root.SmallApps[slug]);
})(typeof self !== 'undefined' ? self : this, function (L, Core, app) {
  'use strict';
  const meta = { id: 'text-writing', name: 'Writing Desk', icon: 'pen', tagline: 'Type your text once; count, check, clean and change it in one place',
    description: 'Word count, readability, cleaning, case, sorting, letters, CV, cover letter, hashtags, Morse, Braille and numbers in words. Works offline; nothing leaves your device.',
    others: [{ name: 'Business Desk', href: '../business/index.html' }, { name: 'Calculator & Converter', href: '../calculator-converter/index.html' }, { name: 'Design Studio', href: '../design-media/index.html' }, { name: 'Developer & Security Toolbox', href: '../dev-security/index.html' }, { name: 'Family Organiser', href: '../family/index.html' }, { name: 'Health Planner', href: '../health/index.html' }, { name: 'Money Planner', href: '../money/index.html' }, { name: 'Planner & Travel', href: '../planner-travel/index.html' }, { name: 'Study Desk', href: '../study/index.html' }],
    scripts: ['tools.js', 'answer.js', 'screens.js'] };

  const text = x => String(x === undefined || x === null ? '' : x).trim();

  // ---------- what a person types once ----------
  const SAMPLE = 'Writing well is mostly rewriting. The first draft gets the ideas down; the second makes them clear.\n\n' +
    'Keep sentences short. Use plain words, and cut any word that does no work. Read your text aloud: if you stumble, so will your reader.\n\n' +
    'Dr. Ayesha Khan, who teaches English in Lahore, says: \u201cWrite for one reader, and write as you would speak to them.\u201d';
  /** blank: what is left when the examples go. Only the text is the person's own; the rest keep their example until changed. */
  const PROFILE = {
    text: { id: 'text', me: 'text', label: 'Your text', type: 'textarea', rows: 9, wide: true, value: SAMPLE, blank: '', placeholder: 'Type or paste your text here.', help: 'Typed once: every tool under Your text uses it, and it stays on this device.' },
    list: { id: 'list', label: 'Names or items (one per line)', type: 'textarea', rows: 7, value: 'Ayesha\nBilal\nFatima\nHamza\nSana\nUsman\nZainab' },
    name: { id: 'name', label: 'Your name', type: 'text', value: 'Ayesha Khan' }, email: { id: 'email', label: 'Email', type: 'text', value: 'ayesha.khan@example.com' },
    phone: { id: 'phone', label: 'Phone', type: 'text', value: '0300-1234567' }, city: { id: 'city', label: 'City', type: 'text', value: 'Lahore' }
  };
  Object.keys(PROFILE).forEach(k => { PROFILE[k].me = k; if (k !== 'text') PROFILE[k].blank = PROFILE[k].value; });
  const checkText = s => { if (!text(s.text)) L.fail('Type or paste your text in the box first.'); };
  const me = keys => { const o = {}; keys.forEach(k => { o[k] = { me: k }; }); return o; };
  const DETAILS = me(['name', 'email', 'phone', 'city']);

  /** A part whose answer is a text (the text changed, a letter): it is shown under the main figure, not behind Details. */
  const writes = part => Object.assign({ lead: 'text' }, part);
  /** A part fed by the one text box. showOptions: its options are shown at once (the only card on its tab). */
  const onText = (slug, more) => Object.assign({ app: slug, from: s => ({ text: s.text }) }, more);
  /** A tab that works on Your text. */
  const textTab = (id, name, words, parts) => ({ id, name, words, side: true, shared: [PROFILE.text], check: checkText, parts: parts.length === 1 ? [Object.assign({ showOptions: true }, parts[0])] : parts });
  const one = (id, name, words, slug, more) => ({ id, name, words, parts: [Object.assign({ app: slug }, more)] });

  const tools = [
    { id: 'count', name: 'Count words', icon: 'lines', group: 'Your text', blurb: 'Words, characters, paragraphs and reading time', words: 'word count counter character letters length how many', tabs: [
      textTab('counts', 'Words & paragraphs', 'word counter characters sentences paragraphs reading time', [
        onText('word-counter', { name: 'Words and characters', own: { read: { label: 'Reading speed (words a minute)' }, speak: { label: 'Speaking speed (words a minute)' } } }),
        onText('paragraph-counter', { name: 'Paragraphs and sentences' })]),
      textTab('report', 'Full report', 'statistics report summary of text top words', [onText('text-statistics-report', { name: 'Text report' })])] },
    { id: 'analyse', name: 'Check the writing', icon: 'gauge', group: 'Your text', blurb: 'How easy it is to read, the words you use most, a summary', words: 'analyse analyze readability seo style', tabs: [
      textTab('readability', 'Readability', 'flesch reading ease grade level gunning fog easy hard', [onText('readability-score', { name: 'How easy to read' })]),
      textTab('words', 'Word frequency', 'most used words keyword density seo repeated', [
        onText('word-frequency-counter', { name: 'Words used most' }),
        onText('keyword-density-checker', { name: 'Keyword density', own: { keyword: { value: 'reader' } } })]),
      textTab('summary', 'Summary', 'summarise summarize shorten tl;dr key sentences', [writes(onText('text-summarizer-extractive', { name: 'The key sentences' }))]),
      textTab('sentences', 'Sentences', 'split sentences one per line', [writes(onText('sentence-splitter', { name: 'One sentence a line' }))])] },
    { id: 'clean', name: 'Clean up', icon: 'sparkle', group: 'Your text', blurb: 'Extra spaces, hidden characters, repeated lines and find & replace', words: 'tidy fix pdf paste', tabs: [
      textTab('tidy', 'Tidy text', 'clean extra spaces curly quotes pdf line breaks dashes', [writes(onText('text-cleaner', { name: 'Tidied text' }))]),
      textTab('hidden', 'Hidden characters', 'invisible zero width space tab whitespace nbsp line endings crlf', [
        writes(onText('invisible-character-detector', { name: 'Hidden characters' })),
        writes(onText('whitespace-visualizer', { name: 'Spaces, tabs and line endings', when: { file: v => v.source === 'file' } }))]),
      textTab('duplicates', 'Repeated lines', 'remove duplicate lines dedupe unique', [writes(onText('remove-duplicate-lines', { name: 'Without repeats' }))]),
      textTab('replace', 'Find & replace', 'find replace regex substitute', [writes(onText('find-and-replace', { name: 'Replaced', own: { pairs: { value: 'reader => listener' } } }))])] },
    { id: 'change', name: 'Change text', icon: 'case', group: 'Your text', blurb: 'Upper or lower case, sort, reverse, number or wrap lines', words: 'convert transform format', tabs: [
      textTab('case', 'Case', 'upper lower uppercase lowercase capitalise capitalize title sentence camel snake kebab capital letters', [writes(onText('case-converter', { name: 'In the new case' }))]),
      textTab('sort', 'Sort lines', 'sort alphabetical a to z order shuffle', [writes(onText('sort-lines', { name: 'Sorted' }))]),
      textTab('reverse', 'Reverse', 'reverse backwards mirror flip', [writes(onText('text-reverser', { name: 'Reversed' }))]),
      textTab('number', 'Number lines', 'line numbers numbering list', [writes(onText('line-numberer', { name: 'Numbered' }))]),
      textTab('wrap', 'Add to each line', 'prefix suffix quotes join comma sql list', [writes(onText('bulk-text-prefix-suffix', { name: 'Each line changed' }))])] },
    { id: 'columns', name: 'Columns & tables', icon: 'table', group: 'Your text', blurb: 'Rows from Excel as a neat table, or split into CSV', words: 'csv tsv excel split delimiter', tabs: [
      { id: 'table', name: 'Rows', words: 'table columns csv split align markdown ascii', shared: [{ use: 'plain-text-table-formatter/text', label: 'Rows (tabs from Excel, commas, pipes or spaces between columns)', rows: 6 }], parts: [
        writes({ app: 'plain-text-table-formatter', name: 'Lined up as a table', from: s => ({ text: s.text }), showOptions: true }),
        writes({ app: 'text-to-columns-splitter', name: 'Split into columns', from: s => ({ text: s.text }), own: { delimiter: { value: 'tab' } } })] }] },
    { id: 'speak', name: 'Read aloud & type', icon: 'speaker', group: 'Your text', blurb: 'Hear your text, time a speech, test your typing speed', words: 'voice audio listen', tabs: [
      textTab('aloud', 'Read aloud & time it', 'text to speech tts listen voice speech timer how long minutes', [
        onText('text-to-speech-reader', { name: 'Read aloud', showOptions: true }),
        { app: 'speech-timer-estimator', name: 'How long the speech takes', from: s => ({ script: s.text }) }]),
      one('typing', 'Typing test', 'typing speed wpm words per minute accuracy', 'typing-speed-test', { lead: 'text',
        check: (s, own) => { if (text(own.typed)) app('typing-speed-test').keystroke(own.typed); } })] }, // the clock starts at the first key, as in the app

    { id: 'documents', name: 'Letters & documents', icon: 'mail', group: 'Write', blurb: 'Letters, emails, a CV, a cover letter, minutes and references', words: 'write template application', tabs: [
      one('letter', 'Letter', 'leave application complaint request principal manager', 'letter-writer', writes({ own: { fromName: { me: 'name' } } })),
      one('email', 'Email template', 'email mail merge placeholders invoice reminder', 'email-template-builder', writes({})),
      one('cover', 'Cover letter', 'cover letter job application', 'cover-letter-builder', writes({ own: DETAILS })),
      one('resume', 'CV / resume', 'cv resume biodata experience', 'resume-builder', writes({ own: DETAILS })),
      one('minutes', 'Meeting minutes', 'minutes meeting agenda action items', 'meeting-minutes-template', writes({})),
      one('citation', 'Reference', 'citation reference apa mla bibliography', 'citation-generator', writes({}))] },
    { id: 'social', name: 'Social posts', icon: 'hash', group: 'Write', blurb: 'Fits the limit? Hashtags, headlines and emoji', words: 'instagram twitter x facebook linkedin youtube', tabs: [
      textTab('post', 'Post length', 'character limit counter twitter x instagram caption linkedin', [onText('character-counter-for-social', { name: 'Does it fit' })]),
      one('hashtags', 'Hashtags', 'hashtag tags', 'hashtag-generator', writes({})),
      one('headline', 'Headline', 'headline title score power words', 'headline-analyzer'),
      one('emoji', 'Emoji', 'emoji smiley heart', 'emoji-picker', { lead: 'text' })] },

    { id: 'games', name: 'Word games', icon: 'puzzle', group: 'Play & convert', blurb: 'Anagrams, palindromes, acronyms and story ideas', words: 'fun puzzle game', tabs: [
      one('anagram', 'Anagram', 'anagram same letters jumble', 'anagram-finder'),
      one('palindrome', 'Palindrome', 'palindrome same backwards', 'palindrome-checker'),
      one('acronym', 'Acronym', 'acronym abbreviation initials short form', 'acronym-generator', writes({})),
      one('story', 'Story ideas', 'story prompt writing idea creative', 'story-prompt-generator')] },
    { id: 'draw', name: 'Pick & shuffle', icon: 'dice', group: 'Play & convert', blurb: 'Pick winners, shuffle a list or split it into groups', words: 'random lucky draw raffle', tabs: [
      one('pick', 'Pick winners', 'name picker winner draw raffle lucky', 'name-picker', { own: { names: { me: 'list' } } }),
      one('shuffle', 'Shuffle & groups', 'shuffle randomize list teams groups order', 'list-randomizer', { own: { items: { me: 'list' } } })] },
    { id: 'codes', name: 'Codes & scripts', icon: 'lock', group: 'Play & convert', blurb: 'Morse, Braille, Caesar and Roman Urdu to Urdu', words: 'code cipher secret script', tabs: [
      { id: 'codes', name: 'Morse, Braille & ciphers', words: 'morse braille rot13 caesar cipher atbash encode decode secret', shared: [{ id: 'message', label: 'Message (text, or Morse code to read)', type: 'textarea', rows: 3, wide: true, value: 'SOS Help needed' }],
        check: s => { if (!text(s.message)) L.fail('Type a message first.'); }, parts: [
          { app: 'morse-code-translator', name: 'Morse code', from: s => ({ text: s.message }) },
          { app: 'braille-translator', name: 'Braille', from: s => ({ text: s.message }) },
          { app: 'rot13-caesar-cipher', name: 'Cipher', from: s => ({ text: s.message }) }] },
      one('urdu', 'Roman Urdu to Urdu', 'roman urdu script nastaleeq transliterate', 'roman-urdu-to-urdu-helper', writes({}))] },
    { id: 'numbers', name: 'Numbers in words', icon: 'maths', group: 'Play & convert', blurb: 'An amount in English and Urdu words, for a cheque', words: 'cheque amount words rupees lakh crore', tabs: [
      { id: 'words', name: 'In words', words: 'number to words english urdu cheque', shared: [{ use: 'number-to-words/amount', help: '1,25,000, 1.5 lakh or 2 crore' }], parts: [
        { app: 'number-to-words', name: 'In English', from: s => ({ amount: Core.readAmount(s.amount) }) },
        { app: 'number-to-urdu-words', name: 'In Urdu', from: s => ({ amount: Core.readAmount(s.amount) }) }] }] }
  ];
  const GROUPS = ['Your text', 'Write', 'Play & convert'];
  const EXAMPLES = ['125000 in words', 'sos in morse', 'rot13 hello', 'anagram listen silent', 'acronym portable document format', 'hashtags street food lahore'];
  return { meta, tools, GROUPS, EXAMPLES, PROFILE, SAMPLE };
});
