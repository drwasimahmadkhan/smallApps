(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'http-status-code-reference', name: 'HTTP Status Code Reference', tagline: 'Searchable list of status codes with meaning',
    features: ['Every IANA-registered code from 100 to 511', 'Search by number, name or meaning', 'Type an unknown number to learn its class', 'Common unofficial codes (nginx 499, Cloudflare 52x) clearly marked', 'Where each code is defined'] };
  // [code, name, meaning, defined in]. Names follow RFC 9110 and the IANA registry.
  const CODES = [
    [100, 'Continue', 'The server got the request headers; the client may send the body.', 'RFC 9110'],
    [101, 'Switching Protocols', 'The server is switching protocol as asked, e.g. to WebSocket.', 'RFC 9110'],
    [102, 'Processing', 'WebDAV: still working on it (deprecated).', 'RFC 2518'],
    [103, 'Early Hints', 'Preload hints (Link headers) sent before the final response.', 'RFC 8297'],
    [200, 'OK', 'The request succeeded.', 'RFC 9110'],
    [201, 'Created', 'A new resource was created; its address is usually in the Location header.', 'RFC 9110'],
    [202, 'Accepted', 'Accepted for processing, which has not finished yet.', 'RFC 9110'],
    [203, 'Non-Authoritative Information', 'Success, but a proxy changed the content.', 'RFC 9110'],
    [204, 'No Content', 'Success with no body, e.g. after a delete or save.', 'RFC 9110'],
    [205, 'Reset Content', 'Success; the client should reset the form or view.', 'RFC 9110'],
    [206, 'Partial Content', 'Only the requested byte range is sent (resumed downloads, video).', 'RFC 9110'],
    [207, 'Multi-Status', 'WebDAV: several status results in one XML body.', 'RFC 4918'],
    [208, 'Already Reported', 'WebDAV: members already listed earlier in this response.', 'RFC 5842'],
    [226, 'IM Used', 'The response is the result of instance manipulations (delta encoding).', 'RFC 3229'],
    [300, 'Multiple Choices', 'Several representations are available; pick one.', 'RFC 9110'],
    [301, 'Moved Permanently', 'Permanent move to the Location URL. Clients may change POST to GET.', 'RFC 9110'],
    [302, 'Found', 'Temporary redirect to the Location URL. Clients may change POST to GET.', 'RFC 9110'],
    [303, 'See Other', 'Go to the Location URL with GET, e.g. after submitting a form.', 'RFC 9110'],
    [304, 'Not Modified', 'The cached copy is still good (conditional GET); no body.', 'RFC 9110'],
    [305, 'Use Proxy', 'Deprecated; must not be used.', 'RFC 9110'],
    [306, '(Unused)', 'Reserved; no longer used.', 'RFC 9110'],
    [307, 'Temporary Redirect', 'Temporary redirect that keeps the method and body.', 'RFC 9110'],
    [308, 'Permanent Redirect', 'Permanent redirect that keeps the method and body.', 'RFC 9110'],
    [400, 'Bad Request', 'The request is malformed or invalid.', 'RFC 9110'],
    [401, 'Unauthorized', 'Not signed in: authentication is missing or wrong.', 'RFC 9110'],
    [402, 'Payment Required', 'Reserved for future use; some APIs use it for billing problems.', 'RFC 9110'],
    [403, 'Forbidden', 'Signed in (or not) but not allowed to do this.', 'RFC 9110'],
    [404, 'Not Found', 'Nothing exists at this address.', 'RFC 9110'],
    [405, 'Method Not Allowed', 'The method (GET, POST…) is not supported here; see the Allow header.', 'RFC 9110'],
    [406, 'Not Acceptable', 'No version matches the Accept headers.', 'RFC 9110'],
    [407, 'Proxy Authentication Required', 'Authenticate with the proxy first.', 'RFC 9110'],
    [408, 'Request Timeout', 'The client took too long to send the request.', 'RFC 9110'],
    [409, 'Conflict', 'Clashes with the current state, e.g. an edit conflict or duplicate.', 'RFC 9110'],
    [410, 'Gone', 'Removed on purpose and not coming back.', 'RFC 9110'],
    [411, 'Length Required', 'A Content-Length header is needed.', 'RFC 9110'],
    [412, 'Precondition Failed', 'An If-Match or similar condition was false.', 'RFC 9110'],
    [413, 'Content Too Large', 'The body is bigger than the server accepts (was Payload Too Large).', 'RFC 9110'],
    [414, 'URI Too Long', 'The URL is longer than the server will read.', 'RFC 9110'],
    [415, 'Unsupported Media Type', 'The body format (Content-Type) is not supported.', 'RFC 9110'],
    [416, 'Range Not Satisfiable', 'The requested byte range is outside the file.', 'RFC 9110'],
    [417, 'Expectation Failed', 'The Expect header cannot be met.', 'RFC 9110'],
    [418, '(Unused)', 'Reserved; known from the "I\'m a teapot" April Fools\' joke (RFC 2324).', 'RFC 9110'],
    [421, 'Misdirected Request', 'Sent to a server that cannot answer for this host.', 'RFC 9110'],
    [422, 'Unprocessable Content', 'Well-formed but the data is invalid, e.g. failed validation.', 'RFC 9110'],
    [423, 'Locked', 'WebDAV: the resource is locked.', 'RFC 4918'],
    [424, 'Failed Dependency', 'WebDAV: failed because an earlier request failed.', 'RFC 4918'],
    [425, 'Too Early', 'The server will not risk processing a request that might be replayed.', 'RFC 8470'],
    [426, 'Upgrade Required', 'Switch to another protocol (see the Upgrade header).', 'RFC 9110'],
    [428, 'Precondition Required', 'The request must be conditional (If-Match) to avoid lost updates.', 'RFC 6585'],
    [429, 'Too Many Requests', 'Rate limited; slow down (see Retry-After).', 'RFC 6585'],
    [431, 'Request Header Fields Too Large', 'Headers (often cookies) are too large.', 'RFC 6585'],
    [451, 'Unavailable For Legal Reasons', 'Blocked for legal reasons, e.g. a court order.', 'RFC 7725'],
    [500, 'Internal Server Error', 'The server hit an unexpected error.', 'RFC 9110'],
    [501, 'Not Implemented', 'The server does not support this feature or method.', 'RFC 9110'],
    [502, 'Bad Gateway', 'A gateway or proxy got a bad response from the server behind it.', 'RFC 9110'],
    [503, 'Service Unavailable', 'Overloaded or down for maintenance; try later (see Retry-After).', 'RFC 9110'],
    [504, 'Gateway Timeout', 'A gateway or proxy did not hear back from the server behind it in time.', 'RFC 9110'],
    [505, 'HTTP Version Not Supported', 'The HTTP version is not supported.', 'RFC 9110'],
    [506, 'Variant Also Negotiates', 'Content negotiation is misconfigured on the server.', 'RFC 2295'],
    [507, 'Insufficient Storage', 'WebDAV: no space left to store the result.', 'RFC 4918'],
    [508, 'Loop Detected', 'WebDAV: an infinite loop was found.', 'RFC 5842'],
    [510, 'Not Extended', 'Further extensions are needed (obsoleted).', 'RFC 2774'],
    [511, 'Network Authentication Required', 'Sign in to the network first, e.g. a hotel or airport Wi-Fi portal.', 'RFC 6585'],
    [444, 'No Response', 'nginx closed the connection without replying.', 'Unofficial: nginx'],
    [499, 'Client Closed Request', 'nginx: the client hung up before the server answered.', 'Unofficial: nginx'],
    [520, 'Web Server Returned an Unknown Error', 'Cloudflare: the origin server sent an empty or unexpected reply.', 'Unofficial: Cloudflare'],
    [521, 'Web Server Is Down', 'Cloudflare: the origin server refused the connection.', 'Unofficial: Cloudflare'],
    [522, 'Connection Timed Out', 'Cloudflare: could not connect to the origin server in time.', 'Unofficial: Cloudflare'],
    [523, 'Origin Is Unreachable', 'Cloudflare: could not reach the origin server (DNS or routing).', 'Unofficial: Cloudflare'],
    [524, 'A Timeout Occurred', 'Cloudflare: connected, but the origin took too long to reply.', 'Unofficial: Cloudflare']
  ].sort((a, b) => a[0] - b[0]);
  const CLASSES = { 1: '1xx Informational: request received, continuing', 2: '2xx Success: the request worked', 3: '3xx Redirection: further action is needed', 4: '4xx Client error: the request has a problem', 5: '5xx Server error: the server failed to fulfil a valid request' };

  function classOf(code) { return CLASSES[Math.floor(code / 100)]; }

  /** Codes matching a search (number, prefix like "4", "4xx", or words) and a class filter. */
  function search(query, cls, includeUnofficial) {
    const q = String(query || '').trim().toLowerCase();
    let list = CODES.filter(c => includeUnofficial || !c[3].startsWith('Unofficial'));
    if (cls && cls !== 'all') list = list.filter(c => String(c[0])[0] === cls);
    if (!q) return list;
    const xx = /^([1-5])xx$/.exec(q);
    if (xx) return list.filter(c => String(c[0])[0] === xx[1]);
    if (/^\d+$/.test(q)) return list.filter(c => String(c[0]).startsWith(q));
    const words = q.split(/\s+/);
    return list.filter(c => { let hay = (c[0] + ' ' + c[1] + ' ' + c[2] + ' ' + c[3]).toLowerCase(); hay += ' ' + hay.replace(/timed out/g, 'timeout'); return words.every(w => hay.includes(w)); });
  }

  /** Details for one exact code, known or not. */
  function lookup(code) {
    if (!Number.isInteger(code) || code < 100 || code > 599) L.fail('HTTP status codes are whole numbers from 100 to 599.');
    const hit = CODES.find(c => c[0] === code);
    return hit ? { code, name: hit[1], meaning: hit[2], source: hit[3], cls: classOf(code), known: true }
      : { code, name: 'Not a registered code', meaning: 'Treat it like the general ' + Math.floor(code / 100) + 'xx code (' + Math.floor(code / 100) + '00). It may be specific to one server or app.', source: '—', cls: classOf(code), known: false };
  }

  const spec = {
    inputs: [
      { id: 'q', label: 'Search: a code (404), a class (5xx) or words (timeout)', type: 'text', value: '429', wide: true },
      { id: 'cls', label: 'Class', type: 'select', value: 'all', options: [{ value: 'all', label: 'All classes' }, { value: '1', label: '1xx Informational' }, { value: '2', label: '2xx Success' }, { value: '3', label: '3xx Redirection' }, { value: '4', label: '4xx Client error' }, { value: '5', label: '5xx Server error' }] },
      { id: 'unofficial', label: 'Include common unofficial codes (nginx, Cloudflare)', type: 'checkbox', value: true }
    ],
    compute(v) {
      const q = String(v.q === undefined ? '' : v.q).trim();
      if (q.length > 100) L.fail('Keep the search under 100 characters.');
      if (!['all', '1', '2', '3', '4', '5'].includes(String(v.cls))) L.fail('Choose a class.');
      const items = [];
      if (/^\d{3}$/.test(q)) {
        const d = lookup(L.num(q, 'Status code', { integer: true }));
        items.push({ label: d.code + ' ' + d.name, value: d.meaning, highlight: true }, { label: 'Class', value: d.cls }, { label: 'Defined in', value: d.source });
      } else if (/^\d+$/.test(q) && q.length > 3) {
        L.fail('HTTP status codes are whole numbers from 100 to 599.');
      }
      const rows = search(q, String(v.cls), !!v.unofficial);
      items.push({ label: 'Codes listed', value: String(rows.length) });
      if (!rows.length && !items.length) items.unshift({ label: 'No match', value: 'Try fewer words, or a number like 404' });
      return { items, table: { columns: ['Code', 'Name', 'Meaning', 'Defined in'], rows: rows.map(c => [c[0], c[1], c[2], c[3]]) } };
    }
  };
  return { meta, spec, search, lookup, CODES };
});
