// Starts the Developer & Security Toolbox page, and catches the keys pressed in the Key codes box.
(function () {
  'use strict';
  const T = window.SuiteTools, { start } = window.SuiteUI;
  const PRESS = window.SmallApps['keycode-finder'].spec.inputs.find(i => i.id === 'press').label;

  // On its own page the Keycode Finder listens to the box with the id f_press; here the box is found by its label.
  // The key is recorded, not typed (Tab still moves on, so a keyboard user is never trapped), and the card is worked out again.
  document.addEventListener('keydown', e => {
    const box = e.target, label = box && box.labels && box.labels[0];
    if (!label || !label.firstChild || label.firstChild.textContent !== PRESS) return;
    window.SmallApps['keycode-finder'].record(e);
    if (!(e.key === 'Tab' && !e.ctrlKey && !e.altKey && !e.metaKey)) e.preventDefault();
    box.dispatchEvent(new Event('input', { bubbles: true }));
  }, true);

  document.getElementById('app').classList.add('su-mono'); // code is shown in a fixed-width font
  const short = { data: 'Format', encode: 'Encode', passwords: 'Passwords', reference: 'Look up' };
  T.tools.forEach(t => { if (short[t.id]) t.short = short[t.id]; });
  window.Suite = start({ meta: T.meta, tools: T.tools, groups: T.GROUPS, examples: T.EXAMPLES, profile: T.PROFILE, answer: window.SuiteAnswer.answer, screens: {}, bar: ['data', 'encode', 'passwords', 'reference'],
    hint: 'Type base64 hello, chmod 755, port 5432, or a tool', none: 'Nothing found. Try base64 hello, http 404, 192.168.1.0/24, #ff8800, or a word like jwt.' });
})();
