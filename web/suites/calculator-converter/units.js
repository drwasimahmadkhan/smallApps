// One converter for every quantity, built from the unit tables of the single converter apps, plus the reader that
// turns typed text such as "5 ft 8 in to cm" or "10 marla in sq ft" into a conversion.
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'), slug => require('../../apps/' + slug + '/logic.js'));
  else root.SuiteUnits = factory(root.SmallLib, slug => root.SmallApps[slug]);
})(typeof self !== 'undefined' ? self : this, function (L, app) {
  'use strict';
  const show = app('length-converter').show;
  const list = (slug, names) => app(slug).UNITS.map(u => Object.assign({ id: u.id, label: u.label, factor: u.factor }, unitNames(names[u.id])));
  // "sym | other names": how a unit is written after a number, then everything a person may type for it.
  function unitNames(text) {
    const [sym, rest] = text.split('|').map(s => s.trim());
    return { sym, names: [sym].concat((rest || '').split(',').map(s => s.trim()).filter(Boolean)) };
  }

  const FUEL = app('fuel-economy-converter').UNITS, FUEL_NAMES = {
    kmpl: 'km/l | kmpl, km per litre, km per liter, kilometres per litre, average', l100: 'L/100 km | l/100km, l100km, litres per 100 km, liters per 100 km',
    mpgus: 'mpg (US) | mpg, us mpg, mpg us, miles per gallon', mpguk: 'mpg (UK) | uk mpg, mpg uk, imperial mpg' };
  const FREQ_NAMES = { hz: 'Hz | hertz', khz: 'kHz | kilohertz', mhz: 'MHz | megahertz', ghz: 'GHz | gigahertz', thz: 'THz | terahertz', rpm: 'rpm | revolutions per minute, turns per minute' };
  const AREA_NAMES = {
    sqft: 'sq ft | sqft, square feet, square foot, ft2, ft²', sqyd: 'sq yd | sqyd, square yard, square yards, square gaz, gaz2, yd2, yd²', sqm: 'm² | sq m, sqm, square metre, square meter, m2',
    sarsai: 'sarsai | sirsai', marla: 'marla | marlas, marlay', kanal: 'kanal | kanals', acre_rev: 'revenue acre | killa, qilla', murabba: 'murabba | muraba',
    acre: 'acre | acres, ac', hectare: 'ha | hectare, hectares' };

  const QUANTITIES = [
    { id: 'length', name: 'Length', pair: ['ft', 'm'],
      units: () => list('length-converter', { m: 'm | metre, meter, mtr', km: 'km | kilometre, kilometer', cm: 'cm | centimetre, centimeter', mm: 'mm | millimetre, millimeter',
        in: 'in | inch, inches, "', ft: "ft | foot, feet, '", yd: 'yd | yard, gaz', mi: 'mi | mile', nmi: 'nmi | nautical mile', um: 'µm | um, micron, micrometre, micrometer' }),
      extras: x => [['Feet and inches', app('length-converter').feetInches(x.m), x.m < 1e9]] },
    { id: 'area', name: 'Area', pair: ['marla', 'sqft'], marla: true,
      units: marla => app('land-area-calculator-marla-kanal').units(marla).map(u => Object.assign({}, u, unitNames(AREA_NAMES[u.id])))
        .concat({ id: 'sqkm', label: 'Square kilometres', factor: 1e6 * 10.763910416709722, sym: 'km²', names: ['km²', 'sq km', 'sqkm', 'square kilometre', 'square kilometer', 'km2'] }),
      extras: x => [['Kanal, marla and sarsai', app('land-area-calculator-marla-kanal').kanalMarlaSarsai(x.marla), x.marla < 1e9]] },
    { id: 'weight', name: 'Weight', pair: ['kg', 'lb'],
      units: () => list('weight-converter', { kg: 'kg | kilogram, kilo, kgs', g: 'g | gram, gm, gms', mg: 'mg | milligram', lb: 'lb | lbs, pound', oz: 'oz | ounce', t: 't | tonne, ton, metric ton', tola: 'tola | tolas, tole',
        masha: 'masha | mashas', ratti: 'ratti | rattis', seer: 'seer | ser', maund40: 'maund (40 kg) | maund, man, mann', maund: 'maund (old) | old maund', ct: 'ct | carat, karat', st: 'st | stone' }),
      extras: x => [['Pounds and ounces', app('weight-converter').poundsOunces(x.g), x.g < 1e9], ['Tola, masha and ratti', app('weight-converter').tolaMashaRatti(x.g), x.g < 1e7]] },
    { id: 'volume', name: 'Volume', pair: ['l', 'galuk'],
      units: () => list('volume-converter', { l: 'L | litre, liter, ltr', ml: 'ml | millilitre, milliliter, cc, cm3', m3: 'm³ | m3, cubic metre, cubic meter', galus: 'US gal | gal, gallon, us gallon',
        galuk: 'UK gal | uk gallon, imperial gallon, imp gal', ft3: 'cu ft | cft, ft3, cubic feet, cubic foot, ft³', cup: 'cup | cups, metric cup', tbsp: 'tbsp | tablespoon', tsp: 'tsp | teaspoon', floz: 'fl oz | us fl oz, fluid ounce, floz, oz',
        cupus: 'US cup | us cups', ptus: 'US pt | us pint, pint, pt', ptuk: 'UK pt | uk pint', flozuk: 'UK fl oz | uk fluid ounce', in3: 'cu in | in3, cubic inch, cubic inches' }) },
    { id: 'temperature', name: 'Temperature', pair: ['c', 'f'], negative: true,
      units: () => [{ id: 'c', label: 'Celsius', sym: '°C', names: ['°C', 'c', 'celsius', 'centigrade', 'deg c', 'degree c', 'degrees c', 'degrees celsius'] },
        { id: 'f', label: 'Fahrenheit', sym: '°F', names: ['°F', 'f', 'fahrenheit', 'deg f', 'degree f', 'degrees f', 'degrees fahrenheit'] }, { id: 'k', label: 'Kelvin', sym: 'K', names: ['K', 'kelvin'] }],
      all: (x, from) => app('temperature-converter').convert(x, from), show: n => L.fmtSmart(Math.abs(n) < 0.005 ? 0 : n, 2) },
    { id: 'speed', name: 'Speed', pair: ['kmh', 'mph'],
      units: () => list('speed-converter', { kmh: 'km/h | kmh, kph, kmph, km per hour, kilometres per hour', mph: 'mph | miles per hour, mi/h', ms: 'm/s | mps, metres per second, meters per second', kn: 'knots | knot, kn, kt', fts: 'ft/s | fps, feet per second' }) },
    { id: 'time', name: 'Time', pair: ['h', 'min'],
      units: () => list('time-converter', { ms: 'ms | millisecond, msec', s: 's | sec, second', min: 'min | mins, minute', h: 'h | hr, hrs, hour', d: 'days | day, d', wk: 'weeks | week, wk', mo: 'months | month, mo', yr: 'years | year, yr' }),
      extras: x => [['In days, hours, minutes', app('time-converter').breakdown(x.s), x.s >= 60 && x.s < 1e12]] },
    { id: 'data', name: 'Data size', pair: ['GB', 'MB'],
      units: () => list('data-size-converter', { b: 'bit | bits', B: 'B | byte', KB: 'KB | kilobyte', KiB: 'KiB | kibibyte', MB: 'MB | megabyte', MiB: 'MiB | mebibyte', GB: 'GB | gigabyte', GiB: 'GiB | gibibyte', TB: 'TB | terabyte', TiB: 'TiB | tebibyte',
        PB: 'PB | petabyte', PiB: 'PiB | pebibyte', Mb: 'Mb | Mbit, megabit', Gb: 'Gb | Gbit, gigabit', kb: 'kb | kbit, kilobit' }) },
    { id: 'pressure', name: 'Pressure', pair: ['psi', 'bar'],
      units: () => list('pressure-converter', { pa: 'Pa | pascal', kpa: 'kPa | kilopascal', mpa: 'MPa | megapascal', bar: 'bar | bars', mbar: 'mbar | hpa, millibar', psi: 'psi | lb/in2, pounds per square inch', atm: 'atm | atmosphere', mmhg: 'mmHg | mm hg, torr', inhg: 'inHg | in hg', kgcm2: 'kgf/cm² | kg/cm2, kgf/cm2, kg/cm²' }) },
    { id: 'energy', name: 'Energy', pair: ['kwh', 'btu'],
      units: () => list('energy-converter', { j: 'J | joule', kj: 'kJ | kilojoule', cal: 'cal | small calorie', kcal: 'kcal | kilocalorie, food calorie, calorie', wh: 'Wh | watt hour, watt-hour', kwh: 'kWh | kilowatt hour, kilowatt-hour, unit, bijli unit', btu: 'BTU | btus', ev: 'eV | electronvolt', mmbtu: 'MMBtu | million btu' }) },
    { id: 'power', name: 'Power', pair: ['hp', 'kw'],
      units: () => list('power-converter', { w: 'W | watt', kw: 'kW | kilowatt', mw: 'MW | megawatt', hp: 'hp | horsepower, bhp', ps: 'PS | metric hp, metric horsepower', ehp: 'hp (electric) | electric hp', btuh: 'BTU/h | btu per hour, btu/hr', ton: 'AC ton | ac tons, ton of refrigeration, tons of refrigeration', kcalh: 'kcal/h | kcal per hour' }) },
    { id: 'fuel', name: 'Fuel economy', pair: ['kmpl', 'l100'], positive: true,
      units: () => Object.keys(FUEL).map(id => Object.assign({ id, label: FUEL[id].label }, unitNames(FUEL_NAMES[id]))),
      all: (x, from) => app('fuel-economy-converter').convert(x, from) },
    { id: 'angle', name: 'Angle', pair: ['deg', 'rad'], negative: true,
      units: () => list('angle-converter', { deg: '° | deg, degree', rad: 'rad | radian', grad: 'grad | gradian, gon', turn: 'turn | revolution', arcmin: 'arcmin | arc minute, minute of arc', arcsec: 'arcsec | arc second, second of arc' }),
      extras: x => [['Degrees, minutes, seconds', app('angle-converter').dms(x.deg), Math.abs(x.deg) < 1e9]] },
    { id: 'frequency', name: 'Frequency', pair: ['mhz', 'ghz'], positive: true,
      units: () => Object.keys(FREQ_NAMES).map(id => Object.assign({ id, label: { hz: 'Hertz', khz: 'Kilohertz', mhz: 'Megahertz', ghz: 'Gigahertz', thz: 'Terahertz', rpm: 'Turns per minute' }[id], factor: app('frequency-converter').toHz(1, id) }, unitNames(FREQ_NAMES[id]))),
      extras: x => [['One cycle takes', app('frequency-converter').si(1 / x.hz, 's'), true]] }
  ];
  const MARLA_SIZES = [{ value: '225', label: '225 sq ft (most housing societies)' }, { value: '250', label: '250 sq ft (some schemes)' }, { value: '272.25', label: '272.25 sq ft (revenue record)' }];

  const quantity = id => QUANTITIES.find(q => q.id === id) || L.fail('Choose what to convert.');
  const units = (id, marla) => quantity(id).units(marlaSize(marla));
  function marlaSize(m) {
    const s = m === undefined || m === '' ? '225' : String(m);
    if (!MARLA_SIZES.some(x => x.value === s)) L.fail('Choose a marla size.');
    return Number(s);
  }

  /**
   * x of unit `from` in every unit of the quantity: { q, from, to, rows: [{ id, label, sym, value, text }], target, extras }.
   * `to` picks the main answer; left out, it is the usual partner of `from`.
   */
  function convert(qid, x, from, to, opts) {
    const q = quantity(qid), us = units(qid, opts && opts.marla), f = us.find(u => u.id === from);
    if (!f) L.fail('Choose a unit to convert from.');
    const n = L.num(x, 'the ' + q.name.toLowerCase(), q.negative ? {} : q.positive ? { positive: true } : { min: 0 });
    const all = q.all ? q.all(n, from) : null;
    const text = q.show || show;
    const rows = us.map(u => { const value = u.id === from ? n : all ? all[u.id] : n * f.factor / u.factor; return { id: u.id, label: u.label, sym: u.sym, value, text: text(value) }; });
    if (rows.some(r => !Number.isFinite(r.value))) L.fail('That number is too large to convert.');
    if (n > 0 && !q.negative && rows.some(r => r.value === 0)) L.fail('That number is too small to convert.');
    const target = rows.find(r => r.id === (to || partner(q, from)));
    if (!target) L.fail('Choose a unit to convert to.');
    const by = {};
    rows.forEach(r => { by[r.id] = r.value; });
    const extras = n < 0 && !q.negative || !q.extras ? [] : q.extras(by).filter(e => e[2]).map(e => ({ label: e[0], value: e[1] }));
    return { q, value: n, from: rows.find(r => r.id === from), target, rows, extras };
  }
  /** The main answer, short enough to read at a glance: 96.5606, 172.72, 0.00321. The full figure is in the list of units. */
  const headline = n => { const a = Math.abs(n); return a >= 1 && a < 1e15 ? L.fmtSmart(n, a >= 1000 ? 2 : 4) : a === 0 || a >= 1e-6 && a < 1 ? L.fmtSmart(Number(n.toPrecision(5)), 12) : show(n); };
  const withUnit = (text, sym) => text + (sym === '°' ? '' : ' ') + sym;
  /** The unit people most often want next to this one: kg and lb, cm and in, tola and g... */
  const PARTNERS = { length: { cm: 'in', in: 'cm', m: 'ft', km: 'mi', mi: 'km', mm: 'in', yd: 'm' }, area: { kanal: 'marla', sqft: 'marla', sqyd: 'marla', sqm: 'sqft', acre: 'kanal', acre_rev: 'kanal' }, weight: { tola: 'g', g: 'tola', maund40: 'kg', maund: 'kg', oz: 'g', seer: 'kg', st: 'kg', ct: 'g' },
    volume: { ml: 'floz', galus: 'l', galuk: 'l', ft3: 'l', m3: 'l', cup: 'ml', tbsp: 'ml', tsp: 'ml', floz: 'ml' }, time: { s: 'min', min: 'h', d: 'h', wk: 'd', mo: 'd', yr: 'd' }, energy: { kcal: 'kj', j: 'cal', kj: 'kcal' }, power: { w: 'hp', ton: 'btuh', btuh: 'ton' } };
  function partner(q, from) {
    const p = L.own(L.own(PARTNERS, q.id, {}), from);
    return p || (from === q.pair[1] ? q.pair[0] : q.pair[1]);
  }

  // ---------- reading typed text ----------
  const clean = s => s.replace(/\bsq\.?\s*/gi, 'sq ').replace(/\bcu\.?\s+/gi, 'cu ').replace(/\s+/g, ' ').trim().replace(/\.$/, '');
  let EXACT = null, LOWER = null;
  function index() {
    if (EXACT) return;
    EXACT = new Map(); LOWER = new Map();
    const add = (map, key, hit) => { if (!map.has(key)) map.set(key, []); if (!map.get(key).some(h => h.q === hit.q && h.u === hit.u)) map.get(key).push(hit); };
    for (const q of QUANTITIES) for (const u of units(q.id)) for (const name of u.names) {
      const hit = { q: q.id, u: u.id }, k = clean(name);
      add(EXACT, k, hit); add(LOWER, k.toLowerCase(), hit);
      if (/[a-z]{3,}$/i.test(k) && !/s$/i.test(k)) add(LOWER, k.toLowerCase() + 's', hit); // plurals: metres, tolas, inches are listed
    }
  }
  /** Every unit the text can mean, best first. Case matters only where it changes the unit (Mb and MB). */
  function findUnits(text) {
    index();
    const k = clean(String(text));
    if (!k) return [];
    return EXACT.get(k) || LOWER.get(k.toLowerCase()) || [];
  }

  const NUM = '(?:\\d{1,3}(?:,\\d{2,3})*,\\d{3}(?:\\.\\d+)?|\\d+(?:\\.\\d+)?(?:e[-+]?\\d+)?|\\.\\d+)';
  const FRACTION = { '½': 0.5, '¼': 0.25, '¾': 0.75, '⅓': 1 / 3, '⅔': 2 / 3, '⅛': 0.125 };
  const AMOUNT = new RegExp(`^(-?)(?:(\\d+)\\s+(\\d+)\\s*/\\s*(\\d+)|(\\d+)\\s*/\\s*(\\d+)|(${NUM})?\\s*([½¼¾⅓⅔⅛])|(${NUM}))\\s*`, 'i');
  /** Reads a number at the start of s: { n, rest } or null. Takes 1,250.5 and 2.5e3 and fractions such as 1/2, 1 1/2 and 1½. */
  function readAmount(s) {
    const m = AMOUNT.exec(s);
    if (!m) return null;
    const plain = t => Number(String(t).replace(/,/g, ''));
    if (m[4] === '0' || m[6] === '0') return null;
    const n = m[2] ? +m[2] + m[3] / m[4] : m[5] ? m[5] / m[6] : m[8] ? (m[7] ? plain(m[7]) : 0) + FRACTION[m[8]] : plain(m[9]);
    return { n: m[1] ? -n : n, rest: s.slice(m[0].length) };
  }

  /**
   * "5 ft 8 in", `5'8"`, "2 kanal 5 marla" or "37.5 c" -> every reading as { q, u, x } with x in unit u (the first one
   * typed). Parts must be of one quantity, each smaller than the last, or it is not a compound amount.
   */
  function readMeasure(text) {
    let s = String(text).trim().replace(/′/g, "'").replace(/[″”]/g, '"').replace(/''/g, '"');
    s = s.replace(/^(\d+)\s*'\s*(\d+(?:\.\d+)?)$/, "$1'$2\""); // 5'8 means 5 ft 8 in
    const parts = [];
    while (s) {
      const a = readAmount(s);
      if (!a) return [];
      const m = /^(\D+?)(?=\s*-?[\d½¼¾⅓⅔⅛]|$)/.exec(a.rest);
      // A unit may hold digits (m2, lb/in2, L/100 km), so the longest known name wins.
      let hits = [], used = 0;
      for (let end = a.rest.length; end > 0 && !hits.length; end--) if (end === a.rest.length || /[\s\d½¼¾⅓⅔⅛]/.test(a.rest[end])) { hits = findUnits(a.rest.slice(0, end)); used = end; }
      if (!hits.length && m) { hits = findUnits(m[1]); used = m[1].length; }
      if (!hits.length) return [];
      parts.push({ n: a.n, hits });
      s = a.rest.slice(used).replace(/^\s*(?:,|and\b|&)?\s*/i, '');
      if (parts.length > 4) return [];
    }
    if (!parts.length) return [];
    return parts[0].hits.map(h => {
      if (parts.length === 1) return { q: h.q, u: h.u, x: parts[0].n, parts: 1 };
      const us = units(h.q), first = us.find(u => u.id === h.u);
      let x = parts[0].n, last = first.factor;
      if (!last || x < 0) return null;
      for (const p of parts.slice(1)) {
        const hit = p.hits.find(k => k.q === h.q), u = hit && us.find(k => k.id === hit.u);
        if (!u || p.n < 0 || u.factor >= last) return null;
        x += p.n * u.factor / first.factor; last = u.factor;
      }
      return { q: h.q, u: h.u, x, parts: parts.length };
    }).filter(Boolean);
  }

  /**
   * "5 ft 8 in to cm" -> { q, x, from, to, typed }; "10 marla" -> without `to`; "5 kg to cm" -> { mismatch: [from, to] };
   * null when the text is not a conversion. `typed` is the amount as written, for "5 ft 8 in" and the like.
   */
  function read(text) {
    const s = String(text).trim().replace(/^(?:convert|what is|how much is|how many)\s+/i, '').replace(/[?=]+\s*$/, '').trim();
    if (!s || s.length > 100) return null;
    // "in" is both a unit and a joining word (5 in in cm), so every place it could join is tried, from the last one.
    const joins = [], re = /\s+(?:to|into|in|as|=|->|→)\s+|\s*(?:->|→|=)\s*/gi;
    for (let m; (m = re.exec(s));) { joins.push(m); re.lastIndex = m.index + 1; }
    let mismatch = null;
    for (const m of joins.reverse()) {
      const typed = s.slice(0, m.index).trim(), left = readMeasure(typed), right = findUnits(s.slice(m.index + m[0].length));
      for (const a of left) { const b = right.find(r => r.q === a.q); if (b) return { q: a.q, x: a.x, from: a.u, to: b.u, typed: a.parts > 1 ? typed : '' }; }
      if (left.length && right.length && !mismatch) mismatch = { mismatch: [quantity(left[0].q).name, quantity(right[0].q).name] };
    }
    const one = readMeasure(s)[0];
    return one ? { q: one.q, x: one.x, from: one.u, typed: one.parts > 1 ? s : '' } : mismatch;
  }

  return { QUANTITIES: QUANTITIES.map(q => ({ id: q.id, name: q.name, pair: q.pair, marla: !!q.marla })), MARLA_SIZES, units, convert, findUnits, readMeasure, read, show, headline, withUnit };
});
