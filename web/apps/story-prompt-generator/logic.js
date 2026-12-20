(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'story-prompt-generator', name: 'Story Prompt Generator', tagline: 'Random prompts for writing practice',
    features: ['A character, a place, a goal and a twist for every prompt', 'Seven kinds of story, from mystery to comedy, or a mix',
      'Settings anywhere in the world, in Pakistan, or both', 'An optional writing challenge (100 words, second person, only dialogue …)',
      'No character or goal repeats within a set; a seed brings a set back for a class or a writing group'] };

  const MAX_SEED = 4294967295;
  // [characters, goals (finish "A <character> in <setting> ..."), twists]
  const GENRES = {
    mystery: { name: 'Mystery', chars: ['retired postman', 'night-shift nurse', 'school librarian', 'taxi driver', 'twelve-year-old chess champion', 'hotel receptionist', 'newspaper crossword setter', 'locksmith'],
      goals: ['finds a letter addressed to someone who died fifty years ago', 'notices the same stranger in every photograph from a wedding', 'must find out who has been leaving money on their doorstep', 'is the only one who saw the clock tower stop at 3:17',
        'receives a parcel with their own lost diary inside', 'must prove a missing painting was never stolen', 'hears their name called from an empty room', 'tries to work out why every key in town stopped working'],
      twists: ['the culprit is trying to protect them', 'the clue was hidden in a recipe all along', 'two of the suspects are the same person', 'the crime has not happened yet', 'the detective in charge is the one who started it', 'nothing was stolen: something was returned'] },
    fantasy: { name: 'Fantasy', chars: ['young blacksmith', 'grandmother who sells spices', 'apprentice mapmaker', 'retired dragon', 'shy river spirit', 'royal tailor', 'boy who can hear trees', 'travelling storyteller'],
      goals: ['must return a borrowed star before the sky notices', 'is given a door that opens onto yesterday', 'has to win a riddle contest against the wind', 'must find a cure for a king who has forgotten how to laugh',
        'is chosen to guard a bridge no one is allowed to cross', 'swaps shadows with a stranger by mistake', 'must deliver a sealed jar that hums at night', 'finds a map that redraws itself every morning'],
      twists: ['the magic only works when no one believes in it', 'the villain is their future self', 'the prize they seek is the thing they gave away', 'the monster is guarding something from the hero, for good reason', 'every wish costs a memory', 'the prophecy was about someone else'] },
    scifi: { name: 'Science fiction', chars: ['repair robot', 'first child born on Mars', 'cargo pilot', 'farmer of floating crops', 'translator for an alien embassy', 'museum guide in the year 2300', 'astronaut back after 40 years', 'programmer who talks to her phone too much'],
      goals: ['must convince a ship\'s computer that it is not dreaming', 'receives a message from the next century', 'has one hour to stop a city-wide power cut', 'discovers that the moon has been moved slightly',
        'must teach an alien what a joke is', 'wakes up to find everyone else speaking backwards', 'is the last person who remembers how to write by hand', 'finds a seed that grows in total darkness'],
      twists: ['the aliens are tourists', 'the machine has been protecting them all along', 'Earth is the strange planet', 'the "future" message was sent by themselves', 'the experiment is still running and they are inside it', 'the robot is learning to lie, kindly'] },
    life: { name: 'Slice of life', chars: ['new teacher on her first day', 'shopkeeper about to retire', 'student away from home for the first time', 'grandfather learning to use a smartphone', 'cricket coach for a street team', 'wedding cook', 'rickshaw driver', 'twin who always gets blamed'],
      goals: ['has to cook dinner for twenty unexpected guests', 'must apologise to someone they have avoided for ten years', 'tries to keep a promise made to a child', 'finds an old school report card in a second-hand book',
        'loses the most important document the day before a deadline', 'is asked to give a speech they never prepared', 'must choose between two job offers in two cities', 'teaches a neighbour to ride a bicycle'],
      twists: ['the person they are avoiding has been looking for them', 'the small favour changes someone\'s whole year', 'the guest list includes their old teacher', 'the thing they lost was never needed', 'everyone already knew the secret', 'the worst day turns out to be the best story'] },
    adventure: { name: 'Adventure', chars: ['mountain guide', 'pair of cousins on summer holiday', 'fisherman\'s daughter', 'wildlife photographer', 'retired pilot', 'trainee park ranger', 'delivery rider', 'archaeology student'],
      goals: ['must cross a frozen pass before nightfall', 'follows a map drawn on the back of a wedding card', 'must return a lost snow leopard cub to its mother', 'is trapped in a cave as the tide comes in',
        'races to deliver medicine through a flooded valley', 'searches for a village that appears only once a year', 'must lead a group home after their bus breaks down', 'finds the wreck of a plane that was never reported missing'],
      twists: ['the treasure is a library', 'the guide has never actually been there', 'the rival is trying to save the same thing', 'the shortcut is the longest way', 'the storm was the only thing keeping them safe', 'they have been going in a circle, on purpose'] },
    spooky: { name: 'Spooky (gentle)', chars: ['night watchman', 'girl who collects old radios', 'caretaker of an empty school', 'ghost who is afraid of people', 'new family in an old house', 'bus driver on the last route', 'boy who sees colours in voices', 'retired magician'],
      goals: ['hears music from a room that has no door', 'keeps finding fresh flowers on an abandoned grave', 'receives phone calls from their own number', 'notices the portrait in the hall changes expression',
        'must spend one night in a house nobody will rent', 'follows footprints that start in the middle of a field', 'finds a diary that writes back', 'meets a passenger who asks for a stop that closed years ago'],
      twists: ['the ghost is trying to warn them', 'the house is lonely, not haunted', 'the voice is their own, from years ago', 'the scary noise is a family of owls', 'they are the ghost', 'the haunting stops when someone finally says sorry'] },
    comedy: { name: 'Comedy', chars: ['overconfident chef', 'goat that thinks it is a dog', 'uncle who gives advice on everything', 'lazy superhero', 'nervous groom', 'parrot that repeats secrets', 'shop owner who never gives change', 'grandmother who is secretly a gamer'],
      goals: ['must hide a goat from the landlord for one day', 'accidentally joins a marathon', 'promises to cook biryani for 300 people by noon', 'is mistaken for a famous singer',
        'tries to return a gift without the giver noticing', 'enters a cooking contest with no idea how to cook', 'must get a cat out of a ceiling fan', 'loses their voice the day of a big speech'],
      twists: ['everyone else is pretending too', 'the plan works, but for the wrong reason', 'the goat wins', 'the audience loves the mistake', 'the "famous singer" is in the crowd', 'it was all for a cousin\'s video'] }
  };
  const SETTINGS = {
    world: ['a lighthouse on a stormy coast', 'a night train across the desert', 'a floating market', 'an old library with a locked basement', 'a village at the edge of a glacier', 'a busy airport at 3 a.m.', 'a small island with one shop', 'a city where it always rains', 'a hospital on the day of a power cut', 'a theatre on opening night'],
    pakistan: ['an old haveli in Lahore\'s walled city', 'a crowded Saddar bazaar in Karachi', 'a guest house in Hunza', 'a truck stop on the Karakoram Highway', 'a mango farm near Multan', 'a fishing village near Gwadar', 'a hostel at a university in Islamabad', 'a wedding hall during a power cut', 'a tea stall outside a railway station', 'a school at the foot of the Margalla Hills']
  };
  const PLACES = { both: 'Anywhere and Pakistan', world: 'Anywhere in the world', pakistan: 'Pakistan' };
  const CHALLENGES = ['Use exactly 100 words.', 'Tell it in the second person ("you").', 'Start with a line of dialogue.', 'Tell it only through dialogue.', 'Set it all within one hour.',
    'End with a question.', 'Include a smell, a sound and a taste.', 'Tell it from the end to the beginning.', 'Keep it under 300 words.', 'Write it as a series of text messages.'];

  function parseSeed(s) {
    const t = String(s === undefined || s === null ? '' : s).trim();
    if (!t) return null;
    if (!/^\d+$/.test(t)) L.fail('The seed must be a whole number (or leave it empty for new prompts).');
    return L.num(t, 'Seed', { integer: true, min: 0, max: MAX_SEED });
  }

  /** Number of different prompts (character x setting x goal x twist) for a genre choice and place. */
  function combinations(genre, place) {
    const settings = place === 'both' ? SETTINGS.world.length + SETTINGS.pakistan.length : SETTINGS[place].length;
    const keys = genre === 'any' ? Object.keys(GENRES) : [genre];
    return L.sum(keys.map(k => GENRES[k].chars.length * GENRES[k].goals.length * GENRES[k].twists.length * settings));
  }

  function generate(v) {
    const genre = String(v.genre || '');
    if (genre !== 'any') L.choice(GENRES, genre, 'kind of story');
    L.choice(PLACES, v.place, 'setting');
    const count = L.num(String(v.count === undefined ? '' : v.count).trim() || '3', 'How many prompts', { integer: true, min: 1, max: 10 });
    let seed = parseSeed(v.seed);
    const fresh = seed === null;
    if (fresh) seed = Math.floor(L.rng()() * MAX_SEED) + 1;
    const rand = L.rng(seed);
    const settings = L.shuffle(v.place === 'both' ? SETTINGS.world.concat(SETTINGS.pakistan) : SETTINGS[v.place], rand);
    const kinds = genre === 'any' ? L.shuffle(Object.keys(GENRES), rand) : [genre];
    const decks = {};
    for (const k of kinds) decks[k] = { chars: L.shuffle(GENRES[k].chars, rand), goals: L.shuffle(GENRES[k].goals, rand), twists: L.shuffle(GENRES[k].twists, rand), used: 0 };
    const challenges = L.shuffle(CHALLENGES, rand);
    const out = [];
    for (let i = 0; i < count; i++) {
      const k = kinds[i % kinds.length], d = decks[k], j = d.used++;
      const c = d.chars[j % d.chars.length], g = d.goals[j % d.goals.length], t = d.twists[j % d.twists.length], s = settings[i % settings.length];
      const article = /^[aeiou]/i.test(c) ? 'An' : 'A';
      out.push({ genre: GENRES[k].name, character: c, setting: s, goal: g, twist: t, challenge: v.challenge ? challenges[i % challenges.length] : '',
        text: `${article} ${c} in ${s} ${g}. Twist: ${t}.` + (v.challenge ? ' Challenge: ' + challenges[i % challenges.length] : '') });
    }
    return { out, seed, fresh, combos: combinations(genre, v.place) * (v.challenge ? CHALLENGES.length : 1) };
  }

  const spec = {
    inputs: [
      { id: 'genre', label: 'Kind of story', type: 'select', value: 'any', options: [{ value: 'any', label: 'Mix of all kinds' }].concat(Object.keys(GENRES).map(k => ({ value: k, label: GENRES[k].name }))) },
      { id: 'place', label: 'Setting', type: 'select', value: 'both', options: Object.keys(PLACES).map(k => ({ value: k, label: PLACES[k] })) },
      { id: 'count', label: 'How many prompts (1 to 10)', type: 'number', value: '3' },
      { id: 'challenge', label: 'Add a writing challenge', type: 'checkbox', value: false },
      { id: 'seed', label: 'Seed (empty = new prompts; type a seed to get a set back)', type: 'text', value: '', placeholder: 'e.g. 2024' }
    ],
    button: 'New prompts',
    compute(v) {
      const g = generate(v);
      return {
        items: [
          { label: g.out.length === 1 ? 'Your prompt' : 'First prompt', value: g.out[0].text },
          { label: 'Prompts in this set', value: String(g.out.length) },
          { label: 'Different prompts possible', value: L.fmt(g.combos, 0) },
          { label: 'Seed for this set', value: String(g.seed) + (g.fresh ? ' (type it in the seed box to get this set again)' : ' (same seed, same prompts)') }
        ],
        text: g.out.map((p, i) => `${i + 1}. [${p.genre}] ${p.text}`).join('\n\n'), filename: 'story-prompts.txt',
        table: { caption: 'Prompt parts', columns: ['#', 'Kind', 'Character', 'Setting', 'Goal', 'Twist'].concat(v.challenge ? ['Challenge'] : []),
          rows: g.out.map((p, i) => [i + 1, p.genre, p.character, p.setting, p.goal, p.twist].concat(v.challenge ? [p.challenge] : [])) },
        note: 'Set a timer for 15 minutes and write without stopping. Change any part you do not like: the prompt is a starting push, not a rule.'
      };
    }
  };
  return { meta, spec, generate, combinations, GENRES, SETTINGS, CHALLENGES };
});
