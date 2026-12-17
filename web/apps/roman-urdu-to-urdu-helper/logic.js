(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'roman-urdu-to-urdu-helper', name: 'Roman Urdu to Urdu Helper', tagline: 'Common Roman Urdu words mapped to Urdu script',
    features: ['Over 300 everyday Roman Urdu words, with the usual spellings (nahi, nahin, nai, nhi)', 'Words it does not know stay as typed, or are marked [like this], and are listed so you can fix them',
      'Option to leave English look-alikes (is, in, to, or, main) alone in mixed text', 'Urdu punctuation (؟ ، ۔) and Urdu digits if you want them', 'Copy the Urdu text, or download it'] };

  // Urdu: Roman spellings. Only common words; anything else is left for you to write.
  const DICT_TEXT = `
میں: main mein mai me
تم: tum
آپ: aap ap aapp
وہ: woh wo vo voh wuh
یہ: yeh ye yah yeah
ہم: hum ham
میرا: mera meraa
میری: meri
میرے: mere meray
تیرا: tera
تیری: teri
تیرے: tere
تمہارا: tumhara tumhaara
تمہاری: tumhari tumhaari
تمہارے: tumhare tumhaare
آپ کا: aapka apka
آپ کی: aapki apki
آپ کے: aapke apke
ہمارا: hamara humara
ہماری: hamari humari
ہمارے: hamare humare
اس کا: uska iska
اس کی: uski iski
اس کے: uske iske
ان کا: unka inka
ان کی: unki inki
ان کے: unke inke
اس: is us
ان: un in
مجھے: mujhe mujhay mjhe
مجھ: mujh
تمہیں: tumhe tumhein tumhain
انہیں: unhe unhein inhe inhein
ہمیں: hume humein hamein hamen
آپ کو: aapko apko
کوئی: koi koee
کچھ: kuch kuchh kch
سب: sab
سبھی: sabhi
خود: khud
اپنا: apna
اپنی: apni
اپنے: apne apnay
کا: ka
کی: ki
کے: ke k kay
کو: ko
سے: se say sy
نے: ne
پر: par pe pr
تک: tak
لیے: liye liay lie liyay
ساتھ: sath saath
بارے: baare
اندر: andar
باہر: bahar baahar
اوپر: upar oopar
نیچے: neeche niche nichay
پاس: paas pas
بعد: baad
پہلے: pehle pehlay pahle
ہے: hai hay he h hy
ہیں: hain hen hn hein
تھا: tha
تھی: thi
تھے: the thay thy
ہو: ho
ہوگا: hoga
ہوگی: hogi
ہوں گے: honge hongay
ہوں: hun hoon hu
رہا: raha rha
رہی: rahi rhi
رہے: rahe rhe rahay
گیا: gaya gya
گئی: gayi gai gyi
گئے: gaye gae gye gaey
کیا: kya kia kiya kyaa
کرنا: karna krna
کرو: karo kro
کریں: karen karein kren krein
کرتا: karta krta
کرتی: karti krti
کرتے: karte krte kartay
کر: kar kr
جانا: jana jaana
جاؤ: jao jaao
جا: ja
آنا: aana ana
آؤ: aao ao
آ: aa
آیا: aaya aya
آئی: aayi ayi aai
آئے: aaye aye aae
دینا: dena
دو: do
دے: de day
دیا: diya dia
لینا: lena
لو: lo
لے: le lay
لیا: liya lia
دیکھو: dekho
دیکھ: dekh
دیکھنا: dekhna
سنو: suno
سن: sun
بولو: bolo
بول: bol
بتا: bata
بتاؤ: batao
سمجھ: samajh samaj samjh
سمجھنا: samajhna samajna
چاہیے: chahiye chahye chaiye chahiay
سکتا: sakta skta
سکتی: sakti skti
سکتے: sakte skte
ملنا: milna
ملا: mila
ملی: mili
ملے: mile milay
کھانا: khana khaana
پینا: pina peena
سونا: sona
چلو: chalo
چلیں: chalein chalen
چل: chal
رکو: ruko rukko
بیٹھو: baitho betho
لکھو: likho
پڑھو: parho padho
پڑھنا: parhna padhna
سوچو: socho
سوچنا: sochna
پتا: pata pta
لگتا: lagta
لگتی: lagti
لگا: laga
لگی: lagi
کیوں: kyun kyon kiun kiyon q
کب: kab
کہاں: kahan kahaan kahain
کون: kaun kon
کیسے: kaise kese kaisay
کیسا: kaisa kesa
کیسی: kaisi kesi
کتنا: kitna
کتنے: kitne kitnay
کتنی: kitni
کون سا: konsa kaunsa
نہیں: nahi nahin nai nhi ni nahee
ہاں: haan han
جی: ji jee
اچھا: acha achha accha achaa
اچھی: achi achhi acchi
اچھے: ache achhe achay acche
برا: bura
بری: buri
ٹھیک: theek thik theak
بہت: bohat bahut bohot bht bhot
زیادہ: zyada ziada zyadah zayada
کم: kam
تھوڑا: thora thoda
تھوڑی: thori thodi
اور: aur or aor
لیکن: lekin laikin lakin
مگر: magar mgr
کیونکہ: kyunke kyunki kiunke kyonke
اگر: agar agr
تو: to tou toh
بھی: bhi bi
صرف: sirf
ابھی: abhi abi
اب: ab
پھر: phir fir phr
جب: jab
تب: tab
یہاں: yahan yahaan yaha
وہاں: wahan wahaan waha
ادھر: idhar udhar
جلدی: jaldi
دیر: der
ہمیشہ: hamesha humesha
کبھی: kabhi kbhi
شاید: shayad
ضرور: zaroor zarur
بالکل: bilkul
سچ: sach
جھوٹ: jhoot jhut
صحیح: sahi
غلط: galat ghalat
آسان: asaan aasan
مشکل: mushkil
نیا: naya
نئی: nayi
پرانا: purana
بڑا: bara bada
بڑی: bari badi
بڑے: bade baray
چھوٹا: chota chhota
چھوٹی: choti chhoti
خوش: khush
اداس: udaas udas
پیار: pyar pyaar
محبت: mohabbat muhabbat
دوست: dost
دوستی: dosti
یار: yaar yar
بھائی: bhai bhaai
بہن: behan bahen
امی: ammi ami
ابو: abbu abu
ماں: maa
باپ: baap
بیٹا: beta
بیٹی: beti
بچہ: bacha bachcha
بچے: bache bachay bachche
گھر: ghar
کام: kaam
اسکول: school
دن: din
رات: raat rat
صبح: subah subha
شام: shaam sham
آج: aaj aj
کل: kal
پرسوں: parson parso
وقت: waqt waqat
سال: saal sal
مہینہ: mahina maheena
ہفتہ: hafta
گھنٹہ: ghanta
پانی: paani pani
چائے: chai chaye chae
روٹی: roti
دودھ: doodh dudh
پیسہ: paisa
پیسے: paise pese paisay
روپے: rupay rupaye rupey
دکان: dukaan dukan
بازار: bazaar bazar
شہر: shehar shahar
ملک: mulk
پاکستان: pakistan
لاہور: lahore
کراچی: karachi
اسلام آباد: islamabad
اللہ: allah
شکریہ: shukriya shukria
مہربانی: meherbani mehrbani
معاف: maaf maf
معافی: maafi mafi
سلام: salam salaam
السلام علیکم: assalamualaikum assalamoalaikum aoa
وعلیکم السلام: walaikumsalam walaikumassalam
خدا: khuda
حافظ: hafiz
ان شاء اللہ: inshallah inshaallah
ماشاء اللہ: mashallah mashaallah
الحمدللہ: alhamdulillah
دل: dil
زندگی: zindagi
دنیا: duniya dunya
لوگ: log
آدمی: aadmi admi
عورت: aurat
لڑکا: larka ladka
لڑکی: larki ladki
لڑکے: larke ladke
نام: naam nam
بات: baat bat
باتیں: baatein batein
سوال: sawal sawaal
جواب: jawab jawaab
کتاب: kitab kitaab
کہانی: kahani
خبر: khabar
مسئلہ: masla
مدد: madad
نوکری: naukri nokri
گاڑی: gari gaari gaadi
سڑک: sarak sadak
راستہ: rasta raasta
دروازہ: darwaza
کمرہ: kamra
ایک: ek aik
تین: teen
چار: char chaar
پانچ: panch paanch
چھ: chhe
سات: saat
آٹھ: aath
نو: nau
دس: das
سو: sau
ہزار: hazar hazaar
لاکھ: lakh
کروڑ: crore karor
پہلا: pehla pahla
دوسرا: dusra doosra
تیسرا: teesra
ہر: har
کافی: kaafi kafi
بس: bas
مطلب: matlab
ضرورت: zaroorat zarurat
خیال: khayal khyal khayaal
امید: umeed umid
دعا: dua
نماز: namaz
روزہ: roza
عید: eid
شادی: shaadi shadi
مبارک: mubarak
سالگرہ: saalgirah salgirah
خوبصورت: khoobsurat khubsurat
گرم: garam garm
ٹھنڈا: thanda
موسم: mausam mosam
بارش: barish baarish
دھوپ: dhoop dhup
جان: jaan
انتظار: intezar intezaar intazar
یاد: yaad
پسند: pasand
کہا: kaha kahaa
کہتے: kehte kahte kehtay
کہنا: kehna kahna
بولا: bola
بولی: boli
سوچا: socha
دیکھا: dekha
دیکھی: dekhi
سنا: suna
لکھا: likha
پڑھا: parha padha
کھایا: khaya khaaya
کھائی: khayi khai
پیا: piya pia
چلا: chala
چلی: chali
آتا: aata ata
آتی: aati ati
آتے: aate atay aatay
جاتا: jata jaata
جاتی: jati jaati
جاتے: jate jaate jatay
ہوتا: hota
ہوتی: hoti
ہوتے: hote hotay
ہوا: hua huwa howa
ہوئی: hui huwi hoi
ہوئے: hue huay hoe
کرے گا: karega krega
کرے گی: karegi kregi
جائے گا: jaega jayega jaayega
ملے گا: milega
والا: wala waala
والی: wali waali
والے: wale waale walay
`;
  const DICT = new Map();
  for (const line of DICT_TEXT.trim().split('\n')) {
    const i = line.indexOf(': ');
    for (const r of line.slice(i + 2).split(' ')) DICT.set(r, line.slice(0, i));
  }
  // Roman Urdu words that are also common English words (or single letters).
  const LOOKALIKE = new Set(['is', 'in', 'us', 'or', 'to', 'he', 'do', 'me', 'main', 'sun', 'bat', 'log', 'rat', 'lo', 'le', 'de', 'bas', 'das', 'char', 'pas', 'say', 'day', 'lay',
    'jab', 'tab', 'din', 'par', 'hen', 'hum', 'ham', 'mere', 'teen', 'sat', 'hun', 'ho', 'aye', 'h', 'k', 'q', 'ab', 'bi', 'ki', 'ka', 'ko', 'ne', 'pe', 'se', 'the', 'hoe']);
  const DIGITS = '۰۱۲۳۴۵۶۷۸۹';
  const UNKNOWN = { keep: 'Keep them as typed', mark: 'Mark them [like this]' };

  function convert(text, o) {
    const opt = o || {};
    const counts = new Map(), unknown = new Map();
    let words = 0, done = 0;
    let out = String(text).replace(/[A-Za-z]+(?:'[A-Za-z]+)*/g, w => {
      words++;
      const key = w.toLowerCase().replace(/'/g, '');
      const u = DICT.get(key);
      if (u && !(opt.mixed && LOOKALIKE.has(key))) {
        done++;
        const c = counts.get(key) || { roman: key, urdu: u, n: 0 };
        c.n++; counts.set(key, c);
        return u;
      }
      unknown.set(key, (unknown.get(key) || 0) + 1);
      return opt.mark ? `[${w}]` : w;
    });
    if (opt.punct) out = out.replace(/\?/g, '؟').replace(/,(?!\d)/g, '،').replace(/;/g, '؛').replace(/(?<!\d)\.(?=\s|$)/g, '۔');
    if (opt.digits) out = out.replace(/\d/g, d => DIGITS[+d]);
    return { out, words, done, counts: [...counts.values()], unknown: [...unknown].sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : 1)) };
  }

  const spec = {
    inputs: [
      { id: 'text', label: 'Roman Urdu text', type: 'textarea', rows: 6, wide: true, value: 'Assalamualaikum! Aap kaise hain? Main theek hoon, shukriya.\nKal hum bazaar gaye the aur bohat acha khana khaya.' },
      { id: 'unknown', label: 'Words not in the list', type: 'select', value: 'mark', options: Object.keys(UNKNOWN).map(k => ({ value: k, label: UNKNOWN[k] })) },
      { id: 'mixed', label: 'My text has English words too (leave is, in, to, or, main … as they are)', type: 'checkbox', value: false },
      { id: 'punct', label: 'Use Urdu punctuation (؟ ، ۔)', type: 'checkbox', value: true },
      { id: 'digits', label: 'Use Urdu digits (۱۲۳)', type: 'checkbox', value: false }
    ],
    compute(v) {
      const text = String(v.text === undefined || v.text === null ? '' : v.text);
      if (!text.trim()) L.fail('Type or paste some Roman Urdu, like "aap kaise hain".');
      if (text.length > 100000) L.fail('The text is too long: paste at most 100,000 characters at a time.');
      L.choice(UNKNOWN, v.unknown, 'option for unknown words');
      const r = convert(text, { mark: v.unknown === 'mark', mixed: !!v.mixed, punct: v.punct !== false, digits: !!v.digits });
      if (!r.words) L.fail('No Roman (English-alphabet) words found. This helper turns Roman Urdu into Urdu script.');
      const rows = r.counts.sort((a, b) => b.n - a.n || (a.roman < b.roman ? -1 : 1)).map(c => [c.roman, c.urdu, c.n]).concat(r.unknown.map(([w, n]) => [w, '(not in the list)', n]));
      return {
        items: [
          { label: 'Converted', value: `${r.done} of ${r.words} words (${L.pct(r.done / r.words * 100, 0)})` },
          { label: 'Not in the list', value: r.unknown.length ? r.unknown.slice(0, 12).map(([w]) => w).join(', ') + (r.unknown.length > 12 ? ` and ${r.unknown.length - 12} more` : '') : 'None' },
          { label: 'Different words found', value: String(r.counts.length + r.unknown.length) }
        ],
        text: r.out, filename: 'urdu.txt',
        table: { caption: 'Words', columns: ['Roman', 'Urdu', 'Times'], rows },
        note: 'Word by word, from a fixed list of common words: names and less common words are left for you, and a spelling with two meanings gets the common one (kal is both yesterday and tomorrow, and is written the same). Check the result before you send it.'
      };
    }
  };
  return { meta, spec, convert, DICT, LOOKALIKE };
});
