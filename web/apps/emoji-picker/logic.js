(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'emoji-picker',
    name: 'Emoji Picker',
    tagline: 'Search and copy emoji by name',
    features: ['About 390 everyday emoji with their official Unicode (CLDR) names and extra search words',
      'Search in English or common Roman Urdu words (dil, chai, shukriya, mubarak, barish...)',
      'Browse by category: smileys, people and hands, hearts, animals, food, travel, activities, objects, symbols, flags',
      'Skin tones for hands and people that support them',
      'Put one result (by number) or all of them in the copy box, with code points for developers']
  };

  // emoji | CLDR short name | extra search words | t = accepts a skin tone
  const DATA = {
    smileys: `😀|grinning face|happy smile
😃|grinning face with big eyes|happy smile khush
😄|grinning face with smiling eyes|happy smile laugh
😁|beaming face with smiling eyes|happy grin
😆|grinning squinting face|laugh haha
😅|grinning face with sweat|relief nervous phew
🤣|rolling on the floor laughing|lol rofl haha hansi
😂|face with tears of joy|lol laugh crying haha hansi
🙂|slightly smiling face|smile ok
🙃|upside-down face|silly sarcasm
😉|winking face|wink
😊|smiling face with smiling eyes|blush happy khush shy
😇|smiling face with halo|angel innocent
🥰|smiling face with hearts|love adore pyar
😍|smiling face with heart-eyes|love crush pyar
🤩|star-struck|wow amazing
😘|face blowing a kiss|kiss love
😋|face savoring food|yum tasty mazedar
😛|face with tongue|tongue playful
😜|winking face with tongue|crazy joke
🤪|zany face|crazy goofy
🤑|money-mouth face|money rich paisa
🤗|smiling face with open hands|hug hugs
🤭|face with hand over mouth|oops giggle
🤫|shushing face|quiet secret chup
🤔|thinking face|think hmm soch
🤐|zipper-mouth face|secret quiet
🤨|face with raised eyebrow|doubt suspicious
😐|neutral face|meh blank
😑|expressionless face|blank meh
😶|face without mouth|silent speechless
😏|smirking face|smirk smug
😒|unamused face|bored meh
🙄|face with rolling eyes|eyeroll annoyed
😬|grimacing face|awkward eek
😌|relieved face|calm relief sukoon
😔|pensive face|sad thoughtful udaas
😪|sleepy face|tired
🤤|drooling face|hungry drool
😴|sleeping face|sleep zzz neend
😷|face with medical mask|sick mask ill
🤒|face with thermometer|sick fever bukhar
🤕|face with head-bandage|hurt injury
🤢|nauseated face|sick nausea
🤮|face vomiting|sick vomit
🥵|hot face|hot heat garmi
🥶|cold face|cold freezing sardi
🥴|woozy face|dizzy
😵|face with crossed-out eyes|dizzy dead
🤯|exploding head|mind blown shocked
🤠|cowboy hat face|cowboy
🥳|partying face|party birthday celebrate mubarak
😎|smiling face with sunglasses|cool sunglasses
🤓|nerd face|nerd geek study
🧐|face with monocle|curious inspect
😕|confused face|confused
😟|worried face|worried pareshan
🙁|slightly frowning face|sad
😮|face with open mouth|surprised wow
😲|astonished face|shocked surprised
😳|flushed face|embarrassed shy
🥺|pleading face|please puppy eyes
😢|crying face|sad tear rona
😭|loudly crying face|sob crying rona
😱|face screaming in fear|scared scream
😖|confounded face|frustrated
😞|disappointed face|sad disappointed
😓|downcast face with sweat|stress sweat
😩|weary face|tired weary
😫|tired face|tired exhausted thaka
🥱|yawning face|yawn bored sleepy
😤|face with steam from nose|angry frustrated triumph
😡|enraged face|angry mad gussa
😠|angry face|angry mad gussa
🤬|face with symbols on mouth|swearing angry
😈|smiling face with horns|devil mischief
💀|skull|dead lol
💩|pile of poo|poop
🤡|clown face|clown
👻|ghost|ghost boo
👽|alien|alien ufo
🤖|robot|robot bot`,
    people: `👋|waving hand|hello hi bye salam wave|t
🤚|raised back of hand|hand stop|t
✋|raised hand|hand stop high five|t
🖐️|hand with fingers splayed|hand five|t
👌|OK hand|ok perfect theek|t
🤌|pinched fingers|italian what|t
✌️|victory hand|peace victory two|t
🤞|crossed fingers|luck hope|t
🤟|love-you gesture|love you|t
🤘|sign of the horns|rock metal|t
🤙|call me hand|call phone|t
👈|backhand index pointing left|left point|t
👉|backhand index pointing right|right point|t
👆|backhand index pointing up|up point|t
👇|backhand index pointing down|down point|t
☝️|index pointing up|one up point|t
👍|thumbs up|yes like good ok agree|t
👎|thumbs down|no dislike bad|t
✊|raised fist|fist power|t
👊|oncoming fist|punch fist bump|t
👏|clapping hands|clap applause shabash wah|t
🙌|raising hands|celebrate hooray|t
👐|open hands|open hands|t
🤲|palms up together|dua prayer pray|t
🤝|handshake|deal agreement meeting
🙏|folded hands|please thanks thank you pray shukriya dua|t
✍️|writing hand|write writing|t
💪|flexed biceps|strong muscle gym|t
👀|eyes|look see watch
🧠|brain|brain smart think
👶|baby|baby child bacha|t
🧒|child|child kid bacha|t
👦|boy|boy kid larka|t
👧|girl|girl kid larki|t
🧑|person|person adult|t
👨|man|man aadmi|t
👩|woman|woman aurat|t
🧓|older person|elderly old|t
👴|old man|grandfather dada nana|t
👵|old woman|grandmother dadi nani|t
🧕|woman with headscarf|hijab headscarf|t
👮|police officer|police cop|t
👷|construction worker|builder worker|t
🧑‍⚕️|health worker|doctor nurse|t
🧑‍🎓|student|student graduate|t
🧑‍🏫|teacher|teacher ustad|t
🧑‍🍳|cook|cook chef|t
🧑‍💻|technologist|coder developer programmer laptop|t
🤷|person shrugging|shrug dunno|t
🤦|person facepalming|facepalm|t
🙋|person raising hand|question hand up|t
🙇|person bowing|sorry bow|t
🏃|person running|run running|t
🚶|person walking|walk walking|t
🧎|person kneeling|kneel|t
👪|family|family khandan
💑|couple with heart|couple love`,
    hearts: `❤️|red heart|love heart dil pyar
🧡|orange heart|heart dil
💛|yellow heart|heart dil
💚|green heart|heart dil pakistan
💙|blue heart|heart dil
💜|purple heart|heart dil
🖤|black heart|heart dil
🤍|white heart|heart dil
🤎|brown heart|heart dil
💔|broken heart|heartbreak sad dil
❣️|heart exclamation|heart dil
💕|two hearts|love hearts dil
💞|revolving hearts|love hearts
💓|beating heart|heartbeat love
💗|growing heart|love heart
💖|sparkling heart|love sparkle
💘|heart with arrow|cupid love
💝|heart with ribbon|gift love
💯|hundred points|100 perfect score
💢|anger symbol|angry
💥|collision|boom bang
💫|dizzy|dizzy star
💦|sweat droplets|water sweat
💬|speech balloon|chat message comment
💭|thought balloon|think thought
💤|ZZZ|sleep zzz`,
    animals: `🐶|dog face|dog puppy kutta
🐱|cat face|cat kitten billi
🐭|mouse face|mouse chuha
🐰|rabbit face|rabbit bunny khargosh
🦊|fox|fox lomri
🐻|bear|bear bhalu
🐼|panda|panda
🐯|tiger face|tiger sher
🦁|lion|lion sher
🐮|cow face|cow gaye
🐐|goat|goat bakra eid
🐑|ewe|sheep dumba
🐪|camel|camel oont
🐴|horse face|horse ghora
🐵|monkey face|monkey bandar
🙈|see-no-evil monkey|monkey shy
🐔|chicken|chicken murgi
🐦|bird|bird parinda
🦜|parrot|parrot tota
🦅|eagle|eagle bird
🦉|owl|owl ullu
🐍|snake|snake saanp
🐢|turtle|turtle tortoise
🐟|fish|fish machli
🦋|butterfly|butterfly titli
🐝|honeybee|bee
🐜|ant|ant
🌸|cherry blossom|flower blossom phool
🌹|rose|rose flower gulab phool
🌻|sunflower|flower sunflower phool
🌷|tulip|flower tulip
🌳|deciduous tree|tree darakht
🌴|palm tree|palm tree
🌵|cactus|cactus desert
🍀|four leaf clover|luck clover`,
    food: `🍎|red apple|apple fruit saib phal
🍌|banana|banana kela phal
🥭|mango|mango aam phal
🍉|watermelon|watermelon tarbooz
🍊|tangerine|orange kinnow malta
🍇|grapes|grapes angoor
🍓|strawberry|strawberry
🍋|lemon|lemon nimbu
🥥|coconut|coconut
🍅|tomato|tomato tamatar
🥕|carrot|carrot gajar
🌽|ear of corn|corn makai bhutta
🌶️|hot pepper|chilli mirch spicy
🥔|potato|potato aloo
🧅|onion|onion pyaz
🍞|bread|bread double roti
🫓|flatbread|roti naan paratha
🥚|egg|egg anda
🍳|cooking|fried egg breakfast
🍗|poultry leg|chicken leg
🍖|meat on bone|meat gosht
🍔|hamburger|burger
🍕|pizza|pizza
🌭|hot dog|hotdog
🍟|french fries|fries chips
🥪|sandwich|sandwich
🍛|curry rice|curry rice biryani salan
🍚|cooked rice|rice chawal
🍜|steaming bowl|noodles soup
🍲|pot of food|stew handi
🥗|green salad|salad
🍰|shortcake|cake slice
🎂|birthday cake|birthday cake salgirah
🍩|doughnut|donut
🍪|cookie|biscuit cookie
🍫|chocolate bar|chocolate
🍬|candy|sweet candy
🍯|honey pot|honey shehad
🥛|glass of milk|milk doodh
☕|hot beverage|tea coffee chai
🍵|teacup without handle|tea green chai
🧃|beverage box|juice
🥤|cup with straw|soda drink
🧊|ice|ice baraf
💧|droplet|water drop pani`,
    travel: `🏠|house|home ghar
🏡|house with garden|home garden ghar
🏢|office building|office daftar
🏥|hospital|hospital
🏫|school|school
🕌|mosque|mosque masjid namaz
🕋|kaaba|kaaba makkah umrah hajj
🏰|castle|castle fort qila
🌍|globe showing Europe-Africa|world earth globe
🌏|globe showing Asia-Australia|world earth globe asia
🏔️|snow-capped mountain|mountain pahar k2
⛰️|mountain|mountain pahar
🏖️|beach with umbrella|beach sea
🌋|volcano|volcano
🚗|automobile|car gari
🚕|taxi|taxi cab
🛺|auto rickshaw|rickshaw
🚌|bus|bus
🚆|train|train rail
🚇|metro|metro subway
🚲|bicycle|bicycle cycle
🏍️|motorcycle|motorbike bike
✈️|airplane|plane flight travel jahaz
🚀|rocket|rocket launch
⛽|fuel pump|petrol fuel
🚦|vertical traffic light|traffic signal
⏰|alarm clock|alarm clock time
⌛|hourglass done|time hourglass
📅|calendar|calendar date
☀️|sun|sun sunny dhoop
🌙|crescent moon|moon chand ramadan eid
⭐|star|star sitara
🌟|glowing star|star shine
☁️|cloud|cloud badal
🌧️|cloud with rain|rain barish
⛈️|cloud with lightning and rain|storm thunder toofan
❄️|snowflake|snow cold barf
🌈|rainbow|rainbow
🔥|fire|fire hot lit aag
🌊|water wave|wave sea`,
    activities: `🎉|party popper|party celebrate congratulations mubarak
🎊|confetti ball|party confetti
🎈|balloon|balloon birthday
🎁|wrapped gift|gift present tohfa
🏆|trophy|trophy win champion
🥇|1st place medal|gold medal first
🏅|sports medal|medal
⚽|soccer ball|football soccer
🏏|cricket game|cricket bat ball
🏑|field hockey|hockey
🏸|badminton|badminton
🏀|basketball|basketball
🎾|tennis|tennis
🎯|bullseye|target goal dart
🎮|video game|game gaming
♟️|chess pawn|chess
🎲|game die|dice ludo
🎨|artist palette|art paint
🎵|musical note|music song gana
🎤|microphone|sing mic karaoke
🎧|headphone|music headphones
📸|camera with flash|photo camera
🎬|clapper board|movie film
📚|books|books study kitab
✏️|pencil|pencil write
🎓|graduation cap|graduation degree`,
    objects: `📱|mobile phone|phone mobile
💻|laptop|laptop computer
⌨️|keyboard|keyboard typing
🖨️|printer|printer print
📷|camera|camera photo
📺|television|tv
💡|light bulb|idea bulb bijli
🔋|battery|battery charge
🔌|electric plug|plug power bijli
💰|money bag|money paisa rupees
💵|dollar banknote|money cash dollar
💳|credit card|card payment
🧾|receipt|receipt bill
📈|chart increasing|growth up profit
📉|chart decreasing|down loss
📊|bar chart|chart stats
📌|pushpin|pin
📎|paperclip|attachment clip
✂️|scissors|cut
🔒|locked|lock secure password
🔑|key|key password chabi
🔨|hammer|tool fix
🔧|wrench|tool fix spanner
🧹|broom|clean jharu
🧼|soap|soap wash clean
💊|pill|medicine dawai
💉|syringe|injection vaccine
🩺|stethoscope|doctor health
🛒|shopping cart|shopping trolley
🛍️|shopping bags|shopping bags
📦|package|parcel box delivery
✉️|envelope|mail letter email
📧|e-mail|email mail
📞|telephone receiver|call phone
🔔|bell|notification bell
📣|megaphone|announcement
🕯️|candle|candle light
⏳|hourglass not done|wait time`,
    symbols: `✅|check mark button|done yes tick ok
✔️|check mark|done tick
❌|cross mark|no wrong cancel
❎|cross mark button|no cancel
⭕|hollow red circle|circle
❗|red exclamation mark|important warning
❓|red question mark|question
⚠️|warning|warning caution
🚫|prohibited|no forbidden
⛔|no entry|stop no entry
♻️|recycling symbol|recycle
➕|plus|add plus
➖|minus|minus subtract
➗|divide|divide
✖️|multiply|multiply times
🔴|red circle|red dot
🟢|green circle|green dot
🔵|blue circle|blue dot
⬆️|up arrow|up arrow
⬇️|down arrow|down arrow
➡️|right arrow|right arrow next
⬅️|left arrow|left arrow back
🔁|repeat button|repeat loop
🆗|OK button|ok
🆕|NEW button|new
🆓|FREE button|free
☪️|star and crescent|islam moon star
☮️|peace symbol|peace
©️|copyright|copyright
®️|registered|registered trademark
™️|trade mark|trademark tm`,
    flags: `🇵🇰|flag: Pakistan|pakistan pk green
🇸🇦|flag: Saudi Arabia|saudi ksa
🇦🇪|flag: United Arab Emirates|uae dubai emirates
🇶🇦|flag: Qatar|qatar
🇹🇷|flag: Türkiye|turkey turkiye
🇨🇳|flag: China|china
🇬🇧|flag: United Kingdom|uk britain england
🇺🇸|flag: United States|usa america us
🇨🇦|flag: Canada|canada
🇦🇺|flag: Australia|australia
🇩🇪|flag: Germany|germany
🏁|chequered flag|race finish
🏳️|white flag|surrender`
  };
  const CAT_LABEL = { all: 'All categories', smileys: 'Smileys', people: 'People and hands', hearts: 'Hearts and signs', animals: 'Animals and nature', food: 'Food and drink', travel: 'Travel, places and weather', activities: 'Activities', objects: 'Objects', symbols: 'Symbols', flags: 'Flags' };
  const LIST = [];
  for (const cat of Object.keys(DATA)) {
    for (const line of DATA[cat].split('\n')) {
      const [ch, name, words, tone] = line.split('|');
      LIST.push({ ch, name, cat, tone: tone === 't', words: (name + ' ' + words).toLowerCase().split(/[\s:,-]+/).filter(Boolean) });
    }
  }
  const TONES = { none: '', light: '\u{1F3FB}', mediumLight: '\u{1F3FC}', medium: '\u{1F3FD}', mediumDark: '\u{1F3FE}', dark: '\u{1F3FF}' };
  const TONE_LABEL = { none: 'Default (yellow)', light: 'Light', mediumLight: 'Medium-light', medium: 'Medium', mediumDark: 'Medium-dark', dark: 'Dark' };

  /** The emoji with a skin tone right after its first character, replacing a variation selector there (as Unicode's sequences do). */
  function withTone(e, tone) {
    if (!tone || !e.tone) return e.ch;
    const parts = [...e.ch];
    const rest = parts.slice(parts[1] === '\uFE0F' ? 2 : 1);
    return parts[0] + tone + rest.join('');
  }
  const codes = s => [...s].map(c => 'U+' + c.codePointAt(0).toString(16).toUpperCase().padStart(4, '0')).join(' ');

  /** Emoji whose name or search words start with every word of the query. */
  function find(query, cat) {
    const terms = String(query || '').toLowerCase().split(/[\s,]+/).filter(Boolean);
    return LIST.filter(e => (cat === 'all' || e.cat === cat) && terms.every(t => e.words.some(w => w.startsWith(t)) || e.ch === t));
  }

  const spec = {
    inputs: [
      { id: 'q', label: 'Search by name', type: 'text', value: 'heart', placeholder: 'smile, heart, chai, thanks' },
      { id: 'cat', label: 'Category', type: 'select', value: 'all', options: Object.keys(CAT_LABEL).map(k => ({ value: k, label: CAT_LABEL[k] })) },
      { id: 'tone', label: 'Skin tone (for hands and people)', type: 'select', value: 'none', options: Object.keys(TONE_LABEL).map(k => ({ value: k, label: TONE_LABEL[k] })) },
      { id: 'pick', label: 'Put in the copy box: result number (blank = all results)', type: 'number', value: '' }
    ],
    compute(v) {
      const cat = String(v.cat);
      L.choice(CAT_LABEL, cat, 'category');
      const tone = L.choice(TONES, String(v.tone), 'skin tone');
      const q = String(v.q || '').trim();
      if (q.length > 100) L.fail('Keep the search under 100 characters.');
      const found = find(q, cat);
      if (!found.length) {
        return { items: [{ label: 'No emoji found', value: `Nothing matches "${q}"${cat !== 'all' ? ' in ' + CAT_LABEL[cat] : ''}. Try a shorter word, another category or All categories.` }, { label: 'Emoji in this picker', value: String(LIST.length) }] };
      }
      const pRaw = String(v.pick === undefined || v.pick === null ? '' : v.pick).trim();
      const pick = pRaw ? L.num(pRaw, 'The result number', { min: 1, max: found.length, integer: true }) : null;
      const shown = found.map(e => withTone(e, tone));
      const chosen = pick ? [pick - 1] : found.map((_, i) => i);
      const text = chosen.map(i => shown[i]).join(pick ? '' : ' ');
      return {
        items: [
          { label: pick ? `Result ${pick}: ${found[pick - 1].name}` : 'In the copy box', value: pick ? shown[pick - 1] : `all ${found.length} results` },
          { label: 'Found', value: `${found.length} emoji${q ? ` for "${q}"` : ''}${cat !== 'all' ? ' in ' + CAT_LABEL[cat] : ''}` },
          { label: 'Code points', value: pick ? codes(shown[pick - 1]) : codes(shown[0]) + ` (result 1)` }
        ],
        table: { caption: 'Results', columns: ['#', 'Emoji', 'Name', 'Category'], rows: found.map((e, i) => [i + 1, shown[i], e.name, CAT_LABEL[e.cat]]) },
        text,
        note: 'Press "Copy text" to copy. How an emoji looks depends on your device; older phones may show a box for the newest ones (like 🫓).'
      };
    }
  };
  return { meta, spec, find, withTone, codes, LIST };
});
