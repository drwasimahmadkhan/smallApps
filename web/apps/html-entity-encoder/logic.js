(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'html-entity-encoder', name: 'HTML Entity Encoder', tagline: 'Escape and unescape HTML entities',
    features: ['Safe escaping of < > & " \'', 'Optional encoding of every non-ASCII character', 'Decodes all 252 classic named entities (&eacute;, &rsquo;, &alpha;…), decimal and hex', 'Old Windows codes like &#150; decode as the dash they meant', 'Works offline'] };
  // All 252 HTML 4 named entities (as in the HTML 5 list, where &lang; and &rang; are U+27E8/U+27E9), plus &apos; and &check;.
  const NAMED = Object.create(null);
  'quot:22 amp:26 lt:3c gt:3e nbsp:a0 iexcl:a1 cent:a2 pound:a3 curren:a4 yen:a5 brvbar:a6 sect:a7 uml:a8 copy:a9 ordf:aa laquo:ab not:ac shy:ad reg:ae macr:af deg:b0 plusmn:b1 sup2:b2 sup3:b3 acute:b4 micro:b5 para:b6 middot:b7 cedil:b8 sup1:b9 ordm:ba raquo:bb frac14:bc frac12:bd frac34:be iquest:bf Agrave:c0 Aacute:c1 Acirc:c2 Atilde:c3 Auml:c4 Aring:c5 AElig:c6 Ccedil:c7 Egrave:c8 Eacute:c9 Ecirc:ca Euml:cb Igrave:cc Iacute:cd Icirc:ce Iuml:cf ETH:d0 Ntilde:d1 Ograve:d2 Oacute:d3 Ocirc:d4 Otilde:d5 Ouml:d6 times:d7 Oslash:d8 Ugrave:d9 Uacute:da Ucirc:db Uuml:dc Yacute:dd THORN:de szlig:df agrave:e0 aacute:e1 acirc:e2 atilde:e3 auml:e4 aring:e5 aelig:e6 ccedil:e7 egrave:e8 eacute:e9 ecirc:ea euml:eb igrave:ec iacute:ed icirc:ee iuml:ef eth:f0 ntilde:f1 ograve:f2 oacute:f3 ocirc:f4 otilde:f5 ouml:f6 divide:f7 oslash:f8 ugrave:f9 uacute:fa ucirc:fb uuml:fc yacute:fd thorn:fe yuml:ff OElig:152 oelig:153 Scaron:160 scaron:161 Yuml:178 fnof:192 circ:2c6 tilde:2dc Alpha:391 Beta:392 Gamma:393 Delta:394 Epsilon:395 Zeta:396 Eta:397 Theta:398 Iota:399 Kappa:39a Lambda:39b Mu:39c Nu:39d Xi:39e Omicron:39f Pi:3a0 Rho:3a1 Sigma:3a3 Tau:3a4 Upsilon:3a5 Phi:3a6 Chi:3a7 Psi:3a8 Omega:3a9 alpha:3b1 beta:3b2 gamma:3b3 delta:3b4 epsilon:3b5 zeta:3b6 eta:3b7 theta:3b8 iota:3b9 kappa:3ba lambda:3bb mu:3bc nu:3bd xi:3be omicron:3bf pi:3c0 rho:3c1 sigmaf:3c2 sigma:3c3 tau:3c4 upsilon:3c5 phi:3c6 chi:3c7 psi:3c8 omega:3c9 thetasym:3d1 upsih:3d2 piv:3d6 ensp:2002 emsp:2003 thinsp:2009 zwnj:200c zwj:200d lrm:200e rlm:200f ndash:2013 mdash:2014 lsquo:2018 rsquo:2019 sbquo:201a ldquo:201c rdquo:201d bdquo:201e dagger:2020 Dagger:2021 bull:2022 hellip:2026 permil:2030 prime:2032 Prime:2033 lsaquo:2039 rsaquo:203a oline:203e frasl:2044 euro:20ac image:2111 weierp:2118 real:211c trade:2122 alefsym:2135 larr:2190 uarr:2191 rarr:2192 darr:2193 harr:2194 crarr:21b5 lArr:21d0 uArr:21d1 rArr:21d2 dArr:21d3 hArr:21d4 forall:2200 part:2202 exist:2203 empty:2205 nabla:2207 isin:2208 notin:2209 ni:220b prod:220f sum:2211 minus:2212 lowast:2217 radic:221a prop:221d infin:221e ang:2220 and:2227 or:2228 cap:2229 cup:222a int:222b there4:2234 sim:223c cong:2245 asymp:2248 ne:2260 equiv:2261 le:2264 ge:2265 sub:2282 sup:2283 nsub:2284 sube:2286 supe:2287 oplus:2295 otimes:2297 perp:22a5 sdot:22c5 lceil:2308 rceil:2309 lfloor:230a rfloor:230b lang:27e8 rang:27e9 loz:25ca spades:2660 clubs:2663 hearts:2665 diams:2666 apos:27 check:2713'.split(' ').forEach(p => { const [n, h] = p.split(':'); NAMED[n] = String.fromCodePoint(parseInt(h, 16)); });
  // HTML reads &#128; to &#159; as Windows-1252 characters (old Word text): &#150; is an en dash, not a control code.
  const CP1252 = { 0x80: 0x20AC, 0x82: 0x201A, 0x83: 0x0192, 0x84: 0x201E, 0x85: 0x2026, 0x86: 0x2020, 0x87: 0x2021, 0x88: 0x02C6, 0x89: 0x2030, 0x8A: 0x0160, 0x8B: 0x2039, 0x8C: 0x0152, 0x8E: 0x017D,
    0x91: 0x2018, 0x92: 0x2019, 0x93: 0x201C, 0x94: 0x201D, 0x95: 0x2022, 0x96: 0x2013, 0x97: 0x2014, 0x98: 0x02DC, 0x99: 0x2122, 0x9A: 0x0161, 0x9B: 0x203A, 0x9C: 0x0153, 0x9E: 0x017E, 0x9F: 0x0178 };
  function encode(text, all) {
    let out = '';
    for (const ch of String(text)) {
      const c = ch.codePointAt(0);
      if (ch === '&') out += '&amp;'; else if (ch === '<') out += '&lt;'; else if (ch === '>') out += '&gt;';
      else if (ch === '"') out += '&quot;'; else if (ch === "'") out += '&#39;';
      else if (all && c >= 0xd800 && c <= 0xdfff) out += '&#65533;';   // a lone surrogate (broken text) cannot be written; use the replacement character
      else if (all && c > 126) out += '&#' + c + ';';
      else out += ch;
    }
    return out;
  }
  function decode(text) {
    return String(text).replace(/&(#x[0-9a-f]+|#\d+|[a-z][a-z0-9]*);/gi, (m, e) => {
      if (e[0] === '#') {
        const c = e[1] === 'x' || e[1] === 'X' ? parseInt(e.slice(2), 16) : parseInt(e.slice(1), 10);
        if (CP1252[c]) return String.fromCodePoint(CP1252[c]);
        return c > 0 && c <= 0x10ffff && !(c >= 0xd800 && c <= 0xdfff) ? String.fromCodePoint(c) : m;
      }
      return NAMED[e] !== undefined ? NAMED[e] : m; // names are case-sensitive in HTML
    });
  }
  const spec = {
    inputs: [
      { id: 'text', label: 'Text or HTML', type: 'textarea', value: '<p class="note">Fish & chips — 5 > 3</p>' },
      { id: 'mode', label: 'Action', type: 'select', value: 'encode', options: [{ value: 'encode', label: 'Escape (text → safe HTML)' }, { value: 'decode', label: 'Unescape (entities → text)' }] },
      { id: 'all', label: 'Also escape every non-English character', type: 'checkbox', value: false }
    ],
    compute(v) {
      if (v.mode !== 'encode' && v.mode !== 'decode') L.fail('Choose escape or unescape.');
      const text = String(v.text === undefined ? '' : v.text);
      if (text.length > 5000000) L.fail('The text is too long (over 5,000,000 characters).');
      const out = v.mode === 'decode' ? decode(text) : encode(text, v.all);
      const entities = ((v.mode === 'decode' ? text : out).match(/&(#x[0-9a-f]+|#\d+|[a-z][a-z0-9]*);/gi) || []).length;
      const left = v.mode === 'decode' ? (out.match(/&(#x[0-9a-f]+|#\d+|[a-z][a-z0-9]*);/gi) || []).length : 0;
      return { items: [{ label: 'Characters', value: `${text.length} → ${out.length}` }, { label: v.mode === 'decode' ? 'Entities decoded' : 'Entities written', value: String(entities - left) },
        { label: 'Unknown entities left as is', value: String(left) }], text: out, filename: v.mode === 'decode' ? 'decoded.txt' : 'escaped.html' };
    }
  };
  return { meta, spec, encode, decode };
});
