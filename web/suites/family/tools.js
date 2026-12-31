// Which tools the Family Organiser has, which existing apps each one merges, and what is typed only once (PROFILE).
// See shared/suite-core.js for how a tool is put together.
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'), slug => require('../../apps/' + slug + '/logic.js'));
  else root.SuiteTools = factory(root.SmallLib, slug => root.SmallApps[slug]);
})(typeof self !== 'undefined' ? self : this, function (L, app) {
  'use strict';
  const meta = { id: 'family', name: 'Family Organiser', icon: 'home', tagline: 'Home, children, events, chores and shopping in one place',
    description: 'Family spending, school fees, a reward chart, baby names, a family tree, events and guest lists, birthdays and gifts, bills and meters, rent, car service, pets, plants, recipes and laundry symbols. Works offline; nothing leaves your device.',
    others: [{ name: 'Business Desk', href: '../business/index.html' }, { name: 'Calculator & Converter', href: '../calculator-converter/index.html' }, { name: 'Design Studio', href: '../design-media/index.html' }, { name: 'Developer & Security Toolbox', href: '../dev-security/index.html' }, { name: 'Health Planner', href: '../health/index.html' }, { name: 'Money Planner', href: '../money/index.html' }, { name: 'Planner & Travel', href: '../planner-travel/index.html' }, { name: 'Study Desk', href: '../study/index.html' }, { name: 'Writing Desk', href: '../text-writing/index.html' }],
    scripts: ['tools.js', 'answer.js', 'screens.js'] };

  const text = x => String(x === undefined || x === null ? '' : x).trim();

  // ---------- what is typed once ----------
  /** blank: the value kept when the examples go. These are not personal, so they keep their example until changed. */
  const PROFILE = {
    odo: { id: 'odo', me: 'odo', label: 'Odometer now (km)', type: 'number', value: '45000', blank: '45000', help: 'Typed once: Car service and the Repairs log both use it.' }
  };

  // ---------- one guest list for the plan and the headcount ----------
  const whole = s => /^\d+$/.test(s);
  /** A family's adults and children as the event planner's "People": 2 + 2 is 4. A figure that is not a whole number is passed on as typed, so the planner says what is wrong. */
  function people(r) {
    const a = text(r.adults), k = text(r.kids);
    if (a === '' && k === '') return '';
    if (!whole(a || '0')) return a;
    if (!whole(k || '0')) return k;
    const n = Number(a || 0) + Number(k || 0);
    return n ? String(n) : '';
  }
  const RSVP = { yes: 'yes', maybe: 'maybe', pending: 'waiting', no: 'no' };
  /** The guest list's rows in the event planner's columns. */
  const toPlanner = rows => (rows || []).map(r => ({ who: text(r.name), count: people(r), rsvp: L.own(RSVP, String(r.rsvp || 'pending'), String(r.rsvp || '')) }));

  const one = (id, name, words, slug, more) => ({ id, name, words, parts: [Object.assign({ app: slug }, more)] });

  const tools = [
    { id: 'spending', name: 'Family spending', icon: 'wallet', group: 'Family', blurb: 'Household expenses, school fees and tutors', words: 'money kharcha expense budget ghar fees', tabs: [
      one('expenses', 'Expenses', 'expense tracker spending groceries bills who paid month household budget', 'family-expense-tracker', { own: { log: { rowName: 'expense' } } }),
      one('school', 'School fees', 'school fee year term admission books uniform transport', 'school-fee-planner', { own: { fees: { rowName: 'fee' } } }),
      one('tutors', 'Tutors', 'tuition tutor home tuition academy quran teacher classes', 'tuition-fee-tracker', { own: { log: { rowName: 'month' } } })] },
    { id: 'kids', name: 'Children', icon: 'child', group: 'Family', blurb: 'A reward chart for good habits and chores, and baby names', words: 'kids bachay baby chores', tabs: [
      one('rewards', 'Reward chart', 'reward chart stars habits chores good behaviour sticker', 'kids-reward-chart', { own: { log: { rowName: 'habit' }, rewards: { rowName: 'reward' } } }),
      one('names', 'Baby names', 'baby names meaning boy girl islamic urdu arabic naam', 'baby-name-finder', { open: 'table' })] },
    { id: 'people', name: 'Family tree & emergency card', icon: 'people', group: 'Family', blurb: 'Who is who in the family, and a card with who to call', words: 'relatives contacts', tabs: [
      one('tree', 'Family tree', 'family tree ancestors shajra grandparents generations', 'family-tree-builder', { lead: 'text', own: { people: { rowName: 'person' } } }),
      one('emergency', 'Emergency card', 'emergency contacts blood group allergies ice medical card', 'emergency-contacts-card', { lead: 'text', own: { contacts: { rowName: 'person' } } })] },

    { id: 'events', name: 'Events & guests', icon: 'calendar', group: 'Events', blurb: 'One guest list for the plan, the headcount, food and tables', words: 'party wedding shadi dawat function', tabs: [
      { id: 'plan', name: 'Plan an event', words: 'event planner guest list rsvp tasks budget tables catering diet', shared: [{ use: 'event-planner/name' }, { use: 'event-planner/date' }, { use: 'guest-list-manager/guests', help: 'Typed once: the plan and the headcount both use it.' }], parts: [
        { app: 'event-planner', name: 'The plan', from: s => ({ name: s.name, date: s.date, guests: toPlanner(s.guests) }), showOptions: true },
        { app: 'guest-list-manager', name: 'Headcount & tables', from: s => ({ guests: s.guests }) }] }] },
    { id: 'dates', name: 'Birthdays & gifts', icon: 'star', group: 'Events', blurb: 'Upcoming birthdays, gift ideas and a secret gift draw', words: 'eid gift present salgirah', tabs: [
      one('birthdays', 'Birthdays', 'birthday reminder age next birthday salgirah', 'birthday-reminder-list', { own: { people: { rowName: 'birthday' } } }),
      one('gifts', 'Gift ideas', 'gift ideas presents eid shopping budget', 'gift-ideas-tracker', { own: { gifts: { rowName: 'gift' } } }),
      one('exchange', 'Secret gift draw', 'secret santa gift exchange draw names pairs', 'secret-gift-exchange', { lead: 'text' })] },

    { id: 'bills', name: 'Electricity, gas & water', icon: 'bolt', group: 'Home', blurb: 'Meter readings, what can run at once, and water use', words: 'bill bijli gas pani units utility', tabs: [
      one('meters', 'Meter readings', 'meter reading units bill electricity gas water', 'utility-meter-log', { own: { readings: { rowName: 'reading' } } }),
      one('load', 'Load planner', 'load kw inverter generator ups solar appliances sanctioned watts', 'electricity-load-planner', { own: { list: { rowName: 'appliance' } } }),
      one('water', 'Water use', 'water tank tanker litres gallons usage', 'water-usage-calculator', { own: { uses: { rowName: 'use' } } })] },
    { id: 'rent', name: 'Rent', icon: 'bank', group: 'Home', blurb: 'Rent owed by each tenant, and rent receipts to print', words: 'landlord kiraya tenant', tabs: [
      one('tenants', 'Tenants', 'tenant rent owed due paid advance increase', 'tenant-rent-tracker', { own: { tenants: { rowName: 'tenant' }, payments: { rowName: 'payment' } } }),
      one('receipt', 'Rent receipt', 'rent receipt print landlord tenant', 'rent-receipt-generator', { lead: 'text' })] },
    { id: 'car', name: 'Car & repairs', icon: 'car', group: 'Home', blurb: 'What the car needs next, and a log of every repair', words: 'gari vehicle mechanic', tabs: [
      one('service', 'Car service', 'car service oil change tyres odometer km tuning', 'car-service-reminder', { own: { odo: { me: 'odo', help: 'Typed once: the Repairs log starts with it too.' }, items: { rowName: 'service' } } }),
      one('repairs', 'Repairs log', 'repair maintenance log ac generator geyser service history', 'maintenance-log', { own: { log: { rowName: 'job' },
        odos: { fromMe: me => (text(me.odo) ? 'Car: ' + text(me.odo) : ''), help: 'Used for services that repeat by kilometres. Starts with the car\'s odometer from Car service.' } } })] },
    { id: 'care', name: 'Pets & plants', icon: 'drop', group: 'Home', blurb: 'Pet food, vaccines and when to water each plant', words: 'care animals garden', tabs: [
      one('pets', 'Pets', 'pet dog cat food vaccine deworm vet', 'pet-care-tracker', { own: { care: { rowName: 'record' } } }),
      one('plants', 'Plants', 'plants watering garden pots', 'plant-watering-schedule', { own: { plants: { rowName: 'plant' } } })] },
    { id: 'things', name: 'Belongings & moving', icon: 'room', group: 'Home', blurb: 'Your valuables for insurance, and a checklist for moving house', words: 'house items', tabs: [
      one('inventory', 'Valuables', 'home inventory valuables insurance list serial', 'home-inventory', { own: { items: { rowName: 'item' } } }),
      one('moving', 'Moving house', 'moving house shifting checklist new home', 'moving-checklist', { lead: 'text' })] },
    { id: 'kitchen', name: 'Cooking & laundry', icon: 'kitchen', group: 'Home', blurb: 'Your recipes, what to cook with what you have, and laundry symbols', words: 'chores shopping clothes', tabs: [
      one('recipes', 'Recipes', 'recipes cook ingredients shopping scale servings khana', 'recipe-box', { lead: 'text' }),
      one('laundry', 'Laundry symbols', 'laundry wash symbols label iron dry clean clothes', 'laundry-symbol-guide', { open: 'table' })] }
  ];
  const GROUPS = ['Family', 'Events', 'Home'];
  const EXAMPLES = ['girl names meaning light', 'iron 2 dots', 'birthday 1990-12-25', 'secret santa Ali, Sara, Bilal, Hina', 'rent receipt 45000', '3000 watts in amps'];
  const MONEY = '../money/index.html#/', HEALTH = '../health/index.html#/', CALC = '../calculator-converter/index.html#/';
  const ALSO = [['Monthly budget', 'budget income savings', MONEY + 'budget', 'In Money Planner'], ['Wedding budget', 'wedding shadi budget', MONEY + 'goals/wedding', 'In Money Planner'],
    ['Vaccines and growth of a child', 'vaccines vaccination growth teeka', HEALTH + 'child', 'In Health Planner'], ['Electricity and gas bill', 'bill tariff units electricity gas', CALC + 'power', 'In Calculator & Converter'],
    ['Cups to grams', 'cups grams baking measure kitchen', CALC + 'kitchen', 'In Calculator & Converter']].map(([name, words, href, note]) => ({ name, words, href, note }));
  return { meta, tools, GROUPS, EXAMPLES, ALSO, PROFILE, toPlanner };
});
