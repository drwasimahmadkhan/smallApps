(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'passphrase-generator', name: 'Passphrase Generator', tagline: 'Memorable word passphrases',
    features: ['Picks words at random from a built-in list of 1,024 short, common English words using the browser\'s secure random numbers',
      'Choose 3 to 12 words, the separator and capital letters', 'Optional digit for sites that insist on one',
      'Honest strength in bits and crack times, assuming the attacker knows this word list'] };

  /** 1,024 words (exactly 2^10), so each word adds 10 bits and picking one is unbiased. */
  const WORDS = (
    'able acid acorn acrobat actor admiral adult aerial afraid agenda agent agree aim air airport aisle alarm album alert ' +
    'alien alley almond alpha alpine amber amount anchor angle animal ankle answer ant anthem apple apricot apron arch ' +
    'arena arm armor army aroma arrow art artist artwork ash aspen atlas atom attic audio august aunt autumn avocado awake ' +
    'award axis baby bacon badge badger bag bagel bake baker balcony ball balloon bamboo banana band banjo bank banner ' +
    'barley barn barrel basil basket bat bath battery bay beach beacon bead beam bean bear beard beaver bed bedroom bee ' +
    'beef beehive beetle bell belt bench berry bicycle big bike bird biscuit bishop bison black blade blank blanket blaze ' +
    'blend blender blink block bloom blossom blue blush board boat body boil bold bolt bone bonfire bonus book boot border ' +
    'bottle bounce bouquet bowl box brain branch brass brave bread breeze brick bridge bright brook broom brother brown ' +
    'brush bubble bucket buckle buddy budget buffalo bug build bulb bulldog bumper bundle bunny burger burrow burst bus ' +
    'bush butler butter button cabbage cabin cable cactus cadet cafe cage cake calm camel camera camp camper canal candle ' +
    'candy canoe canteen canvas canyon cap captain car caramel carbon card cargo carpet carrot cart cashew castle cat ' +
    'catalog catch cattle cave cavern cedar ceiling celery cello cement cereal chair chalk chapel chariot charm chart cheek ' +
    'cheese cheetah chef cherry chess chest chicken chief child chili chimney chin chip chorus chowder cider cinema circle ' +
    'circus citrus city clam class clay clean cliff climb clock closet cloud clover clown club coach coal coast coat ' +
    'cobbler cobra cocoa coconut code coffee coin cold collar colony comet comic compass console cook cookie copper coral ' +
    'corn corner cottage cotton couch country cousin cow cowboy coyote crab cradle crane crater crayon cream creek crew ' +
    'cricket crisp crow crown crumb crystal cub cube cup cupcake curtain curve cushion custard cycle cyclone daisy dance ' +
    'dawn deer delta denim dentist desert desk detour dew diamond diary dice dinner dish diver doctor dog doll dolphin dome ' +
    'donkey door doormat dove dragon drama drawer dream dress drift drill drink drizzle drum duck dune dust eagle ear early ' +
    'earth easel east echo eclipse edge eel egg elbow elder elk elm ember emerald empty energy engine equal eraser essay ' +
    'evening exam eye fabric face fair fairway falafel falcon family fan farm feast feather fence fern ferry fever fiber ' +
    'fiddle field fig film finger fire firefly fish flag flame flannel flash flat flock floor flour flower flute foam fog ' +
    'folder forest fork fossil fox frame freezer fresh friend frisbee frog frost fruit fuel funny fur gadget galaxy gallery ' +
    'game garage garden garlic garnet gate gazelle gecko gem gentle ghost giant gift ginger giraffe glacier glass glider ' +
    'glove glow glue goat goblet gold golf gondola goose gopher gorilla grain granite grape graph grass gravel gravy green ' +
    'grid grill grin guard guest guitar gulf gumball gym habit hair hammer hammock hamster hand handbag harbor harp harvest ' +
    'hat hatchet hawk hazel head heart heater hedge helium helmet hen herb hero heron highway hill hilltop hippo hobby ' +
    'hockey honey hood hook hope horizon horn hornet horse hostel hotel house hug humble hunter hut ice iceberg icicle icon ' +
    'idea igloo inch ink inkwell insect iron island ivory ivy jacket jaguar jam jar jasmine jazz jeans jelly jet jewel ' +
    'jigsaw job jockey joke journal juggler juice jungle kayak kernel ketchup kettle key kid kidney king kingdom kiosk ' +
    'kitchen kite kitten kiwi knee knife knot koala label ladder lady ladybug lagoon lake lamb lamp lane lantern laptop ' +
    'large laser lava lawn leaf ledge lemon lens leopard letter lettuce level lever library lily lime linen lion lip liquid ' +
    'list lizard llama lobby lobster lock locket log logic lotus loud lumber lunar lunch lynx magnet mail mailbox mammoth ' +
    'mango mansion map maple marble market mascot mask meadow medal melody melon memory menu mermaid metal meteor milk mill ' +
    'minnow mint mirror mist mitten mixer model monkey monsoon month moon moose morning mosaic moss moth motor mouse mouth ' +
    'movie mud muffin muffler mule museum music mustard nail name napkin narrow nature navy neck nectar needle nest net ' +
    'never nickel night noble noodle north nose note novel nugget nurse nut nutmeg oak oar oasis oatmeal ocean octopus ' +
    'olive omelet onion orange orbit orchard orchid ostrich otter outlet oven owl oyster paddle paddock page pagoda paint ' +
    'pajamas palace palm pancake panda panther papaya paper parade parcel park parrot parsley party pasta paste pastry path ' +
    'peach peacock peanut pear pearl pebble pecan pedal pelican pencil pendant penguin pepper piano pickle picnic piece pig ' +
    'pigeon pillow pilot pine pink pipe pirate pizza planet plant plate plum plumber pocket poem polar pond pony popcorn ' +
    'poppy porch potato potluck pouch powder pretzel prism prize puddle puffin pulse pump pumpkin puppy purple puzzle ' +
    'pyramid quail quarry queen quest quick quiet quilt quiz rabbit raccoon radar radio raft rain rainbow raisin ranch ' +
    'raven razor recipe reef relay rhino ribbon rice ridge ring river road robin robot rocket roof rooftop room root rope ' +
    'rose round rubber ruby rug ruler saddle safari sail salad salmon salt sand sandal sandbox sardine satin sauce sawdust ' +
    'scarf school science scooter screen sea seal season seed seesaw shadow shark sheep shelf shell sherbet shield ship ' +
    'shirt shoe shore shovel silk silver singer sister skate ski sky skyline sled sleep slice slipper slope smile snack ' +
    'snail snake snow snowman soap soccer sock sofa soil solar song soup south spark sparrow spatula spice spider spinach ' +
    'sponge spoon spring square squid stable stadium stage stairs stamp star statue steam steel stem stick stone storm ' +
    'story stove straw stream street string studio sugar suit summer sun sunrise sunset swan sweater swimmer swing table ' +
    'tablet taco tadpole tail tea teacher teacup teapot temple tennis tent thimble thistle thread throne thumb thunder ' +
    'ticket tiger timber toast toaster toe tomato tooth topaz torch towel tower town toy track train tree trophy truck ' +
    'tulip tuna tunnel turkey turnip turtle tuxedo twig uncle valley vase velcro velvet violin visit voice waffle wagon ' +
    'waiter wallet walnut walrus wave wax whale wheat wheel window wing winter wizard wolf wood wool world worm wrench ' +
    'yacht yard yarn yellow yogi yogurt zebra zero zipper zone'
  ).split(' ');
  const SEPS = { '-': 'Hyphen (correct-horse)', ' ': 'Space (correct horse)', '.': 'Dot (correct.horse)', '_': 'Underscore (correct_horse)', camel: 'No separator, Capital Letters (CorrectHorse)' };

  const pick = (n, rand) => Math.min(n - 1, Math.floor(rand() * n));

  /** One passphrase: k random words, optional capitals and an optional digit after a random word. */
  function generate(k, opts, rand) {
    const words = [];
    for (let i = 0; i < k; i++) words.push(WORDS[pick(WORDS.length, rand)]);
    const cap = opts.sep === 'camel' || opts.capitals;
    const shown = words.map(w => (cap ? w.charAt(0).toUpperCase() + w.slice(1) : w));
    if (opts.digit) { const at = pick(k, rand); shown[at] += String(pick(10, rand)); }
    return shown.join(opts.sep === 'camel' ? '' : opts.sep);
  }

  /** Entropy in bits when the attacker knows the list and the settings. */
  function bits(k, digit) { return k * Math.log2(WORDS.length) + (digit ? Math.log2(10 * k) : 0); }

  function crackTime(sec) {
    if (sec < 1) return 'under a second';
    const units = [[1, 'seconds', 60], [60, 'minutes', 3600], [3600, 'hours', 86400], [86400, 'days', 31556952]];
    for (const [size, name, limit] of units) if (sec < limit) return L.fmtSmart(sec / size, 0) + ' ' + name;
    const years = sec / 31556952;
    if (years < 1e6) return L.fmtSmart(years, 0) + ' years';
    return 'over a million years';
  }

  function strength(b) { return b < 45 ? 'Weak' : b < 60 ? 'Fair' : b < 75 ? 'Strong' : 'Very strong'; }

  const spec = {
    button: 'Generate',
    inputs: [
      { id: 'words', label: 'Words per passphrase', type: 'number', value: '6' },
      { id: 'count', label: 'How many passphrases', type: 'number', value: '5' },
      { id: 'sep', label: 'Between words', type: 'select', value: '-', options: Object.keys(SEPS).map(k => ({ value: k, label: SEPS[k] })) },
      { id: 'capitals', label: 'Capitalise each word', type: 'checkbox', value: false },
      { id: 'digit', label: 'Add a digit (for sites that require one)', type: 'checkbox', value: false }
    ],
    compute(v, seed) {
      const k = L.num(v.words, 'words per passphrase', { integer: true, min: 3, max: 12 });
      const n = L.num(v.count, 'how many passphrases', { integer: true, min: 1, max: 50 });
      L.choice(SEPS, v.sep === undefined || v.sep === '' ? '-' : v.sep, 'separator');
      const opts = { sep: v.sep === undefined || v.sep === '' ? '-' : v.sep, capitals: !!v.capitals, digit: !!v.digit };
      const rand = L.rng(seed);
      const list = [];
      for (let i = 0; i < n; i++) list.push(generate(k, opts, rand));
      const b = bits(k, opts.digit);
      const half = Math.pow(2, b - 1);
      return {
        items: [
          { label: 'Your passphrase', value: list[0] },
          { label: 'Strength', value: `${strength(b)}: ${L.fmt(b, 1)} bits` },
          { label: 'Average time to guess offline (10 billion guesses a second)', value: crackTime(half / 1e10) },
          { label: 'Average time to guess on a website (100 guesses a second)', value: crackTime(half / 100) }
        ],
        text: list.join('\n'),
        table: { caption: 'Pick the one you find easiest to remember', columns: ['Passphrase', 'Characters'], rows: list.map(p => [p, String(p.length)]) },
        note: `Each word is one of ${WORDS.length.toLocaleString('en-US')} (${L.fmt(Math.log2(WORDS.length), 0)} bits per word). Strength assumes the attacker knows this list and your settings, so it never counts capitals or separators. Use 6 or more words for important accounts and a password manager to store them. Generated on your device; nothing is sent anywhere.`
      };
    }
  };
  return { meta, spec, generate, bits, WORDS };
});
