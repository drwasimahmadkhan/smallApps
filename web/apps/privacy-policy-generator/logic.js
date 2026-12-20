(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'privacy-policy-generator', name: 'Privacy Policy Generator', tagline: 'Basic privacy policy for small sites',
    features: ['Plain-English policy built from what your site actually collects', 'Sections for contact forms, accounts, orders, analytics, ads cookies and newsletters',
      'Names your payment and analytics services so visitors know who else sees their data', 'Keeping period, visitor rights and a contact to reach you', 'Download as a text file to paste into your site'] };

  const on = x => x === true || x === 'true' || x === 'on';
  const blank = x => x === undefined || x === null || String(x).trim() === '';

  function list(items) { return items.map(s => '- ' + s).join('\n'); }

  /** Sections as [title, body]; `o` holds the validated answers. */
  function build(o) {
    const S = [];
    S.push(['Who we are', `This privacy policy explains how ${o.name} ("we", "us") collects and uses information when you visit ${o.site}. We are based in ${o.country}. If you have any questions, email us at ${o.email}.`]);
    const collect = ['Basic technical details your browser sends to every website, such as your IP address, browser type, the pages you visit and the time of your visit. Our hosting provider keeps these in server logs.'];
    if (o.contact) collect.push('Your name, email address, phone number (if you give it) and your message when you use our contact form or write to us.');
    if (o.accounts) collect.push('Your name, email address and password (stored scrambled, never in plain text) when you create an account, and what you save in it.');
    if (o.orders) collect.push(`Your name, phone number, delivery address and order details when you buy from us. Online card or wallet payments are handled by ${o.payments || 'our payment provider'}; we do not see or store your full card or account number.`);
    if (o.newsletter) collect.push('Your email address when you sign up for our newsletter.');
    if (o.analytics) collect.push(`How visitors use the site (pages viewed, time spent, device type, rough location from the IP address), collected by ${o.analyticsName}.`);
    S.push(['Information we collect', list(collect)]);
    const use = ['To run the website, keep it secure and fix problems.'];
    if (o.contact) use.push('To answer your messages.');
    if (o.accounts) use.push('To provide your account and let you sign in.');
    if (o.orders) use.push('To process, deliver and support your orders, and to keep records the law requires.');
    if (o.newsletter) use.push('To send you our newsletter. Every email has a link to unsubscribe.');
    if (o.analytics) use.push('To understand which pages are useful and improve the site.');
    if (o.ads) use.push('To show advertising, which may be based on your interests.');
    use.push('We do not sell your personal information.');
    S.push(['How we use it', list(use)]);
    if (o.analytics || o.ads || o.accounts) {
      const c = [];
      if (o.accounts) c.push('Essential cookies keep you signed in. The site cannot work without them.');
      if (o.analytics) c.push(`${o.analyticsName} uses cookies to count visits and see how the site is used.`);
      if (o.ads) c.push('Advertising partners may use cookies to show ads and measure them, including ads based on your visits to other sites.');
      c.push('You can block or delete cookies in your browser settings; some parts of the site may then not work.');
      S.push(['Cookies', list(c)]);
    }
    const share = ['Our hosting provider, which stores the website and its data.'];
    if (o.orders) share.push(`${o.payments || 'Our payment provider'} to take payments, and the courier who delivers your order (name, phone and address only).`);
    if (o.analytics) share.push(`${o.analyticsName}, which processes visit data for us.`);
    if (o.ads) share.push('Advertising partners, as described under Cookies.');
    if (o.newsletter) share.push('The service we use to send our newsletter.');
    share.push('Police or other authorities, only when the law requires it.');
    S.push(['Who we share it with', list(share)]);
    S.push(['How long we keep it', `We keep personal information only as long as we need it for the purposes above: usually no longer than ${o.months} months after your last contact or order${o.orders ? ', except order records that we must keep for accounting and tax' : ''}. Server logs are deleted sooner.`]);
    S.push(['Keeping it safe', (o.https ? 'The site uses HTTPS so information is encrypted on its way to us. ' : '') + 'Only people who need it to do their work can see personal information. No website is completely secure, so we cannot promise that information will never be lost or misused, but we will tell you if a breach puts you at risk.']);
    S.push(['Your choices and rights', list(['Ask us for a copy of the personal information we hold about you.', 'Ask us to correct it, or to delete it when we no longer need to keep it.'].concat(o.newsletter ? ['Unsubscribe from the newsletter at any time.'] : []).concat([`Contact us at ${o.email}; we will reply within 30 days. Depending on where you live, you may also have extra rights under your local privacy law.`]))]);
    S.push(['Children', o.children ? 'This site is meant for children and families. We collect only what we need, and we ask a parent or guardian to agree before a child under 13 gives us personal information. Parents can ask us to see or delete their child\u2019s information.' : 'This site is not meant for children under 13, and we do not knowingly collect their information. If you think a child has given us personal information, contact us and we will delete it.']);
    S.push(['Changes to this policy', 'If we change this policy we will update it on this page and change the effective date at the top.']);
    S.push(['Contact', `${o.name}\nWebsite: ${o.site}\nEmail: ${o.email}`]);
    return S;
  }

  const spec = {
    inputs: [
      { id: 'name', label: 'Business or site name', type: 'text', value: 'Noor Crafts' },
      { id: 'site', label: 'Website address', type: 'text', value: 'https://noorcrafts.pk' },
      { id: 'email', label: 'Contact email for privacy questions', type: 'text', value: 'hello@noorcrafts.pk' },
      { id: 'country', label: 'Country you operate from', type: 'text', value: 'Pakistan' },
      { id: 'date', label: 'Effective date', type: 'date', value: '2027-01-01' },
      { id: 'months', label: 'Keep personal data for at most (months)', type: 'number', value: '24' },
      { id: 'contact', label: 'Contact form or WhatsApp/email enquiries', type: 'checkbox', value: true },
      { id: 'accounts', label: 'Customer accounts / sign-in', type: 'checkbox', value: false },
      { id: 'orders', label: 'Online orders and payments', type: 'checkbox', value: true },
      { id: 'payments', label: 'Online payment services you use (optional)', type: 'text', value: 'JazzCash and Easypaisa' },
      { id: 'newsletter', label: 'Email newsletter', type: 'checkbox', value: false },
      { id: 'analytics', label: 'Visitor analytics', type: 'checkbox', value: true },
      { id: 'analyticsName', label: 'Analytics service', type: 'text', value: 'Google Analytics' },
      { id: 'ads', label: 'Advertising cookies (AdSense, Meta Pixel...)', type: 'checkbox', value: false },
      { id: 'children', label: 'The site is aimed at children', type: 'checkbox', value: false }
    ],
    compute(v) {
      const name = String(v.name || '').trim();
      if (!name) L.fail('Enter your business or site name.');
      if (name.length > 100) L.fail('Keep the name under 100 characters.');
      let site = String(v.site || '').trim();
      if (!site) L.fail('Enter your website address.');
      if (!/^https?:\/\//i.test(site)) site = 'https://' + site;
      if (!/^https?:\/\/[a-z0-9-]+(\.[a-z0-9-]+)+(:\d+)?(\/[^\s]*)?$/i.test(site)) L.fail('Enter the website like https://example.com.');
      site = site.replace(/\/+$/, '');
      const email = String(v.email || '').trim();
      if (!/^[^\s@<>()",;]+@[a-z0-9-]+(\.[a-z0-9-]+)+$/i.test(email)) L.fail('Enter a contact email like hello@example.com.');
      const country = String(v.country || '').trim() || 'Pakistan';
      if (country.length > 60) L.fail('Keep the country under 60 characters.');
      const date = L.parseDate(v.date, 'effective date', { minYear: 2000, maxYear: 2100 });
      const months = L.num(v.months, 'Months to keep data', { integer: true, min: 1, max: 120 });
      const payments = String(v.payments || '').trim();
      const analyticsName = String(v.analyticsName || '').trim() || 'our analytics service';
      if (payments.length > 120 || analyticsName.length > 60) L.fail('Keep service names short (under 120 characters).');
      const o = { https: /^https:/i.test(site), name, site, email, country, months, payments, analyticsName, contact: on(v.contact), accounts: on(v.accounts), orders: on(v.orders), newsletter: on(v.newsletter), analytics: on(v.analytics), ads: on(v.ads), children: on(v.children) };
      const sections = build(o);
      const text = [`Privacy Policy for ${name}`, `Effective date: ${L.longDate(date).replace(/^\w+, /, '')}`, '']
        .concat(...sections.map(([t, b], i) => [`${i + 1}. ${t}`, b, ''])).join('\n').trimEnd() + '\n';
      const words = text.split(/\s+/).filter(Boolean).length;
      const todo = [];
      if (o.ads || o.analytics) todo.push('show a cookie notice if your visitors are in the EU or UK');
      if (o.children) todo.push('ask a lawyer: children\u2019s data has strict rules in many countries');
      if (o.orders && !payments) todo.push('name your payment services');
      if (!o.https) todo.push('move the site to https (the policy then says data is encrypted in transit)');
      todo.push('link the policy in your site footer');
      return {
        items: [
          { label: 'Policy ready', value: `${sections.length} sections, ${words} words` },
          { label: 'Covers', value: ['contact', 'accounts', 'orders', 'newsletter', 'analytics', 'ads'].filter(k => o[k]).join(', ') || 'only basic visit logs' },
          { label: 'Also do', value: todo.join('; ') }
        ],
        text, filename: 'privacy-policy.txt',
        note: 'A plain starting point for a small site, not legal advice. Read it, make sure every line is true for your site, and have a lawyer check it if you handle health, financial or children\u2019s data.'
      };
    }
  };
  return { meta, spec, build };
});
