(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'baby-name-finder', name: 'Baby Name Finder', tagline: 'Search names by meaning and origin',
    features: ['144 names used in Pakistan with their meaning and origin: Arabic, Persian, Turkish, Pashto, Urdu, Hebrew and more',
      'Search by name or by meaning: type "light", "lion", "flower" or "Noor"',
      'Filter by boy or girl, by origin and by first letter',
      'Other spellings are found too (Ahmed and Ahmad, Ayesha and Aisha, Usman and Uthman)',
      'Download the shortlist as CSV']
  };

  // name | other spellings | b = boy, g = girl, u = either | origin | meaning
  const DATA = `Abbas||b|Arabic|stern, like a lion; uncle of the Prophet
Abdullah|Abdallah|b|Arabic|servant of God
Abdul Rahman|Abdur Rehman,Abdurrahman|b|Arabic|servant of the Most Merciful
Adam||b|Hebrew|man, of the earth; the first prophet
Ahmad|Ahmed|b|Arabic|most praiseworthy; a name of the Prophet
Ali||b|Arabic|high, exalted
Ammar||b|Arabic|long-lived; one who builds
Anas||b|Arabic|affection, friendliness
Aqib||b|Arabic|follower, successor
Arham||b|Arabic|most merciful
Arslan||b|Turkish|lion
Asad||b|Arabic|lion
Aydin||b|Turkish|bright, enlightened
Babar|Babur|b|Persian|tiger
Bilal||b|Arabic|moisture, freshness; the first muezzin of Islam
Burak||b|Turkish|lightning
Daniyal|Daniel|b|Hebrew|God is my judge
Danish||b|Persian|knowledge, wisdom
David|Dawood,Dawud|b|Hebrew|beloved
Ehsan|Ihsan|b|Arabic|kindness, doing good
Emre||b|Turkish|friend, brother
Fahad|Fahd|b|Arabic|leopard, panther
Faisal||b|Arabic|a judge who decides between right and wrong
Farhan||b|Arabic|happy, joyful
Hadi||b|Arabic|guide
Haider|Haidar|b|Arabic|lion; a title of Ali
Hamza|Hamzah|b|Arabic|strong, steadfast
Haris|Harith|b|Arabic|ploughman, one who cultivates
Hassan|Hasan|b|Arabic|good, handsome
Hussain|Husain,Hussein|b|Arabic|good, handsome (the little Hassan)
Ibrahim|Abraham|b|Hebrew|father of many; the Prophet Abraham
Idris||b|Arabic|a prophet (Enoch); one who studies
Imran||b|Arabic|prosperity; the family of Imran in the Quran
Irfan||b|Arabic|knowledge, wisdom; gratitude
Isa||b|Arabic|the Prophet Jesus
Ismail|Ishmael|b|Hebrew|God hears
Jahangir||b|Persian|conqueror of the world
Joseph||b|Hebrew|God will increase
Junaid||b|Arabic|young soldier, warrior
Kaan||b|Turkish|ruler, king
Kamran||b|Persian|successful, fortunate
Khalid||b|Arabic|eternal, everlasting
Michael|Mikail|b|Hebrew|who is like God?
Moiz|Muizz|b|Arabic|one who gives honour
Muhammad|Mohammad,Mohammed|b|Arabic|praised; the Prophet of Islam
Murtaza|Murtada|b|Arabic|one who is pleasing to God; a title of Ali
Musa||b|Arabic|the Prophet Moses
Mustafa||b|Arabic|the chosen one
Nabeel|Nabil|b|Arabic|noble
Nadeem|Nadim|b|Arabic|companion, friend
Naveed|Navid|b|Persian|good news
Owais|Uwais,Awais|b|Arabic|little wolf
Peter||b|Greek|rock
Qasim|Kasim|b|Arabic|one who shares out
Raza|Rida,Reza|b|Arabic|contentment, satisfaction
Rayyan|Rayan|b|Arabic|well-watered, lush; a gate of Paradise
Rehan|Rayhan,Raihan|b|Arabic|sweet basil, a fragrant plant
Rizwan|Ridwan|b|Arabic|goodwill, contentment; the keeper of Paradise
Saad|Sad|b|Arabic|good fortune, happiness
Saeed|Said|b|Arabic|happy, fortunate
Salman||b|Arabic|safe, secure
Sami|Samee|b|Arabic|high, sublime
Samuel||b|Hebrew|God has heard
Shahid||b|Arabic|witness
Shahzaib|Shahzeb|b|Persian|ornament of the king
Shayan||b|Persian|worthy, deserving
Sohail|Suhail|b|Arabic|the star Canopus
Taimur|Timur,Temur|b|Turkish|iron
Talha||b|Arabic|a kind of acacia tree
Tariq|Tarik|b|Arabic|the morning star; one who knocks at night
Umar|Omar|b|Arabic|life, long-lived
Usman|Uthman,Osman|b|Arabic|young bustard (a bird); the third caliph
Yasir|Yasser|b|Arabic|easy; well-off
Yusuf|Yousaf,Yousuf|b|Hebrew|God will increase; the Prophet Joseph
Zaid|Zayd|b|Arabic|growth, abundance
Zain|Zayn|b|Arabic|beauty, grace
Zakariya|Zakaria|b|Hebrew|God has remembered
Zeeshan|Zishan|b|Persian|of high rank, dignified
Zubair|Zubayr|b|Arabic|strong, firm
Aliya|Aaliya|g|Arabic|high, exalted
Amal||g|Arabic|hope
Amna|Aminah,Amina|g|Arabic|safe, trustworthy; the mother of the Prophet
Areeba|Ariba|g|Arabic|clever, witty
Asma|Asmaa|g|Arabic|eminent, excellent
Ayesha|Aisha,Aysha|g|Arabic|alive, living
Ayla||g|Turkish|halo of light around the moon
Bushra||g|Arabic|good news
Defne||g|Turkish|laurel tree
Dua||g|Arabic|prayer
Elif||g|Turkish|the first letter of the alphabet; slender
Elizabeth||g|Hebrew|God is my oath
Esther||g|Persian|star
Farah||g|Arabic|joy, happiness
Fatima|Fatimah|g|Arabic|one who weans; the daughter of the Prophet
Fiza|Fizza|g|Persian|breeze, open air
Ghazal||g|Persian|a love poem in verse
Grace||g|Latin|grace, kindness
Gul||g|Persian|flower, rose
Gulalai||g|Pashto|flower
Hafsa|Hafsah|g|Arabic|young lioness
Hania|Haniya|g|Arabic|happy, delighted
Hannah|Hanna|g|Hebrew|grace, favour
Hina||g|Arabic|henna
Hira|Heera|g|Urdu|diamond (also the cave of Hira)
Hoorain|Hurain|g|Arabic|maidens of Paradise
Huma||g|Persian|a legendary bird that brings good fortune
Iman|Eman|u|Arabic|faith
Iqra||g|Arabic|read!, the first word revealed
Jannat||g|Arabic|paradise, garden
Javeria|Juwayriya|g|Arabic|young girl; a wife of the Prophet
Kainat|Kaynat|g|Arabic|the universe
Khadija|Khadijah|g|Arabic|born early; the first wife of the Prophet
Kiran||g|Sanskrit|ray of light
Laila|Layla,Leila|g|Arabic|night
Madiha|Madeeha|g|Arabic|praiseworthy
Mahira|Maheera|g|Arabic|skilful, expert
Mahnoor|Mahnur|g|Persian|light of the moon
Malala|Malalai|g|Pashto|grief-stricken; after the heroine Malalai of Maiwand
Maryam|Mariam,Maryum|g|Arabic|the mother of the Prophet Jesus (meaning of the name itself is uncertain)
Mehwish|Mahwash|g|Persian|like the moon
Nargis||g|Persian|narcissus flower
Noor|Nur|g|Arabic|light
Parveen|Parween,Parvin|g|Persian|the Pleiades, a cluster of stars
Rabia|Rabiah|g|Arabic|spring (the season); also fourth
Rida|Ridha|g|Arabic|contentment, God's favour
Roshan||u|Persian|bright, shining
Rukhsar|Rukhsaar|g|Persian|cheek, face
Saba||g|Arabic|morning breeze; also the land of Sheba
Sadia|Saadia|g|Arabic|fortunate, lucky
Saima|Saimah|g|Arabic|one who fasts
Samina|Sameena,Thamina|g|Arabic|precious, valuable
Sana|Sanaa|g|Arabic|brilliance, radiance
Sarah|Sara|g|Hebrew|princess
Shabnam||g|Persian|dew
Shazia||g|Persian|rare, unique
Sidra|Sidrah|g|Arabic|the lote tree of the highest heaven
Tahira|Tahirah|g|Arabic|pure, chaste
Tooba|Tuba|g|Arabic|blessedness; a tree in Paradise
Uzma||g|Arabic|greatest, supreme
Warda|Wardah|g|Arabic|rose
Yasmin|Yasmeen,Jasmine|g|Persian|jasmine flower
Zahra|Zehra|g|Arabic|radiant, shining; a title of Fatima
Zainab|Zaynab|g|Arabic|a fragrant flowering tree (also said: the father's pride); the Prophet's daughter
Zoya|Zoe|g|Greek|life`;

  const GENDER = { all: 'Boys and girls', b: 'Boys', g: 'Girls', u: 'Either' };
  const GENDER_WORD = { b: 'Boy', g: 'Girl', u: 'Boy or girl' };
  const NAMES = DATA.split('\n').map(line => {
    const [name, alt, g, origin, meaning] = line.split('|');
    return { name, alt: alt ? alt.split(',').filter(a => a !== name) : [], g, origin, meaning };
  });
  const ORIGINS = ['all'].concat([...new Set(NAMES.map(n => n.origin))].sort());

  const fold = s => String(s).toLowerCase().replace(/[^a-z ]/g, '');

  /** Names matching the words: best first (exact name, start of a name, inside a name, in the meaning). */
  function find(q, opts) {
    const o = opts || {};
    const words = fold(q).split(/\s+/).filter(Boolean);
    const out = [];
    for (const n of NAMES) {
      if (o.gender && o.gender !== 'all' && n.g !== o.gender && !(n.g === 'u')) continue;
      if (o.origin && o.origin !== 'all' && n.origin !== o.origin) continue;
      if (o.letter && !n.name.toUpperCase().startsWith(o.letter)) continue;
      const spell = [n.name].concat(n.alt).map(fold);
      const mean = fold(n.meaning);
      let rank = 0;
      for (const w of words) {
        const r = spell.some(s => s === w || s.replace(/ /g, '') === w) ? 0 : spell.some(s => s.startsWith(w)) ? 1 : spell.some(s => s.includes(w)) ? 2 : new RegExp(`\\b(${w}|${w.length > 3 ? w.replace(/s$/, '') : w})(s|es)?\\b`).test(mean) ? 3 : 9;
        rank = Math.max(rank, r);
      }
      if (rank < 9) out.push([rank, n]);
    }
    return out.sort((a, b) => a[0] - b[0] || a[1].name.localeCompare(b[1].name)).map(x => x[1]);
  }

  const spec = {
    inputs: [
      { id: 'q', label: 'Search a name or a meaning', type: 'text', value: 'light', placeholder: 'Noor, lion, flower, star' },
      { id: 'gender', label: 'For', type: 'select', value: 'all', options: Object.keys(GENDER).map(k => ({ value: k, label: GENDER[k] })) },
      { id: 'origin', label: 'Origin', type: 'select', value: 'all', options: ORIGINS.map(k => ({ value: k, label: k === 'all' ? 'Any origin' : k })) },
      { id: 'letter', label: 'Starts with (optional letter)', type: 'text', value: '' }
    ],
    compute(v) {
      const q = String(v.q || '').trim();
      if (q.length > 40) L.fail('Keep the search under 40 characters.');
      if (q && !/[a-z]/i.test(q)) L.fail('Search with English letters, like "Noor" or "light".');
      const gender = String(v.gender || 'all');
      L.choice(GENDER, gender, 'choice of boys or girls');
      const origin = String(v.origin || 'all');
      if (!ORIGINS.includes(origin)) L.fail('Choose a valid origin.');
      const letter = String(v.letter || '').trim().toUpperCase();
      if (letter && !/^[A-Z]$/.test(letter)) L.fail('For "Starts with", enter one letter from A to Z.');
      const list = find(q, { gender, origin, letter });
      if (!list.length) {
        return { items: [{ label: 'Names found', value: '0' }, { label: 'Try', value: 'a shorter word, another spelling, or "Any origin"' }, { label: 'Names in the list', value: String(NAMES.length) }] };
      }
      const top = list[0];
      const count = g => list.filter(n => n.g === g).length;
      return {
        items: [
          { label: 'Names found', value: `${list.length} (${count('b')} boys, ${count('g')} girls${count('u') ? `, ${count('u')} either` : ''})` },
          { label: top.name + (top.alt.length ? ` (also ${top.alt.join(', ')})` : ''), value: `${top.meaning}` },
          { label: 'Origin and use', value: `${top.origin}, ${GENDER_WORD[top.g].toLowerCase()}` }
        ],
        table: { caption: q ? `Names matching "${q}"` : 'Names', columns: ['Name', 'Also spelt', 'For', 'Origin', 'Meaning'],
          rows: list.map(n => [n.name, n.alt.join(', ') || '—', GENDER_WORD[n.g], n.origin, n.meaning]) },
        note: 'Meanings are the commonly given ones, kept short; some names have more than one meaning, and scholars differ on a few. Check a name you choose with family or a scholar you trust.'
      };
    }
  };
  return { meta, spec, NAMES, find };
});
