(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'mime-type-lookup', name: 'MIME Type Lookup', tagline: 'Find the MIME type for a file extension',
    features: ['About 120 extensions: web, documents, images, audio, video, fonts, archives, apps', 'Look up many at once: file names, extensions or MIME types',
      'Reverse lookup from a MIME type to its extensions, including old aliases like application/javascript', 'Ready lines for a Content-Type header, nginx or Apache'] };

  // [extensions, MIME type, kind, note]. Types follow the IANA registry; a note marks common unregistered ones.
  const TYPES = [
    [['html', 'htm'], 'text/html', 'web', ''],
    [['css'], 'text/css', 'web', ''],
    [['js', 'mjs'], 'text/javascript', 'web', 'RFC 9239; application/javascript is the older name.'],
    [['json'], 'application/json', 'data', 'No charset parameter: JSON is always UTF-8.'],
    [['jsonld'], 'application/ld+json', 'data', ''],
    [['map'], 'application/json', 'data', 'JavaScript and CSS source maps.'],
    [['webmanifest'], 'application/manifest+json', 'web', 'Web app manifest.'],
    [['xml'], 'application/xml', 'data', 'text/xml is also accepted.'],
    [['xhtml'], 'application/xhtml+xml', 'web', ''],
    [['wasm'], 'application/wasm', 'web', 'Needed for WebAssembly streaming compile.'],
    [['txt', 'text', 'log', 'ini', 'conf'], 'text/plain', 'text', ''],
    [['csv'], 'text/csv', 'data', ''],
    [['tsv'], 'text/tab-separated-values', 'data', ''],
    [['md', 'markdown'], 'text/markdown', 'text', 'RFC 7763.'],
    [['yaml', 'yml'], 'application/yaml', 'data', 'Registered in 2024 (RFC 9512); text/yaml and application/x-yaml are older names.'],
    [['sql'], 'application/sql', 'data', ''],
    [['ics'], 'text/calendar', 'text', 'Calendar invites.'],
    [['vcf', 'vcard'], 'text/vcard', 'text', 'Contact cards.'],
    [['vtt'], 'text/vtt', 'text', 'WebVTT subtitles for HTML video.'],
    [['srt'], 'application/x-subrip', 'text', 'Common, not registered.'],
    [['rtf'], 'application/rtf', 'document', ''],
    [['py'], 'text/x-python', 'code', 'Common, not registered.'],
    [['sh'], 'application/x-sh', 'code', 'Common, not registered.'],
    [['pdf'], 'application/pdf', 'document', ''],
    [['doc'], 'application/msword', 'document', 'Word 97-2003.'],
    [['docx'], 'application/vnd.openxmlformats-officedocument.wordprocessingml.document', 'document', ''],
    [['xls'], 'application/vnd.ms-excel', 'document', 'Excel 97-2003.'],
    [['xlsx'], 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', 'document', ''],
    [['ppt'], 'application/vnd.ms-powerpoint', 'document', 'PowerPoint 97-2003.'],
    [['pptx'], 'application/vnd.openxmlformats-officedocument.presentationml.presentation', 'document', ''],
    [['odt'], 'application/vnd.oasis.opendocument.text', 'document', ''],
    [['ods'], 'application/vnd.oasis.opendocument.spreadsheet', 'document', ''],
    [['odp'], 'application/vnd.oasis.opendocument.presentation', 'document', ''],
    [['epub'], 'application/epub+zip', 'document', ''],
    [['ps', 'eps', 'ai'], 'application/postscript', 'document', ''],
    [['zip'], 'application/zip', 'archive', ''],
    [['gz'], 'application/gzip', 'archive', 'RFC 6713; application/x-gzip is the older name.'],
    [['tar'], 'application/x-tar', 'archive', ''],
    [['bz2'], 'application/x-bzip2', 'archive', ''],
    [['xz'], 'application/x-xz', 'archive', ''],
    [['zst'], 'application/zstd', 'archive', 'RFC 8878.'],
    [['7z'], 'application/x-7z-compressed', 'archive', ''],
    [['rar'], 'application/vnd.rar', 'archive', 'application/x-rar-compressed is the older name.'],
    [['jar'], 'application/java-archive', 'app', ''],
    [['apk'], 'application/vnd.android.package-archive', 'app', 'Android app.'],
    [['exe', 'dll'], 'application/vnd.microsoft.portable-executable', 'app', 'Often served as application/octet-stream.'],
    [['iso'], 'application/x-iso9660-image', 'app', 'Disc image; common, not registered.'],
    [['dmg'], 'application/x-apple-diskimage', 'app', 'macOS disk image; common, not registered.'],
    [['bin'], 'application/octet-stream', 'app', 'Generic binary data; browsers download it.'],
    [['png'], 'image/png', 'image', ''],
    [['jpg', 'jpeg', 'jpe', 'jfif'], 'image/jpeg', 'image', 'There is no image/jpg.'],
    [['gif'], 'image/gif', 'image', ''],
    [['webp'], 'image/webp', 'image', ''],
    [['avif'], 'image/avif', 'image', ''],
    [['svg', 'svgz'], 'image/svg+xml', 'image', 'Serve .svgz with Content-Encoding: gzip.'],
    [['heic'], 'image/heic', 'image', 'iPhone photos.'],
    [['heif'], 'image/heif', 'image', ''],
    [['jxl'], 'image/jxl', 'image', ''],
    [['bmp'], 'image/bmp', 'image', ''],
    [['tif', 'tiff'], 'image/tiff', 'image', ''],
    [['ico'], 'image/vnd.microsoft.icon', 'image', 'image/x-icon is also widely used.'],
    [['psd'], 'image/vnd.adobe.photoshop', 'image', ''],
    [['mp3'], 'audio/mpeg', 'audio', 'There is no audio/mp3.'],
    [['wav'], 'audio/wav', 'audio', 'The name browsers expect; audio/wave, audio/x-wav and the registered audio/vnd.wave are also seen.'],
    [['ogg', 'oga', 'opus'], 'audio/ogg', 'audio', 'An .ogg file can hold video too (then video/ogg).'],
    [['m4a'], 'audio/mp4', 'audio', ''],
    [['aac'], 'audio/aac', 'audio', ''],
    [['flac'], 'audio/flac', 'audio', ''],
    [['weba'], 'audio/webm', 'audio', ''],
    [['amr'], 'audio/amr', 'audio', 'Older phone voice recordings.'],
    [['mid', 'midi'], 'audio/midi', 'audio', ''],
    [['mp4'], 'video/mp4', 'video', ''],
    [['m4v'], 'video/x-m4v', 'video', 'Common, not registered; video/mp4 also works.'],
    [['webm'], 'video/webm', 'video', ''],
    [['ogv'], 'video/ogg', 'video', ''],
    [['mov'], 'video/quicktime', 'video', ''],
    [['avi'], 'video/x-msvideo', 'video', ''],
    [['mkv'], 'video/x-matroska', 'video', ''],
    [['mpeg', 'mpg'], 'video/mpeg', 'video', ''],
    [['3gp'], 'video/3gpp', 'video', ''],
    [['wmv'], 'video/x-ms-wmv', 'video', ''],
    [['flv'], 'video/x-flv', 'video', ''],
    [['ts', 'mts', 'm2ts'], 'video/mp2t', 'video', 'MPEG transport stream (HLS video). TypeScript files also use .ts; they have no registered type.'],
    [['m3u8'], 'application/vnd.apple.mpegurl', 'video', 'HLS playlist.'],
    [['woff'], 'font/woff', 'font', ''],
    [['woff2'], 'font/woff2', 'font', ''],
    [['ttf'], 'font/ttf', 'font', ''],
    [['otf'], 'font/otf', 'font', ''],
    [['eot'], 'application/vnd.ms-fontobject', 'font', 'Old Internet Explorer fonts.'],
    [['eml'], 'message/rfc822', 'text', 'A saved email.'],
    [['atom'], 'application/atom+xml', 'web', ''],
    [['rss'], 'application/rss+xml', 'web', 'Common, not registered.'],
    [['kml'], 'application/vnd.google-earth.kml+xml', 'data', ''],
    [['kmz'], 'application/vnd.google-earth.kmz', 'data', ''],
    [['gpx'], 'application/gpx+xml', 'data', 'GPS tracks; common, not registered.'],
    [['gltf'], 'model/gltf+json', 'model', ''],
    [['glb'], 'model/gltf-binary', 'model', ''],
    [['stl'], 'model/stl', 'model', '3D printing.'],
    [['obj'], 'model/obj', 'model', ''],
    [['torrent'], 'application/x-bittorrent', 'app', ''],
    [['cer'], 'application/pkix-cert', 'data', 'Certificate (RFC 2585).'],
    [['crt'], 'application/x-x509-ca-cert', 'data', 'Certificate; common, not registered.']
  ];
  const ALIASES = { 'application/javascript': 'text/javascript', 'application/x-javascript': 'text/javascript', 'text/ecmascript': 'text/javascript', 'application/ecmascript': 'text/javascript',
    'image/x-icon': 'image/vnd.microsoft.icon', 'audio/x-wav': 'audio/wav', 'audio/wave': 'audio/wav', 'text/xml': 'application/xml', 'application/x-zip-compressed': 'application/zip',
    'application/x-rar-compressed': 'application/vnd.rar', 'application/x-gzip': 'application/gzip', 'application/x-yaml': 'application/yaml', 'text/yaml': 'application/yaml',
    'text/x-yaml': 'application/yaml', 'text/rtf': 'application/rtf', 'image/jpg': 'image/jpeg', 'image/pjpeg': 'image/jpeg', 'audio/mp3': 'audio/mpeg', 'audio/x-m4a': 'audio/mp4',
    'application/x-msdownload': 'application/vnd.microsoft.portable-executable', 'text/x-markdown': 'text/markdown', 'application/x-font-woff': 'font/woff' };
  const BY_EXT = new Map();
  TYPES.forEach(t => t[0].forEach(e => BY_EXT.set(e, t)));
  const COMPOUND = { 'tar.gz': 'application/gzip', 'tgz': 'application/gzip', 'tar.bz2': 'application/x-bzip2', 'tar.xz': 'application/x-xz', 'tar.zst': 'application/zstd' };

  function lookupOne(token) {
    const t = token.trim();
    if (t.includes('/')) {
      const mime = t.split(';')[0].trim().toLowerCase();
      if (!/^[a-z0-9][a-z0-9!#$&^_.+-]*\/[a-z0-9][a-z0-9!#$&^_.+-]*$/.test(mime)) L.fail(`"${t}" is not a MIME type. They look like type/subtype, for example image/png.`);
      const canon = ALIASES[mime] || mime;
      const hits = TYPES.filter(x => x[1] === canon);
      if (!hits.length) return { query: t, found: false, mime, exts: [], kind: '', note: 'Not in this list.' };
      return { query: t, found: true, mime: canon, exts: [].concat(...hits.map(h => h[0])), kind: hits[0][2],
        note: (canon !== mime ? `${mime} is an old or wrong name; use ${canon}. ` : '') + hits.map(h => h[3]).filter(Boolean).join(' ') };
    }
    let name = t.toLowerCase().replace(/^.*[\\/]/, '');
    if (!/^[\p{L}\p{N} ._~()-]+$/u.test(name)) L.fail(`"${t}" is not a file name or extension.`);
    const compound = Object.keys(COMPOUND).find(k => name === k || name === '.' + k || name.endsWith('.' + k));
    if (compound) return { query: t, found: true, mime: COMPOUND[compound], exts: [compound], kind: 'archive', note: 'A compressed tar archive: the type is the outer compression; browsers and servers do not unpack it.' };
    const ext = name.includes('.') ? name.slice(name.lastIndexOf('.') + 1) : name;
    if (!ext) L.fail(`"${t}" ends with a dot and has no extension.`);
    const hit = BY_EXT.get(ext);
    if (!hit) return { query: t, found: false, mime: 'application/octet-stream', exts: [ext], kind: '', note: `.${ext} is not in this list; servers usually send unknown files as application/octet-stream (download).` };
    return { query: t, found: true, mime: hit[1], exts: [ext], kind: hit[2], note: hit[3] };
  }

  function lookup(text) {
    const tokens = String(text || '').split(/[\s,]+/).filter(Boolean);
    if (!tokens.length) L.fail('Type a file name, an extension like pdf, or a MIME type like image/png.');
    if (tokens.length > 500) L.fail('Look up at most 500 at a time.');
    return tokens.map(lookupOne);
  }

  function header(mime) { return 'Content-Type: ' + mime + (/^text\//.test(mime) ? '; charset=utf-8' : ''); }

  function configLines(results, format) {
    const ok = results.filter(r => r.found);
    if (format === 'header') return [...new Set(ok.map(r => header(r.mime)))].join('\n');
    const byMime = new Map();
    ok.forEach(r => { if (!byMime.has(r.mime)) byMime.set(r.mime, new Set()); r.exts.forEach(e => byMime.get(r.mime).add(e)); });
    if (format === 'nginx') return 'types {\n' + [...byMime].map(([m, e]) => `    ${m}  ${[...e].join(' ')};`).join('\n') + '\n}';
    if (format === 'apache') return [...byMime].map(([m, e]) => `AddType ${m} ${[...e].map(x => '.' + x).join(' ')}`).join('\n');
    return L.fail('Choose an output format.');
  }

  const spec = {
    inputs: [
      { id: 'q', label: 'File names, extensions or MIME types', type: 'textarea', rows: 4, value: 'report.pdf\nwebp\n.docx\napplication/javascript', wide: true, placeholder: 'e.g. photo.jpg, mp4, image/png' },
      { id: 'format', label: 'Ready-to-paste lines', type: 'select', value: 'header', options: [{ value: 'header', label: 'Content-Type header' }, { value: 'nginx', label: 'nginx types block' }, { value: 'apache', label: 'Apache AddType' }] },
      { id: 'kind', label: 'Show the full list of', type: 'select', value: 'none', options: [{ value: 'none', label: 'Only what I typed' }, { value: 'all', label: 'Every type' }].concat(['web', 'data', 'text', 'document', 'image', 'audio', 'video', 'font', 'archive', 'app', 'code', 'model'].map(k => ({ value: k, label: k[0].toUpperCase() + k.slice(1) + ' types' }))) }
    ],
    compute(v) {
      if (!['none', 'all'].includes(v.kind) && !TYPES.some(t => t[2] === v.kind)) L.fail('Choose which list to show.');
      const results = v.kind === 'none' || String(v.q || '').trim() ? lookup(v.q) : [];
      const list = v.kind === 'none' ? [] : TYPES.filter(t => v.kind === 'all' || t[2] === v.kind).map(t => ({ query: '.' + t[0].join(', .'), found: true, mime: t[1], exts: t[0], kind: t[2], note: t[3] }));
      const all = results.concat(list);
      const first = results[0] || all[0];
      const found = results.filter(r => r.found).length;
      return {
        items: [{ label: first.query, value: first.found ? first.mime : 'not found' }, { label: 'Found', value: `${found} of ${results.length} typed` },
          { label: 'Extensions for it', value: first.found ? first.exts.map(e => '.' + e).join(', ') : '—' }, { label: 'Header', value: first.found ? header(first.mime) : '—' }],
        text: configLines(all, v.format),
        table: { columns: ['You typed', 'MIME type', 'Extensions', 'Kind', 'Note'], rows: all.map(r => [r.query, r.found ? r.mime : 'not found', r.exts.map(e => '.' + e).join(' '), r.kind, r.note]) },
        note: 'Types starting with x- are widely used but not officially registered. Text types get "; charset=utf-8" in the header. Browsers trust this header more than the file name, so a wrong type can stop a script, font or video from loading.'
      };
    }
  };
  return { meta, spec, lookup, lookupOne, configLines, TYPES };
});
