(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'area-converter', name: 'Area Converter', tagline: 'Square feet, marla, kanal, acres and hectares', features: ['Marla as 225 or 272.25 sq ft', 'Kanal, acre, hectare, square metres', 'All units at once'] };
  const SQFT = 0.09290304;
  function units(marlaSqft) {
    return [
      { id: 'sqft', label: 'Square feet', factor: SQFT }, { id: 'sqm', label: 'Square metres', factor: 1 }, { id: 'sqyd', label: 'Square yards (gaz)', factor: 0.83612736 },
      { id: 'marla', label: 'Marla', factor: marlaSqft * SQFT }, { id: 'kanal', label: 'Kanal (20 marla)', factor: 20 * marlaSqft * SQFT },
      { id: 'acre', label: 'Acres', factor: 4046.8564224 }, { id: 'ha', label: 'Hectares', factor: 10000 }, { id: 'sqkm', label: 'Square kilometres', factor: 1e6 }];
  }
  const spec = {
    inputs: [
      { id: 'value', label: 'Value', type: 'number', value: '1' },
      { id: 'from', label: 'From', type: 'select', value: 'kanal', options: units(225).map(u => ({ value: u.id, label: u.label })) },
      { id: 'marla', label: 'Size of one marla', type: 'select', value: '225', options: [{ value: '225', label: '225 sq ft (most housing societies, DHA, Bahria)' }, { value: '272.25', label: '272.25 sq ft (old revenue standard)' }, { value: '250', label: '250 sq ft (some areas)' }] }
    ],
    compute(v) {
      const x = L.num(v.value, 'Value', { min: 0 });
      const rows = L.convertUnits(units(Number(v.marla) || 225), x, v.from);
      return { items: rows.filter(r => r.id !== v.from).slice(0, 4).map(r => ({ label: r.label, value: L.fmtSmart(r.value, 4) })),
        table: { caption: 'All units', columns: ['Unit', 'Value'], rows: rows.map(r => [r.label, L.fmtSmart(r.value, 6)]) },
        note: 'Marla size differs by area; check your property papers.' };
    }
  };
  return { meta, spec, units };
});
