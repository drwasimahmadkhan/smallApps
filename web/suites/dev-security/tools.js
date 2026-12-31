// Which tools the Developer & Security Toolbox has, which existing apps each one merges, and what a person types only once
// (PROFILE: the site details that start the privacy policy and the terms). See shared/suite-core.js for how a tool is put together.
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'), slug => require('../../apps/' + slug + '/logic.js'));
  else root.SuiteTools = factory(root.SmallLib, slug => root.SmallApps[slug]);
})(typeof self !== 'undefined' ? self : this, function (L, app) {
  'use strict';
  const meta = { id: 'dev-security', name: 'Developer & Security Toolbox', icon: 'lock', tagline: 'Format, encode, test and check code and data; make and check passwords',
    description: 'JSON, YAML, XML, SQL and CSV formatters, Base64, URL and JWT decoders, regex, hashes, passwords, colours and CSS, cron, subnets, HTTP codes, ports and privacy checks. Works offline; nothing leaves your device.',
    others: [{ name: 'Business Desk', href: '../business/index.html' }, { name: 'Calculator & Converter', href: '../calculator-converter/index.html' }, { name: 'Design Studio', href: '../design-media/index.html' }, { name: 'Family Organiser', href: '../family/index.html' }, { name: 'Health Planner', href: '../health/index.html' }, { name: 'Money Planner', href: '../money/index.html' }, { name: 'Planner & Travel', href: '../planner-travel/index.html' }, { name: 'Study Desk', href: '../study/index.html' }, { name: 'Writing Desk', href: '../text-writing/index.html' }],
    scripts: ['tools.js', 'answer.js', 'screens.js'] };

  const text = x => String(x === undefined || x === null ? '' : x).trim();

  // ---------- what a person types once: their site, for the privacy policy, the terms and the cookie banner ----------
  const PROFILE = {
    name: { id: 'name', label: 'Business or site name', type: 'text', value: 'Noor Crafts' },
    site: { id: 'site', label: 'Website address', type: 'text', value: 'https://noorcrafts.pk' },
    email: { id: 'email', label: 'Contact email', type: 'text', value: 'hello@noorcrafts.pk' },
    country: { id: 'country', label: 'Country you operate from', type: 'text', value: 'Pakistan' }
  };
  // Not facts about a person: the example stays until it is changed, and no "example figures" banner is shown.
  Object.keys(PROFILE).forEach(k => { PROFILE[k].me = k; PROFILE[k].blank = PROFILE[k].value; });
  const me = keys => { const o = {}; keys.forEach(k => { o[k] = { me: k }; }); return o; };
  const SITE = me(['name', 'site', 'email', 'country']);

  // ---------- reading a picture (the QR code reader) ----------
  // The single app's page decodes the picture into pixels before compute; here the file's bytes are decoded the same way.
  // `pictures.read` can be swapped in tests, where there is no canvas.
  const MAX_FILE_BYTES = 60 * 1024 * 1024, decoded = new WeakMap();
  const pictures = {
    read(bytes) {
      if (decoded.has(bytes)) return decoded.get(bytes);
      const done = new Promise((resolve, reject) => {
        const bad = msg => reject(new L.InputError(msg));
        if (bytes.length > MAX_FILE_BYTES) return bad(`This file is ${L.fileSize(bytes.length)}. The limit is ${L.fileSize(MAX_FILE_BYTES)}.`);
        if (typeof document === 'undefined' || typeof Image === 'undefined' || typeof window.CanvasRenderingContext2D !== 'function') return bad('This browser cannot read images. Try a current version of Chrome, Edge, Firefox or Safari.');
        const url = URL.createObjectURL(new Blob([bytes])), img = new Image();
        img.onload = () => {
          try {
            const w = img.naturalWidth, h = img.naturalHeight;
            if (!w || !h) return bad('This image has no size the browser can read. Try a PNG or JPEG.');
            if (w * h > L.MAX_IMAGE_PIXELS) return bad(`This image is ${L.fmt(w, 0)} × ${L.fmt(h, 0)} pixels. The limit is ${L.MAX_IMAGE_PIXELS / 1e6} megapixels; shrink it in another app first.`);
            const c = document.createElement('canvas'); c.width = w; c.height = h;
            const ctx = c.getContext('2d');
            if (!ctx) return bad('This browser could not draw the image (it may be out of memory). Try a smaller image.');
            ctx.drawImage(img, 0, 0);
            resolve({ width: w, height: h, data: ctx.getImageData(0, 0, w, h).data, name: 'image', type: '', size: bytes.length });
          } catch (e) { bad('This browser could not read the pixels of this image. Try another file.'); } finally { URL.revokeObjectURL(url); }
        };
        img.onerror = () => { URL.revokeObjectURL(url); bad('This file is not an image this browser can open. Use PNG, JPEG, WebP, GIF or BMP (iPhone HEIC photos need converting to JPEG first).'); };
        img.src = url;
      });
      decoded.set(bytes, done);
      done.catch(() => decoded.delete(bytes));
      return done;
    }
  };
  const IMAGES = 'image/png,image/jpeg,image/webp,image/gif,image/bmp';
  const readQr = (s, own) => {
    const run = img => app('qr-code-reader').spec.compute({ img, show: own.show, invisible: own.invisible });
    return own.img instanceof Uint8Array && own.img.length ? pictures.read(own.img).then(run) : run('');
  };

  // ---------- how tabs are made ----------
  /** A part whose answer is code or text: shown under the main figure, not behind Details. */
  const writes = part => Object.assign({ lead: 'text' }, part);
  /** A tab that is one app. A table the app gives (a reference list) is shown open. */
  const one = (id, name, words, slug, more) => ({ id, name, words, parts: [Object.assign({ app: slug }, more)] });
  const shows = slug => ({ app: slug, open: 'table' });
  /** A tab where one box feeds several apps; each card keeps the app's own options. */
  const box = (id, name, words, input, parts, check) => ({ id, name, words, side: true, shared: [input], check, parts });
  const filled = (id, what) => s => { if (!text(s[id])) L.fail(`Type or paste ${what} in the box first.`); };

  // ---------- examples for the shared boxes ----------
  const BOOKS_SCHEMA = JSON.stringify({ type: 'object', required: ['store'], properties: { store: { type: 'object', required: ['book'], properties: {
    book: { type: 'array', minItems: 1, items: { type: 'object', required: ['title', 'author', 'price'], properties: { title: { type: 'string', minLength: 1 }, author: { type: 'string' }, price: { type: 'number', minimum: 0 }, isbn: { type: 'string', pattern: '^[0-9-]+$' } } } },
    bicycle: { type: 'object' } } } } }, null, 2);
  const ENCODE_SAMPLE = '<p>Ali\'s "chai" & samosa: 5 > 3 👋</p>';

  const tools = [
    // ---------- Code & data ----------
    { id: 'data', name: 'Format & validate', icon: 'lines', group: 'Code & data', blurb: 'Pretty-print and check JSON, YAML, XML and SQL', words: 'formatter beautify prettify minify validator lint check', tabs: [
      box('json', 'JSON', 'json format validate pretty minify path query jsonpath schema', { use: 'json-path-tester/json', label: 'JSON', rows: 10, help: 'Pasted once: it is formatted, queried with a path and checked against a schema.' }, [
        writes({ app: 'json-formatter-and-validator', name: 'Formatted', from: s => ({ json: s.json }), showOptions: true }),
        writes({ app: 'json-path-tester', name: 'Path query', from: s => ({ json: s.json }), showOptions: true }),
        { app: 'json-schema-validator', name: 'Schema check', from: s => ({ data: s.json }), own: { schema: { value: BOOKS_SCHEMA } } }], filled('json', 'your JSON')),
      one('yaml', 'YAML ↔ JSON', 'yaml yml json convert kubernetes docker compose', 'yaml-json-converter', writes({})),
      one('xml', 'XML', 'xml format pretty minify validate', 'xml-formatter', writes({})),
      one('sql', 'SQL', 'sql query format beautify keywords', 'sql-formatter', writes({}))] },
    { id: 'tables', name: 'CSV & tables', icon: 'table', group: 'Code & data', blurb: 'View, sort and convert CSV; JSON to CSV; Markdown tables', words: 'csv tsv spreadsheet excel rows columns', tabs: [
      box('csv', 'CSV', 'csv view sort filter to json markdown table spreadsheet', { use: 'csv-viewer/csv', label: 'Table (CSV, or rows pasted from a spreadsheet)', rows: 8 }, [
        { app: 'csv-viewer', name: 'Rows, sorted and filtered', from: s => ({ csv: s.csv }), open: 'table', own: { sortBy: { value: '' } } }, // file order: a pasted table has no "Amount (Rs)" column
        writes({ app: 'csv-to-json-converter', name: 'As JSON', from: s => ({ csv: s.csv }) }),
        writes({ app: 'table-to-markdown', name: 'As a Markdown table', from: s => ({ text: s.csv }) })], filled('csv', 'a table')),
      one('json-csv', 'JSON to CSV', 'json to csv excel export flatten', 'json-to-csv-converter', writes({})),
      one('markdown', 'Markdown table', 'markdown table generator grid github readme', 'markdown-table-generator', writes({}))] },
    { id: 'encode', name: 'Encode & decode', icon: 'swap', group: 'Code & data', blurb: 'Base64, URL, HTML entities, escapes, JWT, Unicode and QR codes', words: 'encoder decoder escape unescape convert', tabs: [
      box('text', 'Base64, URL & HTML', 'base64 url percent encode decode html entities escape unescape json string sql quotes', { id: 'text', label: 'Text or code to encode or decode', type: 'textarea', rows: 5, wide: true, value: ENCODE_SAMPLE, help: 'Typed once: each card encodes it, or decodes it when you choose Decode in its options.' }, [
        writes({ app: 'base64-encoder-decoder', name: 'Base64', from: s => ({ input: s.text }) }),
        writes({ app: 'url-encoder-decoder', name: 'URL encoding', from: s => ({ input: s.text }) }),
        writes({ app: 'html-entity-encoder', name: 'HTML entities', from: s => ({ text: s.text }) }),
        writes({ app: 'text-escape-tool', name: 'Escaped for code', from: s => ({ text: s.text }) })], filled('text', 'text or code')),
      box('unicode', 'Unicode & length', 'unicode code point emoji characters bytes utf-8 utf-16 length limit varchar', { use: 'unicode-inspector/text', label: 'Text to inspect', rows: 4 }, [
        { app: 'unicode-inspector', name: 'Every character', from: s => ({ text: s.text }), open: 'table' },
        { app: 'string-length-counter', name: 'Length in characters and bytes', from: s => ({ text: s.text }) }], filled('text', 'some text')),
      one('jwt', 'JWT', 'jwt json web token decode bearer claims expiry', 'jwt-decoder', writes({})),
      one('image', 'Image to Base64', 'image picture data uri base64 embed css html', 'image-to-base64', writes({})),
      one('qr', 'Read a QR code', 'qr code reader scan decode picture photo screenshot', 'qr-code-reader', {
        own: { img: { type: 'file', binary: true, accept: IMAGES, noSave: true } }, sum: readQr })] },
    { id: 'text', name: 'Text for code', icon: 'case', group: 'Code & data', blurb: 'Regex, compare two texts, slugs, code names, test data and snippets', words: 'developer strings', tabs: [
      one('regex', 'Regex', 'regex regexp regular expression test match replace groups', 'regex-tester', writes({ open: 'table' })),
      one('diff', 'Compare', 'diff compare two texts difference changes', 'text-diff-checker', writes({})),
      one('slug', 'Slugs', 'slug url friendly permalink', 'slug-generator', writes({})),
      one('names', 'Code names', 'camel snake kebab pascal constant case variable names identifiers', 'case-converter-for-code', writes({})),
      one('lorem', 'Placeholder text', 'lorem ipsum dummy filler placeholder text', 'lorem-ipsum-generator', writes({})),
      one('mock', 'Test data', 'mock fake test data json csv records generator', 'mock-data-generator', writes({})),
      one('snippets', 'Snippets', 'snippet manager library code saved vscode', 'snippet-manager', writes({}))] },
    { id: 'time', name: 'Time & cron', icon: 'calendar', group: 'Code & data', blurb: 'Unix timestamps to dates and back; explain or build a cron schedule', words: 'epoch date time schedule', tabs: [
      one('timestamp', 'Timestamp', 'unix timestamp epoch seconds milliseconds date convert', 'unix-timestamp-converter'),
      one('batch', 'Many timestamps', 'epoch batch list log timestamps convert many', 'epoch-batch-converter', { open: 'table' }),
      one('explain', 'Cron', 'cron expression explain meaning next runs', 'cron-expression-explainer', { open: 'table' }),
      one('build', 'Crontab builder', 'crontab generator schedule job every', 'crontab-generator', writes({}))] },
    { id: 'project', name: 'Project files', icon: 'diary', group: 'Code & data', blurb: '.gitignore, Dockerfile, .env, commit messages, versions, licence, chmod', words: 'repo git repository config', tabs: [
      one('gitignore', '.gitignore', 'gitignore ignore files git node python', 'gitignore-builder', writes({})),
      one('docker', 'Dockerfile', 'dockerfile docker lint container image', 'dockerfile-linter', { open: 'table' }),
      one('env', '.env', 'env dotenv environment variables validate', 'env-file-validator', { open: 'table' }),
      one('commit', 'Commit message', 'git commit message conventional commits', 'git-commit-message-helper', writes({})),
      one('semver', 'Versions', 'semver semantic version compare sort npm', 'semantic-version-comparator', { open: 'table' }),
      one('license', 'Licence', 'license licence open source mit apache gpl choose', 'license-picker', writes({})),
      one('chmod', 'chmod', 'chmod permissions octal 755 644 rwx unix linux file', 'chmod-calculator', { open: 'table' })] },

    // ---------- Web & network ----------
    { id: 'css', name: 'Colours & CSS', icon: 'theme', group: 'Web & network', blurb: 'Colour codes, gradients, shadows, SVG and screen sizes', words: 'design front end style', tabs: [
      one('colour', 'Colour', 'color colour hex rgb hsl cmyk convert tints shades', 'color-converter', { open: 'table', after: r => Object.assign({}, r, { highlightFirst: true }) }),
      one('gradient', 'Gradient', 'css gradient linear radial background', 'css-gradient-generator', writes({})),
      one('shadow', 'Box shadow', 'box shadow css tailwind', 'box-shadow-generator', writes({})),
      one('svg', 'SVG', 'svg optimize optimise minify icon', 'svg-optimizer', writes({})),
      one('breakpoints', 'Breakpoints', 'responsive breakpoints screen sizes mobile tablet preview media query', 'responsive-breakpoint-tester', writes({ open: 'table' }))] },
    { id: 'web', name: 'Web pages & SEO', icon: 'screen', group: 'Web & network', blurb: 'Meta tags, robots.txt, sitemap and Markdown', words: 'website seo google search html', tabs: [
      one('meta', 'Meta tags', 'meta tags open graph og twitter card seo head', 'meta-tag-generator', writes({})),
      one('robots', 'robots.txt', 'robots txt crawler googlebot disallow', 'robots-txt-generator', writes({})),
      one('sitemap', 'Sitemap', 'sitemap xml urls google', 'sitemap-xml-generator', writes({})),
      one('markdown', 'Markdown to HTML', 'markdown preview html readme md', 'markdown-previewer', writes({})),
      one('html', 'HTML to Markdown', 'html to markdown convert md', 'html-to-markdown-converter', writes({}))] },
    { id: 'network', name: 'Network & APIs', icon: 'circuit', group: 'Web & network', blurb: 'Read a link, build an API request, work out a subnet', words: 'http internet ip', tabs: [
      one('url', 'Link & query', 'url query string parameters utm tracking clean link', 'query-string-parser', { open: 'table' }),
      one('api', 'API request', 'api request curl fetch http rest post headers', 'api-request-builder', writes({})),
      one('subnet', 'IP subnet', 'ip subnet cidr netmask ipv4 network range hosts', 'ip-subnet-calculator', { open: 'table' })] },
    { id: 'reference', name: 'Look up', icon: 'search', group: 'Web & network', blurb: 'HTTP codes, ports, MIME types, key codes, Big-O and byte sizes', words: 'reference cheat sheet list', tabs: [
      one('http', 'HTTP status', 'http status code 404 500 error response', 'http-status-code-reference', { open: 'table' }),
      one('ports', 'Ports', 'port number tcp udp service 443 22', 'port-number-reference', { open: 'table' }),
      one('mime', 'MIME types', 'mime type content type extension file', 'mime-type-lookup', writes({ open: 'table' })),
      one('keys', 'Key codes', 'keycode key code keyboard event javascript', 'keycode-finder', { open: 'table' }),
      one('bigo', 'Big-O', 'big o complexity algorithm sorting data structures', 'big-o-cheat-sheet', { open: 'table' }),
      one('bytes', 'Byte sizes', 'bytes kb mb gb tb kib mib gib file size convert', 'byte-size-converter', { open: 'table' })] },

    // ---------- Security & privacy ----------
    { id: 'passwords', name: 'Passwords & keys', icon: 'lock', group: 'Security & privacy', blurb: 'Make and check passwords, PINs, UUIDs, backup codes; encrypt a text', words: 'password security random generator', tabs: [
      one('password', 'Password', 'password generator random strong new', 'password-generator', writes({})),
      one('passphrase', 'Passphrase', 'passphrase words diceware memorable', 'passphrase-generator', writes({})),
      one('pin', 'PIN', 'pin random digits atm card code', 'random-pin-generator', writes({})),
      box('check', 'Check a password', 'password strength check how strong crack time hash bcrypt', { use: 'password-strength-meter/pw', help: 'Checked only in this browser and never saved.' }, [
        { app: 'password-strength-meter', name: 'How strong it is', from: s => ({ pw: s.pw }) },
        { app: 'password-hash-strength-checker', name: 'If the site’s database leaks', from: s => ({ pw: s.pw }) }], filled('pw', 'a password')),
      one('uuid', 'UUID', 'uuid guid generate v4 v7 check', 'uuid-generator', writes({})),
      one('backup', '2FA backup codes', '2fa two factor backup recovery codes print', '2fa-backup-code-formatter', writes({})),
      one('encrypt', 'Encrypt a text', 'encrypt decrypt aes secret message password', 'text-encryptor-aes', writes({}))] },
    { id: 'hash', name: 'Hashes & checksums', icon: 'hash', group: 'Security & privacy', blurb: 'MD5 and SHA hashes; check a download against its published hash', words: 'checksum digest verify integrity', tabs: [
      one('text', 'Hash a text', 'hash generator md5 sha1 sha256 sha512 digest', 'hash-generator', { open: 'table' }),
      one('download', 'Check a download', 'file hash checksum sha256sums verify download certutil', 'file-hash-checker', writes({}))] },
    { id: 'privacy', name: 'Safety checks', icon: 'target', group: 'Security & privacy', blurb: 'Suspicious links and emails, hiding private details, after a data breach', words: 'scam fraud security privacy', tabs: [
      one('links', 'Suspicious link', 'phishing link check url fake scam', 'phishing-link-checker', { open: 'table' }),
      one('email', 'Email header', 'email header spf dkim dmarc spoof received', 'email-header-analyzer', { open: 'table' }),
      one('shred', 'Hide private details', 'redact hide cnic phone card iban email private note', 'secure-note-shredder', writes({})),
      one('breach', 'After a data breach', 'data breach hacked leaked account checklist', 'data-breach-hygiene-checklist', { open: 'table' })] },
    { id: 'legal', name: 'Privacy policy & terms', icon: 'scales', group: 'Security & privacy', blurb: 'A privacy policy, terms of service and a cookie banner for your site', words: 'legal gdpr website policy', tabs: [
      one('privacy', 'Privacy policy', 'privacy policy gdpr data', 'privacy-policy-generator', writes({ own: SITE })),
      one('terms', 'Terms of service', 'terms of service conditions tos', 'terms-of-service-generator', writes({ own: Object.assign({ privacy: { fromMe: m => (text(m.site) ? text(m.site).replace(/\/+$/, '') + '/privacy' : '') } }, SITE) })),
      one('cookies', 'Cookie banner', 'cookie banner consent gdpr', 'cookie-banner-generator', writes({}))] }
  ];
  const GROUPS = ['Code & data', 'Web & network', 'Security & privacy'];
  const EXAMPLES = ['base64 hello', 'chmod 755', 'http 429', 'port 5432', '192.168.1.0/24', '#3554d1', 'md5 hello', 'cron */15 9-17 * * 1-5', 'password'];
  return { meta, tools, GROUPS, EXAMPLES, PROFILE, pictures };
});
