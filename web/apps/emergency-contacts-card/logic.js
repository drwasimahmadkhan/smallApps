(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'emergency-contacts-card', name: 'Emergency Contacts Card', tagline: 'Printable emergency info card',
    features: ['Name, blood group, allergies, conditions, medicines, doctor and home address on one card',
      'Up to 8 people to call, in order, with how they are related to you',
      'Optional Pakistan emergency numbers: Rescue 1122, Police 15, Edhi 115, Fire 16, Motorway Police 130',
      'Checks phone numbers (a Pakistani mobile has 11 digits, like 0300-1234567)',
      'Print it, or download a text copy for your wallet, fridge or phone; kept only in this browser']
  };

  const BLOOD = { unknown: 'Not known', 'A+': 'A+', 'A-': 'A−', 'B+': 'B+', 'B-': 'B−', 'AB+': 'AB+', 'AB-': 'AB−', 'O+': 'O+', 'O-': 'O−' };
  const PK_NUMBERS = [['Rescue (ambulance, fire, rescue)', '1122'], ['Police', '15'], ['Edhi ambulance', '115'], ['Fire brigade', '16'], ['Motorway Police', '130']];
  const MAX_CONTACTS = 8;

  function text(value, label, max) {
    const s = String(value === undefined || value === null ? '' : value).replace(/\s+/g, ' ').trim();
    if (s.length > max) L.fail(`${L.sentence(label)} is too long (${max} characters at most).`);
    return s;
  }

  /** Check a phone number and return it tidied (single spaces). */
  function phone(value, label) {
    const s = String(value === undefined || value === null ? '' : value).trim().replace(/\s+/g, ' ');
    if (!s) L.fail(`Enter a phone number for ${label}.`);
    if (!/^\+?[\d\s\-()]+$/.test(s)) L.fail(`The phone number for ${label} may only have digits, spaces, dashes, brackets and a leading +.`);
    const digits = s.replace(/\D/g, '');
    if (/^03/.test(digits) && digits.length !== 11) L.fail(`The mobile number for ${label} should have 11 digits, like 0300-1234567 (it has ${digits.length}).`);
    if (s.startsWith('+') && /^923/.test(digits) && digits.length !== 12) L.fail(`The mobile number for ${label} should be +92 and 10 more digits, like +92 300 1234567.`);
    if (digits.length < 7 || digits.length > 15) L.fail(`The phone number for ${label} should have 7 to 15 digits (it has ${digits.length}).`);
    return s;
  }

  const spec = {
    inputs: [
      { id: 'name', label: 'Your name', type: 'text', value: 'Ahmed Raza' },
      { id: 'blood', label: 'Blood group', type: 'select', value: 'B+', options: Object.keys(BLOOD).map(k => ({ value: k, label: BLOOD[k] })) },
      { id: 'allergies', label: 'Allergies (or "None")', type: 'text', value: 'Penicillin' },
      { id: 'conditions', label: 'Medical conditions', type: 'text', value: 'Asthma' },
      { id: 'medicines', label: 'Regular medicines', type: 'text', value: 'Salbutamol inhaler' },
      { id: 'doctor', label: 'Doctor (name and phone)', type: 'text', value: '' },
      { id: 'address', label: 'Home address', type: 'textarea', rows: 2, value: '' },
      { id: 'contacts', label: 'People to call, in order', type: 'rows', rowName: 'contact', columns: [
        { id: 'who', label: 'Name', placeholder: 'Sara' }, { id: 'relation', label: 'Relation', placeholder: 'Wife' }, { id: 'phone', label: 'Phone', placeholder: '0300-1234567' }],
        value: [{ who: 'Sara Raza', relation: 'Wife', phone: '0300-1234567' }, { who: 'Imran Raza', relation: 'Brother', phone: '0321 7654321' }] },
      { id: 'pk', label: 'Add Pakistan emergency numbers', type: 'checkbox', value: true },
      { id: 'updated', label: 'Card date', type: 'date', value: () => L.todayISO() }
    ],
    compute(v) {
      const name = text(v.name, 'your name', 60);
      if (!name) L.fail('Enter your name.');
      const blood = L.choice(BLOOD, String(v.blood), 'blood group');
      const fields = [['Allergies', text(v.allergies, 'allergies', 150)], ['Medical conditions', text(v.conditions, 'medical conditions', 150)],
        ['Medicines', text(v.medicines, 'medicines', 150)], ['Doctor', text(v.doctor, 'the doctor field', 100)], ['Address', text(v.address, 'the address', 200)]];
      const rows = (v.contacts || []).filter(c => ['who', 'relation', 'phone'].some(k => String(c[k] === undefined ? '' : c[k]).trim() !== ''));
      if (!rows.length) L.fail('Add at least one person to call, with a phone number.');
      if (rows.length > MAX_CONTACTS) L.fail(`Add at most ${MAX_CONTACTS} people to call so the card stays readable.`);
      const contacts = rows.map((c, i) => {
        const who = text(c.who, `contact ${i + 1}'s name`, 50) || `Contact ${i + 1}`;
        return { who, relation: text(c.relation, `${who}'s relation`, 30), phone: phone(c.phone, who) };
      });
      const dateText = String(v.updated || '').trim();
      const updated = dateText ? L.parseDate(dateText, 'the card date', { minYear: 1900, maxYear: 2200 }) : null;

      const lines = ['EMERGENCY INFORMATION', '', `Name: ${name}`, `Blood group: ${blood}`];
      for (const [k, val] of fields) if (val) lines.push(`${k}: ${val}`);
      lines.push('', 'IN AN EMERGENCY PLEASE CALL');
      contacts.forEach((c, i) => lines.push(`${i + 1}. ${c.who}${c.relation ? ` (${c.relation})` : ''}: ${c.phone}`));
      if (v.pk) {
        lines.push('', 'EMERGENCY NUMBERS (PAKISTAN)');
        for (const [k, n] of PK_NUMBERS) lines.push(`${k}: ${n}`);
      }
      if (updated) lines.push('', `Updated: ${L.formatDate(updated)}`);
      const missing = fields.filter(f => !f[1]).map(f => f[0].toLowerCase());
      return {
        items: [
          { label: 'Card for', value: `${name}, blood group ${blood}` },
          { label: 'First person to call', value: `${contacts[0].who}: ${contacts[0].phone}` },
          { label: 'People to call', value: String(contacts.length) },
          { label: 'Left blank (not printed)', value: missing.length ? missing.join(', ') : 'nothing' }
        ],
        text: lines.join('\n'),
        filename: 'emergency-card.txt',
        table: { caption: 'People to call', columns: ['#', 'Name', 'Relation', 'Phone'], rows: contacts.map((c, i) => [i + 1, c.who, c.relation || '—', c.phone]) },
        note: 'Saved only in this browser. Check the emergency numbers for your city (Rescue 1122 does not cover every area). Keep the card up to date when medicines or numbers change.'
      };
    }
  };
  return { meta, spec, phone };
});
