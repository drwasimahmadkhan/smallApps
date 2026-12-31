// Which tools the Calculator & Converter suite has, and which existing apps each one merges. See shared/suite-core.js.
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SuiteTools = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { id: 'calculator-converter', name: 'Calculator & Converter', tagline: 'One place for every sum, unit and measurement',
    description: 'Scientific calculator, unit converter with marla, kanal and tola, percentages, dates, room and electricity planners. Works offline.', others: [{ name: 'Business Desk', href: '../business/index.html' }, { name: 'Design Studio', href: '../design-media/index.html' }, { name: 'Developer & Security Toolbox', href: '../dev-security/index.html' }, { name: 'Family Organiser', href: '../family/index.html' }, { name: 'Health Planner', href: '../health/index.html' }, { name: 'Money Planner', href: '../money/index.html' }, { name: 'Planner & Travel', href: '../planner-travel/index.html' }, { name: 'Study Desk', href: '../study/index.html' }, { name: 'Writing Desk', href: '../text-writing/index.html' }],
    scripts: ['../../shared/suite-math.js', 'units.js', 'answer.js', 'tools.js', 'screens.js'] };

  const text = x => String(x === undefined || x === null ? '' : x).trim();
  const number = x => { const n = Number(text(x).replace(/,/g, '')); return text(x) !== '' && Number.isFinite(n) ? n : null; };
  /** A length typed in `unit` as feet, for the apps that only take feet. Text that is not a number is handed on, to be refused there. */
  const feet = (x, unit) => { const n = number(x); return n === null ? x : String(unit === 'm' ? n / 0.3048 : n); };
  const DOOR_SQFT = 1.9 / 0.09290304, WINDOW_SQFT = 1.5 / 0.09290304; // the same 1.9 m² door and 1.5 m² window as the paint sum

  // ---------- room planner: one set of measurements for five sums ----------
  const ROOM = [
    { id: 'unit', label: 'Measured in', type: 'select', value: 'ft', options: [{ value: 'ft', label: 'Feet' }, { value: 'm', label: 'Metres' }] },
    { id: 'l', label: 'Length', type: 'number', value: '14' }, { id: 'w', label: 'Width', type: 'number', value: '12' }, { id: 'h', label: 'Wall height', type: 'number', value: '10' },
    { id: 'doors', label: 'Doors', type: 'number', value: '1' }, { id: 'windows', label: 'Windows', type: 'number', value: '1' }];
  function checkRoom(s) {
    const max = s.unit === 'm' ? 60 : 200;
    const l = L.num(s.l, 'the length', { positive: true, max }), w = L.num(s.w, 'the width', { positive: true, max }), h = L.num(s.h, 'the wall height', { positive: true, max: s.unit === 'm' ? 20 : 65 });
    const d = L.num(text(s.doors) || '0', 'doors', { integer: true, min: 0, max: 50 }), n = L.num(text(s.windows) || '0', 'windows', { integer: true, min: 0, max: 50 });
    const k = s.unit === 'm' ? 1 / 0.3048 : 1;
    if (d * DOOR_SQFT + n * WINDOW_SQFT >= 2 * (l + w) * h * k * k) L.fail('The doors and windows take up all the wall area. Check the numbers.');
  }
  /** Brick walls round a room: the length along the middle of the wall is the inside edge plus one wall thickness at each corner. */
  function roomWalls(s, own) {
    const l = number(feet(s.l, s.unit)), w = number(feet(s.w, s.unit)), t = (number(own.thick) || 0) / 12;
    return { length: String(2 * (l + w) + 4 * t), height: feet(s.h, s.unit), openings: String((number(s.doors) || 0) * DOOR_SQFT + (number(s.windows) || 0) * WINDOW_SQFT) };
  }

  // ---------- power planner: one list of appliances for the bill, the UPS and solar ----------
  const APPLIANCES = { id: 'list', label: 'Your appliances', type: 'rows', rowName: 'appliance', wide: true, columns: [
    { id: 'name', label: 'Appliance', placeholder: 'Fan' }, { id: 'watts', label: 'Watts each', type: 'number' }, { id: 'qty', label: 'How many', type: 'number', value: '1' },
    { id: 'day', label: 'Hours by day', type: 'number', value: '0' }, { id: 'night', label: 'Hours by night', type: 'number', value: '0' },
    { id: 'ups', label: 'On UPS', type: 'select', value: 'no', options: [{ value: 'no', label: 'No' }, { value: 'yes', label: 'Yes' }] }],
  value: [{ name: 'Ceiling fan', watts: '80', qty: '3', day: '6', night: '8', ups: 'yes' }, { name: 'LED bulb', watts: '12', qty: '6', day: '0', night: '6', ups: 'yes' },
    { name: 'Fridge (average draw)', watts: '100', qty: '1', day: '12', night: '12', ups: 'no' }, { name: '1.5 ton inverter AC (average draw)', watts: '1100', qty: '1', day: '3', night: '5', ups: 'no' }] };
  const used = list => (Array.isArray(list) ? list : []).filter(r => ['name', 'watts', 'day', 'night'].some(k => text(r[k]) && text(r[k]) !== '0'));
  function checkList(s) {
    const rows = used(s.list);
    if (!rows.length) L.fail('Add at least one appliance with its watts and hours.');
    rows.forEach((r, i) => {
      const n = text(r.name) || `appliance ${i + 1}`;
      L.num(r.watts, `watts of ${n}`, { min: 0, max: 50000 });
      L.num(text(r.qty) || '1', `how many of ${n}`, { integer: true, min: 0, max: 500 });
      if (L.num(text(r.day) || '0', `hours by day of ${n}`, { min: 0, max: 24 }) + L.num(text(r.night) || '0', `hours by night of ${n}`, { min: 0, max: 24 }) > 24) L.fail(`The hours of ${n} add up to more than 24.`);
    });
  }
  const upsWatts = list => used(list).filter(r => r.ups === 'yes').reduce((t, r) => t + number(r.watts) * (text(r.qty) ? number(r.qty) : 1), 0);

  // ---------- one screen for sizes of a display ----------
  const gcd = (a, b) => (b ? gcd(b, a % b) : a);
  /** 1920 and 1080 as "16:9"; shapes that do not reduce to small numbers as a decimal, like 2.3704. */
  function ratioOf(w, h) {
    const a = number(w), b = number(h);
    if (!(a > 0) || !(b > 0)) return '';
    const g = Number.isInteger(a) && Number.isInteger(b) ? gcd(a, b) : 1;
    return a / g <= 1000 && b / g <= 1000 ? `${a / g}:${b / g}` : String(Math.round(a / b * 1e4) / 1e4);
  }

  /** Labels with the letter the formula under the result uses: "Length (a)". */
  const lettered = labels => { const out = {}; Object.keys(labels).forEach(k => { out[k] = `${labels[k]} (${k})`; }); return out; };
  const is = (id, ...values) => v => values.includes(String(v[id]));
  const tools = [
    { id: 'calculator', name: 'Calculator', icon: 'calculator', group: 'Every day', blurb: 'Everyday and scientific, with a history you can reuse', words: 'scientific sin cos tan log root power sum add multiply divide plus minus', screen: 'calculator', apps: ['scientific-calculator'] },
    { id: 'convert', name: 'Convert units', icon: 'convert', group: 'Every day', blurb: 'Length, area, weight, volume, temperature and 9 more on one screen', screen: 'convert',
      words: 'converter unit length area weight volume temperature speed time data size pressure energy power fuel economy angle frequency marla kanal tola feet metre kg pound gallon litre celsius fahrenheit mb gb psi bar kwh horsepower mpg',
      apps: ['length-converter', 'area-converter', 'weight-converter', 'volume-converter', 'temperature-converter', 'speed-converter', 'time-converter', 'data-size-converter', 'pressure-converter', 'energy-converter', 'power-converter', 'fuel-economy-converter', 'angle-converter', 'frequency-converter'] },
    { id: 'percent', name: 'Percent & prices', icon: 'percent', group: 'Every day', blurb: 'Percentages, discount, tax and splitting a bill', words: 'percentage money', tabs: [
      { id: 'percent', name: 'Percentage', words: 'percent of increase decrease', parts: [{ app: 'percentage-calculator', own: { mode: { label: 'I want to' } },
        short: { mode: { of: 'Find a percent of a number', what: 'See what percent one number is of another', change: 'Find the percent change', add: 'Add a percent', sub: 'Take off a percent', reverse: 'Find the price before a percent was added' } },
        labels: v => ({ of: { a: 'Percent', b: 'Of this number' }, what: { a: 'This number', b: 'Is what % of' }, change: { a: 'From', b: 'To' }, add: { a: 'Start with', b: 'Add (%)' }, sub: { a: 'Start with', b: 'Take off (%)' }, reverse: { a: 'Price or value now', b: '% that was added' } }[v.mode] || {}) }] },
      { id: 'change', name: 'Change over time', words: 'percentage change growth increase decrease series', parts: [{ app: 'percentage-change-calculator', when: { from: is('mode', 'two'), to: is('mode', 'two'), periods: is('mode', 'two'), series: is('mode', 'series') }, own: { series: { label: 'Values, one per line' } } }] },
      { id: 'discount', name: 'Discount', words: 'sale price off coupon', parts: [{ app: 'discount-calculator' }] },
      { id: 'tax', name: 'Sales tax (GST)', words: 'vat gst tax', parts: [{ app: 'sales-tax-gst-calculator' }] },
      { id: 'tip', name: 'Tip & split', words: 'restaurant bill share people', parts: [{ app: 'tip-calculator', when: { tipOn: v => number(v.tax) > 0 } }] }] },
    { id: 'dates', name: 'Dates & time', icon: 'calendar', group: 'Every day', blurb: 'Days between dates, working days, age and time zones', words: 'calendar date', tabs: [
      { id: 'between', name: 'Between two dates', words: 'days difference working days weekdays holidays count duration', shared: [{ use: 'date-difference-calculator/a', label: 'From' }, { use: 'date-difference-calculator/b', label: 'To' }], parts: [
        { app: 'date-difference-calculator', name: 'Time between', from: s => ({ a: s.a, b: s.b }) },
        { app: 'working-days-calculator', name: 'Working days', from: s => ({ start: s.a, end: s.b }) }] },
      { id: 'day', name: 'About a date', words: 'weekday day of the week leap year week number', shared: [{ use: 'date-to-day-finder/date', label: 'Date' }], parts: [
        { app: 'date-to-day-finder', name: 'Day of the week', from: s => ({ date: s.date }), hide: ['today'] },
        { app: 'leap-year-checker', name: 'Leap year', from: s => ({ year: text(s.date).slice(0, 4) }) }] },
      { id: 'age', name: 'Age', words: 'birthday born how old', parts: [{ app: 'age-calculator', own: { on: { label: 'Age on (blank = today)' } } }] },
      { id: 'hours', name: 'Hours worked', words: 'time duration start end break shift', parts: [{ app: 'time-duration-calculator' }] },
      { id: 'add', name: 'Add up times', words: 'hours and minutes sum total timesheet', parts: [{ app: 'hours-and-minutes-calculator' }] },
      { id: 'zones', name: 'Time zones', words: 'time zone world clock london dubai new york', parts: [{ app: 'time-zone-converter' }] }] },
    { id: 'chance', name: 'Dice, coin & random', icon: 'dice', group: 'Every day', blurb: 'Roll, flip or draw numbers fairly', words: 'random number generator lucky draw ludo toss', tabs: [
      { id: 'dice', name: 'Dice', words: 'roll', parts: [{ app: 'dice-roller' }] }, { id: 'coin', name: 'Coin', words: 'flip toss heads tails', parts: [{ app: 'coin-flipper' }] },
      { id: 'number', name: 'Random numbers', words: 'lucky draw lottery generator', parts: [{ app: 'random-number-generator' }] }] },

    { id: 'room', name: 'Room planner', icon: 'room', group: 'Home', blurb: 'Measure once: paint, tiles, AC size, bricks and concrete', words: 'paint tile tiles air conditioner ac ton bricks cement concrete slab wall floor', tabs: [
      { id: 'room', name: 'Room', shared: ROOM, check: checkRoom, parts: [
        { app: 'paint-calculator', name: 'Paint for the walls', from: s => ({ unit: s.unit, l: s.l, w: s.w, h: s.h, doors: s.doors, windows: s.windows }) },
        { app: 'tile-calculator', name: 'Floor tiles', from: s => ({ unit: s.unit, l: s.l, w: s.w }) },
        { app: 'air-conditioner-size-calculator', name: 'Air conditioner', from: s => ({ len: feet(s.l, s.unit), wid: feet(s.w, s.unit), ht: feet(s.h, s.unit) }) },
        { app: 'construction-material-estimator', name: 'Brick walls', from: roomWalls },
        { app: 'concrete-calculator', name: 'Concrete floor or roof', from: s => ({ len: feet(s.l, s.unit), wid: feet(s.w, s.unit) }), fix: { shape: 'rect', units: 'ft', count: '1' }, hide: ['dia'], own: { thick: { label: 'Thickness (inches)' } } }] }] },
    { id: 'power', name: 'Power & gas bills', icon: 'bolt', group: 'Home', blurb: 'One list of appliances: monthly bill, UPS backup and solar size', words: 'electricity units kwh solar panel battery ups inverter load shedding sui gas', tabs: [
      { id: 'electricity', name: 'Electricity', words: 'bill ups backup solar panels battery appliance cost', shared: [APPLIANCES], check: checkList, parts: [
        { app: 'electricity-cost-of-appliance', name: 'Monthly bill', from: s => ({ items: used(s.list).map(r => ({ name: r.name, watts: r.watts, qty: r.qty, hours: String((number(r.day) || 0) + (number(r.night) || 0)) })) }) },
        { app: 'ups-backup-calculator', name: 'UPS backup time', check: s => { if (!(upsWatts(s.list) > 0)) L.fail('Set "On UPS" to Yes for what should stay on when the power goes.'); }, from: s => ({ load: String(upsWatts(s.list)) }) },
        { app: 'solar-panel-calculator', name: 'Solar system', from: s => ({ loads: used(s.list).map(r => ({ name: r.name, watts: r.watts, qty: r.qty, day: r.day, night: r.night })) }) }] },
      { id: 'gas', name: 'Gas bill', words: 'sui gas slab meter heater geyser stove', parts: [{ app: 'household-gas-usage-estimator' }] }] },
    { id: 'building', name: 'Plot & building', icon: 'plot', group: 'Home', blurb: 'Plot size in marla, a wall, concrete and a water tank', words: 'land construction house', tabs: [
      { id: 'plot', name: 'Plot size', words: 'marla kanal acre land area length width', parts: [{ app: 'land-area-calculator-marla-kanal', own: { mode: { value: 'plot' } }, when: { value: is('mode', 'area'), from: is('mode', 'area'), len: is('mode', 'plot'), wid: is('mode', 'plot'), plotUnit: is('mode', 'plot') } }] },
      { id: 'wall', name: 'Boundary wall', words: 'brick bricks cement sand mortar', parts: [{ app: 'construction-material-estimator' }] },
      { id: 'concrete', name: 'Slab or column', words: 'concrete cement crush sand beam footing', parts: [{ app: 'concrete-calculator', when: { wid: is('shape', 'rect'), thick: is('shape', 'rect'), dia: is('shape', 'round') },
        labels: v => { const small = v.units === 'm' ? '(cm)' : '(inches)', big = v.units === 'm' ? '(m)' : '(ft)'; return { len: (v.shape === 'round' ? 'Height ' : 'Length ') + big, wid: 'Width ' + big, thick: 'Thickness ' + small, dia: 'Diameter ' + small }; } }] },
      { id: 'tank', name: 'Water tank', words: 'litres gallons capacity pump fill', parts: [{ app: 'water-tank-capacity', when: { len: is('shape', 'rect', 'hcyl'), wid: is('shape', 'rect'), ht: is('shape', 'rect', 'vcyl'), dia: is('shape', 'vcyl', 'hcyl') },
        labels: () => ({ len: 'Length', wid: 'Width', ht: 'Height', dia: 'Diameter' }) }] }] },
    { id: 'kitchen', name: 'Kitchen', icon: 'kitchen', group: 'Home', blurb: 'Cups to grams by ingredient, and recipes for more people', words: 'cooking baking recipe', tabs: [
      { id: 'cups', name: 'Cups to grams', words: 'cup spoon tablespoon teaspoon flour sugar atta rice', parts: [{ app: 'cooking-measurement-converter' }] },
      { id: 'recipe', name: 'Scale a recipe', words: 'servings guests people ingredients', parts: [{ app: 'recipe-scaler', lead: 'text' }] }] },
    { id: 'sizes', name: 'Shoe & clothing sizes', icon: 'shirt', group: 'Home', blurb: 'UK, US, EU and Pakistani sizes', words: 'shoes dress shirt trousers', tabs: [
      { id: 'shoes', name: 'Shoes', words: 'shoe size', parts: [{ app: 'shoe-size-converter' }] },
      { id: 'clothes', name: 'Clothes', words: 'clothing dress shirt suit trousers', parts: [{ app: 'clothing-size-converter', when: { measure: is('cat', 'shirts', 'suits', 'trousers') } }] }] },
    { id: 'travel', name: 'Travel & fuel', icon: 'car', group: 'Home', blurb: 'Speed, distance and time, trip cost and fuel average', words: 'petrol car bike mileage', tabs: [
      { id: 'speed', name: 'Speed, distance, time', words: 'how long journey pace', parts: [{ app: 'speed-distance-time', when: { dist: v => v.what !== 'distance', speed: v => v.what !== 'speed', time: v => v.what !== 'time' }, labels: v => ({ distUnit: v.what === 'distance' ? 'Show distance in' : 'Distance unit', speedUnit: v.what === 'speed' ? 'Show speed in' : 'Speed unit' }) }] },
      { id: 'trip', name: 'Trip cost', words: 'fuel petrol cost share', parts: [{ app: 'fuel-cost-calculator' }] },
      { id: 'log', name: 'Fuel average', words: 'mileage log fill-ups odometer', parts: [{ app: 'mileage-log-calculator' }] }] },

    { id: 'maths', name: 'Maths helper', icon: 'maths', group: 'Study & technical', blurb: 'Fractions, ratios, averages, grades, LCM and number systems', words: 'math homework school', tabs: [
      { id: 'fraction', name: 'Fractions', words: 'fraction mixed number', parts: [{ app: 'fraction-calculator' }] },
      { id: 'ratio', name: 'Ratio', words: 'share proportion', parts: [{ app: 'ratio-calculator', when: { value: v => v.mode !== 'simplify', part: is('mode', 'scale') }, labels: v => ({ value: v.mode === 'scale' ? 'New value of that part' : 'Amount to share' }) }] },
      { id: 'average', name: 'Average', words: 'mean weighted', parts: [{ app: 'average-calculator', when: { nextWeight: is('kind', 'weighted') } }] },
      { id: 'grade', name: 'Course grade', words: 'marks final exam weighted grade', parts: [{ app: 'grade-calculator-weighted' }] },
      { id: 'lcm', name: 'LCM & HCF', words: 'gcd factors multiple prime', parts: [{ app: 'lcm-and-hcf-calculator' }] },
      { id: 'bases', name: 'Binary & hex', words: 'number base octal decimal hexadecimal', parts: [{ app: 'number-base-converter' }] },
      { id: 'roman', name: 'Roman numerals', words: 'roman', parts: [{ app: 'roman-numeral-converter' }] }] },
    { id: 'shapes', name: 'Shapes', icon: 'shapes', group: 'Study & technical', blurb: 'Area, perimeter and volume; right triangles', words: 'geometry circle cylinder triangle square', tabs: [
      { id: 'flat', name: 'Flat shapes', words: 'area perimeter circle rectangle triangle', parts: [{ app: 'geometry-calculator', short: { shape: { triangle3: 'Triangle, three sides', triangleBH: 'Triangle, base and height' } }, own: { shape: { help: '' }, c: { value: '10' }, h: { value: '5' } },
        when: { b: is('shape', 'rectangle', 'triangle3', 'parallelogram', 'trapezium', 'rhombus', 'ellipse'), c: is('shape', 'triangle3'), h: is('shape', 'triangleBH', 'parallelogram', 'trapezium'), n: is('shape', 'polygon') },
        labels: v => lettered(Object.assign({ a: 'Side', b: 'Width', c: 'Third side', h: 'Height', n: 'Number of sides' }, { rectangle: { a: 'Length' }, triangle3: { a: 'First side', b: 'Second side' }, triangleBH: { a: 'Base' }, circle: { a: 'Radius' }, semicircle: { a: 'Radius' },
          parallelogram: { a: 'Base', b: 'Slanted side' }, trapezium: { a: 'First parallel side', b: 'Second parallel side' }, rhombus: { a: 'First diagonal', b: 'Second diagonal' }, ellipse: { a: 'Half of the length', b: 'Half of the width' }, polygon: { a: 'Length of a side' } }[v.shape])) }] },
      { id: 'solid', name: 'Solid shapes', words: 'volume cylinder sphere cone box cube capacity', parts: [{ app: 'volume-calculator', short: { shape: {} }, own: { shape: { help: '' }, b: { value: '1' } }, when: { b: is('shape', 'cuboid'), h: is('shape', 'cuboid', 'cylinder', 'cone', 'pyramid'), diameter: is('shape', 'cylinder', 'sphere', 'hemisphere', 'cone') },
        labels: v => Object.assign(lettered({ a: ['cylinder', 'sphere', 'hemisphere', 'cone'].includes(v.shape) ? (v.diameter ? 'Diameter' : 'Radius') : v.shape === 'cuboid' ? 'Length' : v.shape === 'pyramid' ? 'Side of the base' : 'Side', b: 'Width', h: 'Height' }), { diameter: 'I measured the diameter' }) }] },
      { id: 'triangle', name: 'Right triangle', words: 'pythagoras hypotenuse', parts: [{ app: 'pythagoras-calculator', labels: () => ({ a: 'Side a', b: 'Side b', c: 'Longest side c (leave one blank)' }) }] }] },
    { id: 'electrical', name: 'Electrical', icon: 'circuit', group: 'Study & technical', blurb: 'Ohm\'s law, resistor colours and cable size', words: 'electronics wiring', tabs: [
      { id: 'ohm', name: 'Ohm\'s law', words: 'voltage current resistance power watt amp', parts: [{ app: 'ohm-s-law-calculator', intro: 'Fill in any two; leave the others blank.' }] },
      { id: 'resistor', name: 'Resistor colours', words: 'color code bands', parts: [{ app: 'resistor-color-code', when: { d1: is('mode', 'read'), d2: is('mode', 'read'), d3: v => v.mode === 'read' && v.bands !== '4', mult: is('mode', 'read'), temp: is('bands', '6'), value: is('mode', 'find') }, labels: () => ({ d1: 'First band', d2: 'Second band', d3: 'Third band', mult: 'Multiplier band', temp: 'Temperature band', value: 'Resistance, like 4.7k' }) }] },
      { id: 'cable', name: 'Cable size', words: 'wire gauge voltage drop load', parts: [{ app: 'wire-size-calculator' }] }] },
    { id: 'screen', name: 'Screens & images', icon: 'screen', group: 'Study & technical', blurb: 'Sharpness, real size and resizing, from one set of numbers', words: 'ppi dpi pixels tv monitor phone aspect ratio diagonal resize photo', tabs: [
      { id: 'screen', name: 'Screen', shared: [{ use: 'ppi-calculator/w', label: 'Width (pixels)' }, { use: 'ppi-calculator/h', label: 'Height (pixels)' }, { use: 'ppi-calculator/diag', label: 'Diagonal' }, { use: 'ppi-calculator/unit', label: 'Diagonal in' }], parts: [
        { app: 'ppi-calculator', name: 'Sharpness', from: s => ({ w: s.w, h: s.h, diag: s.diag, unit: s.unit }) },
        { app: 'screen-size-calculator', name: 'Real size', from: s => ({ diag: s.diag, unit: s.unit, ratio: ratioOf(s.w, s.h) }) },
        { app: 'aspect-ratio-calculator', name: 'Resize to fit', from: s => ({ w: s.w, h: s.h }) }] }] }
  ];
  const GROUPS = ['Every day', 'Home', 'Study & technical'];
  const EXAMPLES = ['5 ft 8 in to cm', '10 marla in sq ft', '2500 + 10%', '20% off 5000', '100 f to c', '1 tola to g'];
  return { meta, tools, GROUPS, EXAMPLES, roomWalls, upsWatts, ratioOf, feet };
});
