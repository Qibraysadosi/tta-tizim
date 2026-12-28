# Panel qo'llanmasi

Panel markazdagi lidlar, operatorlar, guruhlar va reklama raqamlarini bitta joyda ko'rsatadi. U faqat o'qiydi: Telegram'ga, jadvalga, vaucher tizimiga yoki reklama kabinetiga hech narsa yozmaydi.

- [1. Rahbar uchun](#1-rahbar-uchun) — raqamlar nimani bildiradi, qizil bo'lsa nima qilish kerak
- [2. Operator uchun](#2-operator-uchun) — sizga nima yoziladi va nima yozilmaydi
- [3. Administrator uchun](#3-administrator-uchun)
  - [Birinchi kun](#birinchi-kun)
  - [Fayllarni qayerdan olish](#fayllarni-qayerdan-olish)
  - [Faylni yuklash](#faylni-yuklash)
  - [Har hafta](#har-hafta)
  - [Tanilmagan yozuvlar](#tanilmagan-yozuvlar)
  - [Hisobot va tabel](#hisobot-va-tabel)
  - [Hisoblar va parollar](#hisoblar-va-parollar)
  - [API tokenlar](#api-tokenlar)
  - [Import savol bersa yoki chiqmasa](#import-savol-bersa-yoki-chiqmasa)
- [4. Ko'p beriladigan savollar](#4-kop-beriladigan-savollar)

**Kirish.** Panel manzilini oching, login va parolni yozing. Birinchi safar parolni almashtiring: ismingizning bosh harflari yozilgan doirachani bosing → «Parolni almashtirish». Kamida 8 belgi bo'lsin; 12345678 yoki login kabi oson parolni panel qabul qilmaydi.

**Telegram ichida.** Panel botga ulangan bo'lsa, botning menyu tugmasini bosing, parol so'ralmaydi. Birinchi marta «Telegram hisobingiz ulanmagan» chiqadi: raqamni «Nusxalash» bilan olib, administratorga yuboring.

Hamma rasmda o'ylab topilgan ma'lumot turibdi. Qolgan rasmlar — [galereyada](skrinshotlar/README.md).

## 1. Rahbar uchun

«Bosh sahifa»ni yuqoridan pastga o'qing. Raqamni bossangiz, ortidagi ro'yxat ochiladi.

- «Bugungi lidlar» — bugun kelgan arizalar, yonidagi soatgacha.
- «Ishlov berilgan» — kelgan lidlarning qanchasiga operator belgi qo'ygan yoki izoh yozgan.
- «Qarovsiz lidlar» — 3 ish soatidan beri hech kim tegmagan lidlar.
- «Shu hafta «keladi»» — shu hafta kelib, «keladi» degan lidlar.
- «Vaucher tizimida bor» — lidlarning qanchasi vaucher ro'yxatidan topilgan. Bu taxminiy son: [nega?](#nega-vaucher-tizimida-yoq-odam-bor-bolib-chiqdi)
- «Imtihonga qo'yilmaydi» — guruhi 120 soatni tugatgan, o'zi 60 soatdan kam qatnashgan o'quvchilar.
- «Bitta lid narxi» — reklamaga ketgan pul ÷ kelgan lidlar.

**Raqam qizil bo'lsa yoki yonida ⚠ tursa,** pastdagi «E'tibor bering» ro'yxatiga qarang. Qatorni bossangiz, aynan o'sha odamlar chiqadi.

| Qatorda yozilgani | Nima qilasiz |
|---|---|
| «…hozirgidek qatnashsa, imtihonga qo'yilmaydi» | Shundan boshlang: ular hali ulguradi. Ism ostidagi raqamni bosing, telefon qo'ng'iroq qiladi |
| «…soati endi hamma darsga kelsa ham yetmaydi» yoki «…soati yetmagan» | Endi ulgurmaydi. Avval so'rang: davomat to'liq yuklanganmi? |
| «…hech kim javob bermagan» | Ochib, «Excel»ni bosing va faylni call-centerga bering: operatorlar bu ro'yxatni ko'rmaydi |
| «…kundan beri yangilanmagan», «Hali yuklanmagan: …» yoki «…javob berilgani noma'lum» | Raqamlar eski yoki chala: administrator yangi fayl yuklasin |
| «…zaxira nusxa olinmagan» | Panelni o'rnatgan odamga ayting: server buzilsa, ma'lumot yo'qoladi |

**Boshqa savollar**

- Kim qancha ishladi? «Operatorlar». «Voronka» va «Vaucher solishtirish»da ham «Operator» filtri bor.
- Odamlar qaysi bosqichda to'xtab qolyapti? «Voronka»: javob sarlavhaning o'zida.
- Reklamadan kelgan bitta odam qanchaga tushdi? «Yana» → «Reklama» → «Bitta «keladi» narxi».
- Raqamlarga ishonsa bo'ladimi? «Bosh sahifa» oxiridagi «Ma'lumot sifati»: nechta kartochka chala.
- Kunlik xulosa fayl bo'lib kerakmi? «Yana» → «Hisobotlar» → «PDF yuklab olish».
- Boshqa kunlar kerakmi? Tepadagi «7 kun» → davrni tanlang → «Ko'rsatish».

Katakda «—» tursa, bu nol emas: [shu kunlar uchun ma'lumot yo'q](#nega-0-emas--turibdi).

<details>
<summary>Rasm: bosh sahifa telefonda</summary>
<img src="skrinshotlar/02-bosh-sahifa-telefon.png" width="260" alt="Bosh sahifa: tepada katta raqamlar, qizil va ⚠ belgilari, pastda «E'tibor bering» ro'yxati">
</details>

## 2. Operator uchun

Panelda faqat o'zingiz ishlagan lidlarni ko'rasiz. Belgi (reaksiya) va izohni avvalgidek Telegram'da qo'yasiz.

**Sizga yoziladi:**

- belgi qo'ygan yoki izoh yozgan har bir lidingiz;
- natija — siz qo'ygan oxirgi belgi: 👍 keladi, 🤝 va 🤔 o'ylayapti, 🆒 ko'tarmadi, 👎 rad etdi, 💔 raqam yo'q;
- javob vaqti — birinchi bo'lib siz javob bergan lidlarda, ish soati hisobida.

**Yozilmaydi:**

- belgisiz va izohsiz qolgan qo'ng'iroq;
- **kanaldagi** postga qo'yilgan belgi: Telegram uni kim qo'yganini aytmaydi;
- anonim yozilgan izoh.

Shuning uchun belgini **muhokama guruhidagi** postga, **o'z nomingizdan** qo'ying. Faqat izoh yozilgan lid «Holatsiz» bo'lib turadi.

**Bilib qo'ying:**

- Raqamlar administrator fayl yuklaganda yangilanadi, darrov emas.
- «Lidlar»dagi son bosh sahifadagidan kam bo'lsa, «Ishlangan kuni bo'yicha»ni tanlang.
- Ishingiz kam ko'rinsa, administratorga ayting: ikkinchi Telegram hisobingiz ulanmagan bo'lishi mumkin.
- 10 daqiqada 30 tadan ko'p telefon raqamini qidirsangiz, panel biroz kuttiradi.
- [Nimalarni ko'rmaysiz?](#operator-nimalarni-kormaydi)

<details>
<summary>Rasmlar: bosh sahifa, «Operatorlar»dagi o'z sahifangiz va bitta lid</summary>
<img src="skrinshotlar/02-bosh-sahifa-operator-telefon.png" width="240" alt="Operatorning bosh sahifasi: nechta lidga ishlov bergani, o'rtacha javob vaqti, qo'ng'iroqlar natijasi">
<img src="skrinshotlar/04-operatorlar-ozi-telefon.png" width="240" alt="Operatorning o'z sahifasi: hafta davomida ishlov bergan lidlari va ularning natijasi">
<img src="skrinshotlar/03-lidlar-kartochka-operator-telefon.png" width="240" alt="Bitta lid: telefon raqamining o'rtasi yashirilgan, tarixi va vaucher tizimidagi javob">
</details>

## 3. Administrator uchun

### Birinchi kun

Panel o'rnatilgan, siz administrator bo'lib kirgansiz ([ORNATISH.md](ORNATISH.md), 2–3-bo'limlar). Kompyuterda ishlang va kanaldagi bitta haqiqiy lid kartochkasini yonida ochib qo'ying.

**Avval sozlamalar.** «Sozlamalar»da har birini ochib tekshiring. O'zgartirsangiz, «Saqlash»ni bosing.

1. **«Foydalanuvchilar»** → «Qo'shish»: rahbarga hisob oching. Parol faqat bir marta ko'rinadi: «Nusxalash»ni bosib, o'zingiz yetkazing. Operatorlarga hisobni oxirida ochasiz (14-qadam).
2. **«Kartochka so'zlari»**: kartochkada har ma'lumot oldida turgan so'z («Telefon raqami», «Kursi») ro'yxatda bormi? Yo'g'ini o'z qatoriga yozib, «Qo'shish»ni bosing. Buni birinchi fayldan oldin qiling.
3. **«Reaksiyalar»**: operatorlaringiz qo'yadigan har bir belgi bormi va ma'nosi to'g'rimi?
4. **«Kurslar»**: yetishmaganini «Kurs qo'shish» bilan kiriting. Sizda yo'q kursni ochib, «Kurs ochiq»ni o'chiring.
5. **«Markaz nomlari»**: vaucher ro'yxatida markazingiz qanday yozilsa, shuni ham qo'shing. Aks holda o'quvchilaringiz begona sanaladi.
6. **«Ish vaqti va qarovsizlik»**: ish kunlari va soatlari to'g'rimi?
7. **«Solishtirish qoidalari»**: 3-qoidada «Faqat ismi to'liq bo'lmagan lidlarga» tavsiya etiladi ([nega](#nega-vaucher-tizimida-yoq-odam-bor-bolib-chiqdi)).
8. **«Tabel imzolovchilari»**: mas'ul xodimning ismi bo'sh turibdi, yozing.

**Keyin fayllar.** «Import» sahifasida, shu tartibda. [Qayerdan olinadi](#fayllarni-qayerdan-olish), [qanday yuklanadi](#faylni-yuklash).

9. Telegram: lidlar kanali, keyin muhokama guruhi.
10. «Lidlar» ro'yxatini ko'zdan kechiring. Kurs yoki telefon o'rnida «—» tursa, lidni ochib, «Kartochka matni»ni o'qing. U yerda yozilgan bo'lsa, 2-qadamga qaytib, oldidagi so'zni qo'shing.
11. «Sozlamalar» → «Tanilmaganlar» → «Odamlar»: har ismni bosib, «Yangi operator qilib qo'shish»ni bosing. Rahbar va botni ham qo'shing, keyin «Operatorlar»da faqat shu ikkisining «Ishi hisobotda sanalsin» belgisini o'chiring.
12. «Kursga yozilganlar» jadvali → vaucher ro'yxati → davomat → reklama sarfi.
13. «Tanilmaganlar»dagi kurs va tumanlarni [biriktiring](#tanilmagan-yozuvlar).

11-qadamdagi oyna:

<img src="skrinshotlar/12-sozlamalar-bu-kim-kompyuter.png" width="640" alt="«Bu kim?» oynasi: ism yozilgan maydon, «Yangi operator qilib qo'shish» tugmasi, ostida ro'yxatdagi operatorlar">

**Oxirida**

14. Operatorlarga hisob oching: rolida «Operator», «Qaysi operator»da o'zini tanlang.
15. Har kecha zaxira nusxa olinishini yoqing ([ORNATISH.md](ORNATISH.md), 5-bo'lim).

### Fayllarni qayerdan olish

Bu yo'riqnoma panelda ham bor: «Import» → «Ma'lumotlar qachon yangilangan» → manbani bosing.

**Lidlar (Telegram)**

1. Kompyuterda Telegram Desktop'ni oching (Mac'da u «Telegram Lite» deb ataladi). Telefonda va brauzerdagi Telegram'da bunday imkoniyat yo'q.
2. Lidlar kanaliga kiring, o'ng yuqoridagi ⋮ → «Export chat history».
3. Rasm, video va boshqa hamma belgini olib tashlang. «Format» qatorini bosib, **JSON** ni tanlang.
4. Sanalarga tegmang, «Export»ni bosing. Tayyor papkada `result.json` bo'ladi.
5. Muhokama guruhi uchun ham xuddi shunday qiling.

Telegram Desktop'ga endi kirgan bo'lsangiz, u 24 soat kutishni yoki boshqa qurilmangizda tasdiqlashni so'raydi.

> **Kanal va guruhni har doim birga yuklang.** Operatorlarning belgi va izohlari guruh faylida keladi. Faqat kanal yangilansa, yangi lidlarning natijasi bilinmaydi: panel «…ta lidga javob berilgani noma'lum» deb ogohlantiradi.

**«Kursga yozilganlar» jadvali.** Google Sheets'da «Fayl» → «Yuklab olish» → «Microsoft Excel (.xlsx)» (inglizcha: File → Download).

**Vaucher ro'yxati.** Tizimda fuqarolar arizalari ro'yxatini oching va Excel qilib yuklab oling. Tuman yoki holat bo'yicha filtr qo'ymang.

**Davomat.** Guruhlar davomatini oy boshidan bugungacha Excel faylga oling. Har o'quvchiga bitta qator, har dars kuniga bitta ustun, guruh raqami ham yozilgan bo'lsin. Kun ustunlarini yashirmang.

**Reklama sarfi.** Hisobotni bir marta tuzasiz, keyin faqat davrini almashtirasiz.

1. Ads Manager'da «Ads Reporting» bo'limini oching va yangi hisobot tuzing.
2. «Breakdown»dan «Campaign name», «Ad set name», «Ad name» va albatta «By time → Day»ni tanlang. Kunlarga bo'linmagan hisobot yuklanmaydi.
3. Ustunlarga «Amount spent», «Impressions», «Link clicks» va «Leads»ni qo'shing. Filtr qo'ymang.
4. Davr — kamida oxirgi 2 hafta. «Export»dan CSV ni tanlang.
5. Faylni Excel'da ochib saqlamang, borligicha yuklang.

### Faylni yuklash

1. «Import» → «Faylni tanlash». Qanday fayl ekanini panel o'zi aniqlaydi. Fayllarni birma-bir yuklang.
2. Jadval birinchi marta kelganda panel savol beradi:
   - «Qaysi ustun nima?» — ustunlarni panel o'zi tanlab qo'yadi. Ostidagi misollarga qarab tekshiring va «Keyingisi»ni bosing.
   - «Bu yozuvlar nimani bildiradi?» — faqat vaucher ro'yxatida. Har holatning ma'nosini tasdiqlang.
   - «Faylda ro'yxatning hammasi bormi?» — filtrsiz olgan bo'lsangiz, «Ha, to'liq ro'yxat».
   - Davomatda: «Fayldagi guruhlarning shu oylardagi hamma darslari bormi?» — oy boshidan olgan bo'lsangiz, «Ha, hamma darslari».
3. «Importni boshlash»ni bosing. Javoblar eslab qolinadi: keyingi safar shunday fayl savolsiz yuklanadi.
4. Natijani o'qing. «Batafsil» ostida nima yetishmagani va uni tuzatadigan havola turadi.

<img src="skrinshotlar/11-import-ustunlar-kompyuter.png" width="640" alt="«Qaysi ustun nima?» savoli: F.I.Sh., telefon, kurs va izoh ustunlari tanlangan, har birining ostida misollar">

Birinchi yuklashda uchta sonni tekshiring:

| Fayl | Nimani solishtirasiz |
|---|---|
| Telegram | Lidlar soni kanaldagi kartochkalar soniga yaqinmi |
| Vaucher ro'yxati | «…kishi bizning markazga yozilgan» degan son. «Bizning fuqarolar topilmadi» chiqsa, «Markaz nomini qo'shish»ni bosing, keyin faylni yana yuklab, «Baribir qayta yuklash»ni tanlang |
| Reklama | «Jami sarf» kabinetdagi summa bilan bir xilmi |

### Har hafta

| Qachon | Nima qilasiz |
|---|---|
| Kun ora | Telegram: kanal va guruh, har safar butun tarix |
| Har 3 kunda | Reklama sarfi, oxirgi 2 hafta |
| Haftada bir | «Kursga yozilganlar», vaucher ro'yxati, davomat |
| Har yuklashdan keyin | «Bosh sahifa»dagi «E'tibor bering» va «Sozlamalar» → «Tanilmaganlar» |
| Haftada bir | Zaxira nusxa har kecha olinyaptimi ([ORNATISH.md](ORNATISH.md), 5-bo'lim) |
| Oy boshida | O'tgan oy tabeli va «Oylik hisobot» |

Takror kelgan qator va kunlar ikki marta sanalmaydi. Yuklab bo'lgach, faylni kompyuterdan o'chiring: ichida odamlarning ismi va telefoni bor.

**Muddat qayerda ko'rinadi.** «Import» → «Ma'lumotlar qachon yangilangan»: har manba ostida yuklangan kuni, ma'lumot qaysi kungacha ekani («ma'lumot …gacha») va necha kunda yangilash kerakligi yozilgan. Muddat o'tsa, «…kundan beri yangilanmagan» chiqadi, uni rahbar va operatorlar ham ko'radi. Muddatlar «Sozlamalar» → «Imtihon va ma'lumot eskirishi»da.

Telegram, davomat va reklamada panel fayl **ichidagi** oxirgi kunga qaraydi: eski eksportni bugun yuklasangiz ham, ogohlantirish qoladi. «Kursga yozilganlar» va vaucher ro'yxatida esa **yuklangan** kun olinadi, shuning uchun ularning faylini har safar yangidan yuklab oling.

<img src="skrinshotlar/11-import-kompyuter.png" width="640" alt="Import sahifasi: fayl yuklash, javob kutayotgan fayllar, o'ngda har manba qachon yuklangani va ma'lumoti qaysi kungacha ekani, pastda import tarixi">

### Tanilmagan yozuvlar

Odamlar kurs va tumanni har xil yozadi. Panel tushunmaganini «Sozlamalar» → «Tanilmaganlar»ga yig'adi.

1. «Kurslar», «Tumanlar» yoki «Odamlar»ni tanlang. Ko'p uchraydiganlari birinchi turadi.
2. Yozuvni bosing va nima ekanini tanlang. Eski lidlarni panel o'zi qayta hisoblaydi.
3. «Farqi yo'q», «bilmayman» kabi yozuvlarni qoldiring, bu xato emas.
4. Adashsangiz, «Kurslar» yoki «Tumanlar»da shu nomni ochib, yozuvni ✕ bilan olib tashlang.

**O'qilmagan kartochkalar:** «Lidlar»da «Tanilmagan» tugmasini bosing. Matnida yangi so'z bo'lsa, uni «Kartochka so'zlari»ga qo'shing. Keyin Telegram faylini yana yuklab, «Baribir qayta yuklash»ni bosing: avval lid deb olinmagan xabarlar faqat shunda o'qiladi.

<img src="skrinshotlar/12-sozlamalar-tanilmaganlar-kompyuter.png" width="640" alt="Tanilmaganlar: kurslar, tumanlar va odamlar soni, ostida panel tushunmagan yozuvlar va necha marta uchragani">

### Hisobot va tabel

| Nima kerak | Qayerda |
|---|---|
| Kunlik xulosa (PDF), haftalik va oylik hisobot (Excel) | «Hisobotlar»: davrni tanlab, yuklab olish tugmasini bosing |
| Davomat tabeli (Word) | «Tabel»: oy va tumanni tanlang → «Word yuklab olish». 0 — kelmagan, bo'sh katak — dars bo'lmagan |
| Lidlar ro'yxati (Excel) | «Lidlar» → «Excel»: ekrandagi ro'yxat, filtrlari bilan |
| Qarovsiz lidlar ro'yxati (Excel) | «Lidlar» → «Qarovsiz» → «Excel»: hamma telefonlari bilan, call-centerga berish uchun |
| Bor va yo'qlar ro'yxati (Excel) | «Vaucher solishtirish» → «Excel»: xuddi shunday |
| O'quvchiga qo'ng'iroq | «Guruhlar va davomat»da «Imtihonga qo'yilmaydi» yoki «Xavf ostida»ni oching va ism ostidagi raqamni bosing: telefon shu odamga qo'ng'iroq qiladi |

Tayyor fayllar «Oldingi hisobotlar»da qoladi. Ularda ism va telefonlar bor, keraksizini o'chiring. Rahbar yuklab oladi, lekin o'chira olmaydi.

### Hisoblar va parollar

«Sozlamalar» → «Foydalanuvchilar» → odamni bosing.

| Vaziyat | Nima qilasiz |
|---|---|
| Parol unutilgan | «Yangi parol qo'yish» → «Nusxalash» → o'zingiz yetkazing |
| Xodim ketdi | «Panelga kira oladi»ni o'chirib, saqlang. Shu zahoti hamma joydan chiqariladi |
| Telefon yo'qoldi | «Telegram ID raqami»ni o'chirib, saqlang. Keyin yangi parol qo'ying |
| Telegram ichida parolsiz ochilsin | Odam botni ochadi, panel unga raqamini ko'rsatadi, u «Nusxalash»ni bosib sizga yuboradi. Raqamni «Telegram ID raqami»ga yozing. Botni ulash — [ORNATISH.md](ORNATISH.md), 7-bo'lim |

Kim nima qilganini «Amallar tarixi»da ko'rasiz.

### API tokenlar

Token — botning kaliti: u bilan bot yangi lidni panelga o'zi yuboradi. Bunday bot bo'lmasa, bu bo'lim kerak emas.

1. «Sozlamalar» → «API tokenlar» → «Token yaratish». Kim uchunligini yozing, har botga alohida.
2. Nima yubora olishini tanlang: «Lid», «Reaksiya va izoh».
3. «Yaratish» → «Nusxalash». Token faqat shu payt ko'rinadi. Uni bot dasturchisiga bering, guruhga yozmang. Dasturchi uchun hujjat — [API.md](API.md).
4. Token begonaga ko'rinib qolsa, «To'xtatish»ni bosib, yangisini yarating.

### Import savol bersa yoki chiqmasa

Siz javob bermaguningizcha bazada hech narsa o'zgarmaydi, «Import chiqmadi» degan fayl ham hech narsani o'zgartirmaydi. Javob kutayotgan fayllar «Import» sahifasining tepasida turadi: «Davom etish»ni bosing.

| Panel yozgani | Nima qilasiz |
|---|---|
| «Bu qanday fayl?» | Turini tanlang |
| «…ustunida yangi yozuv bor» | Ma'nosini tanlang. Bilmasangiz, «Bilmayman, keyin so'ralsin» |
| «Bu to'liq ro'yxatmi?» | Bazadagi ko'p odam bu faylda yo'q. Faylda bir tuman yoki bir qismi bo'lsa — «Yo'q, faqat bir qismi», hammasi bo'lsa — «Ha, to'liq ro'yxat» |
| «Aynan shu fayl avval yuklangan» | Hech narsa. Yangi eksport oling |
| «Muammoli qatorlar» | Yonida Excel'dagi qator raqamlari bor. Faylda tuzatib, qayta yuklang |
| «Import chiqmadi» | Sababi va yechimi ostida yozilgan. Ko'pincha: Telegram JSON emas, HTML qilib olingan; fayl eski `.xls`; reklama hisoboti kunlarga bo'linmagan |
| Natija kutganingizdek emas | Natija sahifasida «Ustunlarni qayta moslash»ni bosib, javoblarni tuzating. Noto'g'ri o'qilganda kirgan qatorlarni panel o'zi olib tashlaydi |

**«Yo'q, faqat bir qismi» degan javob ham eslab qolinadi.** Keyingi to'liq ro'yxatni panel savolsiz yuklaydi, lekin undan tushib qolgan odamlarni hisobdan chiqarmaydi. Shuning uchun to'liq faylni yuklagach, natija sahifasidagi «Bu to'liq ro'yxat edimi?» ostida «Javobni o'zgartirish»ni bosing va «Ha, to'liq ro'yxat»ni tanlang.

Natijani keyinroq, «Import tarixi»dan ochsangiz, bu tugmalar o'rnida «Shu faylni qayta tanlash» va «Faylni tanlab, javobni o'zgartirish» turadi: aynan o'sha faylni yana ko'rsating.

## 4. Ko'p beriladigan savollar

### Nega son o'zim sanaganimdan boshqa?

Avval tepadagi davr va filtrga, keyin «…gacha» degan soatga qarang. Shunda ham farq qolsa:

- bir odam ikki marta yozgan bo'lsa, bu 2 ta lid, lekin 1 kishi;
- kanaldagi e'lonlar va tanilmagan kartochkalar lid sanalmaydi;
- «Operatorlar»da ish **qilingan** kun, boshqa sahifalarda lid **kelgan** kun olinadi;
- bitta lid bilan ikki operator ishlagan bo'lsa, u ikkalasida ham bor, jamida esa bir marta;
- «Ishi hisobotda sanalsin» o'chirilgan odamning belgilari hech qayerda sanalmaydi.

Har bir raqamning aniq hisobi — [KORSATKICHLAR.md](KORSATKICHLAR.md).

### Nega vaucher tizimida yo'q odam «Bor» bo'lib chiqdi?

Bu 3-qoida (Q3). Lidning ism-familiyasi ro'yxatda topilmasa, panel shu kursga 15-iyuldan boshlab vaucher olgan **shu ismli** odamni qidiradi. Familiyasi boshqa bo'lsa ham «Bor» deydi, lekin yoniga «Tekshirib ko'ring» belgisini qo'yadi.

- **Bitta odamni tekshirish:** «Vaucher solishtirish»da qatorni bosing. Ikki tomon yonma-yon chiqadi. «familiyasi boshqa» deb tursa, bu boshqa odam bo'lishi mumkin.
- **Umuman o'zgartirish:** «Sozlamalar» → «Solishtirish qoidalari» → 3-qoida → «Faqat ismi to'liq bo'lmagan lidlarga». O'ylab topilgan ma'lumotda sinalganda «bor» ulushi 45% dan 35% ga tushdi, haqiqatan tizimda borlarni topish esa deyarli yomonlashmadi (haqiqiy ulush 19% edi).

Qoida egasiniki, qaror ham uniki: [SAVOLLAR.md](../SAVOLLAR.md), 3-savol.

<details>
<summary>Rasm: ikki tomon yonma-yon</summary>
<img src="skrinshotlar/06-vaucher-tafsilot-telefon.png" width="260" alt="Solishtirish tafsiloti: ismi bir xil, familiyasi va telefoni boshqa, kursi mos">
</details>

### Nega oxirgi kun boshqalaridan past?

Ma'lumot fayl olingan daqiqada tugaydi. «Bugungi lidlar, 14:20 gacha» deb yozilgan bo'lsa, 14:20 dan keyingi lidlar keyingi fayl bilan keladi.

### Nega 0 emas, «—» turibdi?

0 — ma'lumot bor, natija nol. «—» — javob yo'q: shu davr uchun fayl yuklanmagan yoki bo'lishga hech narsa yo'q. Masalan, eksport bir hafta oldin olingan bo'lsa, «7 kun»da deyarli hamma katak «—» bo'ladi. Davrni «30 kun» qiling yoki yangi fayl yuklang.

### Nega qarovsiz lidlar birdan ko'payib ketdi?

- Biror operatorning «Ishi hisobotda sanalsin» belgisi o'chib qolgan: «Sozlamalar» → «Operatorlar».
- Bayram bo'lgan: panel bayramlarni bilmaydi, faqat «Ish vaqti va qarovsizlik»dagi ish kunlariga qaraydi.

«…ta lidga javob berilgani noma'lum» — bu boshqa narsa: kanal yangilangan, muhokama guruhi esa yo'q. Guruhni ham eksport qilib yuklang.

### Noto'g'ri natijani qanday tuzataman?

Panelda lidni ham, bitta «bor» yoki «yo'q» javobini ham qo'lda o'zgartirib bo'lmaydi. Xatoni o'z joyida tuzating:

| Nima xato | Qayerda tuzatiladi |
|---|---|
| Qo'ng'iroq natijasi | Telegram'da belgini almashtiring, keyingi eksportda yangilanadi |
| Kurs, tuman yoki operator tanilmagan | «Sozlamalar» → «Tanilmaganlar» |
| Yozilgan odamning ismi yoki telefoni | Google Sheets jadvalida, keyin faylni qayta yuklang |
| Davomat soati | Davomat faylida, keyin qayta yuklang |
| «Bor» juda ko'p yoki kam | «Solishtirish qoidalari» |

### Operator nimalarni ko'rmaydi?

- Boshqa operatorlarning ishi va hali hech kim tegmagan lidlar.
- Telefonning to'liq raqami: `+998 90 *** ** 67`. To'lig'i Telegram'dagi kartochkada.
- O'quvchilar, reklama puli, «E'tibor bering» ro'yxati.
- «Bosh sahifa», «Lidlar» va «Operatorlar»dan boshqa hamma sahifa.

### Panel nima qilmaydi?

- Xabar yoki SMS yubormaydi, qo'ng'iroq qilmaydi.
- Telegram, Google Sheets, vaucher tizimi va reklama kabinetida hech narsani o'zgartirmaydi. U yerlarga o'zi kirmaydi ham: faqat siz yuklagan faylni va tokenli bot yuborgan lidni oladi.
- Lidni tahrirlamaydi, unga holat qo'ymaydi, operatorga biriktirmaydi.

## Boshqa dasturlardagi tugmalar qayerda tekshirilgan

Tekshirilgan sana: 2026-12-29.

| Nima | Manba |
|---|---|
| Telegram: ⋮ → «Export chat history», JSON, 24 soat kutish yoki boshqa qurilmada tasdiqlash | [Telegram'ning rasmiy maslahati](https://bugs.telegram.org/c/60), [Telegram blogi](https://telegram.org/blog/export-and-more); `result.json` — [rasmiy hujjat](https://core.telegram.org/import-export) |
| Mac'da chatlarni «Telegram Lite» eksport qiladi | [App Store'dagi rasmiy sahifa](https://apps.apple.com/app/telegram-desktop/id946399090) |
| Google Sheets: File → Download → Excel | [Google yordami](https://support.google.com/docs/answer/9331167). O'zbekcha menyu nomlari `[TEKSHIRILSIN]` |
| Ads Reporting hisobot tuzadi va eksport qiladi, CSV bor | Meta yordami: [Ads Reporting](https://en-gb.facebook.com/business/help/487269218011981), [eksport](https://es-la.facebook.com/business/help/205067636197240). Sahifalarning faqat qisqa tavsifi ochildi |
| Ads Manager'dagi «By time → Day», ustunlar va «Export» | Norasmiy: [Ours Privacy](https://docs.oursprivacy.com/docs/channels/import-meta-ads), [Reportiful](https://reportiful.com/guide/) (2026-10-14). Ads Reporting ichida tugmalar boshqacharoq joylashgan bo'lishi mumkin `[TEKSHIRILSIN]` |
