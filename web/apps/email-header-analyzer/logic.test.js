const test = require('node:test');
const assert = require('node:assert/strict');
const app = require('./logic.js');
const defaults = () => Object.fromEntries(app.spec.inputs.map(i => [i.id, i.value]));

test('sample header by hand: hops 05:01:50 UTC, 10:01:55 +0500 (5 s later), 10:02:07 +0500 (12 s later); 19 s since the Date line 10:01:48 +0500', () => {
  const r = app.spec.compute(defaults());
  assert.equal(r.items[0].value, 'No warning signs: authentication passed and the domains line up');
  assert.equal(r.items[2].value, 'PASS / PASS / PASS');
  assert.equal(r.items[4].value, '19 s over 3 hops since the Date line');
  assert.deepEqual(r.table.rows.map(x => [x[2], x[5]]), [['out.mail.example-shop.com', '—'], ['mx.example.pk', '5 s'], ['inbox.example.pk', '12 s']]);
  const pk = app.spec.compute(Object.assign(defaults(), { show: 'pkt' }));
  assert.equal(pk.table.rows[0][4], '2027-12-15 10:01:50 PKT'); // 05:01:50 UTC + 5 h
});

test('dates: numeric offsets, old US zone names, two-digit years and comments', () => {
  assert.equal(new Date(app.parseDate('Wed, 15 Dec 2027 10:01:48 +0500').ms).toISOString(), '2027-12-15T05:01:48.000Z');
  assert.equal(new Date(app.parseDate('15 Dec 27 10:00 EST').ms).toISOString(), '2027-12-15T15:00:00.000Z');
  assert.equal(new Date(app.parseDate('Thu, 1 Jan 2026 00:00:00 -0000 (UTC)').ms).toISOString(), '2026-01-01T00:00:00.000Z');
  assert.equal(new Date(app.parseDate('Mon, 3 Mar 2025 23:30:00 -0330').ms).toISOString(), '2025-03-04T03:00:00.000Z');
  assert.equal(app.parseDate('yesterday at noon'), null);
  assert.equal(app.orgDomain('mail.shop.com.pk'), 'shop.com.pk');
  assert.deepEqual(app.parseHeaders('From - Wed Dec 15 10:02:07 2027\nSubject: Hi\n there\n\nBody text: ignored').map(x => [x.name, x.value]), [['Subject', 'Hi there']]);
});

test('a fake bank mail: free address, Reply-To elsewhere, failed DMARC, hops out of order', () => {
  const header = [
    'Received: from mx.example.pk by inbox.example.pk; Wed, 15 Dec 2027 09:59:00 +0500',
    'Received: from sender.example by mx.example.pk; Wed, 15 Dec 2027 10:00:00 +0500',
    'Authentication-Results: mx.example.pk; spf=softfail smtp.mailfrom=gmail.com; dkim=none; dmarc=fail header.from=gmail.com',
    'From: "HBL Support service@hbl.com" <hbl.alerts.pk@gmail.com>',
    'Reply-To: <claims@prize-desk.top>',
    'Subject: Account blocked',
    'Date: Wed, 15 Dec 2027 09:58:00 +0500'].join('\n');
  const r = app.spec.compute({ header, show: 'written', expected: 'hbl.com' });
  const verdict = r.items[0].value;
  assert.match(verdict, /^7 warnings/);
  for (const bit of [/SPF result is "softfail"/, /DKIM result is "none"/, /DMARC result is "fail"/, /Replies go to claims@prize-desk.top/, /display name shows "service@hbl.com"|display name shows "hbl.com"/, /free gmail.com address/, /not hbl.com as you expected/]) assert.match(verdict, bit);
  assert.equal(r.table.rows[1][5], '−1 min 0 s (clocks disagree)');
});

test('bad input is refused with a friendly message', () => {
  assert.throws(() => app.spec.compute({ header: '', show: 'utc', expected: '' }), /Paste the full header/);
  assert.throws(() => app.spec.compute({ header: 'From: a@b.com\nSubject: hi', show: 'utc', expected: '' }), /No "Received:" lines/);
  assert.throws(() => app.spec.compute({ header: 'Hello there, this is the body', show: 'utc', expected: '' }), /not a header field/);
  assert.throws(() => app.spec.compute({ header: '   folded first', show: 'utc', expected: '' }), /indented line/);
  assert.throws(() => app.spec.compute({ header: 'Received: x; Wed, 15 Dec 2027 10:00:00 +0500\nFrom: nobody', show: 'utc', expected: '' }), /no From address/);
  assert.throws(() => app.spec.compute(Object.assign(defaults(), { show: 'mars' })), /Choose a valid way to show times/);
  assert.throws(() => app.spec.compute(Object.assign(defaults(), { expected: 'my bank' })), /expected domain/);
});
