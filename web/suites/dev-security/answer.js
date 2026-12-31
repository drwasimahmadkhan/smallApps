// Instant answers for the Developer & Security Toolbox: "base64 hello", "chmod 755", "http 404", "port 5432", "192.168.1.0/24".
// Each answer comes from the tested compute of the single app that does it.
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/suite-core.js'), slug => require('../../apps/' + slug + '/logic.js'));
  else root.SuiteAnswer = factory(root.SuiteCore, slug => root.SmallApps[slug]);
})(typeof self !== 'undefined' ? self : this, function (Core, app) {
  'use strict';
  /** The app's result for its own defaults with `v` over them. */
  const run = (slug, v) => app(slug).spec.compute(Object.assign(Core.defaults(app(slug).spec.inputs), v));
  const item = (r, re) => { const i = (r.items || []).find(x => re.test(x.label)); return i ? String(i.value) : ''; };
  const say = (title, value, extra, path, params) => ({ kind: 'text', title, value: String(value), extra: extra || '', go: path ? { path, params } : null });
  const first = t => String(t).split('\n')[0];
  const CASES = { camel: 'camel', pascal: 'pascal', snake: 'snake', kebab: 'kebab', constant: 'constant', screaming: 'constant' };

  // Each rule: a pattern over the whole text (case ignored) and what to answer. The first that matches answers.
  const RULES = [
    // base64 hello; hello to base64; decode base64 aGVsbG8=
    [/^(?:(?:base64\s+decode|decode\s+(?:from\s+)?base64|from\s+base64|unbase64)\s+(.+)|(.+?)\s+from\s+base64)$/i, m => {
      const t = m[1] || m[2], r = run('base64-encoder-decoder', { mode: 'decode', input: t });
      return say('Base64 decoded', r.text, '', 'encode/text', { text: t });
    }],
    [/^(?:base64(?:\s+encode)?\s+(.+)|(.+?)\s+(?:to|in)\s+base64)$/i, m => {
      const t = m[1] || m[2], r = run('base64-encoder-decoder', { mode: 'encode', input: t });
      return say(`${t} in Base64`, r.text, '', 'encode/text', { text: t });
    }],
    // url encode a b&c; url decode a%20b
    [/^url\s*(encode|decode)\s+(.+)$/i, m => {
      const r = run('url-encoder-decoder', { mode: m[1].toLowerCase(), input: m[2] });
      return say(`URL ${m[1].toLowerCase()}d`, r.text, '', 'encode/text', { text: m[2] });
    }],
    // html escape <b>; escape html <b>
    [/^(?:html\s+(?:escape|encode)|(?:escape|encode)\s+html)\s+(.+)$/i, m => say('HTML escaped', run('html-entity-encoder', { mode: 'encode', text: m[1] }).text, '', 'encode/text', { text: m[1] })],
    // md5 hello (SHA hashes are worked out in the background, so they are on the page)
    [/^md5\s+(.+)$/i, m => {
      const h = app('hash-generator'), hex = h.toHex(h.md5(new TextEncoder().encode(m[1])));
      return say(`MD5 of ${m[1]}`, hex, 'SHA-1, SHA-256 and SHA-512 are on the page', 'hash/text', { text: m[1] });
    }],
    [/^(sha-?(?:1|256|384|512))\s+(.+)$/i, m => say(`${m[1].toUpperCase()} of ${m[2]}`, 'Open to see it', 'MD5, SHA-1, SHA-256 and SHA-512, worked out on this device', 'hash/text', { text: m[2] })],
    // pasted JSON: {"a": 1} or [1, 2]
    [/^([[{][\s\S]*[\]}])$/, m => {
      const r = run('json-formatter-and-validator', { json: m[1] });
      return say('JSON: ' + item(r, /^Status/), item(r, /^Top level/), item(r, /^Values inside/) ? item(r, /^Values inside/) + ' values inside' : '', 'data/json', { json: m[1] });
    }],
    // a JWT
    [/^(eyJ[\w-]*\.[\w-]*\.[\w-]*)$/, m => {
      const r = run('jwt-decoder', { token: m[1] });
      return say('JWT: ' + item(r, /^Status/), item(r, /^Algorithm/) ? 'Signed with ' + item(r, /^Algorithm/) : r.items[0].value, first(r.text.split('\n\n')[1] || ''), 'encode/jwt', { token: m[1] });
    }],
    // uuid; uuid v7
    [/^(?:new\s+)?(?:uuid|guid)(?:\s+v?([47]))?$/i, m => say('A new UUID v' + (m[1] || '4'), first(run('uuid-generator', { count: '1', version: m[1] || '4' }).text), 'Tap to copy', null)],
    // password; password 20; passphrase; pin; pin 6
    [/^(?:(?:strong|random|new|generate(?:\s+a)?)\s+)?password(?:\s+(\d{1,3}))?$/i, m => {
      const r = run('password-generator', { count: '1', length: m[1] || '16' });
      return say('A new password', first(r.text), item(r, /^Strength/), null);
    }],
    [/^(?:(?:random|new)\s+)?passphrase$/i, () => { const r = run('passphrase-generator', { count: '1' }); return say('A new passphrase', first(r.text), item(r, /^Strength/), null); }],
    [/^(?:(?:random|new)\s+)?pin(?:\s+(\d{1,2}))?$/i, m => { const r = run('random-pin-generator', { count: '1', length: m[1] || '4' }); return say('A new PIN', first(r.text), item(r, /^Strength/), null); }],
    // how strong is hunter2; password strength hunter2
    [/^(?:how\s+strong\s+is|check\s+password|password\s+strength(?:\s+of)?)\s+(\S.*)$/i, m => {
      const r = run('password-strength-meter', { pw: m[1], personal: '' });
      return say('Password strength', item(r, /^Strength/), 'Time to crack: ' + item(r, /^Time to crack/), 'passwords/check', null); // the password is not put in the address
    }],
    // 1700000000; timestamp 1700000000; now; timestamp 2026-12-15T10:30:00Z
    // (alone, only as long as seconds, milliseconds, microseconds or nanoseconds are now: a phone number is not a time)
    [/^(?:(?:unix|epoch|timestamp|unix\s+time)\s+(\d{9,19})|(\d{10}|\d{13}|\d{16}|\d{19}))$/i, m => {
      const ts = m[1] || m[2], r = run('unix-timestamp-converter', { mode: 'from', ts });
      return say(`${ts} (${item(r, /^Read as/)})`, item(r, /^UTC$/), item(r, /^Pakistan time/) ? 'Pakistan time: ' + item(r, /^Pakistan time/) : '', 'time/timestamp', { mode: 'from', ts });
    }],
    [/^(?:(?:unix\s+|epoch\s+)?(?:time(?:stamp)?\s+)?now|current\s+(?:unix\s+)?timestamp)$/i, () => {
      const r = run('unix-timestamp-converter', { mode: 'to', date: new Date().toISOString() });
      return say('Unix time now', item(r, /^Unix seconds/), 'Milliseconds: ' + item(r, /^Milliseconds/), null);
    }],
    [/^(?:unix|epoch|timestamp)\s+(?:of\s+|for\s+)?(\d{4}-\d\d-\d\d(?:[t ]\d\d:\d\d(?::\d\d)?)?\s*(?:z|[+-]\d\d:?\d\d)?)$/i, m => {
      const r = run('unix-timestamp-converter', { mode: 'to', date: m[1] });
      return say(`${m[1]} as a timestamp`, item(r, /^Unix seconds/), 'Milliseconds: ' + item(r, /^Milliseconds/), 'time/timestamp', { mode: 'to', date: m[1] });
    }],
    // cron */15 9-17 * * 1-5; or five cron fields alone; @daily
    [/^(?:cron\s+(\S+(?:\s+\S+){4,5}|@\w+)|((?:[\d*,/-]+\s+){4}[\d*,/-]+))$/i, m => {
      const expr = m[1] || m[2], r = run('cron-expression-explainer', { expr });
      return say(expr, item(r, /^Schedule/), 'Next run: ' + item(r, /^Next run/), 'time/explain', { expr });
    }],
    // chmod 755; chmod rwxr-xr-x; rw-r--r--
    [/^(?:chmod\s+([0-7]{3,4}|[rwxsStT-]{9})|([rwxsStT-]{9}))$/i, m => {
      const v = m[1] || m[2], r = run('chmod-calculator', { value: v });
      return say('chmod ' + v, /^\d/.test(v) ? item(r, /^Symbolic/) : item(r, /^Octal/), item(r, /^Same, in letters/), 'project/chmod', { value: v });
    }],
    // http 404; status 503; error 429
    [/^(?:http|status|error|code|http\s+status(?:\s+code)?|status\s+code)\s+([1-5]\d\d)$/i, m => http(m[1])],
    // port 5432; port ssh; ssh port
    [/^(?:(?:port|ports)\s+(?:for\s+|of\s+)?(\S+(?:\s+\S+)?)|(\S+)\s+port)$/i, m => port(m[1] || m[2])],
    // a bare 3-digit number is an HTTP code if there is one, otherwise a port
    [/^(\d{1,5})$/, m => (/^[1-5]\d\d$/.test(m[1]) && app('http-status-code-reference').lookup(Number(m[1])).known ? http(m[1]) : Number(m[1]) <= 65535 ? port(m[1]) : null)],
    // mime pdf; mime type of .webp; content type json; .png mime
    [/^(?:(?:mime(?:\s+type)?|content[\s-]type)\s+(?:of\s+|for\s+)?(\S+)|(\S+)\s+mime(?:\s+type)?)$/i, m => {
      const q = m[1] || m[2], r = run('mime-type-lookup', { q });
      return say(r.items[0].label, r.items[0].value, item(r, /^Extensions for it/) ? 'Extensions: ' + item(r, /^Extensions for it/) : '', 'reference/mime', { q });
    }],
    // 192.168.1.0/24; subnet 10.0.0.0/8
    [/^(?:(?:subnet|cidr|ip)\s+)?(\d{1,3}(?:\.\d{1,3}){3}\s*\/\s*\d{1,2})$/i, m => {
      const addr = m[1].replace(/\s+/g, ''), r = run('ip-subnet-calculator', { addr, mask: '', split: '' });
      return say(addr, item(r, /^Usable host range/), `${item(r, /^Usable hosts/)} usable hosts · mask ${item(r, /^Subnet mask/)}`, 'network/subnet', { addr, split: '' });
    }],
    // #3554d1; rgb(255, 0, 0); hsl(0 100% 50%)
    [/^(#[0-9a-f]{3,8}|(?:rgba?|hsla?)\s*\(.+\))$/i, m => {
      const r = run('color-converter', { text: m[1] });
      return say(m[1], [item(r, /^HEX$/), item(r, /^RGB$/)].filter(x => x && x.toLowerCase() !== m[1].toLowerCase()).join(' · ') || item(r, /^RGB$/), item(r, /^HSL$/), 'css/colour', { text: m[1] });
    }],
    // 1.2.3 vs 1.10.0
    [/^v?(\d+\.\d+\.\d+\S*)\s+(?:vs\.?|or|and|versus|compare(?:d)?\s+to|<|>)\s+v?(\d+\.\d+\.\d+\S*)$/i, m => {
      const r = run('semantic-version-comparator', { a: m[1], b: m[2], list: '' });
      return say(`${m[1]} or ${m[2]}`, item(r, /^Result/), item(r, /^Comparison/), 'project/semver', { a: m[1], b: m[2] });
    }],
    // 1.5 GB in MiB; 500 mb to gb
    [/^([\d.,]+\s*[kmgtp]?i?b(?:ytes?)?)\s+(?:in|to)\s+([kmgtp]i?b|bytes?)$/i, m => {
      const to = m[2].toLowerCase(), unit = to.startsWith('b') ? '0' : String('kmgtp'.indexOf(to[0]) + 1), bin = /i/.test(to);
      const r = run('byte-size-converter', { sizes: m[1], unit, capacity: '' });
      return say(m[1], bin ? item(r, /^Binary/) : item(r, /^Decimal/), bin ? 'Decimal: ' + item(r, /^Decimal/) : 'Binary: ' + item(r, /^Binary/), 'reference/bytes', { sizes: m[1], unit });
    }],
    // keycode enter; key code esc
    [/^(?:key\s*code|keycode)\s+(?:for\s+|of\s+)?(\S+)$/i, m => {
      const r = run('keycode-finder', { find: m[1] });
      return say(r.items[0].label, r.items[0].value, item(r, /^Test it/), 'reference/keys', { find: m[1] });
    }],
    // slug Hello World!
    [/^slug(?:ify)?\s+(.+)$/i, m => say('Slug', run('slug-generator', { titles: m[1] }).text, '', 'text/slug', { titles: m[1] })],
    // snake case userId; camel case first name
    [/^(camel|pascal|snake|kebab|constant|screaming)(?:[\s_-]*case)?\s+(.+)$/i, m => {
      const to = CASES[m[1].toLowerCase()], r = run('case-converter-for-code', { names: m[2], to });
      return say(r.items[0].label, r.text, '', 'text/names', { names: m[2], to });
    }],
    // is http://hbl-login.xyz safe; www.example.com
    [/^(?:is\s+)?((?:https?:\/\/|www\.)\S+?)(?:\s+(?:safe|real|fake|a\s+scam))?$/i, m => {
      const r = run('phishing-link-checker', { links: m[1], expected: '' });
      return say('Link check: ' + item(r, /^Verdict/), item(r, /^Real site/) ? 'The real site is ' + item(r, /^Real site/) : item(r, /^Verdict/), item(r, /^Signs found/) ? item(r, /^Signs found/) + ' warning signs' : '', 'privacy/links', { links: m[1] });
    }],
    // lorem ipsum; lorem 3 sentences
    [/^lorem(?:\s+ipsum)?(?:\s+(\d{1,2})\s+(paragraphs?|sentences?|words?))?$/i, m => {
      const kind = m[2] ? m[2].toLowerCase().replace(/s?$/, 's') : 'paragraphs', count = m[1] || (kind === 'paragraphs' ? '1' : '3');
      return say(`${count} ${kind} of placeholder text`, run('lorem-ipsum-generator', { kind, count }).text, '', 'text/lorem', { kind, count });
    }]
  ];
  function http(code) {
    const r = run('http-status-code-reference', { q: code });
    return say(r.items[0].label, r.items[0].value, item(r, /^Class/), 'reference/http', { q: code });
  }
  function port(q) {
    const r = run('port-number-reference', { q }), row = r.table && r.table.rows[0];
    if (/^\d+$/.test(q)) return say(r.items[0].label, r.items[0].value, item(r, /^Port range/), 'reference/ports', { q });
    if (!row) return null; // "which port": the tools are listed instead
    return say(`${row[2]} port`, `${row[0]} (${row[1]})`, item(r, /^Matches/), 'reference/ports', { q });
  }

  /** { kind, title, value, extra, go } or null, as shown under the search box. go: the page that shows it in full; without it, a tap copies it. */
  function answer(typed) {
    const s = String(typed).trim().replace(/\s*\?+$/, '');
    if (!s || s.length > 300) return null;
    for (const [re, make] of RULES) {
      const m = re.exec(s);
      if (!m) continue;
      try { const a = make(m); if (a) return a; } catch (e) { if (e.name !== 'InputError') throw e; return { kind: 'problem', title: e.message }; }
    }
    return null;
  }
  return { answer };
});
