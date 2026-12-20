(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'terms-of-service-generator', name: 'Terms of Service Generator', tagline: 'Simple terms for small sites',
    features: ['Plain-English terms built from what your site does: information site, online shop or online service', 'Sections for accounts, orders and payment, delivery, returns and refunds, and comments or uploads',
      'Your refund window, minimum age, governing law and courts filled in', 'Links your privacy policy', 'Download as a text file to paste into your site'] };

  const TYPES = { info: 'Information site or blog', shop: 'Online shop (sells products)', service: 'Online service, booking or subscription' };
  const on = x => x === true || x === 'true' || x === 'on';
  const list = items => items.map(s => '- ' + s).join('\n');

  /** Sections as [title, body]; `o` holds the validated answers. */
  function build(o) {
    const S = [];
    const sells = o.type !== 'info';
    S.push(['Agreement', `These terms are an agreement between you and ${o.name} ("we", "us") about your use of ${o.site}${sells ? ' and anything you buy through it' : ''}. By using the site you accept these terms. If you do not agree, please do not use the site.`]);
    S.push(['Who may use the site', `You must be at least ${o.age} years old to use the site.` + (o.age < 18 ? ' If you are under 18, a parent or guardian must agree to these terms for you' + (sells ? ', and purchases must be made by an adult.' : '.') : '')]);
    if (o.accounts) S.push(['Your account', list(['Give true and up-to-date information when you sign up.', 'Keep your password secret. You are responsible for what happens under your account.', `Tell us at ${o.email} straight away if you think someone else has used your account.`, 'We may suspend an account that breaks these terms.'])]);
    if (sells) {
      const pay = [`Prices are shown in ${o.currency} and include taxes unless we say otherwise.`, 'An order is a request to buy. It becomes a contract when we confirm it by message or email.', 'We may refuse or cancel an order, for example if an item is out of stock or the price was shown wrongly; if you already paid, we refund you in full.'];
      if (o.type === 'service') pay.push('Subscriptions or bookings run for the period shown when you buy. You can cancel future renewals at any time before the next payment.');
      S.push(['Orders and payment', list(pay)]);
      if (o.type === 'shop') S.push(['Delivery', list(['We deliver to the address you give us. Delivery times are estimates and can change because of the courier, weather or holidays.', 'Check your parcel when it arrives and tell us about any damage or missing items within 48 hours, with photos.', 'If a delivery fails because the address or phone number was wrong, we may charge the delivery cost again.'])]);
      const faulty = o.type === 'shop' ? 'Faulty or wrong items are always replaced or refunded, and we pay the return cost. Contact ' + o.email + ' with photos.'
        : 'If the service does not work as described, we fix it or refund you for the part that did not work. Contact ' + o.email + '.';
      S.push(['Returns and refunds', o.refundDays > 0
        ? list([`You can ask for a ${o.type === 'shop' ? 'return' : 'cancellation and refund'} within ${o.refundDays} day${o.refundDays === 1 ? '' : 's'} of ${o.type === 'shop' ? 'delivery' : 'purchase'} by contacting ${o.email}.`,
          o.type === 'shop' ? 'Items must be unused, in their original packing, with proof of purchase. Some items, such as perishable or personalised goods, cannot be returned unless they are faulty.' : 'Any part of the service you have already used may be deducted from the refund.',
          'We refund to the original payment method, or by bank transfer for cash orders, within 14 days of approving the refund.', faulty])
        : list([o.type === 'shop' ? 'All sales are final: we do not take back items or refund a change of mind.' : 'All sales are final: we do not refund a change of mind.', faulty])]);
    }
    if (o.content) S.push(['What you post', list(['You own the comments, reviews, photos or files you post, but you let us show, store and share them on the site.', 'Only post what you have the right to share. Do not post anything unlawful, abusive, hateful, misleading or that invades someone\u2019s privacy.', 'We may remove anything that breaks these terms, without notice.'])]);
    S.push(['Fair use', list(['Do not try to break, overload or get unauthorised access to the site.', 'Do not copy the site\u2019s content in bulk or use automated tools to scrape it.', 'Do not use the site for fraud, spam or anything unlawful.'])]);
    S.push(['Our content', `The site\u2019s text, images, logos and design belong to ${o.name} or are used with permission. You may view and share links to them for personal use, but not copy or sell them without our written permission.`]);
    S.push(['Privacy', o.privacy ? `How we handle your personal information is explained in our privacy policy: ${o.privacy}` : 'How we handle your personal information is explained in our privacy policy, which you can find on the site.']);
    S.push(['No guarantees', `We try to keep the site accurate and working, but we provide it "as is". We do not promise it will always be available, error-free${o.type === 'info' ? ', or that the information on it is complete or up to date. Do not rely on it as professional advice' : ''}.`]);
    S.push(['Limit of our liability', `As far as the law allows, we are not responsible for indirect losses, such as lost profits or data, from using the site. ${sells ? 'Our total responsibility for any order is limited to the amount you paid for it.' : 'Our total responsibility to you is limited to PKR 10,000 or the amount you paid us, whichever is higher.'} Nothing in these terms removes rights you have under consumer protection law.`]);
    S.push(['Ending your use', 'You can stop using the site at any time. We may stop or limit your access if you break these terms. The parts of these terms that by their nature should continue (such as our content, limits of liability and governing law) still apply.']);
    S.push(['Changes to these terms', 'We may update these terms. The new version applies from the date shown at the top. If a change is important, we will tell you on the site or by email before it applies.']);
    S.push(['Governing law', `These terms are governed by the laws of ${o.country}. Any dispute will be decided by the courts of ${o.city ? o.city + ', ' + o.country : o.country}.`]);
    S.push(['Contact', `${o.name}\nWebsite: ${o.site}\nEmail: ${o.email}`]);
    return S;
  }

  const spec = {
    inputs: [
      { id: 'name', label: 'Business or site name', type: 'text', value: 'Noor Crafts' },
      { id: 'site', label: 'Website address', type: 'text', value: 'https://noorcrafts.pk' },
      { id: 'email', label: 'Contact email', type: 'text', value: 'hello@noorcrafts.pk' },
      { id: 'type', label: 'What the site does', type: 'select', value: 'shop', options: Object.keys(TYPES).map(k => ({ value: k, label: TYPES[k] })) },
      { id: 'date', label: 'Effective date', type: 'date', value: '2027-01-01' },
      { id: 'refundDays', label: 'Days to ask for a return or refund (0 = no change-of-mind refunds)', type: 'number', value: '7' },
      { id: 'age', label: 'Minimum age to use the site', type: 'number', value: '18' },
      { id: 'currency', label: 'Currency prices are shown in', type: 'text', value: 'Pakistani rupees (PKR)' },
      { id: 'country', label: 'Laws of (country)', type: 'text', value: 'Pakistan' },
      { id: 'city', label: 'Courts of (city, optional)', type: 'text', value: 'Lahore' },
      { id: 'privacy', label: 'Privacy policy link (optional)', type: 'text', value: 'https://noorcrafts.pk/privacy' },
      { id: 'accounts', label: 'Customers can create accounts', type: 'checkbox', value: false },
      { id: 'content', label: 'Visitors can post comments, reviews or uploads', type: 'checkbox', value: true }
    ],
    compute(v) {
      const text1 = (x, label, max) => { const t = String(x === undefined || x === null ? '' : x).trim().replace(/\s+/g, ' '); if (t.length > max) L.fail(`Keep ${label} under ${max} characters.`); return t; };
      const name = text1(v.name, 'the name', 100);
      if (!name) L.fail('Enter your business or site name.');
      let site = text1(v.site, 'the website address', 200);
      if (!site) L.fail('Enter your website address.');
      if (!/^https?:\/\//i.test(site)) site = 'https://' + site;
      if (!/^https?:\/\/[a-z0-9-]+(\.[a-z0-9-]+)+(:\d+)?(\/[^\s]*)?$/i.test(site)) L.fail('Enter the website like https://example.com.');
      site = site.replace(/\/+$/, '');
      const email = text1(v.email, 'the email', 120);
      if (!/^[^\s@<>()",;]+@[a-z0-9-]+(\.[a-z0-9-]+)+$/i.test(email)) L.fail('Enter a contact email like hello@example.com.');
      L.choice(TYPES, v.type, 'site type');
      const date = L.parseDate(v.date, 'effective date', { minYear: 2000, maxYear: 2100 });
      const refundDays = v.type === 'info' ? 0 : L.num(v.refundDays, 'refund days', { integer: true, min: 0, max: 365 });
      const age = L.num(v.age, 'minimum age', { integer: true, min: 13, max: 21 });
      const currency = text1(v.currency, 'the currency', 40) || 'Pakistani rupees (PKR)';
      const country = text1(v.country, 'the country', 60) || 'Pakistan';
      const city = text1(v.city, 'the city', 60);
      let privacy = text1(v.privacy, 'the privacy policy link', 200);
      if (privacy && !/^https?:\/\/[a-z0-9-]+(\.[a-z0-9-]+)+(:\d+)?(\/[^\s]*)?$/i.test(privacy)) L.fail('Enter the privacy policy link like https://example.com/privacy, or leave it blank.');
      const o = { name, site, email, type: v.type, refundDays, age, currency, country, city, privacy, accounts: on(v.accounts), content: on(v.content) };
      const sections = build(o);
      const text = [`Terms of Service for ${name}`, `Effective date: ${L.longDate(date).replace(/^\w+, /, '')}`, '']
        .concat(...sections.map(([t, b], i) => [`${i + 1}. ${t}`, b, ''])).join('\n').trimEnd() + '\n';
      const words = text.split(/\s+/).filter(Boolean).length;
      const todo = ['link the terms in your site footer and at checkout'];
      if (!privacy) todo.push('publish a privacy policy and add its link');
      if (o.type !== 'info' && refundDays === 0) todo.push('check that a no-refund rule is allowed under your consumer law');
      return {
        items: [
          { label: 'Terms ready', value: `${sections.length} sections, ${words} words` },
          { label: 'Refunds', value: o.type === 'info' ? 'Not selling, so no refund section' : refundDays ? `${refundDays} day${refundDays === 1 ? '' : 's'} to ask` : 'Change-of-mind refunds not offered (faulty items still covered)' },
          { label: 'Also do', value: todo.join('; ') }
        ],
        text, filename: 'terms-of-service.txt',
        note: 'A plain starting point for a small site, not legal advice. Read every line and make sure it matches how you really work; ask a lawyer if you sell to other countries, take subscriptions or handle large amounts.'
      };
    }
  };
  return { meta, spec, build };
});
