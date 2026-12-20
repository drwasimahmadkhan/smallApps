(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'travel-phrasebook', name: 'Travel Phrasebook', tagline: 'Common phrases in several languages',
    features: ['28 everyday phrases in Arabic, Turkish, Malay, Mandarin Chinese, Thai and French', 'Each phrase in its own script with an easy way to say it',
      'Basics, getting around, food (including "Is this halal?"), shopping and emergencies', 'Search by an English word and compare two languages side by side',
      'Emergency phone numbers and a politeness tip for each language', 'Download a phrase card to keep on your phone'] };

  const LANGS = {
    ar: { name: 'Arabic (Saudi Arabia, UAE, Gulf)', short: 'Arabic', sos: 'Saudi Arabia 911 (or 999 police, 997 ambulance); UAE 999 police, 998 ambulance',
      tip: 'To a man say min fadlak, to a woman min fadliki. Gulf Arabic differs from these standard phrases, but they are widely understood.' },
    tr: { name: 'Turkish (Türkiye)', short: 'Turkish', sos: '112 for police, ambulance and fire', tip: 'Add "lütfen" (please) to any request; "Affedersiniz" gets anyone\u2019s attention politely.' },
    ms: { name: 'Malay (Malaysia)', short: 'Malay', sos: '999 for police and ambulance (112 from a mobile)', tip: 'Malay is read almost exactly as it is written. Use "Encik" for a man and "Puan" for a woman.' },
    zh: { name: 'Mandarin Chinese (China)', short: 'Mandarin', sos: '110 police, 120 ambulance, 119 fire', tip: 'Tones change the meaning: if you are not understood, point to the Chinese characters.' },
    th: { name: 'Thai (Thailand)', short: 'Thai', sos: '191 police, 1669 ambulance, 1155 tourist police', tip: 'End sentences with "khrap" if you are a man or "kha" if you are a woman to sound polite.' },
    fr: { name: 'French (France and others)', short: 'French', sos: '112 for any emergency (15 ambulance, 17 police)', tip: 'Always start with "Bonjour" before asking anything; it is considered rude not to.' }
  };
  const CATS = { all: 'All phrases', basics: 'Basics', travel: 'Getting around', food: 'Food', shopping: 'Shopping', emergency: 'Emergency' };

  // [category, English, { lang: [phrase in its script, how to say it] }]
  const P = [
    ['basics', 'Hello', { ar: ['السلام عليكم', 'as-salaamu alaykum'], tr: ['Merhaba', 'mehr-hah-bah'], ms: ['Helo', 'heh-loh'], zh: ['你好', 'nee how (nǐ hǎo)'], th: ['สวัสดี', 'sa-wat-dee'], fr: ['Bonjour', 'bohn-zhoor'] }],
    ['basics', 'Thank you', { ar: ['شكرا', 'shuk-ran'], tr: ['Teşekkür ederim', 'teh-shek-kewr eh-deh-reem'], ms: ['Terima kasih', 'teh-ree-mah kah-see'], zh: ['谢谢', 'syeh-syeh (xièxie)'], th: ['ขอบคุณ', 'kop-khun'], fr: ['Merci', 'mehr-see'] }],
    ['basics', 'Please', { ar: ['من فضلك', 'min fad-lak'], tr: ['Lütfen', 'lewt-fen'], ms: ['Tolong', 'toh-long'], zh: ['请', 'ching (qǐng)'], th: ['กรุณา', 'ga-ru-naa'], fr: ['S\u2019il vous plaît', 'seel voo pleh'] }],
    ['basics', 'Yes / No', { ar: ['نعم / لا', 'na-am / laa'], tr: ['Evet / Hayır', 'eh-vet / hah-yuhr'], ms: ['Ya / Tidak', 'yah / tee-dak'], zh: ['是 / 不是', 'shr / boo shr (shì / bú shì)'], th: ['ใช่ / ไม่ใช่', 'chai / mai chai'], fr: ['Oui / Non', 'wee / nohn'] }],
    ['basics', 'Excuse me / Sorry', { ar: ['عفوا / آسف', 'af-wan / aa-sif'], tr: ['Affedersiniz', 'ahf-feh-der-see-niz'], ms: ['Maaf', 'mah-af'], zh: ['不好意思', 'boo how ee-suh (bù hǎo yìsi)'], th: ['ขอโทษ', 'kor-toht'], fr: ['Excusez-moi', 'ex-kew-zay mwah'] }],
    ['basics', 'I don\u2019t understand', { ar: ['لا أفهم', 'laa af-ham'], tr: ['Anlamıyorum', 'ahn-lah-muh-yo-rum'], ms: ['Saya tidak faham', 'sah-yah tee-dak fah-ham'], zh: ['我听不懂', 'woh ting boo dong (wǒ tīng bù dǒng)'], th: ['ไม่เข้าใจ', 'mai kao jai'], fr: ['Je ne comprends pas', 'zhuh nuh kom-pron pah'] }],
    ['basics', 'Do you speak English?', { ar: ['هل تتكلم الإنجليزية؟', 'hal ta-ta-kal-lam al-ing-lee-zee-ya?'], tr: ['İngilizce biliyor musunuz?', 'in-gee-leez-jeh bee-lee-yor mu-su-nuz?'], ms: ['Boleh cakap bahasa Inggeris?', 'boh-leh cha-kap bah-hah-sah ing-geh-ris?'], zh: ['你会说英语吗？', 'nee hway shwoh ying-yoo mah? (nǐ huì shuō yīngyǔ ma?)'], th: ['พูดภาษาอังกฤษได้ไหม', 'poot pa-saa ang-grit dai mai?'], fr: ['Parlez-vous anglais ?', 'par-lay voo ahn-gleh?'] }],
    ['basics', 'Goodbye', { ar: ['مع السلامة', 'ma-a as-sa-laa-ma'], tr: ['Hoşça kalın', 'hosh-chah kah-luhn'], ms: ['Selamat tinggal', 'seh-lah-mat ting-gal'], zh: ['再见', 'dzai jyen (zàijiàn)'], th: ['ลาก่อน', 'laa gorn'], fr: ['Au revoir', 'oh ruh-vwahr'] }],
    ['travel', 'Where is the toilet?', { ar: ['أين الحمام؟', 'ay-na al-ham-maam?'], tr: ['Tuvalet nerede?', 'too-vah-let neh-reh-deh?'], ms: ['Di mana tandas?', 'dee mah-nah tan-das?'], zh: ['洗手间在哪里？', 'shee-show-jyen dzai nah-lee? (xǐshǒujiān zài nǎlǐ?)'], th: ['ห้องน้ำอยู่ที่ไหน', 'hong naam yoo tee nai?'], fr: ['Où sont les toilettes ?', 'oo sohn lay twah-let?'] }],
    ['travel', 'Please take me to this address', { ar: ['خذني إلى هذا العنوان من فضلك', 'khudh-nee i-laa haa-dhaa al-un-waan min fad-lak'], tr: ['Beni bu adrese götürür müsünüz?', 'beh-nee boo ahd-reh-seh gur-tew-rewr mew-sew-newz?'], ms: ['Tolong bawa saya ke alamat ini', 'toh-long bah-wah sah-yah keh ah-lah-mat ee-nee'], zh: ['请带我去这个地址', 'ching dai woh chew jay-guh dee-jr (qǐng dài wǒ qù zhège dìzhǐ)'], th: ['ช่วยไปส่งที่อยู่นี้หน่อย', 'chuay pai song tee-yoo nee noy'], fr: ['Emmenez-moi à cette adresse, s\u2019il vous plaît', 'ahm-nay mwah ah set ah-dress, seel voo pleh'] }],
    ['travel', 'Stop here, please', { ar: ['قف هنا من فضلك', 'qif hu-naa min fad-lak'], tr: ['Burada durun lütfen', 'boo-rah-dah doo-run lewt-fen'], ms: ['Tolong berhenti di sini', 'toh-long ber-hen-tee dee see-nee'], zh: ['请在这里停', 'ching dzai jur-lee ting (qǐng zài zhèlǐ tíng)'], th: ['จอดตรงนี้', 'jot trong nee'], fr: ['Arrêtez-vous ici, s\u2019il vous plaît', 'ah-reh-tay voo ee-see, seel voo pleh'] }],
    ['travel', 'Where is the train station?', { ar: ['أين محطة القطار؟', 'ay-na ma-hat-tat al-qi-taar?'], tr: ['Tren istasyonu nerede?', 'tren ees-tahs-yo-noo neh-reh-deh?'], ms: ['Di mana stesen kereta api?', 'dee mah-nah steh-sen keh-reh-tah ah-pee?'], zh: ['火车站在哪里？', 'hwoh-chuh-jahn dzai nah-lee? (huǒchēzhàn zài nǎlǐ?)'], th: ['สถานีรถไฟอยู่ที่ไหน', 'sa-taa-nee rot fai yoo tee nai?'], fr: ['Où est la gare ?', 'oo eh lah gahr?'] }],
    ['travel', 'Where is the airport?', { ar: ['أين المطار؟', 'ay-na al-ma-taar?'], tr: ['Havalimanı nerede?', 'hah-vah-lee-mah-nuh neh-reh-deh?'], ms: ['Di mana lapangan terbang?', 'dee mah-nah lah-pang-an ter-bang?'], zh: ['机场在哪里？', 'jee-chahng dzai nah-lee? (jīchǎng zài nǎlǐ?)'], th: ['สนามบินอยู่ที่ไหน', 'sa-naam bin yoo tee nai?'], fr: ['Où est l\u2019aéroport ?', 'oo eh lah-ay-roh-por?'] }],
    ['travel', 'How far is it?', { ar: ['كم يبعد؟', 'kam yab-ud?'], tr: ['Ne kadar uzak?', 'neh kah-dar oo-zahk?'], ms: ['Berapa jauh?', 'beh-rah-pah jah-ooh?'], zh: ['有多远？', 'yo dwoh ywen? (yǒu duō yuǎn?)'], th: ['ไกลเท่าไหร่', 'glai tao rai?'], fr: ['C\u2019est loin ?', 'seh lwahn?'] }],
    ['food', 'Is this halal?', { ar: ['هل هذا حلال؟', 'hal haa-dhaa ha-laal?'], tr: ['Bu helal mi?', 'boo heh-lal mee?'], ms: ['Adakah ini halal?', 'ah-dah-kah ee-nee hah-lal?'], zh: ['这是清真的吗？', 'jur shr ching-jen duh mah? (zhè shì qīngzhēn de ma?)'], th: ['อันนี้ฮาลาลไหม', 'an nee haa-laan mai?'], fr: ['C\u2019est halal ?', 'seh ah-lahl?'] }],
    ['food', 'No pork, please', { ar: ['بدون لحم خنزير من فضلك', 'bi-doon lahm khin-zeer min fad-lak'], tr: ['Domuz eti olmasın lütfen', 'doh-mooz eh-tee ol-mah-suhn lewt-fen'], ms: ['Tanpa daging babi, tolong', 'tan-pah dah-ging bah-bee, toh-long'], zh: ['请不要放猪肉', 'ching boo yow fahng joo-roh (qǐng bú yào fàng zhūròu)'], th: ['ไม่ใส่หมู', 'mai sai moo'], fr: ['Sans porc, s\u2019il vous plaît', 'sahn por, seel voo pleh'] }],
    ['food', 'Water, please', { ar: ['ماء من فضلك', 'maa min fad-lak'], tr: ['Su lütfen', 'soo lewt-fen'], ms: ['Air kosong, tolong', 'ah-yer koh-song, toh-long'], zh: ['请给我水', 'ching gay woh shway (qǐng gěi wǒ shuǐ)'], th: ['ขอน้ำเปล่า', 'kor naam plao'], fr: ['De l\u2019eau, s\u2019il vous plaît', 'duh loh, seel voo pleh'] }],
    ['food', 'The bill, please', { ar: ['الحساب من فضلك', 'al-hi-saab min fad-lak'], tr: ['Hesap lütfen', 'heh-sahp lewt-fen'], ms: ['Minta bil', 'min-tah bil'], zh: ['请结账', 'ching jyeh-jahng (qǐng jiézhàng)'], th: ['เช็คบิล', 'check bin'], fr: ['L\u2019addition, s\u2019il vous plaît', 'lah-dee-syohn, seel voo pleh'] }],
    ['food', 'A table for two, please', { ar: ['طاولة لشخصين من فضلك', 'taa-wi-la li-shakh-sayn min fad-lak'], tr: ['İki kişilik masa lütfen', 'ee-kee kee-shee-leek mah-sah lewt-fen'], ms: ['Meja untuk dua orang', 'meh-jah oon-tuk doo-ah oh-rang'], zh: ['两位', 'lyahng way (liǎng wèi)'], th: ['สองคน', 'song kon'], fr: ['Une table pour deux, s\u2019il vous plaît', 'ewn tah-bluh poor duh, seel voo pleh'] }],
    ['shopping', 'How much is this?', { ar: ['بكم هذا؟', 'bi-kam haa-dhaa?'], tr: ['Bu ne kadar?', 'boo neh kah-dar?'], ms: ['Berapa harga ini?', 'beh-rah-pah har-gah ee-nee?'], zh: ['这个多少钱？', 'jay-guh dwoh-shao chyen? (zhège duōshao qián?)'], th: ['อันนี้เท่าไหร่', 'an nee tao rai?'], fr: ['C\u2019est combien ?', 'seh kohm-byahn?'] }],
    ['shopping', 'Too expensive', { ar: ['غالي جدا', 'ghaa-lee jid-dan'], tr: ['Çok pahalı', 'chok pah-hah-luh'], ms: ['Mahal sangat', 'mah-hal sang-at'], zh: ['太贵了', 'tai gway luh (tài guì le)'], th: ['แพงไป', 'paeng pai'], fr: ['C\u2019est trop cher', 'seh troh shehr'] }],
    ['shopping', 'Can you give a discount?', { ar: ['ممكن تخفيض؟', 'mum-kin takh-feed?'], tr: ['İndirim yapar mısınız?', 'in-dee-rim yah-par muh-suh-nuz?'], ms: ['Boleh kurang sikit?', 'boh-leh koo-rang see-kit?'], zh: ['可以便宜一点吗？', 'kuh-yee pyen-yee ee-dyen mah? (kěyǐ piányi yìdiǎn ma?)'], th: ['ลดได้ไหม', 'lot dai mai?'], fr: ['Vous pouvez faire un prix ?', 'voo poo-vay fehr ahn pree?'] }],
    ['shopping', 'Can I pay by card?', { ar: ['هل يمكنني الدفع بالبطاقة؟', 'hal yum-ki-nu-nee ad-daf bil-bi-taa-qa?'], tr: ['Kartla ödeyebilir miyim?', 'kart-lah ur-deh-yeh-bee-leer mee-yim?'], ms: ['Boleh bayar guna kad?', 'boh-leh bah-yar goo-nah kad?'], zh: ['可以刷卡吗？', 'kuh-yee shwah-kah mah? (kěyǐ shuākǎ ma?)'], th: ['จ่ายด้วยบัตรได้ไหม', 'jai duay bat dai mai?'], fr: ['Je peux payer par carte ?', 'zhuh puh pay-yay par kart?'] }],
    ['emergency', 'Help!', { ar: ['ساعدوني!', 'saa-i-doo-nee!'], tr: ['İmdat!', 'im-daht!'], ms: ['Tolong!', 'toh-long!'], zh: ['救命！', 'jyo-ming! (jiùmìng!)'], th: ['ช่วยด้วย', 'chuay duay!'], fr: ['Au secours !', 'oh suh-koor!'] }],
    ['emergency', 'Call the police', { ar: ['اتصل بالشرطة', 'it-ta-sil bish-shur-ta'], tr: ['Polis çağırın!', 'poh-lees chah-uh-ruhn!'], ms: ['Panggil polis!', 'pang-gil poh-lis!'], zh: ['请报警', 'ching bao-jing (qǐng bàojǐng)'], th: ['เรียกตำรวจ', 'riak tam-ruat'], fr: ['Appelez la police !', 'ah-play lah poh-lees!'] }],
    ['emergency', 'I need a doctor', { ar: ['أحتاج إلى طبيب', 'ah-taa-ju i-laa ta-beeb'], tr: ['Doktora ihtiyacım var', 'dok-toh-rah ih-tee-yah-juhm var'], ms: ['Saya perlu doktor', 'sah-yah per-loo dok-tor'], zh: ['我需要看医生', 'woh shew-yao kahn ee-shung (wǒ xūyào kàn yīshēng)'], th: ['ต้องการหมอ', 'tong-gaan mor'], fr: ['J\u2019ai besoin d\u2019un médecin', 'zhay buh-zwahn dahn mayd-sahn'] }],
    ['emergency', 'Where is the hospital?', { ar: ['أين المستشفى؟', 'ay-na al-mus-tash-faa?'], tr: ['Hastane nerede?', 'hahs-tah-neh neh-reh-deh?'], ms: ['Di mana hospital?', 'dee mah-nah hos-pee-tal?'], zh: ['医院在哪里？', 'ee-ywen dzai nah-lee? (yīyuàn zài nǎlǐ?)'], th: ['โรงพยาบาลอยู่ที่ไหน', 'rong pa-yaa-baan yoo tee nai?'], fr: ['Où est l\u2019hôpital ?', 'oo eh loh-pee-tahl?'] }],
    ['emergency', 'I am lost', { ar: ['أنا تائه', 'a-naa taa-ih'], tr: ['Kayboldum', 'kai-bol-dum'], ms: ['Saya sesat', 'sah-yah seh-sat'], zh: ['我迷路了', 'woh mee-loo luh (wǒ mílù le)'], th: ['หลงทาง', 'long taang'], fr: ['Je suis perdu', 'zhuh swee pehr-dew'] }]
  ];

  function phrases(lang, cat, search) {
    const q = search.toLowerCase();
    return P.filter(p => (cat === 'all' || p[0] === cat) && (!q || p[1].toLowerCase().includes(q))).map(p => ({ cat: p[0], en: p[1], text: p[2][lang][0], say: p[2][lang][1], all: p[2] }));
  }

  const spec = {
    inputs: [
      { id: 'lang', label: 'Language', type: 'select', value: 'ar', options: Object.keys(LANGS).map(k => ({ value: k, label: LANGS[k].name })) },
      { id: 'compare', label: 'Compare with (optional)', type: 'select', value: '', options: [{ value: '', label: 'None' }].concat(Object.keys(LANGS).map(k => ({ value: k, label: LANGS[k].name }))) },
      { id: 'cat', label: 'Topic', type: 'select', value: 'all', options: Object.keys(CATS).map(k => ({ value: k, label: CATS[k] })) },
      { id: 'search', label: 'Find an English word (optional)', type: 'text', value: '', placeholder: 'toilet, halal, police...' }
    ],
    compute(v) {
      const lang = L.choice(LANGS, v.lang, 'language');
      const two = v.compare ? L.choice(LANGS, v.compare, 'language to compare') : null;
      if (two && v.compare === v.lang) L.fail('Choose a different language to compare with, or None.');
      L.choice(CATS, v.cat, 'topic');
      const search = String(v.search || '').trim();
      if (search.length > 40) L.fail('Keep the search word under 40 characters.');
      const list = phrases(v.lang, v.cat, search);
      if (!list.length) L.fail(`No phrase${v.cat === 'all' ? '' : ' in ' + CATS[v.cat]} matches "${search}". Try a simpler word like toilet, halal, bill or help.`);
      const columns = ['English', lang.short, 'Say it'].concat(two ? [two.short, 'Say it (' + two.short + ')'] : []);
      const rows = list.map(p => [p.en, p.text, p.say].concat(two ? [p.all[v.compare][0], p.all[v.compare][1]] : []));
      const card = [`${lang.short} phrase card`, ''].concat(list.map(p => `${p.en}\n  ${p.text}\n  (${p.say})`), ['', `Emergency: ${lang.sos}`, `Tip: ${lang.tip}`]).join('\n') + '\n';
      return {
        items: [
          { label: 'Phrases', value: `${list.length} in ${lang.short}${two ? ' and ' + two.short : ''}` },
          { label: 'Emergency numbers', value: lang.sos },
          { label: 'Politeness tip', value: lang.tip }
        ],
        table: { caption: CATS[v.cat], columns, rows },
        text: card, filename: `phrases-${v.lang}.txt`,
        note: 'The "say it" spellings are rough English-style guides; listening to a native speaker helps. Check emergency numbers locally when you arrive.'
      };
    }
  };
  return { meta, spec, phrases, LANGS, PHRASES: P };
});
