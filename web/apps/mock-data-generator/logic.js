(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'mock-data-generator', name: 'Mock Data Generator', tagline: 'Generate fake names, emails and addresses as JSON or CSV',
    features: ['Pakistani or US-style people and addresses', 'Pick the fields and their order', 'Emails only at reserved example domains, US phones in the fictional 555-01xx range', 'Same seed gives the same data, for repeatable tests', 'JSON or CSV, up to 1,000 records'] };
  const PK = {
    first: ['Ali', 'Ahmed', 'Hassan', 'Usman', 'Bilal', 'Hamza', 'Zain', 'Omar', 'Fahad', 'Imran', 'Kamran', 'Saad', 'Danish', 'Ayesha', 'Fatima', 'Sara', 'Zainab', 'Maryam', 'Hira', 'Sana', 'Amna', 'Mehwish', 'Iqra', 'Rabia', 'Nida'],
    last: ['Khan', 'Ahmed', 'Malik', 'Hussain', 'Sheikh', 'Qureshi', 'Chaudhry', 'Butt', 'Siddiqui', 'Raza', 'Shah', 'Mirza', 'Abbasi', 'Baig', 'Javed', 'Iqbal', 'Akhtar', 'Rana', 'Bhatti', 'Memon'],
    cities: [['Karachi', '75600', ['Clifton Block 5', 'Gulshan-e-Iqbal Block 13', 'North Nazimabad Block H', 'PECHS Block 2']], ['Lahore', '54000', ['Gulberg III', 'Model Town', 'Johar Town', 'DHA Phase 5']],
      ['Islamabad', '44000', ['F-7/2', 'G-11/3', 'E-11/4', 'I-8/4']], ['Rawalpindi', '46000', ['Satellite Town', 'Bahria Town Phase 7', 'Saddar']], ['Faisalabad', '38000', ['Peoples Colony', 'Madina Town', 'Gulberg']],
      ['Multan', '60000', ['Cantt', 'Gulgasht Colony', 'Shah Rukn-e-Alam Colony']], ['Peshawar', '25000', ['Hayatabad Phase 3', 'University Town']], ['Quetta', '87300', ['Jinnah Town', 'Samungli Road']]],
    country: 'Pakistan'
  };
  const US = {
    first: ['James', 'Mary', 'John', 'Linda', 'Michael', 'Sarah', 'David', 'Emma', 'Daniel', 'Olivia', 'Chris', 'Sophia', 'Robert', 'Grace', 'Kevin', 'Laura', 'Brian', 'Nancy', 'Jason', 'Emily'],
    last: ['Smith', 'Johnson', 'Brown', 'Taylor', 'Wilson', 'Davis', 'Miller', 'Clark', 'Lewis', 'Walker', 'Hall', 'Young', 'King', 'Wright', 'Lopez', 'Hill', 'Green', 'Adams', 'Baker', 'Nelson'],
    cities: [['New York, NY', '10001', ['Oak Street', 'Park Avenue']], ['Los Angeles, CA', '90012', ['Maple Drive', 'Sunset Boulevard']], ['Chicago, IL', '60601', ['Lake Street', 'Pine Avenue']], ['Houston, TX', '77002', ['Main Street', 'Cedar Lane']],
      ['Boston, MA', '02108', ['Elm Street', 'Beacon Street']], ['Seattle, WA', '98101', ['Pike Street', 'Hill Road']], ['Denver, CO', '80202', ['Walnut Street', 'Grant Street']], ['Miami, FL', '33130', ['Bay Road', 'Palm Avenue']]],
    country: 'United States'
  };
  const FIELDS = ['id', 'name', 'first_name', 'last_name', 'email', 'phone', 'street', 'city', 'postcode', 'country', 'age'];
  const DOMAINS = ['example.com', 'example.org', 'example.net']; // reserved for examples (RFC 2606): never real inboxes

  /** L.num, but refuses 0x/0b/0o forms and other non-decimal text. */
  function plainNum(s, label, o) {
    if (!/^[-+]?(\d+\.?\d*|\.\d+)$/.test(String(s).trim().replace(/,/g, ''))) L.fail(`Enter a valid number for ${label}.`);
    return L.num(s, label, o);
  }

  function parseFields(text) {
    const f = String(text || '').split(',').map(s => s.trim().toLowerCase().replace(/[\s-]+/g, '_')).filter(Boolean);
    if (!f.length) L.fail('List at least one field, for example: name, email, city');
    for (const x of f) if (!FIELDS.includes(x)) L.fail(`"${x}" is not a field. Choose from: ${FIELDS.join(', ')}.`);
    if (new Set(f).size !== f.length) L.fail('Each field can appear only once.');
    return f;
  }

  /** count records with the given fields; same seed gives the same records. */
  function generate(count, fields, locale, seed) {
    const D = locale === 'us' ? US : PK;
    const rand = L.rng(seed);
    const pick = a => a[Math.floor(rand() * a.length)];
    const used = new Set();
    const out = [];
    for (let i = 1; i <= count; i++) {
      const first = pick(D.first), last = pick(D.last), c = pick(D.cities);
      const area = pick(c[2]);
      let user = (first + '.' + last).toLowerCase(), email;
      for (let n = 0; ; n++) { email = user + (n ? n + 1 : '') + '@' + DOMAINS[(i - 1) % 3]; if (!used.has(email)) break; }
      used.add(email);
      const street = locale === 'us' ? `${L.randInt(rand, 10, 9999)} ${area}` : `House ${L.randInt(rand, 1, 450)}, Street ${L.randInt(rand, 1, 40)}, ${area}`;
      const phone = locale === 'us' ? `(${L.randInt(rand, 201, 989)}) 555-01${String(L.randInt(rand, 0, 99)).padStart(2, '0')}`
        : `+92 3${L.randInt(rand, 0, 4)}${L.randInt(rand, 0, 9)} ${String(L.randInt(rand, 0, 9999999)).padStart(7, '0')}`;
      const all = { id: i, name: first + ' ' + last, first_name: first, last_name: last, email, phone, street, city: c[0], postcode: c[1], country: D.country, age: L.randInt(rand, 18, 80) };
      const rec = {};
      for (const f of fields) rec[f] = all[f];
      out.push(rec);
    }
    return out;
  }

  const spec = {
    inputs: [
      { id: 'count', label: 'Number of records (1 to 1,000)', type: 'number', value: '10' },
      { id: 'fields', label: 'Fields, in order (comma separated)', type: 'text', value: 'id, name, email, phone, street, city, postcode', wide: true, help: 'Available: ' + FIELDS.join(', ') },
      { id: 'locale', label: 'Style', type: 'select', value: 'pk', options: [{ value: 'pk', label: 'Pakistan' }, { value: 'us', label: 'United States' }] },
      { id: 'format', label: 'Format', type: 'select', value: 'json', options: [{ value: 'json', label: 'JSON' }, { value: 'csv', label: 'CSV' }] },
      { id: 'seed', label: 'Seed (optional whole number; the same seed gives the same data)', type: 'number', value: '42' }
    ],
    compute(v) {
      const count = plainNum(v.count, 'Number of records', { min: 1, max: 1000, integer: true });
      const fields = parseFields(v.fields);
      if (v.locale !== 'pk' && v.locale !== 'us') L.fail('Choose a style.');
      if (v.format !== 'json' && v.format !== 'csv') L.fail('Choose JSON or CSV.');
      const seedRaw = String(v.seed === undefined ? '' : v.seed).trim();
      const seed = seedRaw === '' ? undefined : plainNum(seedRaw, 'Seed', { min: 0, max: 4294967295, integer: true });
      const recs = generate(count, fields, v.locale, seed);
      const rows = recs.map(r => fields.map(f => r[f]));
      const text = v.format === 'json' ? JSON.stringify(recs, null, 2) + '\n' : L.toCSV(fields, rows) + '\n';
      return {
        items: [{ label: 'Records', value: String(recs.length) }, { label: 'Fields', value: String(fields.length) }, { label: 'Size', value: L.fmt(new TextEncoder().encode(text).length / 1024, 1) + ' KB' }],
        text, filename: v.format === 'json' ? 'mock-data.json' : 'mock-data.csv', mime: v.format === 'json' ? 'application/json' : 'text/csv',
        table: { caption: 'Preview (first 20)', columns: fields, rows: rows.slice(0, 20) },
        note: 'Made-up test data. Emails use example.com/.org/.net, which can never receive mail. US numbers use the 555-0100 to 555-0199 range kept for fiction; Pakistani numbers are random and could belong to someone, so never call or text them.'
      };
    }
  };
  return { meta, spec, generate, parseFields, FIELDS };
});
