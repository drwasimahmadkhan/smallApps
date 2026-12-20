(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'api-request-builder', name: 'API Request Builder', tagline: 'Compose a curl command from method, headers and body',
    features: ['Any HTTP method, query parameters added and encoded for you', 'Headers, bearer token and a JSON, form or plain-text body', 'JSON body checked before you send it, Content-Type set for you', 'Safe quoting for bash/zsh or PowerShell (curl.exe)', 'Follow redirects and show response headers options']
  };

  const METHODS = ['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'HEAD', 'OPTIONS'];
  const TOKEN = /^[!#$%&'*+.^_`|~0-9A-Za-z-]+$/;

  function quote(s, shell) {
    // PowerShell also treats the curly quotes ‘ ’ ‚ ‛ as single quotes, so each is doubled too.
    return shell === 'ps' ? "'" + String(s).replace(/['\u2018\u2019\u201A\u201B]/g, q => q + q) + "'" : "'" + String(s).replace(/'/g, "'\\''") + "'";
  }

  function parseHeaders(text) {
    return L.lines(text).map((l, i) => [l, i]).filter(([l]) => l.trim()).map(([l, i]) => {
      const k = l.indexOf(':');
      if (k <= 0) L.fail(`Header line ${i + 1}: write it as  Name: value`);
      const name = l.slice(0, k).trim(), value = l.slice(k + 1).trim();
      if (!TOKEN.test(name)) L.fail(`Header line ${i + 1}: "${name}" is not a valid header name (letters, digits and - only, no spaces).`);
      if (/[\r\n]/.test(value)) L.fail(`Header line ${i + 1}: a header value cannot contain a line break.`);
      return [name, value];
    });
  }

  function parsePairs(text, what) {
    return L.lines(text).map((l, i) => [l, i]).filter(([l]) => l.trim()).map(([l, i]) => {
      const k = l.indexOf('=');
      const key = (k < 0 ? l : l.slice(0, k)).trim();
      if (!key) L.fail(`${what} line ${i + 1}: write it as  key=value`);
      return [key, k < 0 ? '' : l.slice(k + 1).trim()];
    });
  }

  /** Build the command. o: { method, url, params, headers, bodyType, body, token, shell, follow, include } */
  function build(o) {
    const method = String(o.method || '').toUpperCase();
    if (!METHODS.includes(method)) L.fail('Choose an HTTP method.');
    const rawUrl = String(o.url || '').trim();
    if (!rawUrl) L.fail('Enter the URL to call, starting with https://');
    if (!/^https?:\/\//i.test(rawUrl)) L.fail('The URL must start with http:// or https://');
    let url;
    try { url = new URL(rawUrl); } catch (e) { L.fail('The URL is not valid. Check for spaces or a missing part.'); }
    const params = parsePairs(o.params, 'Query parameter');
    let finalUrl = rawUrl.replace(/#.*$/, '');
    if (params.length) finalUrl += (/[?&]$/.test(finalUrl) ? '' : finalUrl.includes('?') ? '&' : '?') + params.map(([k, v]) => encodeURIComponent(k) + '=' + encodeURIComponent(v)).join('&');
    if (/\s/.test(finalUrl)) L.fail('The URL contains a space. Put query values in the parameters box so they are encoded.');
    const headers = parseHeaders(o.headers);
    const has = name => headers.some(([n]) => n.toLowerCase() === name.toLowerCase());
    const token = String(o.token || '').trim();
    if (token) {
      if (has('Authorization')) L.fail('You gave both a bearer token and an Authorization header. Keep one.');
      if (/[\s'"]/.test(token)) L.fail('The bearer token cannot contain spaces or quotes.');
      headers.push(['Authorization', 'Bearer ' + token]);
    }
    const type = o.bodyType || 'none';
    if (!['none', 'json', 'form', 'text'].includes(type)) L.fail('Choose a body type.');
    const body = String(o.body === undefined || o.body === null ? '' : o.body);
    const sendBody = type !== 'none' && body.trim() !== '';
    if (sendBody && method === 'HEAD') L.fail('A HEAD request cannot have a body. Choose "No body" or another method.');
    const dataArgs = [];
    if (sendBody && type === 'json') {
      try { JSON.parse(body); } catch (e) { L.fail('The body is not valid JSON. Check quotes, commas and brackets (keys need "double quotes").'); }
      if (!has('Content-Type')) headers.push(['Content-Type', 'application/json']);
      dataArgs.push(['--data-raw', body]);
    } else if (sendBody && type === 'form') {
      // curl encodes only the value of name=value and reads a file for name@file, so the name is
      // encoded here: "e-mail@work" becomes e-mail%40work instead of a file name.
      for (const [k, v] of parsePairs(body, 'Form field')) dataArgs.push(['--data-urlencode', `${encodeURIComponent(k)}=${v}`]);
    } else if (sendBody && type === 'text') {
      if (!has('Content-Type')) headers.push(['Content-Type', 'text/plain']);
      dataArgs.push(['--data-raw', body]);
    }
    const shell = o.shell === 'ps' ? 'ps' : 'bash';
    const parts = [];
    parts.push(shell === 'ps' ? 'curl.exe' : 'curl');
    if (method === 'HEAD') parts.push('-I');
    else if (!(method === 'GET' && !sendBody) && !(method === 'POST' && sendBody)) parts.push(`-X ${method}`);
    if (o.follow) parts.push('-L');
    if (o.include && method !== 'HEAD') parts.push('-i');
    parts.push(quote(finalUrl, shell));
    const args = headers.map(([n, v]) => '-H ' + quote(`${n}: ${v}`, shell)).concat(dataArgs.map(([f, v]) => `${f} ${quote(v, shell)}`));
    const cont = shell === 'ps' ? ' `' : ' \\';
    const command = [parts.join(' ')].concat(args.map(a => '  ' + a)).join(cont + '\n');
    const bytes = sendBody ? new TextEncoder().encode(body).length : 0;
    return { command, method, finalUrl, headers, sendBody, bytes, ignoredBody: type === 'none' && body.trim() !== '' };
  }

  const spec = {
    inputs: [
      { id: 'method', label: 'Method', type: 'select', value: 'POST', options: METHODS },
      { id: 'url', label: 'URL', type: 'text', value: 'https://api.example.com/v1/orders', wide: true },
      { id: 'params', label: 'Query parameters (key=value, one per line)', type: 'textarea', rows: 3, value: 'notify=true' },
      { id: 'headers', label: 'Headers (Name: value, one per line)', type: 'textarea', rows: 4, value: 'Accept: application/json' },
      { id: 'token', label: 'Bearer token (optional, never saved)', type: 'text', value: '', noSave: true },
      { id: 'bodyType', label: 'Body', type: 'select', value: 'json', options: [{ value: 'none', label: 'No body' }, { value: 'json', label: 'JSON' }, { value: 'form', label: 'Form fields (key=value lines)' }, { value: 'text', label: 'Plain text' }] },
      { id: 'body', label: 'Body content', type: 'textarea', rows: 6, value: '{\n  "item": "Chai",\n  "qty": 2\n}' },
      { id: 'shell', label: 'Command for', type: 'select', value: 'bash', options: [{ value: 'bash', label: 'bash / zsh (Linux, macOS, Git Bash, WSL)' }, { value: 'ps', label: 'PowerShell 7.3+ (curl.exe)' }] },
      { id: 'follow', label: 'Follow redirects (-L)', type: 'checkbox', value: false },
      { id: 'include', label: 'Show response headers (-i)', type: 'checkbox', value: false }
    ],
    compute(v) {
      if (String(v.body || '').length > 1000000) L.fail('The body is too long for a command line (over 1 MB). Save it to a file and use --data-binary @file.');
      const r = build(v);
      const notes = [];
      if (r.ignoredBody) notes.push('The body box has text but "No body" is chosen, so it is not sent.');
      if (r.sendBody && r.method === 'GET') notes.push('A GET request with a body is unusual; many servers ignore it.');
      if (v.shell === 'ps' && /"/.test(r.command)) notes.push('Windows PowerShell 5.1 drops double quotes inside arguments to curl.exe; use PowerShell 7.3 or newer, or Git Bash.');
      if (v.token) notes.push('The command contains your token. Do not paste it anywhere public.');
      return {
        items: [
          { label: 'Request', value: `${r.method} ${r.finalUrl}` },
          { label: 'Headers', value: r.headers.length ? r.headers.map(h => h[0]).join(', ') : 'none' },
          { label: 'Body', value: r.sendBody ? `${r.bytes.toLocaleString('en-US')} byte${r.bytes === 1 ? '' : 's'} (${v.bodyType})` : 'none' }
        ],
        text: r.command,
        filename: v.shell === 'ps' ? 'request.ps1' : 'request.sh',
        note: notes.join(' ') || undefined
      };
    }
  };
  return { meta, spec, build };
});
