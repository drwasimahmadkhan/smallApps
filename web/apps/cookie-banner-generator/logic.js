(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'cookie-banner-generator', name: 'Cookie Banner Generator', tagline: 'Simple consent banner code',
    features: ['Copy-paste HTML, CSS and JavaScript with no outside library or tracking of its own', 'Accept and Reject buttons of equal size, or a simple notice for sites with only essential cookies',
      'Analytics or ad scripts marked with data-consent run only after the visitor accepts', 'Remembers the choice in a cookie for the days you set (at most 13 months) and gives a way to reopen it',
      'Checks the colour contrast of your text and buttons (WCAG AA)', 'Everything you type is escaped, so it cannot break the page'] };

  const MODES = { consent: 'Ask: Accept or Reject (analytics, ads)', notice: 'Notice only: essential cookies, one OK button' };
  const POSITIONS = {
    bottom: 'left:0;right:0;bottom:0;', top: 'left:0;right:0;top:0;',
    corner: 'left:16px;bottom:16px;max-width:360px;border-radius:10px;'
  };
  const POSITION_LABELS = { bottom: 'Bar along the bottom', top: 'Bar along the top', corner: 'Box in the bottom-left corner' };
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  function hex(v, label) {
    const s = String(v || '').trim().toLowerCase();
    const m = /^#?([0-9a-f]{3}|[0-9a-f]{6})$/.exec(s);
    if (!m) L.fail(`Enter ${label} as a hex colour like #1f2937.`);
    const h = m[1].length === 3 ? m[1].split('').map(c => c + c).join('') : m[1];
    return '#' + h;
  }
  /** WCAG 2 relative luminance of a #rrggbb colour. */
  function luminance(h) {
    const ch = [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255).map(c => (c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4)));
    return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2];
  }
  /** WCAG contrast ratio, 1 to 21. */
  function contrast(a, b) {
    const x = luminance(a), y = luminance(b);
    return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
  }
  // Shown to 2 decimals; a ratio just under a limit (4.497) is cut down, not rounded up to it, so the text never contradicts the verdict.
  function verdict(r) {
    const shown = [4.5, 7].some(t => r < t && L.round(r, 2) >= t) ? Math.floor(r * 100) / 100 : L.round(r, 2);
    return `${L.fmt(shown, 2)}:1 ${r >= 7 ? '(passes AAA)' : r >= 4.5 ? '(passes AA)' : '(too low: needs 4.5:1 for AA)'}`;
  }

  function build(o) {
    const btnText = contrast(o.button, '#ffffff') >= contrast(o.button, '#000000') ? '#ffffff' : '#000000';
    const link = o.policy ? ` <a href="${esc(o.policy)}">${esc(o.linkText)}</a>` : '';
    const buttons = o.mode === 'consent'
      ? `<button type="button" id="cb-reject">${esc(o.reject)}</button>\n    <button type="button" id="cb-accept">${esc(o.accept)}</button>`
      : `<button type="button" id="cb-accept">${esc(o.accept)}</button>`;
    const js = o.mode === 'consent' ? `(function () {
  var NAME = ${JSON.stringify(o.cookie)}, DAYS = ${o.days};
  var box = document.getElementById('cb-banner');
  function read() { var m = document.cookie.match(new RegExp('(?:^|; )' + NAME + '=([^;]*)')); return m ? m[1] : null; }
  function save(v) { document.cookie = NAME + '=' + v + '; max-age=' + DAYS * 86400 + '; path=/; SameSite=Lax' + (location.protocol === 'https:' ? '; Secure' : ''); }
  // Scripts written as <script type="text/plain" data-consent ...> run only after Accept.
  function runConsentScripts() {
    document.querySelectorAll('script[type="text/plain"][data-consent]').forEach(function (old) {
      var s = document.createElement('script');
      for (var i = 0; i < old.attributes.length; i++) { var a = old.attributes[i]; if (a.name !== 'type' && a.name !== 'data-consent') s.setAttribute(a.name, a.value); }
      s.text = old.text;
      old.parentNode.replaceChild(s, old);
    });
  }
  var choice = read();
  if (choice === 'yes') runConsentScripts(); else if (choice !== 'no') box.hidden = false;
  document.getElementById('cb-accept').onclick = function () { save('yes'); box.hidden = true; runConsentScripts(); };
  document.getElementById('cb-reject').onclick = function () { save('no'); box.hidden = true; };
  // Link "Cookie settings" in your footer to: javascript:cookieSettings()
  window.cookieSettings = function () { document.cookie = NAME + '=; max-age=0; path=/'; box.hidden = false; };
})();` : `(function () {
  var NAME = ${JSON.stringify(o.cookie)}, DAYS = ${o.days};
  var box = document.getElementById('cb-banner');
  if (!new RegExp('(?:^|; )' + NAME + '=').test(document.cookie)) box.hidden = false;
  document.getElementById('cb-accept').onclick = function () {
    document.cookie = NAME + '=seen; max-age=' + DAYS * 86400 + '; path=/; SameSite=Lax' + (location.protocol === 'https:' ? '; Secure' : '');
    box.hidden = true;
  };
})();`;
    return `<!-- Cookie banner (paste just before </body>) -->
<div id="cb-banner" role="region" aria-label="Cookie notice" hidden>
  <p>${esc(o.message)}${link}</p>
  <div class="cb-buttons">
    ${buttons}
  </div>
</div>
<style>
#cb-banner{position:fixed;${POSITIONS[o.position]}z-index:9999;display:flex;flex-wrap:wrap;gap:12px;align-items:center;justify-content:space-between;padding:14px 18px;background:${o.bg};color:${o.fg};font:15px/1.4 system-ui,sans-serif;box-shadow:0 -2px 12px rgba(0,0,0,.2)}
#cb-banner[hidden]{display:none}
#cb-banner p{margin:0;flex:1 1 260px}
#cb-banner a{color:inherit;text-decoration:underline}
#cb-banner .cb-buttons{display:flex;gap:8px}
#cb-banner button{min-width:96px;padding:9px 16px;border:0;border-radius:6px;background:${o.button};color:${btnText};font:inherit;cursor:pointer}
#cb-banner button:focus-visible{outline:3px solid ${o.fg};outline-offset:2px}
</style>
<script>
${js}
</script>
`;
  }

  const spec = {
    inputs: [
      { id: 'mode', label: 'Banner type', type: 'select', value: 'consent', options: Object.keys(MODES).map(k => ({ value: k, label: MODES[k] })) },
      { id: 'message', label: 'Message', type: 'textarea', rows: 3, value: 'We use cookies to keep the site working and, if you agree, to understand how visitors use it.' },
      { id: 'policy', label: 'Privacy or cookie policy link (optional)', type: 'text', value: '/privacy' },
      { id: 'linkText', label: 'Link text', type: 'text', value: 'Privacy policy' },
      { id: 'accept', label: 'Accept button text', type: 'text', value: 'Accept' },
      { id: 'reject', label: 'Reject button text', type: 'text', value: 'Reject' },
      { id: 'position', label: 'Position', type: 'select', value: 'bottom', options: Object.keys(POSITION_LABELS).map(k => ({ value: k, label: POSITION_LABELS[k] })) },
      { id: 'bg', label: 'Background colour', type: 'color', value: '#1f2937' },
      { id: 'fg', label: 'Text colour', type: 'color', value: '#ffffff' },
      { id: 'button', label: 'Button colour', type: 'color', value: '#2563eb' },
      { id: 'days', label: 'Remember the choice for (days)', type: 'number', value: '180' },
      { id: 'cookie', label: 'Cookie name', type: 'text', value: 'cookie_consent' }
    ],
    compute(v) {
      const text1 = (x, label, max, need) => {
        const t = String(x === undefined || x === null ? '' : x).trim().replace(/\s+/g, ' ');
        if (need && !t) L.fail(`Enter ${label}.`);
        if (t.length > max) L.fail(`Keep ${label} under ${max} characters.`);
        return t;
      };
      L.choice(MODES, v.mode, 'banner type');
      L.choice(POSITIONS, v.position, 'position');
      const message = text1(v.message, 'the message', 400, true);
      const policy = text1(v.policy, 'the policy link', 300, false);
      if (policy && !/^(https?:\/\/[a-z0-9-]+(\.[a-z0-9-]+)+(:\d+)?)?\/[^\s"'<>]*$/i.test(policy) && !/^https?:\/\/[a-z0-9-]+(\.[a-z0-9-]+)+(:\d+)?$/i.test(policy)) L.fail('Enter the policy link as a path like /privacy or a full address like https://example.com/privacy.');
      const linkText = text1(v.linkText, 'the link text', 40, !!policy);
      const accept = text1(v.accept, 'the Accept button text', 30, true);
      const reject = v.mode === 'consent' ? text1(v.reject, 'the Reject button text', 30, true) : '';
      const bg = hex(v.bg, 'the background colour'), fg = hex(v.fg, 'the text colour'), button = hex(v.button, 'the button colour');
      const days = L.num(v.days, 'days to remember', { integer: true, min: 1, max: 395 });
      const cookie = String(v.cookie || '').trim();
      if (!/^[A-Za-z0-9_-]{1,40}$/.test(cookie)) L.fail('Use only letters, digits, _ and - in the cookie name (up to 40).');
      const o = { mode: v.mode, position: v.position, message, policy, linkText, accept, reject, bg, fg, button, days, cookie };
      const code = build(o);
      const textC = contrast(fg, bg);
      const btnText = contrast(button, '#ffffff') >= contrast(button, '#000000') ? '#ffffff' : '#000000';
      const btnC = contrast(btnText, button);
      return {
        items: [
          { label: 'Banner', value: v.mode === 'consent' ? `Accept and Reject, remembered for ${days} day${days === 1 ? '' : 's'}` : `Notice with one button, remembered for ${days} day${days === 1 ? '' : 's'}` },
          { label: 'Text contrast', value: verdict(textC) },
          { label: 'Button contrast', value: `${verdict(btnC)} with ${btnText === '#ffffff' ? 'white' : 'black'} text` },
          { label: 'Code size', value: `${code.length} characters` }
        ],
        text: code, filename: 'cookie-banner.html', mime: 'text/html',
        note: v.mode === 'consent'
          ? 'To hold back analytics or ads until the visitor accepts, change their script tags to <script type="text/plain" data-consent ...> (keep src). The banner does not block anything else by itself. Not legal advice: check the rules where your visitors live.'
          : 'A notice only suits sites with essential cookies (sign-in, cart). If you use analytics or ads, choose Accept or Reject instead.'
      };
    }
  };
  return { meta, spec, build, contrast };
});
