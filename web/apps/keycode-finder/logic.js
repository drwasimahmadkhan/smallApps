(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'keycode-finder', name: 'Keycode Finder', tagline: 'Press a key to see its key and code values',
    features: ['Click the box and press any key: shows event.key, event.code, the old keyCode/which, location (left, right, numpad) and the modifiers held',
      'Ready-to-paste JavaScript test for the key you pressed', 'Look up a key by name, code or number (13, Enter, KeyA, esc) without pressing it',
      'Reference table of keys on a standard US keyboard, by group', 'Notes where Firefox and phone keyboards report different values']
  };

  // [key, code, keyCode, group] for a standard US QWERTY keyboard (values as in the UI Events specs and MDN tables).
  const KEYS = [];
  for (let i = 0; i < 26; i++) { const c = String.fromCharCode(97 + i); KEYS.push([c, 'Key' + c.toUpperCase(), 65 + i, 'letters']); }
  for (let i = 0; i < 10; i++) KEYS.push([String(i), 'Digit' + i, 48 + i, 'digits']);
  for (let i = 1; i <= 12; i++) KEYS.push(['F' + i, 'F' + i, 111 + i, 'function']);
  KEYS.push(['Enter', 'Enter', 13, 'editing'], ['Tab', 'Tab', 9, 'editing'], [' ', 'Space', 32, 'editing'], ['Backspace', 'Backspace', 8, 'editing'], ['Delete', 'Delete', 46, 'editing'],
    ['Insert', 'Insert', 45, 'editing'], ['Escape', 'Escape', 27, 'editing'],
    ['ArrowLeft', 'ArrowLeft', 37, 'navigation'], ['ArrowUp', 'ArrowUp', 38, 'navigation'], ['ArrowRight', 'ArrowRight', 39, 'navigation'], ['ArrowDown', 'ArrowDown', 40, 'navigation'],
    ['Home', 'Home', 36, 'navigation'], ['End', 'End', 35, 'navigation'], ['PageUp', 'PageUp', 33, 'navigation'], ['PageDown', 'PageDown', 34, 'navigation'],
    ['Shift', 'ShiftLeft', 16, 'modifiers'], ['Shift', 'ShiftRight', 16, 'modifiers'], ['Control', 'ControlLeft', 17, 'modifiers'], ['Control', 'ControlRight', 17, 'modifiers'],
    ['Alt', 'AltLeft', 18, 'modifiers'], ['AltGraph', 'AltRight', 18, 'modifiers'], ['Meta', 'MetaLeft', 91, 'modifiers'], ['Meta', 'MetaRight', 92, 'modifiers'],
    ['CapsLock', 'CapsLock', 20, 'modifiers'], ['NumLock', 'NumLock', 144, 'modifiers'], ['ScrollLock', 'ScrollLock', 145, 'modifiers'], ['Pause', 'Pause', 19, 'modifiers'],
    ['ContextMenu', 'ContextMenu', 93, 'modifiers'], ['PrintScreen', 'PrintScreen', 44, 'modifiers'],
    [';', 'Semicolon', 186, 'punctuation'], ['=', 'Equal', 187, 'punctuation'], [',', 'Comma', 188, 'punctuation'], ['-', 'Minus', 189, 'punctuation'], ['.', 'Period', 190, 'punctuation'],
    ['/', 'Slash', 191, 'punctuation'], ['`', 'Backquote', 192, 'punctuation'], ['[', 'BracketLeft', 219, 'punctuation'], ['\\', 'Backslash', 220, 'punctuation'],
    [']', 'BracketRight', 221, 'punctuation'], ["'", 'Quote', 222, 'punctuation']);
  for (let i = 0; i < 10; i++) KEYS.push([String(i), 'Numpad' + i, 96 + i, 'numpad']);
  KEYS.push(['*', 'NumpadMultiply', 106, 'numpad'], ['+', 'NumpadAdd', 107, 'numpad'], ['-', 'NumpadSubtract', 109, 'numpad'], ['.', 'NumpadDecimal', 110, 'numpad'],
    ['/', 'NumpadDivide', 111, 'numpad'], ['Enter', 'NumpadEnter', 13, 'numpad']);

  const GROUPS = { all: 'All keys', letters: 'Letters', digits: 'Digits (top row)', function: 'Function keys', editing: 'Enter, Tab, Space, Backspace …', navigation: 'Arrows and page keys', modifiers: 'Shift, Ctrl, Alt and other modifiers', punctuation: 'Punctuation', numpad: 'Number pad' };
  const ALIASES = { space: 'Space', spacebar: 'Space', esc: 'Escape', return: 'Enter', ctrl: 'ControlLeft', control: 'ControlLeft', shift: 'ShiftLeft', alt: 'AltLeft', option: 'AltLeft',
    win: 'MetaLeft', windows: 'MetaLeft', cmd: 'MetaLeft', command: 'MetaLeft', meta: 'MetaLeft', del: 'Delete', ins: 'Insert', pgup: 'PageUp', pgdn: 'PageDown', up: 'ArrowUp',
    down: 'ArrowDown', left: 'ArrowLeft', right: 'ArrowRight', backspace: 'Backspace', caps: 'CapsLock', menu: 'ContextMenu', prtsc: 'PrintScreen' };
  // Firefox reports these three keys with different keyCode numbers.
  const FIREFOX = { Semicolon: 59, Equal: 61, Minus: 173 };
  const LOCATION = ['standard', 'left', 'right', 'number pad'];

  const showKey = k => (k === ' ' ? '" " (a space)' : JSON.stringify(k));

  /** Keys matching a name, code or keyCode number. */
  function lookup(q) {
    const s = String(q).trim();
    if (!s) return [];
    if (/^\d{2,}$/.test(s)) {
      const n = +s;
      if (n < 1 || n > 255) L.fail('A keyCode number is between 1 and 255.');
      const hits = KEYS.filter(k => k[2] === n || FIREFOX[k[1]] === n);
      if (!hits.length) L.fail(`No key on a standard keyboard has keyCode ${n}. (229 means a phone keyboard or an input method is still composing.)`);
      return hits;
    }
    const alias = ALIASES[s.toLowerCase()];
    const lower = s.toLowerCase();
    const hits = KEYS.filter(k => k[1] === alias || k[1].toLowerCase() === lower || (s.length === 1 ? k[0] === s.toLowerCase() || k[0] === s : k[0].toLowerCase() === lower));
    if (!hits.length) L.fail(`No key matches "${s.slice(0, 30)}". Try a name like Enter, a code like KeyA, or a number like 13.`);
    return hits;
  }

  // ---- Live capture (browser only) ----
  let last = null, lastLookup = null, mode = 'none';
  /** Records a keydown event (or any object with the same fields). */
  function record(e) {
    last = { key: e.key, code: e.code, keyCode: e.keyCode, which: e.which, location: e.location, shift: !!e.shiftKey, ctrl: !!e.ctrlKey, alt: !!e.altKey, meta: !!e.metaKey, repeat: !!e.repeat, composing: !!e.isComposing };
    mode = 'key';
  }
  function clear() { last = null; lastLookup = null; mode = 'none'; }
  if (typeof document !== 'undefined' && document.addEventListener) {
    document.addEventListener('keydown', e => {
      if (!e.target || e.target.id !== 'f_press') return;
      record(e);
      // Keep focus moving with Tab, so keyboard users are never trapped; every other key stays in the box.
      if (!(e.key === 'Tab' && !e.ctrlKey && !e.altKey && !e.metaKey)) e.preventDefault();
      if (typeof window !== 'undefined' && window.SmallRuntime) window.SmallRuntime.run();
    }, true);
  }

  function snippet(k) {
    const mods = [k.ctrl && 'event.ctrlKey', k.alt && 'event.altKey', k.shift && k.key.length > 1 && !/^Shift/.test(k.code) && 'event.shiftKey', k.meta && 'event.metaKey'].filter(Boolean);
    const isMod = /^(Shift|Control|Alt|Meta)/.test(k.code || '');
    const test = k.key && k.key !== 'Unidentified' && !isMod && k.key.length > 1 ? `event.key === ${JSON.stringify(k.key)}` : k.code ? `event.code === ${JSON.stringify(k.code)}` : `event.key === ${JSON.stringify(k.key)}`;
    return `document.addEventListener('keydown', (event) => {\n  if (${[test].concat(isMod ? [] : mods).join(' && ')}) {\n    // your code\n  }\n});`;
  }

  const spec = {
    inputs: [
      { id: 'press', label: 'Click here, then press any key', type: 'text', value: '', noSave: true, placeholder: 'Press a key…', help: 'Keys pressed here are shown below and do not type anything.' },
      { id: 'find', label: 'Or look up a key (name, code or number)', type: 'text', value: '', placeholder: 'Enter, KeyA, 13, esc' },
      { id: 'group', label: 'Reference table', type: 'select', value: 'editing', options: Object.keys(GROUPS).map(k => ({ value: k, label: GROUPS[k] })) }
    ],
    compute(v) {
      const group = v.group === undefined || v.group === '' ? 'editing' : v.group;
      L.choice(GROUPS, group, 'key group');
      const find = String(v.find === undefined || v.find === null ? '' : v.find);
      if (find.length > 40) L.fail('Type a key name, code or number of at most 40 characters.');
      if (find !== lastLookup) { if (find.trim()) mode = 'lookup'; else if (mode === 'lookup') mode = last ? 'key' : 'none'; lastLookup = find; }
      const table = { caption: `Reference: ${GROUPS[group]} (US keyboard)`, columns: ['event.key', 'event.code', 'keyCode', 'Group'],
        rows: KEYS.filter(k => group === 'all' || k[3] === group).map(k => [showKey(k[0]), k[1], k[2] + (FIREFOX[k[1]] ? ` (Firefox ${FIREFOX[k[1]]})` : ''), GROUPS[k[3]]]) };
      const note = 'event.key is the character or key name (it changes with Shift and keyboard layout, so Urdu or other layouts give other letters); event.code is the physical key position and never changes; keyCode and which are old and deprecated but still sent. ' +
        'Some keys never reach a web page (Alt+Tab, Ctrl+W, the Windows key on some systems). On phones the on-screen keyboard often reports "Unidentified" with keyCode 229.';
      if (mode === 'lookup' && find.trim()) {
        const hits = lookup(find);
        return {
          items: hits.slice(0, 4).map(k => ({ label: `${showKey(k[0])} (${GROUPS[k[3]].toLowerCase()})`, value: `code ${k[1]} · keyCode ${k[2]}${FIREFOX[k[1]] ? ` (Firefox: ${FIREFOX[k[1]]})` : ''}` }))
            .concat(hits.length > 4 ? [{ label: 'More matches', value: `${hits.length - 4} more in the table` }] : [], [{ label: 'Test it in JavaScript', value: `event.code === ${JSON.stringify(hits[0][1])}` }]),
          table: { caption: `Keys matching "${find.trim()}"`, columns: table.columns, rows: hits.map(k => [showKey(k[0]), k[1], String(k[2]), GROUPS[k[3]]]) },
          note
        };
      }
      if (mode === 'key' && last) {
        const k = last;
        const mods = [k.ctrl && 'Ctrl', k.alt && 'Alt', k.shift && 'Shift', k.meta && 'Meta (Windows/Command)'].filter(Boolean);
        return {
          items: [
            { label: 'event.key', value: showKey(k.key), highlight: true },
            { label: 'event.code', value: k.code ? JSON.stringify(k.code) : '"" (not reported)' },
            { label: 'event.keyCode / which (deprecated)', value: `${k.keyCode} / ${k.which}` },
            { label: 'Location', value: `${k.location} (${LOCATION[k.location] || 'unknown'})` },
            { label: 'Modifiers held', value: mods.join(' + ') || 'none' },
            { label: 'Held down (auto-repeat)', value: k.repeat ? 'yes' : 'no' }
          ],
          text: snippet(k),
          table,
          note: note + (k.keyCode === 229 || k.composing ? ' This key came from an input method or phone keyboard that was still composing text.' : '')
        };
      }
      return {
        items: [{ label: 'Waiting', value: 'Click the box above and press a key, or look one up' }, { label: 'Example', value: 'Enter → key "Enter", code "Enter", keyCode 13' }, { label: 'Tip', value: 'Use event.code for games (keys by position), event.key for shortcuts and typing' }],
        table, note
      };
    }
  };
  return { meta, spec, lookup, record, clear, snippet, KEYS };
});
