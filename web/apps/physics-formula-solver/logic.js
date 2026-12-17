(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'physics-formula-solver',
    name: 'Physics Formula Solver',
    tagline: 'Speed, force, energy and power solved for any unknown',
    features: ['Nine school formulas: speed, acceleration, force, kinetic and potential energy, work, power (two forms) and momentum', 'Type the values you know with their units; leave out the one to find',
      'Mixed units are converted for you: km and km/h, minutes and hours, grams, kJ, kWh, calories, horsepower', 'Shows the rearranged formula and the working in SI units, and the answer in several units',
      'Refuses impossible cases (zero time, negative mass or kinetic energy) instead of giving nonsense']
  };

  // Units per kind: size of one unit in SI.
  const UNITS = {
    length: { m: 1, km: 1000, cm: 0.01, mm: 0.001, mi: 1609.344, ft: 0.3048 },
    time: { s: 1, sec: 1, ms: 0.001, min: 60, h: 3600, hr: 3600 },
    speed: { 'm/s': 1, 'km/h': 1 / 3.6, 'km/hr': 1 / 3.6, kmph: 1 / 3.6, kph: 1 / 3.6, mph: 0.44704, 'cm/s': 0.01 },
    mass: { kg: 1, g: 0.001, t: 1000, lb: 0.45359237 },
    accel: { 'm/s2': 1, 'm/s^2': 1, 'm/s²': 1 },
    force: { N: 1, kN: 1000 },
    energy: { J: 1, kJ: 1000, MJ: 1e6, Wh: 3600, kWh: 3.6e6, cal: 4.184, kcal: 4184 },
    power: { W: 1, kW: 1000, MW: 1e6, hp: 745.69987158227 },
    momentum: { 'kg m/s': 1, 'kg·m/s': 1, 'N s': 1, Ns: 1 }
  };
  const SI = { length: 'm', time: 's', speed: 'm/s', mass: 'kg', accel: 'm/s²', force: 'N', energy: 'J', power: 'W', momentum: 'kg·m/s' };
  const SHOW = { length: ['m', 'km', 'cm', 'ft'], time: ['s', 'min', 'h'], speed: ['m/s', 'km/h', 'mph'], mass: ['kg', 'g', 'lb'], accel: ['m/s²'],
    force: ['N', 'kN'], energy: ['J', 'kJ', 'kWh', 'kcal'], power: ['W', 'kW', 'hp'], momentum: ['kg·m/s'] };
  const NAMES = { d: 'distance', t: 'time', v: 'speed', u: 'starting speed', a: 'acceleration', f: 'force', m: 'mass', ke: 'kinetic energy',
    pe: 'potential energy', h: 'height', w: 'work (energy)', p: 'power' };

  const sq = x => x * x;
  const FORMULAS = {
    speed: { label: 'Speed: v = d / t', show: 'v = d / t', vars: { v: 'speed', d: 'length', t: 'time' },
      solve: { v: ['d / t', k => k.d / k.t], d: ['v × t', k => k.v * k.t], t: ['d / v', k => k.d / k.v] } },
    accel: { label: 'Acceleration: a = (v − u) / t', show: 'a = (v − u) / t', vars: { a: 'accel', v: 'speed', u: 'speed', t: 'time' },
      solve: { a: ['(v − u) / t', k => (k.v - k.u) / k.t], v: ['u + a × t', k => k.u + k.a * k.t], u: ['v − a × t', k => k.v - k.a * k.t], t: ['(v − u) / a', k => (k.v - k.u) / k.a] } },
    force: { label: 'Force: F = m × a', show: 'F = m × a', vars: { f: 'force', m: 'mass', a: 'accel' },
      solve: { f: ['m × a', k => k.m * k.a], m: ['F / a', k => k.f / k.a], a: ['F / m', k => k.f / k.m] } },
    ke: { label: 'Kinetic energy: KE = ½ m v²', show: 'KE = ½ × m × v²', vars: { ke: 'energy', m: 'mass', v: 'speed' },
      solve: { ke: ['½ × m × v²', k => 0.5 * k.m * sq(k.v)], m: ['2 × KE / v²', k => 2 * k.ke / sq(k.v)], v: ['√(2 × KE / m)', k => Math.sqrt(2 * k.ke / k.m)] } },
    pe: { label: 'Potential energy: PE = m g h', show: 'PE = m × g × h', vars: { pe: 'energy', m: 'mass', h: 'length' }, usesG: true,
      solve: { pe: ['m × g × h', k => k.m * k.g * k.h], m: ['PE / (g × h)', k => k.pe / (k.g * k.h)], h: ['PE / (m × g)', k => k.pe / (k.m * k.g)] } },
    work: { label: 'Work: W = F × d', show: 'W = F × d', vars: { w: 'energy', f: 'force', d: 'length' },
      solve: { w: ['F × d', k => k.f * k.d], f: ['W / d', k => k.w / k.d], d: ['W / F', k => k.w / k.f] } },
    power: { label: 'Power: P = W / t (energy per time)', show: 'P = W / t', vars: { p: 'power', w: 'energy', t: 'time' },
      solve: { p: ['W / t', k => k.w / k.t], w: ['P × t', k => k.p * k.t], t: ['W / P', k => k.w / k.p] } },
    powerv: { label: 'Power: P = F × v (force times speed)', show: 'P = F × v', vars: { p: 'power', f: 'force', v: 'speed' },
      solve: { p: ['F × v', k => k.f * k.v], f: ['P / v', k => k.p / k.v], v: ['P / F', k => k.p / k.f] } },
    momentum: { label: 'Momentum: p = m × v', show: 'p = m × v', vars: { p: 'momentum', m: 'mass', v: 'speed' }, rename: { p: ['p', 'momentum'] },
      solve: { p: ['m × v', k => k.m * k.v], m: ['p / v', k => k.p / k.v], v: ['p / m', k => k.p / k.m] } }
  };
  // What a learner may type for each variable.
  const ALIASES = { s: 'd', distance: 'd', time: 't', speed: 'v', velocity: 'v', force: 'f', mass: 'm', 'k.e.': 'ke', ek: 'ke', 'p.e.': 'pe', ep: 'pe', gpe: 'pe', work: 'w', power: 'p', height: 'h', acceleration: 'a' };
  const DISPLAY = { f: 'F', ke: 'KE', pe: 'PE', w: 'W', p: 'P' };
  let current = null; // the formula being solved, for its own variable names (p is momentum in p = m v)
  const disp = k => (current && current.rename && current.rename[k] ? current.rename[k][0] : DISPLAY[k] || k);
  const full = k => (current && current.rename && current.rename[k] ? current.rename[k][1] : NAMES[k]);

  function sig(x, n) {
    if (!Number.isFinite(x)) return '—';
    if (x === 0) return '0';
    const a = Math.abs(x);
    if (a >= 1e12 || a < 1e-6) {
      const [mant, e] = x.toExponential(n - 1).split('e');
      return `${Number(mant)} × 10^${Number(e)}`;
    }
    return Number(x.toPrecision(n)).toLocaleString('en-US', { maximumFractionDigits: 12 });
  }

  function findUnit(kind, u) {
    const table = UNITS[kind];
    if (L.hasOwn(table, u)) return table[u];
    // "kj" or "KM" are read as kJ and km, but never a capital M (mega) from a small m (milli).
    const match = Object.keys(table).find(k => k.toLowerCase() === u.toLowerCase() && !k.startsWith('M'));
    return match === undefined ? null : table[match];
  }

  /** Read "d = 120 km" lines (or ; separated) into SI values for the chosen formula. */
  function readKnowns(text, f, gDefault) {
    current = f;
    const parts = String(text === undefined || text === null ? '' : text).split(/[\n;]/).map(s => s.trim()).filter(s => s && !s.startsWith('#'));
    const known = {};
    const given = [];
    for (const part of parts) {
      const m = /^([A-Za-z][A-Za-z.]*)\s*=\s*([+-]?[\d.,]+(?:[eE][+-]?\d+)?)\s*(.*)$/.exec(part);
      if (!m) L.fail(`"${part}" is not understood. Write each value like d = 120 km or m = 5 kg.`);
      let name = m[1].toLowerCase();
      if (L.hasOwn(ALIASES, name)) name = ALIASES[name];
      if (name === 'g' && f.usesG) { known.g = L.num(m[2], 'g', { positive: true, max: 1000 }); given.push('g'); continue; }
      if (!L.hasOwn(f.vars, name)) L.fail(`"${m[1]}" is not in ${f.show}. Use ${Object.keys(f.vars).map(k => disp(k)).join(', ')}${f.usesG ? ' (and g)' : ''}.`);
      if (L.hasOwn(known, name)) L.fail(`${disp(name)} is given twice.`);
      const kind = f.vars[name];
      const value = L.num(m[2], `${disp(name)} (${full(name)})`, { min: -1e15, max: 1e15 });
      const unitText = m[3].trim();
      let factor = 1;
      if (unitText) {
        factor = findUnit(kind, unitText);
        if (factor === null) L.fail(`"${unitText}" is not a unit of ${kindName(kind)} here. Use ${Object.keys(UNITS[kind]).join(', ')}.`);
      }
      known[name] = value * factor;
      given.push(name);
    }
    if (f.usesG && known.g === undefined) known.g = gDefault;
    return { known, given };
  }
  function kindName(kind) { return { accel: 'acceleration', momentum: 'momentum' }[kind] || kind; }

  /** Solve formula key for the one variable not in known (SI values). */
  function solve(key, known) {
    const f = L.choice(FORMULAS, key, 'formula');
    current = f;
    const missing = Object.keys(f.vars).filter(k => known[k] === undefined);
    if (missing.length === 0) L.fail(`All the values of ${f.show} are given: leave out the one you want to find.`);
    if (missing.length > 1) L.fail(`Give all but one value of ${f.show}: ${missing.map(k => disp(k)).join(' and ')} ${missing.length === 2 ? 'are both' : 'are all'} missing.`);
    const x = missing[0];
    const k = known;
    // Values that would make the formula divide by zero or take a square root of a negative number.
    const pos = (n, msg) => { if (k[n] !== undefined && !(k[n] > 0)) L.fail(msg); };
    pos('t', 'Time must be greater than 0.');
    pos('m', 'Mass must be greater than 0.');
    if (key === 'ke' && k.ke !== undefined && k.ke < 0) L.fail('Kinetic energy cannot be negative.');
    const [rearranged, fn] = f.solve[x];
    const zeroDiv = { speed: { t: 'v' }, accel: { t: 'a' }, force: { m: 'a' }, ke: { m: 'v' }, pe: { m: 'h', h: 'm' }, work: { f: 'd', d: 'f' },
      power: { w: 'p', t: 'p' }, powerv: { f: 'v', v: 'f' }, momentum: { m: 'v', v: 'm' } }[key];
    const div = zeroDiv && zeroDiv[x];
    if (div && k[div] === 0) L.fail(`${disp(div)} is 0, so ${disp(x)} cannot be found (it would mean dividing by zero).`);
    if (key === 'pe' && x !== 'pe' && k.g === 0) L.fail('g cannot be 0.');
    const value = fn(k);
    if (!Number.isFinite(value)) L.fail('The answer is too large to show: check the values and units.');
    if (x === 't' && value <= 0) L.fail(`These values give a time of ${sig(value, 4)} s, which is impossible: check the signs of the speeds and acceleration.`);
    if (x === 'm' && value <= 0) L.fail(`These values give a mass of ${sig(value, 4)} kg, which is impossible: check the signs of the values.`);
    return { name: x, value: value === 0 ? 0 : value, rearranged, kind: f.vars[x] };
  }

  const spec = {
    inputs: [
      { id: 'formula', label: 'Formula', type: 'select', value: 'speed', options: Object.keys(FORMULAS).map(k => ({ value: k, label: FORMULAS[k].label })) },
      { id: 'known', label: 'Values you know (one per line, leave out the unknown)', type: 'textarea', rows: 4, value: 'd = 120 km\nt = 1.5 h', wide: true,
        help: 'Names: d (distance), t (time), v (speed), u (starting speed), a (acceleration), F (force), m (mass), KE, PE, h (height), W (work), P (power), p (momentum). Units such as km, min, h, km/h, g, kJ, kWh, kcal, hp; no unit means SI (m, s, kg, N, J, W).' },
      { id: 'g', label: 'Gravity g (m/s², for potential energy)', type: 'number', value: '9.81', help: '9.81 on Earth; 1.62 on the Moon.' }
    ],
    compute(v) {
      const key = v.formula === undefined || v.formula === '' ? 'speed' : v.formula;
      const f = L.choice(FORMULAS, key, 'formula');
      const g = L.num(v.g, 'Gravity g', { positive: true, max: 1000 });
      const { known, given } = readKnowns(v.known, f, g);
      if (!given.filter(n => n !== 'g').length) L.fail(`Type the values you know, like ${Object.keys(f.vars).slice(1).map(n => (disp(n)) + ' = …').join(' and ')}.`);
      const r = solve(key, known);
      const nm = disp(r.name);
      const unit = SI[r.kind];
      const subst = r.rearranged.replace(/KE|PE|[a-zA-Z]+/g, tok => {
        const k = tok.toLowerCase();
        if (k === 'g' && f.usesG) return sig(known.g, 6);
        return known[k] !== undefined ? '(' + sig(known[k], 6) + ')' : tok;
      });
      const other = SHOW[r.kind].map(u => [u, r.value / (UNITS[r.kind][u] || UNITS[r.kind][u.replace('²', '2')] || 1)]);
      const steps = [`Formula: ${f.show}`, `Rearranged for ${nm}: ${nm} = ${r.rearranged}`,
        'Known values in SI units:', ...Object.keys(f.vars).filter(k => k !== r.name).map(k => `  ${disp(k)} (${full(k)}) = ${sig(known[k], 6)} ${SI[f.vars[k]]}`),
        ...(f.usesG ? [`  g = ${sig(known.g, 6)} m/s²`] : []),
        `${nm} = ${subst} = ${sig(r.value, 6)} ${unit}`];
      return {
        items: [
          { label: `${nm} (${full(r.name)})`, value: `${sig(r.value, 4)} ${unit}` },
          { label: 'In other units', value: other.slice(1).map(([u, x]) => `${sig(x, 4)} ${u}`).join(' · ') || `${sig(r.value, 4)} ${unit} (SI only)` },
          { label: 'Formula used', value: `${nm} = ${r.rearranged}` }
        ],
        text: steps.join('\n'),
        table: { caption: `${nm} in different units`, columns: ['Unit', 'Value'], rows: other.map(([u, x]) => [u, sig(x, 6)]) },
        note: (r.name === 'v' && key === 'ke' ? 'From kinetic energy only the size of the speed can be found, not its direction. ' : '') + 'Answers are rounded to 4 significant figures (6 in the working).'
      };
    }
  };
  return { meta, spec, solve, readKnowns, FORMULAS };
});
