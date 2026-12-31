// Which tools the Business Desk has, which existing apps each one merges, and what a person types only once (PROFILE).
// See shared/suite-core.js for how a tool is put together.
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'), slug => require('../../apps/' + slug + '/logic.js'));
  else root.SuiteTools = factory(root.SmallLib, slug => root.SmallApps[slug]);
})(typeof self !== 'undefined' ? self : this, function (L, app) {
  'use strict';
  const meta = { id: 'business', name: 'Business Desk', icon: 'salary', tagline: 'Type your business details once; invoices, prices, stock, staff and plans in one place',
    description: 'Invoices, quotes, receipts, prices and margins, stock, shipping, profit and cash, payroll, leave, hiring, business plans, cards, QR codes and barcodes. Works offline; nothing leaves your device.',
    others: [{ name: 'Calculator & Converter', href: '../calculator-converter/index.html' }, { name: 'Design Studio', href: '../design-media/index.html' }, { name: 'Developer & Security Toolbox', href: '../dev-security/index.html' }, { name: 'Family Organiser', href: '../family/index.html' }, { name: 'Health Planner', href: '../health/index.html' }, { name: 'Money Planner', href: '../money/index.html' }, { name: 'Planner & Travel', href: '../planner-travel/index.html' }, { name: 'Study Desk', href: '../study/index.html' }, { name: 'Writing Desk', href: '../text-writing/index.html' }],
    scripts: ['tools.js', 'answer.js', 'screens.js'] };

  const text = x => String(x === undefined || x === null ? '' : x).trim();

  // ---------- what a person types once ----------
  /** blank: what is left when the examples go. The details are the person's own; the currency and tax rate keep their example until changed. */
  const PROFILE = {
    company: { id: 'company', label: 'Business name', type: 'text', value: 'Al-Noor Traders' },
    person: { id: 'person', label: 'Your name', type: 'text', value: 'Nadia Hussain' },
    title: { id: 'title', label: 'Your job title', type: 'text', value: 'Owner' },
    phone: { id: 'phone', label: 'Phone', type: 'text', value: '0300-1234567' },
    email: { id: 'email', label: 'Email', type: 'text', value: 'info@alnoor.example' },
    website: { id: 'website', label: 'Website (optional)', type: 'text', value: 'www.alnoor.example' },
    address: { id: 'address', label: 'Address (one line)', type: 'text', value: 'Shop 12, Hall Road, Lahore', wide: true },
    ntn: { id: 'ntn', label: 'NTN or registration number (optional)', type: 'text', value: '1234567-8' },
    currency: { id: 'currency', label: 'Currency', type: 'text', value: 'Rs' },
    tax: { id: 'tax', label: 'Sales tax / GST (%)', type: 'number', value: '18' }
  };
  Object.keys(PROFILE).forEach(k => { PROFILE[k].me = k; PROFILE[k].blank = k === 'currency' || k === 'tax' ? PROFILE[k].value : ''; });
  const DETAILS = ['company', 'person', 'title', 'phone', 'email', 'website', 'address', 'ntn'].map(k => PROFILE[k]);

  /** Name, address, phone and NTN, as the top of an invoice or a purchase order. */
  const letterBlock = me => [text(me.company), text(me.address), text(me.phone) && 'Phone ' + text(me.phone), text(me.ntn) && 'NTN ' + text(me.ntn)].filter(Boolean).join('\n');
  const HELP = 'Starts from your business details (Cards & letterhead); change it here for this one.';
  /** A box that starts from the details typed once and can still be changed on its own. Empty details leave it empty, not at the app's example. */
  const starts = (fromMe, more) => Object.assign({ value: '', fromMe, help: HELP }, more);
  const BLOCK = starts(letterBlock), NAME = starts(me => text(me.company));
  const CUR = { currency: { me: 'currency' } };
  /** A part whose answer is a laid-out document: shown first, in a fixed-width font, to copy or download. */
  const doc = part => Object.assign({ lead: 'text', mono: true }, part);
  const one = (id, name, words, slug, more) => ({ id, name, words, parts: [Object.assign({ app: slug }, more)] });
  /** An SVG file the app makes (a business card) is also shown as a picture. */
  const picture = r => (r.mime === 'image/svg+xml' && r.text ? Object.assign({}, r, { svg: r.text, svgAlt: r.svgAlt || 'Preview', svgDownload: true, svgFilename: r.filename }) : r);

  const tools = [
    { id: 'bills', name: 'Invoices & quotes', icon: 'bill', group: 'Sell & get paid', blurb: 'Invoice, quotation, receipt and a price for a project', words: 'bill billing documents paid payment', tabs: [
      one('invoice', 'Invoice', 'invoice bill tax invoice sales tax gst due', 'invoice-generator', doc({ own: Object.assign({ seller: BLOCK, tax: { me: 'tax' } }, CUR) })),
      one('quote', 'Quotation', 'quotation quote estimate offer price offer', 'quotation-maker', doc({ own: Object.assign({ from: BLOCK }, CUR) })),
      one('receipt', 'Receipt', 'receipt payment received rent cash cheque', 'receipt-generator', doc({ own: Object.assign({ business: BLOCK }, CUR), when: { reference: v => v.method !== 'cash' } })),
      one('estimate', 'Project estimate', 'freelance project estimate hours hourly rate fiverr upwork deposit', 'freelance-project-estimator')] },
    { id: 'prices', name: 'Prices & margins', icon: 'tag', group: 'Sell & get paid', blurb: 'Selling price from cost, markup, margin, break-even and a price list', words: 'pricing profit cost', tabs: [
      { id: 'price', name: 'Price from cost', words: 'selling price markup margin profit cost percent', shared: [{ use: 'pricing-calculator/cost' }, { use: 'pricing-calculator/basis' }, { use: 'pricing-calculator/pct' }], parts: [
        { app: 'pricing-calculator', name: 'Selling price with costs and tax', from: s => ({ cost: s.cost, basis: s.basis, pct: s.pct }), own: { tax: { me: 'tax' } } },
        { app: 'markup-calculator', name: 'Markup and margin on the cost alone', from: s => ({ cost: s.cost, kind: s.basis, pct: s.pct }), when: { price: v => v.mode === 'price' } }] },
      one('margin', 'Margin by product', 'gross margin product profit cost of goods sold', 'gross-margin-calculator'),
      one('breakeven', 'Break-even', 'unit economics break even contribution margin fixed variable cost', 'unit-economics-calculator'),
      one('list', 'Price list', 'price list rate list shop karyana print', 'price-list-maker', doc({ own: Object.assign({ shop: NAME }, CUR) }))] },
    { id: 'customers', name: 'Customers', icon: 'people', group: 'Sell & get paid', blurb: 'Contacts and follow-ups, a feedback form, churn and lifetime value', words: 'client', tabs: [
      one('contacts', 'Contacts & follow-ups', 'crm customer list contacts leads follow up phone', 'customer-list-mini-crm'),
      one('feedback', 'Feedback form', 'feedback form survey questionnaire review rating', 'customer-feedback-form-builder', doc({})),
      { id: 'keep', name: 'Churn & lifetime value', words: 'churn retention lost customers clv ltv lifetime value cac', parts: [
        { app: 'churn-rate-calculator', name: 'Churn rate' },
        { app: 'customer-lifetime-value', name: 'Customer lifetime value' }] }] },
    { id: 'marketing', name: 'Marketing & sales', icon: 'grow', group: 'Sell & get paid', blurb: 'Conversion rate, return on ad spend and sales commission', words: 'ads campaign sales', tabs: [
      one('funnel', 'Conversion', 'conversion rate funnel visitors orders website', 'conversion-rate-calculator'),
      one('ads', 'Ad spend', 'roas roi ad spend facebook google ads campaign cpa', 'ad-spend-roi-roas'),
      one('commission', 'Sales commission', 'commission salespeople tiers target', 'sales-commission-calculator')] },

    { id: 'stock', name: 'Stock & orders', icon: 'table', group: 'Stock & accounts', blurb: 'What to reorder, purchase orders and delivery notes', words: 'supplier purchase', tabs: [
      one('stock', 'Stock list', 'inventory stock reorder out of stock items warehouse', 'inventory-tracker', { own: CUR }),
      one('po', 'Purchase order', 'purchase order po supplier buy order', 'purchase-order-generator', doc({ own: Object.assign({ buyer: BLOCK, tax: { me: 'tax' } }, CUR) })),
      one('challan', 'Delivery note', 'delivery note challan dispatch gate pass', 'delivery-note-generator', doc({ own: { from: BLOCK } }))] },
    { id: 'shipping', name: 'Shipping', icon: 'car', group: 'Stock & accounts', blurb: 'Courier charges and the weight a courier counts', words: 'courier parcel delivery', tabs: [
      one('courier', 'Courier charges', 'shipping cost courier charges tcs leopards parcel price', 'shipping-cost-calculator'),
      one('volume', 'Volumetric weight', 'volumetric weight dimensional chargeable weight box size carton', 'volumetric-weight-calculator')] },
    { id: 'money', name: 'Profit & cash', icon: 'bank', group: 'Stock & accounts', blurb: 'Profit and loss, cash flow, working capital, petty cash and a business loan', words: 'accounts finance', tabs: [
      one('pl', 'Profit & loss', 'profit and loss income statement p&l net profit', 'profit-and-loss-statement', { own: Object.assign({ business: NAME }, CUR) }),
      one('cashflow', 'Cash flow', 'cash flow forecast months runs out', 'cash-flow-forecast'),
      one('capital', 'Working capital', 'working capital current ratio quick ratio receivables payables', 'working-capital-calculator'),
      one('petty', 'Petty cash', 'petty cash book expenses float voucher', 'petty-cash-book', { own: CUR }),
      one('loan', 'Business loan', 'loan installment emi amortization schedule interest bank finance', 'loan-amortization-for-business')] },

    { id: 'staff', name: 'Staff pay & leave', icon: 'wallet', group: 'Team', blurb: 'Payroll, salary slips, expense claims and leave', words: 'employee salary hr', tabs: [
      one('payroll', 'Payroll', 'payroll salaries team eobi provident fund', 'payroll-calculator'),
      one('slip', 'Salary slip', 'salary slip pay slip payslip', 'salary-slip-generator', doc({ own: Object.assign({ company: starts(me => [text(me.company), text(me.address)].filter(Boolean).join('\n')) }, CUR) })),
      one('claim', 'Expense claim', 'expense claim reimbursement travel', 'expense-claim-form', doc({ own: CUR })),
      one('leave', 'Leave', 'leave tracker annual casual sick holidays', 'employee-leave-tracker')] },
    { id: 'team', name: 'Hiring & meetings', icon: 'desk', group: 'Team', blurb: 'A job advert, interview scores and a meeting agenda', words: 'recruit hire job', tabs: [
      one('job', 'Job advert', 'job description advert vacancy post', 'job-description-generator', { lead: 'text', own: { company: NAME, email: starts(me => text(me.email)) } }),
      one('interview', 'Interview scores', 'interview scorecard candidates rank', 'interview-scorecard'),
      one('agenda', 'Meeting agenda', 'meeting agenda minutes schedule', 'meeting-agenda-builder', doc({}))] },

    { id: 'plan', name: 'Plan a business', icon: 'target', group: 'Plan & print', blurb: 'Name ideas, start-up costs, SWOT and canvases', words: 'startup idea strategy', tabs: [
      one('names', 'Name ideas', 'business name generator brand name ideas', 'business-name-generator'),
      one('startup', 'Start-up costs', 'startup cost capital needed funding gap', 'startup-cost-calculator'),
      one('swot', 'SWOT', 'swot strengths weaknesses opportunities threats', 'swot-analysis-builder', doc({})),
      one('canvas', 'Business model canvas', 'business model canvas bmc', 'business-model-canvas', doc({})),
      one('lean', 'Lean canvas', 'lean canvas startup problem solution', 'lean-canvas', doc({}))] },
    { id: 'brand', name: 'Cards & letterhead', icon: 'mail', group: 'Plan & print', blurb: 'Your details once: business card, letterhead and email signature', words: 'brand stationery details business card visiting card letterhead letter pad email signature', tabs: [
      { id: 'details', name: 'From your details', words: 'business card visiting card letterhead letter pad email signature', shared: DETAILS.concat({ use: 'business-card-maker/accent' }), parts: [
        { app: 'business-card-maker', name: 'Business card', from: s => ({ name: s.person, title: s.title, company: s.company, phone: s.phone, email: s.email, website: s.website, address: s.address, accent: s.accent }), after: picture },
        { app: 'letterhead-maker', name: 'Letterhead', from: s => ({ company: s.company, address: s.address, phone: s.phone, email: s.email, website: s.website, accent: s.accent }),
          own: { reg: starts(me => (text(me.ntn) ? 'NTN ' + text(me.ntn) : ''), { help: '' }), signer: starts(me => [text(me.person), text(me.title)].filter(Boolean).join(', '), { help: '' }) } },
        { app: 'email-signature-generator', name: 'Email signature', from: s => ({ name: s.person, title: s.title, company: s.company, phone: s.phone, email: s.email, website: s.website, address: s.address, color: s.accent }) }] }] },
    { id: 'codes', name: 'QR & barcodes', icon: 'hash', group: 'Plan & print', blurb: 'A QR code for a link, phone or Wi-Fi, and a barcode for a product', words: 'scan label', tabs: [
      one('qr', 'QR code', 'qr code link url wifi phone scan', 'qr-code-generator', { after: picture,
        when: { content: v => v.kind !== 'wifi', ssid: v => v.kind === 'wifi', password: v => v.kind === 'wifi' && v.security !== 'nopass', security: v => v.kind === 'wifi', hidden: v => v.kind === 'wifi' },
        labels: v => ({ content: { url: 'Link', text: 'Text', phone: 'Phone number' }[v.kind] || 'Link, text or phone number' }) }),
      one('barcode', 'Barcode', 'barcode code 128 sku label product', 'barcode-generator', { after: picture })] },
    { id: 'restaurant', name: 'Restaurant', icon: 'food', group: 'Plan & print', blurb: 'A menu to print and a sheet of table bookings', words: 'cafe dhaba hotel food', tabs: [
      one('menu', 'Menu', 'menu card dishes prices restaurant', 'restaurant-menu-maker', doc({ own: CUR })),
      one('booking', 'Table bookings', 'table booking reservation sheet seats', 'table-booking-sheet')] }
  ];
  const GROUPS = ['Sell & get paid', 'Stock & accounts', 'Team', 'Plan & print'];
  const EXAMPLES = ['markup 25% on 800', 'cost 800 price 1000', 'volumetric 50x40x30 8 kg', 'loan 50 lakh 16% 3 years', 'roas 50000 200000', 'qr https://example.com'];
  return { meta, tools, GROUPS, EXAMPLES, PROFILE, letterBlock };
});
