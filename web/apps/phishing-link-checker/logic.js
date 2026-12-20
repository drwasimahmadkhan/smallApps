(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'phishing-link-checker', name: 'Phishing Link Checker', tagline: 'Spot suspicious signs in a URL',
    features: ['Shows the real site a link goes to, even when a bank\u2019s name appears earlier in it', 'Catches look-alike names (paypa1, rnicrosoft) and disguised letters (xn--)',
      'Flags IP addresses, hidden user@ tricks, short links, app downloads (.apk) and risky endings', 'Knows Pakistani banks, wallets and government sites (HBL, JazzCash, Easypaisa, NADRA, FBR)',
      'Checks many links at once; works offline, the links are never opened'] };

  // Official registrable domains of commonly imitated brands.
  const BRANDS = {
    hbl: ['hbl.com'], ubl: ['ubldigital.com', 'ubl.com.pk'], meezan: ['meezanbank.com'], mcb: ['mcb.com.pk'], alfalah: ['bankalfalah.com'], allied: ['abl.com'],
    askari: ['askaribank.com'], faysal: ['faysalbank.com'], jazzcash: ['jazzcash.com.pk'], easypaisa: ['easypaisa.com.pk'], sadapay: ['sadapay.pk'], nayapay: ['nayapay.com'],
    nadra: ['nadra.gov.pk'], fbr: ['fbr.gov.pk'], bisp: ['bisp.gov.pk'], pakpost: ['pakpost.gov.pk'], daraz: ['daraz.pk'], jazz: ['jazz.com.pk'], telenor: ['telenor.com.pk'],
    zong: ['zong.com.pk'], paypal: ['paypal.com'], google: ['google.com'], gmail: ['google.com', 'gmail.com'], facebook: ['facebook.com', 'fb.com'], instagram: ['instagram.com'],
    whatsapp: ['whatsapp.com', 'whatsapp.net'], microsoft: ['microsoft.com', 'live.com', 'office.com'], outlook: ['live.com', 'office.com', 'outlook.com'], apple: ['apple.com', 'icloud.com'],
    amazon: ['amazon.com'], netflix: ['netflix.com'], binance: ['binance.com'], payoneer: ['payoneer.com'], dhl: ['dhl.com'], tcs: ['tcsexpress.com'], leopards: ['leopardscourier.com']
  };
  const OFFICIAL = new Set([].concat(...Object.values(BRANDS)));
  const SHORTENERS = new Set(['bit.ly', 'tinyurl.com', 't.co', 'goo.gl', 'is.gd', 'cutt.ly', 'rb.gy', 'ow.ly', 'shorturl.at', 'tiny.cc', 'rebrand.ly', 'buff.ly', 's.id', 'v.gd', 'shorte.st']);
  const RISKY_TLDS = new Set(['xyz', 'top', 'tk', 'ml', 'ga', 'cf', 'gq', 'zip', 'mov', 'click', 'country', 'work', 'support', 'icu', 'buzz', 'rest', 'cam', 'monster', 'cyou', 'sbs', 'cfd']);
  const MIXED_TLDS = new Set(['live', 'online', 'site', 'shop', 'info', 'store', 'app']); // many real sites too
  const TWO_PART = new Set(['com.pk', 'gov.pk', 'edu.pk', 'org.pk', 'net.pk', 'web.pk', 'co.uk', 'org.uk', 'ac.uk', 'gov.uk', 'com.au', 'net.au', 'co.in', 'gov.in', 'co.za', 'com.sa', 'gov.sa', 'com.tr', 'com.br', 'co.jp', 'com.cn', 'co.nz', 'com.my', 'com.sg', 'co.ae', 'gov.ae', 'com.qa', 'com.bd', 'com.eg']);
  const WORDS = ['login', 'log-in', 'signin', 'sign-in', 'verify', 'verification', 'secure', 'account', 'update', 'confirm', 'wallet', 'prize', 'reward', 'gift', 'bonus', 'free', 'kyc', 'otp', 'password', 'unlock', 'suspend', 'claim', 'lucky', 'winner'];
  const RISK = { high: 3, medium: 2, low: 1 };

  /** Registrable domain: the part people actually own (hbl.com from www.hbl.com, meezanbank.com.pk). */
  function siteOf(host) {
    const parts = host.split('.').filter(Boolean);
    if (parts.length <= 2) return parts.join('.');
    const last2 = parts.slice(-2).join('.');
    return parts.slice(TWO_PART.has(last2) ? -3 : -2).join('.');
  }

  function distance(a, b) {
    const d = Array.from({ length: a.length + 1 }, (_, i) => [i]);
    for (let j = 1; j <= b.length; j++) d[0][j] = j;
    for (let i = 1; i <= a.length; i++) for (let j = 1; j <= b.length; j++) d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    return d[a.length][b.length];
  }
  const unglyph = s => s.replace(/rn/g, 'm').replace(/vv/g, 'w').replace(/0/g, 'o').replace(/1/g, 'l').replace(/3/g, 'e').replace(/5/g, 's').replace(/@/g, 'a');

  function check(raw, expected) {
    const signs = [];
    const add = (level, text) => signs.push({ level, text });
    let s = raw.trim();
    if (/^(javascript|data|vbscript|file):/i.test(s)) return { site: '—', signs: [{ level: 'high', text: `A "${s.split(':')[0].toLowerCase()}:" link runs code or opens files instead of a web page.` }] };
    const typedScheme = /^[a-z][a-z0-9+.-]*:\/\//i.test(s);
    if (!typedScheme) s = 'https://' + s;
    let u;
    try { u = new URL(s); } catch (e) { L.fail(`"${raw.length > 60 ? raw.slice(0, 57) + '...' : raw}" is not a web address I can read.`); }
    if (u.protocol !== 'http:' && u.protocol !== 'https:') add('high', `It uses ${u.protocol}// instead of a normal web address.`);
    const host = u.hostname.toLowerCase().replace(/\.$/, '');
    if (!host) L.fail(`"${raw}" has no site name in it.`);
    const isIp = /^\d+\.\d+\.\d+\.\d+$/.test(host) || host.startsWith('[');
    const site = isIp ? host : siteOf(host);
    if (u.protocol === 'http:') add('low', 'Not https: anything you type can be read on the way.');
    if (isIp) add('high', 'Uses a bare IP address instead of a site name; real banks and shops never do.');
    if (u.username || u.password) add('high', `Has a "name@" part before the site: the browser ignores "${decodeURIComponent(u.username)}" and actually opens ${host}.`);
    if (/(^|\.)xn--/.test(host)) add('high', 'The site name has disguised letters (xn--), often a look-alike of a real name using letters from other alphabets.');
    if (/[^\x00-\x7f]/.test(raw.split(/[/?#]/)[2] || '')) add('high', 'The site name contains letters that are not plain English letters.');
    if (u.port) add('medium', `Uses an unusual port (:${u.port}).`);
    const official = OFFICIAL.has(site);
    if (!isIp && !official) {
      const tld = site.split('.').pop();
      const hostWords = host.split(/[.-]/);
      const label = site.split('.')[0];
      for (const [brand, domains] of Object.entries(BRANDS)) {
        const inHost = hostWords.includes(brand) || (brand.length >= 5 && host.replace(/[.-]/g, '').includes(brand));
        if (inHost) { add('high', `Mentions ${brand.toUpperCase()} but the real site is ${site}, not ${domains.join(' or ')}.`); break; }
        const officialLabel = domains[0].split('.')[0];
        const lookalike = hostWords.some(w => w !== brand && unglyph(w) === brand) || (officialLabel.length >= 5 && label !== officialLabel && (unglyph(label) === officialLabel || distance(label, officialLabel) === 1));
        if (lookalike) { add('high', `${site} looks like ${domains[0]} with letters swapped for look-alikes.`); break; }
      }
      if (SHORTENERS.has(site)) add('medium', `A short link (${site}): you cannot see where it really goes.`);
      if (RISKY_TLDS.has(tld)) add('medium', `Ends in .${tld}, an ending that is cheap and often used by scam sites.`);
      else if (MIXED_TLDS.has(tld)) add('low', `Ends in .${tld}: used by real shops too, but also by many scam sites.`);
      if (!label.startsWith('xn--') && (label.match(/-/g) || []).length >= 2) add('low', 'Several hyphens in the site name.');
    }
    if (host.split('.').length >= 5) add('medium', `Many parts in the site name (${host.split('.').length}), a way to push the real site out of view.`);
    const path = decodeURIComponentSafe(u.pathname + u.search).toLowerCase();
    if (/\.(apk|exe|scr|bat|msi|cmd|js|vbs|jar)(?:$|[?#])/.test(u.pathname.toLowerCase())) add('high', 'Downloads an app or program file. Never install apps from links in messages.');
    const redirect = /[?&](?:url|u|redirect|redirect_uri|next|dest|destination|target|link|goto)=(https?(?::|%3a)[^&]+)/i.exec(u.search);
    if (redirect) { const to = safeHost(decodeURIComponentSafe(redirect[1])); if (to && siteOf(to) !== site) add('medium', `Passes you on to another site: ${siteOf(to)}.`); }
    if (!official) {
      const brandInPath = Object.keys(BRANDS).find(b => new RegExp(`(^|[^a-z])${b}([^a-z]|$)`).test(path));
      if (brandInPath && !signs.some(x => /^Mentions/.test(x.text))) add('medium', `Mentions ${brandInPath.toUpperCase()} in the page address, but the site is ${site}.`);
      const found = WORDS.filter(w => (host + ' ' + path).includes(w));
      if (found.length) add('low', `Uses bait words: ${found.slice(0, 4).join(', ')}.`);
    }
    if (raw.length > 120) add('low', `Very long (${raw.length} characters), which hides the real site.`);
    if (expected && site !== expected && !host.endsWith('.' + expected) && host !== expected) add('high', `Not the site you expected (${expected}).`);
    return { site, signs };
  }
  function decodeURIComponentSafe(s) { try { return decodeURIComponent(s); } catch (e) { return s; } }
  function safeHost(s) { try { return new URL(s).hostname.toLowerCase(); } catch (e) { return ''; } }

  function verdict(signs) {
    const pts = L.sum(signs.map(x => RISK[x.level]));
    if (signs.some(x => x.level === 'high')) return 'Dangerous';
    if (pts >= 3 || signs.filter(x => x.level === 'medium').length >= 1) return 'Suspicious';
    if (pts) return 'Some caution';
    return 'No warning signs';
  }

  const spec = {
    inputs: [
      { id: 'links', label: 'Links to check (one per line)', type: 'textarea', rows: 6, wide: true,
        value: 'https://www.hbl.com/personal\nhttp://hbl.com.verify-account.xyz/login\nhttps://bit.ly/3xYzAbc\nhttps://paypa1.com/signin' },
      { id: 'expected', label: 'Site you expected (optional, like hbl.com)', type: 'text', value: '' },
      { id: 'details', label: 'List every sign (not only the worst)', type: 'checkbox', value: true }
    ],
    compute(v) {
      const lines = L.lines(v.links).map(s => s.trim()).filter(Boolean);
      if (!lines.length) L.fail('Paste at least one link.');
      if (lines.length > 100) L.fail('Check at most 100 links at a time.');
      let expected = String(v.expected || '').trim().toLowerCase().replace(/^https?:\/\//, '').replace(/\/.*$/, '').replace(/^www\./, '');
      if (expected && !/^[a-z0-9-]+(\.[a-z0-9-]+)+$/.test(expected)) L.fail('Write the expected site as a plain name like hbl.com or jazzcash.com.pk.');
      if (expected) expected = siteOf(expected);
      const all = v.details === true || v.details === 'true' || v.details === 'on';
      const results = lines.map(l => Object.assign({ link: l }, check(l, expected)));
      const counts = {};
      for (const r of results) { r.verdict = verdict(r.signs); counts[r.verdict] = (counts[r.verdict] || 0) + 1; }
      const order = ['Dangerous', 'Suspicious', 'Some caution', 'No warning signs'];
      const items = results.length === 1
        ? [{ label: 'Verdict', value: results[0].verdict, highlight: true }, { label: 'Real site', value: results[0].site }, { label: 'Signs found', value: String(results[0].signs.length) }]
        : order.filter(k => counts[k]).map((k, i) => ({ label: k, value: `${counts[k]} of ${results.length} link${results.length === 1 ? '' : 's'}`, highlight: i === 0 }));
      if (results.length > 1) items.push({ label: 'Links checked', value: String(results.length) });
      const shortLink = l => (l.length > 70 ? l.slice(0, 67) + '...' : l);
      return {
        items,
        table: { caption: 'Each link', columns: ['Link', 'Real site', 'Verdict', 'Signs'],
          rows: results.map(r => {
            const sorted = r.signs.slice().sort((a, b) => RISK[b.level] - RISK[a.level]);
            const shown = all ? sorted : sorted.slice(0, 1);
            return [shortLink(r.link), r.site, r.verdict, shown.length ? shown.map(x => `[${x.level}] ${x.text}`).join(' ') : '—'];
          }) },
        note: 'These are warning signs only: the links are not opened, and a link with no signs can still be a scam. When in doubt, type the bank\u2019s address yourself or call its helpline from the back of your card.'
      };
    }
  };
  return { meta, spec, check, siteOf, verdict };
});
