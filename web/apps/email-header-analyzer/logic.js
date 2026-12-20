(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'email-header-analyzer', name: 'Email Header Analyzer', tagline: 'Read routing and auth results of an email header',
    features: ['Each server hop in the order the mail travelled, with the delay at each step', 'SPF, DKIM and DMARC results as your mail server recorded them',
      'Checks that the From domain lines up with the signing and sending domains', 'Warns when Reply-To or the display name points somewhere else', 'Times shown as written, in UTC or in Pakistan time'] };

  const MONTHS = { jan: 0, feb: 1, mar: 2, apr: 3, may: 4, jun: 5, jul: 6, aug: 7, sep: 8, oct: 9, nov: 10, dec: 11 };
  const ZONES = { ut: 0, utc: 0, gmt: 0, z: 0, est: -300, edt: -240, cst: -360, cdt: -300, mst: -420, mdt: -360, pst: -480, pdt: -420 };
  const SHOW = { written: 'As written in the header', utc: 'UTC', pkt: 'Pakistan time (UTC+5)' };
  const TWO_PART = new Set(['com.pk', 'gov.pk', 'edu.pk', 'org.pk', 'net.pk', 'co.uk', 'org.uk', 'ac.uk', 'com.au', 'co.in', 'co.za', 'com.sa', 'co.ae', 'com.tr', 'co.jp', 'com.br']);
  const FREE = new Set(['gmail.com', 'googlemail.com', 'yahoo.com', 'hotmail.com', 'outlook.com', 'live.com', 'icloud.com', 'aol.com', 'proton.me', 'protonmail.com', 'yandex.com', 'gmx.com', 'mail.com']);

  /** Organisational domain (mail.shop.com.pk -> shop.com.pk) for DMARC-style relaxed alignment. */
  function orgDomain(d) {
    const p = String(d || '').toLowerCase().replace(/\.$/, '').split('.').filter(Boolean);
    if (p.length <= 2) return p.join('.');
    return p.slice(TWO_PART.has(p.slice(-2).join('.')) ? -3 : -2).join('.');
  }

  /** Header text -> [{ name, value }] in order, with folded lines joined. */
  function parseHeaders(text) {
    const out = [];
    for (const raw of L.lines(text)) {
      if (!raw.trim()) { if (out.length) break; else continue; } // a blank line ends the header (the body follows)
      if (!out.length && /^From \S/.test(raw)) continue; // mbox separator line ("From - Wed ...") saved by some mail programs
      if (/^[ \t]/.test(raw)) {
        if (!out.length) L.fail('The header starts with an indented line. Paste it from the first line (usually Delivered-To or Received).');
        out[out.length - 1].value += ' ' + raw.trim();
        continue;
      }
      const m = /^([!-9;-~]+):\s?(.*)$/.exec(raw);
      if (!m) L.fail(`This line is not a header field: "${raw.length > 60 ? raw.slice(0, 57) + '...' : raw}". Paste only the header part.`);
      out.push({ name: m[1], value: m[2].trim() });
    }
    return out;
  }

  /** RFC 5322 date -> { ms, offset (minutes) } or null. */
  function parseDate(s) {
    const t = String(s || '').replace(/\([^)]*\)/g, ' ').replace(/\s+/g, ' ').trim();
    const m = /^(?:[A-Za-z]{3},?\s*)?(\d{1,2})\s+([A-Za-z]{3})[a-z]*\s+(\d{2,4})\s+(\d{1,2}):(\d{2})(?::(\d{2}))?(?:\.\d+)?\s*([+-]\d{4}|[A-Za-z]{1,3})?$/.exec(t);
    if (!m || !L.hasOwn(MONTHS, m[2].toLowerCase())) return null;
    let y = Number(m[3]); if (m[3].length === 2) y += y < 50 ? 2000 : 1900;
    const d = Number(m[1]), h = Number(m[4]), mi = Number(m[5]), sec = Number(m[6] || 0);
    if (d < 1 || d > 31 || h > 23 || mi > 59 || sec > 60) return null;
    let off = 0;
    if (m[7]) {
      if (/^[+-]\d{4}$/.test(m[7])) { off = (Number(m[7].slice(1, 3)) * 60 + Number(m[7].slice(3))) * (m[7][0] === '-' ? -1 : 1); }
      else if (L.hasOwn(ZONES, m[7].toLowerCase())) off = ZONES[m[7].toLowerCase()];
      else return null;
    }
    const local = L.utcDate(y, MONTHS[m[2].toLowerCase()], d).getTime() + ((h * 60 + mi) * 60 + sec) * 1000;
    return { ms: local - off * 60000, offset: off };
  }

  function parseReceived(v) {
    const semi = v.lastIndexOf(';');
    const body = semi >= 0 ? v.slice(0, semi) : v;
    const word = re => { const m = re.exec(body); return m ? m[1] : ''; };
    return {
      from: word(/\bfrom\s+(.+?)(?=\s+(?:by|with|id|for|via)\b|$)/i), by: word(/\bby\s+(\S+)/i), with: word(/\bwith\s+(\S+)/i),
      date: semi >= 0 ? parseDate(v.slice(semi + 1)) : null, raw: v
    };
  }

  const addrOf = v => { const m = /<([^<>@\s]+@[^<>\s]+)>/.exec(v) || /([^\s<>"]+@[^\s<>",;]+)/.exec(v); return m ? m[1].toLowerCase() : ''; };
  const domainOf = a => (a.split('@')[1] || '').replace(/[>\]]+$/, '');
  const result = (text, key) => { const m = new RegExp(`\\b${key}=([a-z]+)`, 'i').exec(text || ''); return m ? m[1].toLowerCase() : ''; };

  function pad(n) { return String(n).padStart(2, '0'); }
  function showTime(d, mode) {
    const off = mode === 'utc' ? 0 : mode === 'pkt' ? 300 : d.offset;
    const t = new Date(d.ms + off * 60000);
    const z = mode === 'utc' ? 'UTC' : mode === 'pkt' ? 'PKT' : (off < 0 ? '-' : '+') + pad(Math.floor(Math.abs(off) / 60)) + pad(Math.abs(off) % 60);
    return `${L.formatDate(t)} ${pad(t.getUTCHours())}:${pad(t.getUTCMinutes())}:${pad(t.getUTCSeconds())} ${z}`;
  }
  function gap(sec) {
    const a = Math.abs(sec);
    const txt = a < 60 ? `${a} s` : a < 3600 ? `${Math.floor(a / 60)} min ${a % 60} s` : a < 86400 ? `${Math.floor(a / 3600)} h ${Math.floor(a % 3600 / 60)} min` : `${Math.floor(a / 86400)} d ${Math.floor(a % 86400 / 3600)} h`;
    return sec < 0 ? `−${txt} (clocks disagree)` : txt;
  }

  const SAMPLE = [
    'Delivered-To: ali@example.pk',
    'Return-Path: <bounce-4471@mail.example-shop.com>',
    'Received: from mx.example.pk (mx.example.pk [203.0.113.5])',
    '        by inbox.example.pk with ESMTPS id abc123',
    '        for <ali@example.pk>; Wed, 15 Dec 2027 10:02:07 +0500',
    'Received: from out.mail.example-shop.com (out.mail.example-shop.com [198.51.100.20])',
    '        by mx.example.pk with ESMTPS id def456',
    '        for <ali@example.pk>; Wed, 15 Dec 2027 10:01:55 +0500',
    'Received: from app-server-3 (unknown [10.0.0.3])',
    '        by out.mail.example-shop.com with ESMTP id ghi789;',
    '        Wed, 15 Dec 2027 05:01:50 +0000',
    'Authentication-Results: mx.example.pk;',
    '       dkim=pass header.d=example-shop.com header.s=s1;',
    '       spf=pass (sender IP is 198.51.100.20) smtp.mailfrom=mail.example-shop.com;',
    '       dmarc=pass (p=REJECT) header.from=example-shop.com',
    'DKIM-Signature: v=1; a=rsa-sha256; d=example-shop.com; s=s1; h=from:to:subject:date; bh=abc=; b=xyz=',
    'From: Example Shop <orders@example-shop.com>',
    'Reply-To: support@example-shop.com',
    'To: ali@example.pk',
    'Subject: Your order #4471 has shipped',
    'Date: Wed, 15 Dec 2027 10:01:48 +0500',
    'Message-ID: <20271215050148.4471@example-shop.com>'].join('\n');

  const spec = {
    inputs: [
      { id: 'header', label: 'Full email header (Gmail: \u22ee > Show original; Outlook: File > Properties)', type: 'textarea', rows: 12, wide: true, value: SAMPLE },
      { id: 'show', label: 'Show times', type: 'select', value: 'written', options: Object.keys(SHOW).map(k => ({ value: k, label: SHOW[k] })) },
      { id: 'expected', label: 'Domain you expect the mail from (optional)', type: 'text', value: '' }
    ],
    compute(v) {
      const text = String(v.header || '');
      if (!text.trim()) L.fail('Paste the full header of an email.');
      if (text.length > 500000) L.fail('That is too long for a header. Paste only the header part, not attachments.');
      L.choice(SHOW, v.show, 'way to show times');
      const expected = String(v.expected || '').trim().toLowerCase().replace(/^@/, '');
      if (expected && !/^[a-z0-9-]+(\.[a-z0-9-]+)+$/.test(expected)) L.fail('Write the expected domain like example.com or hbl.com.');
      const h = parseHeaders(text);
      const get = name => h.filter(x => x.name.toLowerCase() === name);
      const first = name => (get(name)[0] || {}).value || '';
      const recv = get('received').map(x => parseReceived(x.value)).reverse(); // oldest first
      if (!recv.length) L.fail('No "Received:" lines found. Paste the full original header, not just From/To/Subject.');
      const fromV = first('from'), fromAddr = addrOf(fromV), fromDom = domainOf(fromAddr);
      if (!fromAddr) L.fail('The header has no From address I can read.');
      const replyAddr = addrOf(first('reply-to')), retAddr = addrOf(first('return-path'));
      const auth = first('authentication-results') || first('arc-authentication-results');
      const spf = result(auth, 'spf') || (/^\s*(pass|fail|softfail|neutral|none|temperror|permerror)\b/i.exec(first('received-spf')) || [])[1] || '';
      const dkim = result(auth, 'dkim'), dmarc = result(auth, 'dmarc');
      const dkimDomains = [...new Set(get('dkim-signature').map(x => ((/\bd=([^;\s]+)/i.exec(x.value) || [])[1] || '').toLowerCase()).filter(Boolean))];
      const mailFrom = ((/smtp\.mailfrom=(?:[^;\s]*@)?([^;\s]+)/i.exec(auth) || [])[1] || domainOf(retAddr)).toLowerCase();
      const org = orgDomain(fromDom);
      const warnings = [];
      for (const [name, r] of [['SPF', spf], ['DKIM', dkim], ['DMARC', dmarc]]) if (r && r !== 'pass') warnings.push(`${name} result is "${r}".`);
      if (!auth) warnings.push('No Authentication-Results line: the receiving server did not record SPF/DKIM/DMARC (or it was cut off).');
      if (replyAddr && orgDomain(domainOf(replyAddr)) !== org) warnings.push(`Replies go to ${replyAddr}, not to ${fromDom}. A classic sign of a scam.`);
      const display = fromV.replace(/<[^>]*>/, '').replace(/"/g, '').trim();
      const shown = /([a-z0-9.-]+\.[a-z]{2,})/i.exec(display.replace(fromAddr, ''));
      if (shown && orgDomain(shown[1].replace(/^.*@/, '')) !== org) warnings.push(`The display name shows "${shown[1]}" but the mail is really from ${fromDom}.`);
      if (FREE.has(fromDom) && /bank|support|official|team|service|payment|account|security/i.test(display)) warnings.push(`"${display}" writes from a free ${fromDom} address; real companies use their own domain.`);
      if (expected && org !== orgDomain(expected)) warnings.push(`From ${fromDom}, not ${expected} as you expected.`);
      const dkimAligned = dkimDomains.some(d => orgDomain(d) === org), spfAligned = mailFrom && orgDomain(mailFrom) === org;
      if (dkimDomains.length && !dkimAligned) warnings.push(`Signed by ${dkimDomains.join(', ')}, not by ${org}.`);
      const hops = recv.map((r, i) => {
        const prev = i > 0 ? recv[i - 1].date : null;
        return [i + 1, r.from || '—', r.by || '—', r.with || '—', r.date ? showTime(r.date, v.show) : 'no readable time', r.date && prev ? gap(Math.round((r.date.ms - prev.ms) / 1000)) : '—'];
      });
      const dated = recv.filter(r => r.date);
      const sent = parseDate(first('date'));
      const startMs = sent ? sent.ms : dated.length ? dated[0].date.ms : null;
      const total = dated.length && startMs !== null ? Math.round((dated[dated.length - 1].date.ms - startMs) / 1000) : null;
      const word = r => (r ? r.toUpperCase() : 'not recorded');
      return {
        items: [
          { label: 'Verdict', value: warnings.length ? `${warnings.length} warning${warnings.length === 1 ? '' : 's'}: ${warnings.join(' ')}` : 'No warning signs: authentication passed and the domains line up', highlight: true },
          { label: 'From', value: fromV },
          { label: 'SPF / DKIM / DMARC', value: `${word(spf)} / ${word(dkim)} / ${word(dmarc)}` },
          { label: 'Domains', value: `From ${fromDom}; signed by ${dkimDomains.join(', ') || 'nobody'}${dkimDomains.length ? (dkimAligned ? ' (matches)' : ' (does not match)') : ''}; sent via ${mailFrom || 'unknown'}${mailFrom ? (spfAligned ? ' (matches)' : ' (different)') : ''}` },
          { label: 'Delivery time', value: total === null ? 'not readable' : `${gap(total)} over ${recv.length} hop${recv.length === 1 ? '' : 's'}${sent ? ' since the Date line' : ''}` },
          { label: 'Sent', value: sent ? showTime(sent, v.show) : 'no readable Date line' }
        ],
        table: { caption: 'Hops, oldest first (the bottom Received line is the first hop)', columns: ['Hop', 'From', 'By', 'With', 'Time', 'Delay'], rows: hops },
        note: 'Authentication results are what the receiving server wrote; anything below its own lines could have been forged by the sender. A pass proves which domain sent the mail, not that the sender is honest.'
      };
    }
  };
  return { meta, spec, parseHeaders, parseDate, parseReceived, orgDomain };
});
