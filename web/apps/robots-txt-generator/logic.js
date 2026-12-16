(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'robots-txt-generator', name: 'Robots.txt Generator', tagline: 'Create a robots.txt with allow and disallow rules',
    features: ['Rules grouped by crawler (User-agent)', 'Googlebot-Image and other sub-crawlers fall back to their main crawler\'s rules', 'Wildcards * and end-of-URL $', 'Sitemap lines and optional Crawl-delay', 'Test a URL: see which rule wins, the way Google decides (longest match, Allow wins ties)'] };

  function cleanAgent(a, i) {
    const s = String(a || '').trim() || '*';
    if (s !== '*' && !/^[A-Za-z0-9_.-]+$/.test(s)) L.fail(`Row ${i + 1}: a crawler name has only letters, digits, - _ and . (for example Googlebot), or * for all crawlers.`);
    return s;
  }
  function cleanPath(p, i) {
    const s = String(p || '').trim();
    if (s === '') return '';
    if (/\s/.test(s)) L.fail(`Row ${i + 1}: a path cannot contain spaces. Use %20 instead.`);
    if (s.includes('#')) L.fail(`Row ${i + 1}: "#" starts a comment in robots.txt, so it cannot be part of a path.`);
    if (s[0] !== '/' && s[0] !== '*') L.fail(`Row ${i + 1}: a path must start with / (for example /admin/).`);
    // Non-English characters must be percent-encoded (UTF-8), as crawlers compare encoded URLs.
    return s.replace(/[^\x21-\x7e]/gu, c => encodeURIComponent(c));
  }

  /** L.num, but refuses 0x/0b/0o forms and other non-decimal text. */
  function plainNum(s, label, o) {
    if (!/^[-+]?(\d+\.?\d*|\.\d+)$/.test(String(s).trim().replace(/,/g, ''))) L.fail(`Enter a valid number for ${label}.`);
    return L.num(s, label, o);
  }

  /** Validated rules: [{agent, allow, path}] in the order typed. Blank rows are skipped. */
  function parseRules(rows) {
    const out = [];
    (rows || []).forEach((r, i) => {
      const agentRaw = String(r.agent || '').trim(), pathRaw = String(r.path || '').trim();
      if (!agentRaw && !pathRaw) return;
      const type = String(r.type || 'Disallow');
      if (type !== 'Allow' && type !== 'Disallow') L.fail(`Row ${i + 1}: choose Allow or Disallow.`);
      const path = cleanPath(pathRaw, i);
      if (type === 'Allow' && path === '') L.fail(`Row ${i + 1}: an Allow rule needs a path.`);
      out.push({ agent: cleanAgent(agentRaw, i), allow: type === 'Allow', path });
    });
    return out;
  }

  /** robots.txt text: one group per crawler, in first-seen order. */
  function build(rules, sitemaps, crawlDelay) {
    const groups = [];
    for (const r of rules) {
      let g = groups.find(x => x.agent.toLowerCase() === r.agent.toLowerCase());
      if (!g) { g = { agent: r.agent, rules: [] }; groups.push(g); }
      g.rules.push(r);
    }
    if (!groups.length) groups.push({ agent: '*', rules: [{ allow: false, path: '' }] });
    const blocks = groups.map(g => ['User-agent: ' + g.agent].concat(crawlDelay ? ['Crawl-delay: ' + crawlDelay] : [], g.rules.map(r => (r.allow ? 'Allow: ' : 'Disallow: ') + r.path).map(s => s.trimEnd())).join('\n'));
    const tail = sitemaps.length ? '\n\n' + sitemaps.map(s => 'Sitemap: ' + s).join('\n') : '';
    return { text: blocks.join('\n\n') + tail + '\n', groups };
  }

  function patternMatches(pattern, path) {
    const anchored = pattern.endsWith('$');
    const body = anchored ? pattern.slice(0, -1) : pattern;
    const re = new RegExp('^' + body.split('*').map(p => p.replace(/[.+?^${}()|[\]\\]/g, '\\$&')).join('.*') + (anchored ? '$' : ''));
    return re.test(path);
  }

  /** Is `path` allowed for `agent`? Google/RFC 9309: the crawler's own group (else *), longest matching rule wins, Allow wins a tie. */
  function decide(rules, agent, rawPath) {
    let path = String(rawPath || '').trim();
    if (/^https?:\/\//i.test(path)) {
      let u; try { u = new URL(path); } catch (e) { L.fail('The test address is not a valid URL.'); }
      path = u.pathname + u.search;
    }
    if (!path.startsWith('/')) L.fail('The test path must start with / (or paste a full https:// address).');
    path = path.replace(/[^\x21-\x7e]/gu, c => encodeURIComponent(c));
    const token = String(agent || '').trim().split('/')[0].toLowerCase() || '*';
    if (path === '/robots.txt') return { allowed: true, why: '/robots.txt itself is always readable', group: token };
    // the crawler's own group; Google's sub-crawlers (Googlebot-Image) fall back to the main one (Googlebot)
    let mine = rules.filter(r => r.agent.toLowerCase() === token && token !== '*');
    if (!mine.length && token.includes('-')) { const main = token.split('-')[0]; mine = rules.filter(r => r.agent.toLowerCase() === main); }
    let group = mine.length ? mine[0].agent : '*';
    if (!mine.length) mine = rules.filter(r => r.agent === '*');
    let best = null;
    for (const r of mine) {
      if (r.path === '' || !patternMatches(r.path, path)) continue;
      if (!best || r.path.length > best.path.length || (r.path.length === best.path.length && r.allow && !best.allow)) best = r;
    }
    if (!best) return { allowed: true, why: mine.length ? 'no rule matches this path' : 'no rules apply to this crawler', group };
    return { allowed: best.allow, why: (best.allow ? 'Allow: ' : 'Disallow: ') + best.path, group };
  }

  const spec = {
    inputs: [
      { id: 'rules', label: 'Rules', type: 'rows', rowName: 'rule', columns: [
        { id: 'agent', label: 'Crawler (* = all)', placeholder: '*' },
        { id: 'type', label: 'Rule', type: 'select', options: ['Disallow', 'Allow'], value: 'Disallow' },
        { id: 'path', label: 'Path', placeholder: '/admin/' }],
        value: [{ agent: '*', type: 'Disallow', path: '/admin/' }, { agent: '*', type: 'Allow', path: '/admin/public/' }, { agent: '*', type: 'Disallow', path: '/*.pdf$' }, { agent: 'GPTBot', type: 'Disallow', path: '/' }] },
      { id: 'sitemaps', label: 'Sitemap URLs (one per line, optional)', type: 'textarea', rows: 2, value: 'https://www.example.com/sitemap.xml' },
      { id: 'delay', label: 'Crawl-delay in seconds (optional; Google ignores it)', type: 'number', value: '' },
      { id: 'testPath', label: 'Test a path or URL', type: 'text', value: '/admin/public/prices' },
      { id: 'testAgent', label: 'Test as crawler', type: 'text', value: 'Googlebot' }
    ],
    compute(v) {
      const rules = parseRules(v.rules);
      const sitemaps = L.lines(v.sitemaps).map(s => s.trim()).filter(Boolean).map(s => {
        let u; try { u = new URL(s); } catch (e) { L.fail(`"${s}" is not a full sitemap address. Use https://…`); }
        if (u.protocol !== 'https:' && u.protocol !== 'http:') L.fail(`"${s}" must start with https:// or http://.`);
        return u.href;
      });
      const delayRaw = String(v.delay === undefined ? '' : v.delay).trim();
      const delay = delayRaw === '' ? 0 : plainNum(delayRaw, 'Crawl-delay', { positive: true, max: 3600 });
      const out = build(rules, sitemaps, delay ? L.fmtSmart(delay, 2).replace(/,/g, '') : '');
      const items = [{ label: 'Crawler groups', value: String(out.groups.length) }, { label: 'Rules', value: String(rules.length) }, { label: 'Sitemaps', value: String(sitemaps.length) }];
      const tp = String(v.testPath || '').trim();
      if (tp) {
        const d = decide(rules, v.testAgent, tp);
        items.unshift({ label: `${String(v.testAgent || '').trim() || '*'} → ${tp}`, value: (d.allowed ? 'Allowed' : 'Blocked') + ' (' + d.why + ')', highlight: true });
      }
      const bytes = new TextEncoder().encode(out.text).length;
      return { items, highlightFirst: !!tp, text: out.text, filename: 'robots.txt',
        note: (rules.length ? '' : 'No rules: every crawler may read everything. ') + (bytes > 512000 ? 'Warning: Google reads only the first 500 KiB of robots.txt. ' : '') +
          'Upload as /robots.txt at the root of the site. robots.txt asks polite crawlers to stay out; it does not hide or protect pages.' };
    }
  };
  return { meta, spec, parseRules, build, decide, patternMatches };
});
