(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'data-breach-hygiene-checklist', name: 'Data Breach Hygiene Checklist', tagline: 'Steps after an account leak',
    features: ['Step-by-step plan built from which account leaked and what was in the leak (password, phone, CNIC, card...)',
      'Ordered by urgency: what to do now, today and this week', 'Covers reused passwords, sign-out of other devices, 2-step verification and email forwarding rules',
      'Pakistan steps: check SIMs on your CNIC by SMS to 668, block cards through your bank, report fraud to the national cybercrime agency',
      'Tick off steps by number and see what is left'] };

  const ACCOUNTS = { email: 'Email (Gmail, Outlook, Yahoo)', social: 'Social media (Facebook, Instagram, TikTok, X)', whatsapp: 'WhatsApp or Telegram',
    money: 'Bank, card or wallet (JazzCash, Easypaisa, bank app)', shop: 'Shopping, food or other website', work: 'Work or office account' };
  const WHEN = ['Now', 'Today', 'This week'];
  const on = x => x === true || x === 'true' || x === 'on';

  /** The plan as [whenIndex, step, how] in a sensible order; `o` holds the validated answers. */
  function plan(o) {
    const s = [];
    const add = (w, step, how) => s.push([w, step, how]);
    if (o.account === 'work') add(0, 'Tell your IT or security team', 'Before anything else: they may need to lock the account, check other staff and keep logs.');
    if (o.misuse && o.account === 'money') add(0, 'Call your bank or wallet helpline and block the account or card', 'Use the number on the back of your card or inside the official app, never a number from an SMS or call you received.');
    if (o.card) add(0, 'Block the card and ask for a new card number', 'In your bank app or by calling the number on the back of the card. A new number stops the leaked one being used.');
    if (o.password) add(0, 'Change this account\u2019s password', 'Use a new, long password you have never used anywhere, for example 4 random words. If you cannot sign in, use the site\u2019s account recovery page.');
    if (o.password || o.misuse) add(0, 'Sign out of every other device and session', 'Look for "Where you\u2019re logged in", "Your devices" or "Linked devices" in the security settings and remove anything you do not recognise.');
    if (o.reused) add(0, 'Change the password on every other account that used the same or a similar one', 'Start with your email and money accounts: whoever has the leaked password will try it everywhere.');
    if (o.account === 'email') {
      add(1, 'Check the recovery phone number and recovery email', 'They must be yours; an attacker who changes them can take the account back later.');
      add(1, 'Check mail forwarding rules and filters', 'Attackers add a rule that forwards or deletes mail so they keep reading it. Delete any rule you did not make.');
    }
    if (o.account === 'whatsapp') add(0, 'Turn on the two-step verification PIN', 'WhatsApp: Settings > Account > Two-step verification. Never share the 6-digit registration code sent by SMS with anyone.');
    if (o.account === 'social' || o.account === 'whatsapp') add(1, 'Warn your friends and family', 'Ask them to ignore any message from your account asking for money, codes or links until you confirm by a call.');
    if (o.account === 'social' || o.account === 'email') add(1, 'Remove apps and websites you do not use from the account', 'Connected apps keep access even after a password change.');
    if (o.twofa) add(1, 'Check the 2-step verification phone or app is still yours', 'Then save a fresh set of backup codes somewhere safe and offline.');
    else add(1, 'Turn on 2-step verification', 'An authenticator app is safer than SMS codes. With it, a leaked password alone is not enough to get in.');
    if (o.account === 'money' || o.card) add(1, 'Read your last 3 months of statements', 'Report every payment you did not make to the bank in writing (email or complaint form) and keep the complaint number.');
    if (o.account === 'shop') add(1, 'Remove saved cards and addresses from the site', 'Pay as a guest or with cash on delivery until you trust the site again.');
    if (o.cnic) {
      add(1, 'Check which SIMs are registered on your CNIC', 'SMS your 13-digit CNIC number, without dashes, to 668 (PTA). Block any SIM you do not own at that network\u2019s franchise, which verifies by fingerprint.');
      add(2, 'Watch for loans or accounts opened in your name', 'You can request your own credit report (eCIB) from the State Bank of Pakistan to spot loans you did not take.');
    }
    if (o.phone || o.cnic) add(1, 'Expect scam calls and SMS', 'Fraudsters use leaked details to pose as your bank, a courier, BISP or a prize scheme. No real bank asks for your PIN, password or one-time code.');
    if (o.address) add(2, 'Change security questions that use your birth date, mother\u2019s name or address', 'Use answers that cannot be found in the leak or online.');
    if (o.misuse) add(1, 'Report the fraud or hacking', 'To the national cybercrime agency (NCCIA, formerly the FIA Cyber Crime Wing) with screenshots, dates and transaction IDs. Keep copies.');
    if (o.email && o.account !== 'email') add(2, 'Be extra careful with emails about this leak', 'Phishing emails often mention a real breach to look genuine. Go to the site yourself instead of clicking links.');
    add(2, 'Start using a password manager', 'It creates and remembers a different strong password for every account, so one leak never opens the others.');
    return s.map((x, i) => [x[0], i, x[1], x[2]]).sort((a, b) => a[0] - b[0] || a[1] - b[1]).map(x => ({ when: WHEN[x[0]], step: x[2], how: x[3] }));
  }

  /** "1, 3-5" -> Set of step numbers, each 1..max. */
  function ticked(text, max) {
    const out = new Set();
    for (const part of String(text || '').split(/[,\s]+/).filter(Boolean)) {
      const m = /^(\d+)(?:-(\d+))?$/.exec(part);
      if (!m) L.fail(`"${part}" is not a step number. Type numbers from the list, like 1, 2, 5-7.`);
      const a = L.num(m[1], 'step number', { integer: true, min: 1 }), b = m[2] ? L.num(m[2], 'step number', { integer: true, min: 1 }) : a;
      if (b < a) L.fail(`"${part}": write the smaller number first, like 5-7.`);
      if (b > max) L.fail(`The plan has only ${max} steps, so there is no step ${b}.`);
      for (let i = a; i <= b; i++) out.add(i);
    }
    return out;
  }

  const spec = {
    inputs: [
      { id: 'account', label: 'Which account leaked or was hacked', type: 'select', value: 'email', options: Object.keys(ACCOUNTS).map(k => ({ value: k, label: ACCOUNTS[k] })) },
      { id: 'password', label: 'The password leaked', type: 'checkbox', value: true },
      { id: 'reused', label: 'I used the same or a similar password elsewhere', type: 'checkbox', value: true },
      { id: 'twofa', label: '2-step verification was already on', type: 'checkbox', value: false },
      { id: 'misuse', label: 'I see signs of misuse (unknown logins, messages or payments)', type: 'checkbox', value: false },
      { id: 'email', label: 'My email address leaked', type: 'checkbox', value: true },
      { id: 'phone', label: 'My phone number leaked', type: 'checkbox', value: false },
      { id: 'cnic', label: 'My CNIC number leaked', type: 'checkbox', value: false },
      { id: 'card', label: 'Card details leaked', type: 'checkbox', value: false },
      { id: 'address', label: 'Address or date of birth leaked', type: 'checkbox', value: false },
      { id: 'done', label: 'Steps done (numbers, like 1, 2, 4-5)', type: 'text', value: '' }
    ],
    compute(v) {
      L.choice(ACCOUNTS, v.account, 'account type');
      const o = { account: v.account };
      for (const k of ['password', 'reused', 'twofa', 'misuse', 'email', 'phone', 'cnic', 'card', 'address']) o[k] = on(v[k]);
      if (!['password', 'email', 'phone', 'cnic', 'card', 'address', 'misuse'].some(k => o[k])) L.fail('Tick at least one thing that leaked, or that you see signs of misuse.');
      const steps = plan(o);
      const done = ticked(v.done, steps.length);
      const left = steps.map((s, i) => [i + 1, s]).filter(([n]) => !done.has(n));
      const urgent = left.filter(([, s]) => s.when === 'Now').length;
      return {
        items: [
          { label: 'Next step', value: left.length ? `${left[0][0]}. ${left[0][1].step}` : 'All steps done. Keep watching your accounts for a few weeks.' },
          { label: 'Progress', value: `${done.size} of ${steps.length} steps done` },
          { label: 'Still to do now', value: urgent ? `${urgent} urgent step${urgent === 1 ? '' : 's'}` : 'None' }
        ],
        bars: [{ label: 'Done', value: done.size, max: steps.length, display: `${done.size}/${steps.length}` }],
        table: { caption: 'Your plan', columns: ['#', 'When', 'Step', 'How', 'Done'], rows: steps.map((s, i) => [i + 1, s.when, s.step, s.how, done.has(i + 1) ? 'Yes' : '']) },
        note: 'General safety steps, not legal or bank advice. Use only official apps, websites and helpline numbers you look up yourself.'
      };
    }
  };
  return { meta, spec, plan, ticked };
});
