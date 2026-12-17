(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'packing-list-generator', name: 'Packing List Generator', tagline: 'Packing list by trip type and length',
    features: ['City, business, beach, mountain, wedding and Umrah trips', 'Clothes counted from the trip length, capped when you can wash on the way',
      'Adds warm or rain gear for the weather, passport items for travel abroad and baby items', 'Quantities for the whole group, your own always-pack extras, and a printable checklist'] };

  const TYPES = { city: 'City or family visit', business: 'Business trip', beach: 'Beach holiday', mountains: 'Mountains or trekking (e.g. northern areas)',
    wedding: 'Wedding (shaadi)', umrah: 'Umrah' };
  const WEATHER = { hot: 'Hot', mild: 'Mild', cold: 'Cold' };
  const CATS = ['Documents and money', 'Clothes', 'Trip specials', 'Toiletries', 'Health', 'Electronics', 'Baby', 'Other', 'Your extras'];

  // Each item: category, name, quantity per person (pp) or for the whole group (shared), and when it applies.
  const ITEMS = [
    ['Documents and money', 'CNIC (ID card)', { pp: () => 1 }],
    ['Documents and money', 'Passport with visa', { pp: () => 1, when: x => x.abroad }],
    ['Documents and money', 'Travel insurance papers', { pp: () => 1, when: x => x.abroad }],
    ['Documents and money', 'Tickets and booking confirmations', { shared: () => 1 }],
    ['Documents and money', 'Bank card and some cash in small notes', { pp: () => 1 }],
    ['Documents and money', 'Emergency contacts written on paper', { shared: () => 1 }],
    ['Clothes', 'Underwear', { pp: x => x.c + 1 }],
    ['Clothes', 'Socks (pairs)', { pp: x => (x.type === 'beach' ? Math.ceil(x.c / 2) : x.c + 1) }],
    ['Clothes', 'Shirts or kurtas', { pp: x => x.c }],
    ['Clothes', 'Trousers or shalwars', { pp: x => Math.max(1, Math.ceil(x.c / 2)) }],
    ['Clothes', 'Sleepwear (sets)', { pp: x => Math.min(3, Math.max(1, Math.ceil(x.c / 4))) }],
    ['Clothes', 'Sweater or hoodie', { pp: x => (x.weather === 'cold' ? 2 : 1), when: x => x.weather !== 'hot' || x.type === 'mountains' }],
    ['Clothes', 'Warm jacket', { pp: () => 1, when: x => x.weather === 'cold' }],
    ['Clothes', 'Thermal inner wear (sets)', { pp: x => Math.max(1, Math.ceil(x.c / 3)), when: x => x.weather === 'cold' }],
    ['Clothes', 'Gloves and woollen cap', { pp: () => 1, when: x => x.weather === 'cold' }],
    ['Clothes', 'Rain jacket or umbrella', { pp: () => 1, when: x => x.rain }],
    ['Clothes', 'Comfortable walking shoes', { pp: () => 1 }],
    ['Clothes', 'Sandals or chappals', { pp: () => 1 }],
    ['Clothes', 'Cap or hat and sunglasses', { pp: () => 1, when: x => x.weather === 'hot' || x.type === 'beach' || x.type === 'mountains' }],
    ['Trip specials', 'Formal outfits (suit, or shalwar kameez with waistcoat)', { pp: x => Math.min(x.c, x.days), when: x => x.type === 'business' }],
    ['Trip specials', 'Formal shoes', { pp: () => 1, when: x => x.type === 'business' || x.type === 'wedding' }],
    ['Trip specials', 'Laptop with charger', { pp: () => 1, when: x => x.type === 'business' }],
    ['Trip specials', 'Notebook, pen and business cards', { pp: () => 1, when: x => x.type === 'business' }],
    ['Trip specials', 'Wedding outfits (one per function)', { pp: x => Math.min(3, x.days), when: x => x.type === 'wedding' }],
    ['Trip specials', 'Jewellery and accessories', { pp: () => 1, when: x => x.type === 'wedding' }],
    ['Trip specials', 'Gift and salami envelopes', { shared: () => 1, when: x => x.type === 'wedding' }],
    ['Trip specials', 'Swimwear', { pp: () => 2, when: x => x.type === 'beach' }],
    ['Trip specials', 'Beach towel', { pp: () => 1, when: x => x.type === 'beach' }],
    ['Trip specials', 'Sunscreen SPF 30+ (bottles)', { shared: x => Math.ceil(x.n / 2), when: x => x.type === 'beach' }],
    ['Trip specials', 'Hiking boots', { pp: () => 1, when: x => x.type === 'mountains' }],
    ['Trip specials', 'Small daypack', { pp: () => 1, when: x => x.type === 'mountains' }],
    ['Trip specials', 'Torch or headlamp with spare batteries', { pp: () => 1, when: x => x.type === 'mountains' }],
    ['Trip specials', 'Energy snacks (one pack per day)', { pp: x => x.days, when: x => x.type === 'mountains' }],
    ['Trip specials', 'Ihram sheets (men) or abaya and scarves (women), sets', { pp: () => 2, when: x => x.type === 'umrah' }],
    ['Trip specials', 'Unscented soap and toiletries for ihram', { pp: () => 1, when: x => x.type === 'umrah' }],
    ['Trip specials', 'Travel prayer mat', { pp: () => 1, when: x => x.type === 'umrah' }],
    ['Trip specials', 'Small bag to carry shoes in the Haram', { pp: () => 1, when: x => x.type === 'umrah' }],
    ['Trip specials', 'Tasbeeh and dua book', { pp: () => 1, when: x => x.type === 'umrah' }],
    ['Toiletries', 'Toothbrush', { pp: () => 1 }],
    ['Toiletries', 'Toothpaste', { shared: x => Math.ceil(x.n / 4) }],
    ['Toiletries', 'Soap and shampoo (travel size)', { shared: x => Math.ceil(x.n / 4) }],
    ['Toiletries', 'Deodorant', { pp: () => 1 }],
    ['Toiletries', 'Comb or hairbrush', { pp: () => 1 }],
    ['Toiletries', 'Razor or shaving kit', { pp: () => 1, when: x => x.days > 1 }],
    ['Toiletries', 'Moisturiser and lip balm', { pp: () => 1, when: x => x.weather === 'cold' }],
    ['Toiletries', 'Sunscreen', { shared: () => 1, when: x => x.weather === 'hot' && x.type !== 'beach' }],
    ['Health', 'Your regular medicines (enough for the trip plus 2 days)', { pp: () => 1 }],
    ['Health', 'First-aid kit (plasters, antiseptic)', { shared: () => 1 }],
    ['Health', 'Paracetamol (strips)', { shared: x => Math.max(1, Math.ceil(x.days / 7)) }],
    ['Health', 'ORS sachets', { shared: x => Math.max(2, Math.ceil(x.days / 2)), when: x => x.weather === 'hot' || x.type === 'umrah' }],
    ['Health', 'Motion sickness tablets', { shared: () => 1, when: x => x.type === 'mountains' }],
    ['Health', 'Hand sanitiser', { pp: () => 1 }],
    ['Electronics', 'Phone charger', { pp: () => 1 }],
    ['Electronics', 'Power bank', { pp: () => 1, when: x => x.days > 1 || x.type === 'mountains' }],
    ['Electronics', 'Earphones', { pp: () => 1 }],
    ['Electronics', 'Plug adapter for the country you visit', { shared: x => Math.ceil(x.n / 2), when: x => x.abroad }],
    ['Baby', 'Diapers', { shared: x => x.days * 6, when: x => x.baby }],
    ['Baby', 'Baby wipes (packs)', { shared: x => Math.ceil(x.days / 3), when: x => x.baby }],
    ['Baby', 'Baby clothes (sets)', { shared: x => x.c * 2, when: x => x.baby }],
    ['Baby', 'Feeding bottle and formula or food', { shared: () => 1, when: x => x.baby }],
    ['Baby', 'Baby blanket', { shared: () => 1, when: x => x.baby }],
    ['Baby', 'Baby fever drops and thermometer', { shared: () => 1, when: x => x.baby }],
    ['Other', 'Laundry bag for used clothes', { pp: () => 1 }],
    ['Other', 'Reusable water bottle', { pp: () => 1 }],
    ['Other', 'Snacks for the journey', { shared: () => 1 }]
  ];

  function build(x) {
    const out = [];
    for (const [cat, name, rule] of ITEMS) {
      if (rule.when && !rule.when(x)) continue;
      const qty = rule.pp ? rule.pp(x) * x.n : rule.shared(x);
      if (qty > 0) out.push({ cat, name, qty });
    }
    for (const e of x.extras) out.push({ cat: 'Your extras', name: e, qty: 1 });
    return out;
  }

  const spec = {
    inputs: [
      { id: 'type', label: 'Trip type', type: 'select', value: 'city', options: Object.keys(TYPES).map(k => ({ value: k, label: TYPES[k] })) },
      { id: 'days', label: 'Trip length (days)', type: 'number', value: '3' },
      { id: 'people', label: 'People travelling', type: 'number', value: '1' },
      { id: 'weather', label: 'Weather there', type: 'select', value: 'mild', options: Object.keys(WEATHER).map(k => ({ value: k, label: WEATHER[k] })) },
      { id: 'rain', label: 'Rain likely', type: 'checkbox', value: false },
      { id: 'laundry', label: 'I can wash clothes during the trip', type: 'checkbox', value: false },
      { id: 'abroad', label: 'Travelling abroad', type: 'checkbox', value: false },
      { id: 'baby', label: 'Travelling with a baby or toddler', type: 'checkbox', value: false },
      { id: 'extras', label: 'Things you always take (one per line, optional)', type: 'textarea', rows: 3, value: '', wide: true }
    ],
    compute(v) {
      const type = L.choice(TYPES, v.type, 'trip type');
      const weather = L.choice(WEATHER, v.weather, 'weather');
      const days = L.num(v.days, 'trip length', { integer: true, min: 1, max: 90 });
      const n = L.num(v.people, 'people travelling', { integer: true, min: 1, max: 20 });
      const laundry = !!v.laundry;
      const c = laundry ? Math.min(days, 5) : Math.min(days, 14);
      const extras = L.lines(v.extras).map(s => s.trim()).filter(Boolean);
      if (extras.length > 100) L.fail('Keep your own extras to 100 lines or fewer.');
      if (extras.some(e => e.length > 100)) L.fail('Keep each extra item under 100 characters.');
      const x = { type: v.type, weather: v.weather, days, n, c, rain: !!v.rain, abroad: !!v.abroad || v.type === 'umrah', baby: !!v.baby, extras };
      const list = build(x);
      const pieces = L.sum(list.map(i => i.qty));
      const lines = [`Packing list: ${type}, ${days} day${days === 1 ? '' : 's'}, ${weather.toLowerCase()} weather, ${n} ${n === 1 ? 'person' : 'people'}`];
      for (const cat of CATS) {
        const items = list.filter(i => i.cat === cat);
        if (!items.length) continue;
        lines.push('', cat.toUpperCase());
        for (const i of items) lines.push(`[ ] ${i.qty > 1 ? i.qty + ' x ' : ''}${i.name}`);
      }
      const notes = [];
      if (!laundry && days > 14) notes.push('Clothes are counted for 14 days at most: on a longer trip plan to wash clothes on the way.');
      if (laundry && days > 5) notes.push('With washing, clothes are counted for 5 days and you rewear them.');
      if (v.type === 'umrah') notes.push('Umrah counts as travel abroad, so passport and visa items are included.');
      notes.push('Quantities are for the whole group. Adjust to taste: this is a starting list, not a rule.');
      return {
        items: [
          { label: 'Trip', value: `${type}, ${days} day${days === 1 ? '' : 's'}, ${weather.toLowerCase()}` },
          { label: 'Clothes packed for', value: `${c} day${c === 1 ? '' : 's'}${laundry ? ' (washing on the way)' : ''}` },
          { label: 'Items on the list', value: String(list.length) },
          { label: 'Total pieces', value: L.fmt(pieces, 0) }
        ],
        table: { caption: 'Packing list', columns: ['Category', 'Item', 'Quantity'], rows: list.map(i => [i.cat, i.name, String(i.qty)]) },
        text: lines.join('\n'),
        note: notes.join(' ')
      };
    }
  };
  return { meta, spec, build };
});
