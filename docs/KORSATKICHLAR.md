# Ko'rsatkichlar — nimani bildiradi va qanday hisoblanadi

Paneldagi har bir raqamning ta'rifi shu yerda. Har formula kodda bitta joyda — `backend/app/services/metrics` da — hisoblanadi, sahifalar, Excel va PDF tayyor natijani oladi. Shuning uchun bitta ko'rsatkich hamma joyda bir xil chiqadi. Talab manbasi — [TZ.md](../TZ.md) 4.7-band, tanlovlar sababi — [QARORLAR.md](../QARORLAR.md) 19–26.

- [Umumiy qoidalar](#umumiy-qoidalar)
- [Lidlar va odamlar soni](#lidlar-va-odamlar-soni)
- [Ishlov berilgan lidlar](#ishlov-berilgan-lidlar)
- [Birinchi javob vaqti](#birinchi-javob-vaqti)
- [Holatlar taqsimoti](#holatlar-taqsimoti)
- [Qarovsiz lidlar](#qarovsiz-lidlar)
- [Operator ko'rsatkichlari](#operator-korsatkichlari)
- [Voronka](#voronka)
- [Vaucher qamrovi](#vaucher-qamrovi)
- [Solishtirish chegaralari](#solishtirish-chegaralari)
- [Guruh holati](#guruh-holati)
- [Imtihonga qo'yilmaydiganlar](#imtihonga-qoyilmaydiganlar)
- [Xavf ostidagilar](#xavf-ostidagilar)
- [Tabel](#tabel)
- [Reklama](#reklama)
- [Ma'lumot sifati](#malumot-sifati)
- [Kunlar bo'yicha grafik](#kunlar-boyicha-grafik)
- [Dasturchi uchun](#dasturchi-uchun)

## Umumiy qoidalar

### Davr va filtrlar

- **Davr** — Toshkent vaqtidagi kunlar, birinchi va oxirgi kun ham kiradi. 22-dekabr 23:59 da kelgan lid 22-dekabrga, bir daqiqadan keyin kelgani 23-dekabrga yoziladi.
- **Lid kelgan kuni bo'yicha** davrga tushadi. Faqat operator ko'rsatkichlari ish qilingan kun bo'yicha hisoblanadi.
- **Filtrlar:** kurs, tuman, manba, operator. Bitta filtrda bir nechta qiymat tanlansa, istalgan biri mos kelsa yetadi (Massaj *yoki* SMM). Har xil filtrlar birga bajarilishi kerak (Massaj *va* Yunusobod). «Tanilmagan» kurs yoki tuman va «noma'lum» operatorni ham tanlasa bo'ladi.
- **Kurs** — kartochkada birinchi tanilgan kurs. Ikkinchi kurs hisobga kirmaydi, aks holda bitta lid ikki marta sanalardi.
- **Operator filtri** lidlar sonida shu operator kamida bir marta reaksiya qo'ygan yoki izoh yozgan lidlarni qoldiradi. Shu sabab bu filtr bilan ishlov berilgan ulush doim 100%, qarovsiz lidlar doim 0 bo'ladi: tegilmagan lid hech bir operatorniki emas.

### Nimalar sanalmaydi

- **Tanilmagan kartochkalar:** ular reklama yoki oddiy xabar bo'lishi mumkin. Faqat [Ma'lumot sifati](#malumot-sifati) da ko'rinadi.
- **«Hisobotda sanalmaydi» deb belgilangan operator** (masalan, rahbarning o'zi yoki yordamchi bot): uning reaksiya va izohlari hech bir ko'rsatkichga kirmaydi.

### «—» va 0 ning farqi

| Ekranda | Ma'nosi | Misol |
|---|---|---|
| **0** | Haqiqiy nol: ma'lumot bor, natija nol | 5 ta lid keldi, hech biriga tegilmadi — ishlov berilgan 0% |
| **—** | Javob yo'q: bo'lishga hech narsa yo'q, davr bo'sh yoki kerakli fayl hali yuklanmagan | Tanlangan kunlarda kanaldan bitta ham kartochka tushmagan |

Davr shu kunlarda umuman kartochka tushmagan bo'lsagina bo'sh sanaladi. Boshqa kurslarga lid kelgan-u, tanlangan kursga kelmagan bo'lsa, bu haqiqiy nol.

### Operatorlar ishi hali yuklanmagan bo'lsa

Lidlar kanal tarixidan keladi, operatorlarning reaksiya va izohlari esa odatda alohida faylda — muhokama guruhi tarixida. Bazada hali birorta ham reaksiya yoki izoh bo'lmasa, operatorlar ishi haqida hech narsa ma'lum emas. Shunda quyidagilar 0 emas, «—» bo'ladi:

- ishlov berilgan lidlar, holatlar taqsimoti va bitta «keladi» narxi;
- qarovsiz lidlar: ularning ro'yxati va ogohlantirishi ham chiqmaydi;
- voronkaning «Ishlov berildi» va «Keladi» bosqichlari.

Qaysi fayl yetishmayotganini sahifalarning o'zi aytadi, bosh sahifada esa «Hali yuklanmagan: muhokama guruhi tarixi» ogohlantirishi turadi. Birinchi reaksiya yoki izoh yuklangach, hammasi oddiy songa aylanadi; tanlangan davrda hech kim ishlamagan bo'lsa, bu endi haqiqiy 0. Guruh tarixi bor, lekin eskirgan bo'lsa — [Reaksiyalar lidlardan oldin tugasa](#reaksiyalar-lidlardan-oldin-tugasa).

**Misol.** Faqat kanal tarixi yuklandi, unda 8 ta lid bor: ishlov berilgan — «—». Keyin guruh tarixi ham yuklandi, 7 ta lidga reaksiya yoki izoh tushdi: 7 ÷ 8 = 87,5%.

**Kodda:** `leads.has_answers`; butun baza bo'yicha — `filters.has_work_data`.

### Qaysi vaqt holatiga ko'ra

Ma'lumot fayl bilan keladi, shuning uchun «hozir» o'rniga bazadagi eng so'nggi lid yoki hodisa vaqti olinadi. Masalan, eksport dushanba 18:00 da olingan, siz seshanba kuni qarayapsiz: qarovsiz lidlar dushanba 18:00 holatiga ko'ra chiqadi, oradagi soatlar ularni ko'paytirmaydi. Sahifada shu vaqt yozib qo'yiladi.

### Oldingi davr bilan solishtirish

Oldingi davr — xuddi shuncha kun, bevosita oldin turgani. 14–20-dekabr (7 kun) uchun bu 7–13-dekabr; 1–31-dekabr (31 kun) uchun esa 31-oktabr – 30-noyabr.

Davr bir haftadan qisqa bo'lsa, bir hafta oldingi xuddi shu hafta kunlari olinadi: 21–22-dekabr (dushanba, seshanba) uchun 14–15-dekabr. Aks holda ish kunlari dam olish kunlari bilan solishtirilib qolardi. Ikkita joy bundan mustasno, chunki ularda shunday so'ralgan: bosh sahifadagi «Bugungi lidlar» va kunlik PDF kechagi kun bilan solishtiradi.

```text
o'zgarish = (hozirgi − oldingi) ÷ oldingi
```

100 tadan 125 taga o'sish — +25%. Oldingi davrda 0 yoki «—» bo'lsa, o'zgarish ham «—». Ulushlar foiz punktida solishtiriladi: 80% dan 85% ga — +5 punkt.

**Tugamagan davr.** [So'nggi ma'lumot vaqti](#qaysi-vaqt-holatiga-kora) davrning ichida bo'lsa («Bugun», «Shu hafta» yoki eksport bir necha kun oldin olingan), sahifalar oldingi davrni ham xuddi shu lahzagacha oladi va shunday deb yozadi: «kecha shu vaqtgacha 22 ta». Aks holda yarim kun butun kun bilan solishtirilib qolardi. Oldingi davr o'sha lahzada qanday turgan bo'lsa, shunday sanaladi:

- lid — o'sha lahzagacha kelgan bo'lsa;
- ishlov berilgan — birinchi javob o'sha lahzagacha berilgan bo'lsa; vaqti noma'lum javob berilgan deb olinadi;
- holat — o'sha lahzagacha qo'yilgan bo'lsa. Keyin o'zgargan bo'lsa, undan oldingisi ma'lum emas va lid holatsiz sanaladi.

**Misol.** Ma'lumot seshanba 12:00 da tugaydi. Bir hafta oldingi seshanbaning lidlari:

| Lid | Keldi | Birinchi javob | «Keladi» qo'yildi | 12:00 dagi holati |
|---|---|---|---|---|
| A | 09:00 | 09:30 | 10:00 | ishlov berilgan, «keladi» |
| B | 10:00 | 11:00 | 17:00 | ishlov berilgan, holatsiz |
| C | 11:00 | 15:00 | 15:00 | hali tegilmagan |
| D | 12:00 | — | — | hali tegilmagan |
| E | 12:01 | — | — | hali kelmagan |

Bugungi yarim kun bilan 4 ta lid, 2 ta ishlov berilgan va 1 ta «keladi» solishtiriladi. Butun kun olinsa 5, 3 va 3 bo'lardi, ya'ni har kuni ertalab natija yomon ko'rinardi.

Excel va PDF hisobotlar qog'ozda qoladi, shuning uchun ular tugamagan davrni umuman solishtirmaydi: o'zgarish o'rnida «—» turadi.

**Kodda:** `Filters.previous`, `Filters.shifted`, maydon `until`; API da — `previous_until`.

## Lidlar va odamlar soni

**Savol:** davrda nechta ariza keldi va ularni necha kishi qoldirdi?

```text
lidlar  = davrda kelgan kartochkalar soni
odamlar = shu lidlarni qoldirgan turli odamlar soni
```

Takror ariza o'chirilmaydi, u shu odamning birinchi arizasiga bog'lanadi. Odamlar sanalganda bitta odamning hamma arizasi bir marta olinadi.

**Misol.** 8 ta lid: bir kishi 3 marta, yana bir kishi 2 marta, uch kishi bir martadan yozgan. Lidlar — 8, odamlar — 5.

**E'tibor bering:**

- Odamlar sonini kunlar yoki kurslar bo'yicha qo'shib bo'lmaydi. Dushanba va chorshanba kuni yozgan odam har ikki kunda sanaladi, lekin hafta bo'yicha u baribir bitta odam.
- Odam davrdan oldin ham yozgan bo'lsa, baribir sanaladi: u shu davrda ham murojaat qilgan.

**«—»** — davrda kartochka bo'lmasa.

**Kodda:** `leads.lead_counts`; kurs, tuman, manba, holat va kun kesimida — `leads.breakdown`.

## Ishlov berilgan lidlar

**Savol:** kelgan lidlarning qanchasiga operatorlar tegdi?

```text
ulush = kamida bitta reaksiya yoki izohi bor lidlar ÷ lidlar
```

**Misol.** 8 ta liddan 7 tasida reaksiya yoki izoh bor: 7 ÷ 8 = 87,5%.

Reaksiya keyin olib tashlangan bo'lsa ham lid tegilgan sanaladi.

**«—»** — lid bo'lmasa (0 ÷ 0) yoki [operatorlar ishi hali yuklanmagan](#operatorlar-ishi-hali-yuklanmagan-bolsa) bo'lsa. Lid bor-u, hech biriga tegilmagan bo'lsa — 0%.

**Kodda:** `leads.lead_counts`, maydonlar `processed` va `processed_share`.

## Birinchi javob vaqti

**Savol:** lid kelganidan keyin birinchi reaksiya yoki izohgacha qancha vaqt o'tadi?

```text
javob vaqti = birinchi reaksiya yoki izoh vaqti − lid kelgan vaqt
```

Ikki xil o'lchanadi:

- **kalendar** — kechasi va dam olish kunlari bilan: mijoz aslida qancha kutgani;
- **ish vaqti** — faqat ish soatlari (`work` sozlamasi, sukut bo'yicha dushanba–shanba 09:00–18:00): operator qancha kechikkani.

Masalan, lid dushanba 20:00 da keldi, javob seshanba 09:20 da berildi. Kalendar bo'yicha 13 soat 20 daqiqa, ish vaqtida 20 daqiqa.

Davr uchun uchta son chiqadi:

| Son | Ma'nosi |
|---|---|
| mediana | lidlarning yarmi shundan ko'p kutmagan; bir-ikki juda kech javob uni buzmaydi |
| 90-persentil | 10 ta liddan 9 tasi shundan ko'p kutmagan |
| o'rtacha | yig'indi ÷ soni; bitta juda kech javob ham uni oshirib yuboradi |

Mediana va persentil uchun vaqtlar o'sish tartibida teriladi va 0 dan boshlab raqamlanadi:

```text
kerakli o'rin = ulush × (soni − 1)
```

O'rin ikki son orasiga tushsa, natija ular orasidan mutanosib olinadi.

**Misol.** 5 ta javob: 1, 2, 4, 10, 60 daqiqa.

- mediana: 0,5 × 4 = 2-o'rin — 4 daqiqa;
- 90-persentil: 0,9 × 4 = 3,6-o'rin — 10 + 0,6 × (60 − 10) = 40 daqiqa;
- o'rtacha: 77 ÷ 5 = 15,4 daqiqa.

**Qayerda.** «Operatorlar» sahifasidagi «Javob tezligi» jadvali: butun markaz bo'yicha uchala son, ish vaqtida va kalendar bo'yicha. U yerda davr — birinchi javob berilgan kun. Bitta operatorning sahifasida xuddi shu jadval faqat uning javoblari bo'yicha.

**Hisobga kirmaydi:** javob berilmagan lidlar va reaksiyasining vaqti noma'lum lidlar (kanal eksportida bu vaqt bo'lmasligi mumkin). Shuning uchun natija yonida u necha lid bo'yicha chiqqani ham beriladi.

**«—»** — birorta lidning ham javob vaqti ma'lum bo'lmasa.

**Kodda:** `leads.response_times`; lidning o'z javob vaqtini `services/leads_state.py` hisoblaydi.

## Holatlar taqsimoti

**Savol:** qo'ng'iroqlar nima bilan tugadi?

Har lid joriy holati bo'yicha bitta guruhga tushadi: ko'tarmadi, keladi, rad etdi, raqam yo'q, o'ylayapti yoki holatsiz.

```text
olti guruh yig'indisi = lidlar soni
```

**Joriy holat** — olib tashlanmagan reaksiyalarning eng oxirgisi. Birortasining vaqti noma'lum bo'lsa yoki ikkitasi bir soniyada qo'yilgan bo'lsa, qaysi biri oxirgi ekanini bilib bo'lmaydi, shunda tartib hal qiladi: keladi → rad etdi → o'ylayapti → raqam yo'q → ko'tarmadi (`status_map` sozlamasi). Masalan, 10:15:07 da ham «ko'tarmadi», ham «keladi» qo'yilgan lid — «keladi». Operator jadvalida ham shu qoida ishlaydi.

**Holatsiz** — hech kim tegmagan, faqat izoh yozilgan yoki jadvalda yo'q reaksiya qo'yilgan lid.

**Misol.** 8 ta lid: keladi 2, ko'tarmadi 1, rad etdi 1, raqam yo'q 1, o'ylayapti 1, holatsiz 2. Jami 8.

**«—»** — davrda kartochka bo'lmasa yoki [operatorlar ishi hali yuklanmagan](#operatorlar-ishi-hali-yuklanmagan-bolsa) bo'lsa.

**Kodda:** `leads.lead_counts`, maydon `statuses`.

## Qarovsiz lidlar

**Savol:** qaysi lidlar e'tiborsiz qolib ketyapti?

```text
qarovsiz = reaksiya ham, izoh ham yo'q va kelganidan beri kamida N ish soati o'tgan
```

N — `leads.neglect_hours` sozlamasi, sukut bo'yicha 3 soat. Panel [so'nggi ma'lumot vaqtidan](#qaysi-vaqt-holatiga-kora) N ish soati orqaga sanaydi: shu lahzada yoki undan oldin kelgan, hali tegilmagan lid qarovsiz.

**Misol.** So'nggi ma'lumot — dushanba 10:30. Uch ish soati orqaga: dushanbadan 1,5 soat (09:00–10:30) va shanbadan 1,5 soat (16:30–18:00), yakshanba — dam. Shanba 16:30 da kelgan lid qarovsiz, 16:31 da kelgani hali emas.

Son bilan birga ro'yxat ham chiqadi: qaysi lid, qachon kelgan va necha ish soatidan beri kutyapti. Eng yangisi tepada. «Lidlar» sahifasidagi «Excel» tugmasi ekrandagi ro'yxatning hammasini faylga yozadi: filtrlari, qidiruvi va tartibi o'sha.

**Bosh sahifadagi ogohlantirish** tanlangan davrga qaramaydi, u doim bugun bilan tugaydigan 30 kunni sanaydi. Masalan, 22-dekabrda bu 23-noyabr – 22-dekabr. «Bugun» tanlangan bo'lsa ham, 5-dekabrda kelib, hali hech kim tegmagan lid ogohlantirishda turaveradi; 22-noyabrda kelgani esa chiqmaydi. Ogohlantirishdagi havola ham shu 30 kunlik ro'yxatni ochadi.

**«—»** — davrda kartochka bo'lmasa yoki [operatorlar ishi hali yuklanmagan](#operatorlar-ishi-hali-yuklanmagan-bolsa) bo'lsa. Hammasiga ulgurilgan bo'lsa — 0.

### Reaksiyalar lidlardan oldin tugasa

Lidlar kanal tarixidan, reaksiya va izohlar muhokama guruhi tarixidan keladi. Faqat kanal qayta yuklansa, yangi lidlar javobsiz ko'rinadi, aslida ularga berilgan javoblar shunchaki hali yuklanmagan. Shuning uchun lid **javoblar ma'lum bo'lgan vaqtgacha** baholanadi:

- guruh yuklangan bo'lsa — undagi oxirgi xabargacha. Guruhga har bir lidning nusxasi tushadi, shuning uchun juma kunidan beri hech kim javob bermagan guruh ham shu holicha ko'rinadi;
- hodisalarni bot yuborsa ([API.md](API.md)) — uning oxirgi murojaatigacha;
- guruh hech qachon yuklanmagan, javoblar kanalning o'zida bo'lsa — so'nggi ma'lumot vaqtigacha.

Undan keyingi, lekin so'nggi ma'lumotga ko'ra N soatdan ko'p kutgan javobsiz lidlar qarovsizlarga qo'shilmaydi, alohida sanaladi: ularga javob berilgani **noma'lum**. Bosh sahifa, «Lidlar» va hisobotlar bu sonni va javoblar qachongacha yuklanganini aytadi. Oradagi farq bir soatdan oshmasa, ikkala fayl birga tugagan deb olinadi: ikki chatni ketma-ket eksport qilishga shuncha vaqt ketishi mumkin.

**Misol** (N — 3 soat). Dushanba kelgan lidlar: 10:00 (10:30 da javob berilgan), 11:00 va 17:00. Guruh tarixi shu kuni 17:30 da tugaydi. Seshanba faqat kanal qayta yuklandi, unda yana uchta lid bor: 09:00, 10:00 va 14:30.

- Javoblar dushanba 17:30 gacha ma'lum, uch ish soati orqaga — 14:30. Qarovsiz — 1 ta: 11:00 dagi lid.
- So'nggi ma'lumot — seshanba 14:30, uch ish soati orqaga — 11:30. Dushanba 14:30 bilan seshanba 11:30 orasida kelgan 3 ta lidning (17:00, 09:00, 10:00) javobi noma'lum. Ular ham qarovsiz deb olinsa, 1 o'rniga 4 chiqardi.
- Faqat seshanba tanlansa, qarovsizlar — «—»: bu kunning birorta lidini ham baholab bo'lmaydi.

Boshqa ko'rsatkichlar bunday paytda:

- **Davrning hamma kuni javoblardan keyin** (misolda seshanba): ishlov berilganlar, holatlar va voronkaning «Ishlov berildi», «Keladi» bosqichlari hamma joyda — sahifalarda ham, PDF va Excel da ham — «—». «0% ishlov berilgan» deyish asossiz ayblov bo'lardi. Kunlik grafikda ham shu kunlarning «keladi» soni — «—».
- **Davrning bir qismi javoblardan keyin** (misolda ikkala kun): bosh sahifadagi «Ishlov berilgan» va «Shu hafta keladi» javoblar ma'lum bo'lgan vaqtgacha sanaladi, yonidagi oldingi davr ham shu vaqtgacha. Dushanba 17:30 gacha 3 ta lid kelgan, 1 tasiga javob berilgan: 33%. Hamma 6 ta lidga bo'linsa, 17% chiqardi. Voronka va hisobotlar esa butun davrni oladi, shuning uchun ularda ishlov berilganlar kamroq ko'rinadi; Excel hisobotda buning izohi turadi.

**Kodda:** `leads.neglected_leads`, qoidaning o'zi — `leads.Waiting`; so'nggi ma'lumot va javoblar vaqti — `leads.data_reach`.

## Operator ko'rsatkichlari

**Savol:** kim qancha ishladi va ishi nima bilan tugadi?

Bu yerda davr — **ish qilingan kun**. Yakshanba kelgan lidga dushanba qo'ng'iroq qilingan bo'lsa, u dushanbaning ishi.

| Ustun | Qanday sanaladi |
|---|---|
| Ishlov bergan lidlari | operator davrda kamida bitta reaksiya yoki izoh qoldirgan turli lidlar |
| Holatlar | har bir lidga shu operatorning o'zi davrda qo'ygan oxirgi holat; holat qo'ymagan bo'lsa — holatsiz. Lidning joriy holati boshqacha bo'lishi mumkin |
| Izohlar | yozgan izohlari soni |
| Javob vaqti | birinchi bo'lib shu operator javob bergan va javobi davrga tushgan lidlar bo'yicha: o'rtacha, mediana va 90-persentil, kalendar va ish vaqtida |

**Misol.** Aziza A, B, D lidlar bilan, Malika B, C lidlar bilan ishladi.

- Aziza — 3 ta, Malika — 2 ta, **jami — 4 ta**: B lid ikkalasida ham bor, jami qatorda esa bir marta sanaladi.
- Aziza A lidga dushanba «ko'tarmadi», seshanba «keladi» qo'ydi. Ikki kunlik jadvalda bu bitta «keladi», faqat dushanba tanlansa — bitta «ko'tarmadi».

**E'tibor bering:**

- **Jami qator** xuddi shu qoidada, lekin operatorlarga bo'lmasdan sanaladi: lidning holati — kim qo'yganidan qat'i nazar, davrdagi oxirgisi.
- **«Noma'lum» qatori** — manbada kimniki ekani yozilmagan reaksiya va izohlar.
- Davrda hech narsa qilmagan operator jadvalda chiqmaydi.
- Kunlik grafikda bir lid ustida ikki kun ishlangan bo'lsa, u ikkala kunda ham bor. Kunlar yig'indisi shuning uchun davr sonidan katta bo'lishi mumkin.

**«—»** — davrda hech kim hech narsa qilmagan bo'lsa; javob vaqtida — operator birorta lidga birinchi bo'lib javob bermagan bo'lsa. Bazada hali birorta reaksiya yoki izoh bo'lmasa, sahifa davrni kengaytirishni emas, muhokama guruhi tarixini yuklashni so'raydi.

**Kodda:** `operators.operator_table`, kunlar bo'yicha — `operators.operator_days`. Bitta operator uchun filtrda shu operator tanlanadi.

## Voronka

**Savol:** arizadan o'qishni tugatishgacha odamlarni qayerda yo'qotyapmiz?

| Bosqich | Sharti |
|---|---|
| Lid | davrda kelgan |
| Ishlov berildi | kamida bitta reaksiya yoki izohi bor |
| Keladi | joriy holati «keladi» |
| Vaucher tizimida bor | solishtirish natijasi «bor» va topilgan fuqaro oxirgi vaucher ro'yxatida turibdi |
| O'qiyapti | fuqaroning holati «o'qiyapti» yoki «tugatgan» |
| Tugatgan | fuqaroning holati «tugatgan» |

```text
bosqich soni        = shu bosqich yoki undan keyingi istalgan bosqich shartiga mos lidlar
qadam konversiyasi  = bosqich soni ÷ oldingi bosqich soni
umumiy konversiya   = bosqich soni ÷ lidlar
```

O'qiyotgan odamga «keladi» qo'yilmagan bo'lsa ham, u kelgani aniq. Shuning uchun u oldingi bosqichlarda ham sanaladi va konversiya hech qachon 100% dan oshmaydi. Aynan shu bosqich shartiga mos lidlar soni («o'z soni») yonida alohida turadi.

**Misol.** 10 ta lid:

| Bosqich | Soni | O'z soni | Qadam | Umumiy |
|---|---|---|---|---|
| Lid | 10 | 10 | — | 100% |
| Ishlov berildi | 9 | 8 | 90% | 90% |
| Keladi | 6 | 4 | 67% | 60% |
| Vaucher tizimida bor | 4 | 4 | 67% | 40% |
| O'qiyapti | 2 | 2 | 50% | 20% |
| Tugatgan | 1 | 1 | 50% | 10% |

«Keladi» belgisi 4 ta lidda bor. Yana 2 tasi bunday belgisiz vaucher tizimidan topilgan, demak bu bosqichga 4 + 2 = 6 ta lid yetgan.

**«—»** — davrda kartochka bo'lmasa; [operatorlar ishi hali yuklanmagan](#operatorlar-ishi-hali-yuklanmagan-bolsa) bo'lsa — «Ishlov berildi» va «Keladi» bosqichlarida; vaucher ro'yxati hali yuklanmagan bo'lsa — oxirgi uch bosqichda; oldingi bosqich 0 yoki «—» bo'lsa — qadam konversiyasida.

**Misol.** Kanal tarixi va vaucher ro'yxati yuklangan, guruh tarixi yo'q: 10 ta liddan 4 tasi vaucher tizimida bor. «Ishlov berildi» va «Keladi» — «—». «Vaucher tizimida bor» — 4 ta: umumiy konversiya 40%, qadam konversiyasi «—», chunki oldingi bosqich ma'lum emas.

**Kodda:** `funnel.funnel`; kurslar, tumanlar yoki manbalarni taqqoslash — `funnel.funnel_by`.

## Vaucher qamrovi

**Savol:** lidlarning qancha qismi davlat vaucher tizimida bor?

```text
qamrov = vaucher tizimida topilgan lidlar ÷ lidlar
```

Kim «bor» ekanini Q1–Q3 qoidalari hal qiladi (TZ 4.6-band). Topilgan fuqaro vaucher ro'yxatining oxirgi to'liq faylida bo'lishi yoki, ro'yxatda hali bo'lmasa, davomat faylida o'quvchi sifatida turishi shart.

**Qanchalik ishonchli.** Topilgan har bir lid shu uch guruhning faqat bittasiga tushadi:

| Guruh | Qachon |
|---|---|
| shubhasiz | qoida bitta odamni topdi, hech qanday belgi yo'q |
| tekshirib ko'ring | bu boshqa odam bo'lishi mumkin: sabablari pastdagi jadvalda |
| bir nechta nomzod | bir nechta odam bir xil darajada mos keldi va panel ulardan birini tanladi; «tekshirib ko'ring» belgisi yo'q |

```text
topilganlar = shubhasiz + tekshirib ko'ring + bir nechta nomzod
```

Ikkala belgisi ham bor lid faqat «tekshirib ko'ring»da sanaladi, uni baribir odam ko'rib chiqadi. Uch guruh ham «bor» sanaladi va qamrovga kiradi, lekin panel keyingi ikkitasini qamrov yonida alohida aytadi; yashil rangda faqat shubhasizlari turadi.

Qaysi javobda «tekshirib ko'ring» turishini qoida hal qiladi. Faqat ismning mos kelishi hech narsani isbotlamaydi: belgisiz javob uchun yo familiya, yo telefon ham mos bo'lishi kerak.

| Qoida | Belgisiz | «Tekshirib ko'ring» |
|---|---|---|
| Q1: ism-familiya | bir xil yoki deyarli bir xil ([yuqori chegaradan](#solishtirish-chegaralari) past emas) | o'xshash: bitta harfi yoki otasining ismi boshqa |
| Q2: faqat ism yozilgan, telefoni mos | ismi bir xil | ismi ozgina boshqacha: «Dilnozaxon» va «Dilnoza» |
| Q2: faqat ism yozilgan, shu ismli odam yagona | hech qachon | doim, chunki telefoni buni tasdiqlamaydi |
| Q3: faqat ism yozilgan, kursi mos | telefoni ham mos | telefoni mos emas |
| Q3: ism-familiya yozilgan, kursi mos | hech qachon | doim, chunki familiyasi boshqa |

«Bir nechta nomzod» belgisi Q1 da ism-familiyasi bir xil odamlardan birini telefoni yoki otasining ismi ajratib bersa, qo'yilmaydi.

**Misol.** 6 ta liddan 3 tasi topildi — 50%: 1 tasi shubhasiz, 1 tasi tekshirilsin, 1 tasida bir nechta nomzod bor. Yunusobodda 3 tadan 2 tasi (67%), Chilonzorda 2 tadan 0 tasi (0%).

**E'tibor bering:** odamlar emas, lidlar sanaladi: bitta odam ikki marta ariza qoldirgan va tizimda bo'lsa, ikkala lidi ham «bor». Tuman va kurs — kartochkadagisi, vaucher tizimidagisi emas.

**«—»** — lid bo'lmasa yoki vaucher ro'yxati hali yuklanmagan bo'lsa.

**Kodda:** `coverage.voucher_coverage` (`found`, `to_check`, `several`); tuman va kurs kesimida — `coverage.coverage_by`.

## Solishtirish chegaralari

**Savol:** ikki ism qanchalik o'xshash bo'lsa, bitta odam deb hisoblaymiz?

Q1 qoidasi (TZ 4.6-band) ikki to'liq ismni solishtirib, 0 dan 1 gacha o'xshashlik beradi. Alifbo, so'zlar tartibi va ko'p adashtiriladigan harflar (x va h, o' va o, g' va g) farq sanalmaydi: ular har xil bo'lsa ham o'xshashlik 1 ga teng. Javobni ikki chegara hal qiladi:

| Chegara | Sozlama | Tavsiya | Natija |
|---|---|---|---|
| Yuqori | `matching.exact_threshold` | **0,95** | shu va undan yuqori — «bor» |
| Quyi | `matching.check_threshold` | **0,88** | yuqori chegaragacha — «bor», yonida «tekshirib ko'ring»; undan past — Q1 mos emas |

Lidda faqat ism yozilgan va telefoni mos kelgan bo'lsa (Q2), ismlar ham shu ikki chegara bilan solishtiriladi: raqam o'sha odamniki, shuning uchun «Dilnozaxon» va «Dilnoza» — «bor», yonida «tekshirib ko'ring». Telefoni mos kelmagan joyda (Q2 dagi yagona odam va Q3) ism aynan bir xil bo'lishi kerak.

### Qanday tanlandi

3 000 juft o'ylab topilgan ism sinab ko'rildi. Yarmida bitta odamning ismi ikki xil yozilgan, qolgan yarmida ismi o'xshash, lekin boshqa-boshqa odamlar turibdi. Tekshirilgan sana: 2026-12-22.

| Yuqori | Quyi | Aniqlik | To'liqlik | F1 | Belgisiz natija aniqligi | Tekshiriladigani |
|---|---|---|---|---|---|---|
| 0,95 | 0,95 | 98,5% | 22,6% | 36,8% | 98,5% | 0,0% |
| 0,95 | 0,93 | 66,7% | 34,3% | 45,3% | 98,5% | 55,4% |
| 0,95 | 0,90 | 75,9% | 53,9% | 63,1% | 98,5% | 67,7% |
| 0,95 | 0,88 | 75,5% | 87,7% | 81,2% | 98,5% | 80,3% |
| 0,95 | 0,80 | 75,5% | 87,7% | 81,2% | 98,5% | 80,3% |
| 0,95 | 0,60 | 60,0% | 99,9% | 74,9% | 98,5% | 86,2% |
| 0,93 | 0,88 | 75,5% | 87,7% | 81,2% | 66,7% | 55,7% |
| 0,90 | 0,88 | 75,5% | 87,7% | 81,2% | 75,9% | 38,8% |
| 0,88 | 0,88 | 75,5% | 87,7% | 81,2% | 75,5% | 0,0% |

- **Aniqlik** — «bor» deyilganlarning qanchasi rostdan ham o'sha odam.
- **To'liqlik** — aslida bitta odam bo'lgan juftliklarning qanchasi topildi.
- **F1** — aniqlik va to'liqlikning umumiy bahosi, qancha katta bo'lsa, shuncha yaxshi.
- **Belgisiz natija aniqligi** — belgisiz «bor»ga qanchalik ishonsa bo'ladi.
- **Tekshiriladigani** — topilganlarning qanchasida «tekshirib ko'ring» belgisi bor.

**Nega 0,95.** Bitta harf xato bo'lgan (0,92) yoki otasining ismi boshqa (0,93) odam belgisiz o'tib ketmasligi kerak. Chegara 0,93 bo'lsa, belgisiz natija aniqligi 98,5% dan 66,7% ga tushadi.

**Nega 0,88.** Chegara 0,90 bo'lsa, «Karimov Dilnoza» yoki «Dilnozaxon Karimova» kabi yozuvlar topilmay qoladi: to'liqlik 87,7% dan 53,9% ga tushadi. 0,80 yangi hech narsa qo'shmaydi, 0,60 esa Dilnoza bilan Dilfuzani ham bitta odam qilib qo'yadi: aniqlik 60,0%.

Bu foizlar panelning haqiqiy aniqligi emas. To'plam ataylab hayotdagidan qiyin tuzilgan, u faqat chegaralarni o'zaro solishtirish uchun kerak.

### Tavsiya etilgan chegaralar bilan natija

| Juftlik | Bitta odammi | Bor | Bor, tekshirib ko'ring | Yo'q |
|---|---|---|---|---|
| boshqa alifbo, so'zlar tartibi, x va h kabi farqlar | ha | 250 | 0 | 0 |
| familiyada bitta harf xato (Karimiva) | ha | 4 | 191 | 55 |
| ismda bitta harf xato (Dilniza) | ha | 6 | 121 | 123 |
| ruscha yozilish (Olimov — Alimov) | ha | 79 | 165 | 6 |
| familiyada «-a» tushib qolgan yoki ortiqcha | ha | 0 | 250 | 0 |
| ismga qo'shimcha qo'shilgan (Dilnozaxon) | ha | 0 | 250 | 0 |
| o'xshash ism (Dilnoza — Dilfuza) | yo'q | 0 | 0 | 250 |
| o'xshash familiya (Karimov — Rahimov) | yo'q | 5 | 2 | 243 |
| ism va familiya almashgan (Aliyev Vali — Valiyev Ali) | yo'q | 0 | 0 | 250 |
| aka va singil (Karimov Nodir — Karimova Nodira) | yo'q | 0 | 0 | 250 |
| bir xil ismli erkak va ayol (Karimov Davlat — Karimova Davlat) | yo'q | 0 | 169 | 81 |
| adash, otasining ismi boshqa | yo'q | 0 | 250 | 0 |

### Chegara yordam bera olmaydigan holatlar

- **Adashlar.** Ismi va familiyasi bir xil, otasining ismi boshqa odam ham «bor» bo'ladi, chunki kalitda faqat ism va familiya bor. Lidda ham otasining ismi yozilgan bo'lsa, yonida «tekshirib ko'ring» turadi; yozilmagan bo'lsa, farqni bilib bo'lmaydi.
- **Nurmatov va Normatov.** TZ 4.4-band bo'yicha o va u harflari teng, shuning uchun bu ikki familiya aynan bir xil ko'rinadi. Jadvaldagi belgisiz xatolar faqat shundan.
- **Undosh harfi almashgan yozuv** («Malika» o'rniga «Malija») va qisqa ismdagi xato odatda topilmaydi. Bunga yo'l qo'yilsa, Nodir va Qodir ham bitta odam bo'lib qolardi.

**Kodda:** `services/matching/engine.py`; juftliklar va jadvallar — `backend/tests/matching/calibration.py`. Ism tozalash qoidalari o'zgarsa, jadvallarni qaytadan chiqaring va shu yerga ko'chiring:

```bash
cd backend && PYTHONPATH=.. .venv/bin/python -m tests.matching.calibration
```

## Guruh holati

**Savol:** guruh kursning qancha qismini o'tdi va o'quvchilar darsga qanday qatnashyapti?

| Ustun | Ma'nosi |
|---|---|
| O'tilgan soat | guruhda shu paytgacha o'tilgan darslar soati |
| Rejadagi soat | odatda 120 |
| O'quvchilar | hozir shu guruhda o'qiydiganlar soni |
| O'rtacha davomat | pastdagi formula |
| Tugagan | o'tilgan soat 120 ga yetgan (`exam.group_hours` sozlamasi) |
| Qolgan kunlar | tugash sanasigacha; sana o'tib ketgan bo'lsa — minus bilan |

```text
o'quvchining davomati = qatnashgan soati ÷ guruhda o'tilgan soat
o'rtacha davomat      = o'quvchilar davomatining o'rtachasi
```

**Misol.** Guruhda 90 soat o'tildi, 5 ta o'quvchi 30; 44,5; 29,5; 45 va 0 soat qatnashdi. O'rtacha davomat: 149 ÷ 5 ÷ 90 = 33,1%.

**E'tibor bering:**

- **O'quvchi** — bizning muassasaga tegishli fuqaro. Vaucher ro'yxatining oxirgi to'liq faylidan tushib qolgani sanalmaydi. Imtihon ro'yxatlari va tabelda ham shunday.
- Guruhini almashtirgan o'quvchi faqat hozirgi guruhida sanaladi. Eski guruhdagi soatlari yangisiga qo'shilmaydi.
- O'rtacha davomat 100% dan oshsa, fayldagi «o'tilgan soat» eskirgan: o'quvchilar undan ko'p qatnashgan.

### Ro'yxatlar va tartib

| Ro'yxat | Qaysi guruhlar |
|---|---|
| O'qiyotgan | davomati bor, 120 soat hali o'tilmagan |
| Tugagan | 120 soat o'tilgan |
| Davomati yo'q | bazada o'tilgan soati ham, birorta darsi ham yo'q |

Davomati yo'q guruh hali boshlanmagan bo'lishi ham, davomati shunchaki yuklanmagan bo'lishi ham mumkin: bazadan buni ajratib bo'lmaydi. Shuning uchun u «0 / 120 soat» ham, «o'qiyotgan» ham emas. Faqat vaucher ro'yxati yuklangan bo'lsa, qancha guruh o'qiyotgani va tugagani «—» bo'ladi.

Ro'yxatda avval hali biror narsa qilsa bo'ladigan guruhlar turadi:

1. hozir o'qiyotganlar — eng yaqin tugaydigani tepada, tugash sanasi yozilmaganlar ulardan keyin, soati ko'pi oldinda;
2. tugash sanasidan 14 kundan ko'p o'tgan-u, 120 soatga yetmaganlar: guruh tarqalib ketgan yoki davomati oxirigacha yuklanmagan — sanasi eng yangisi tepada;
3. davomati yo'qlar;
4. tugaganlar — eng yangi boshlangani tepada.

**Misol.** Bugun 22-dekabr. A guruh 23-dekabrda tugaydi (100 soat o'tilgan), B 8-dekabrda tugashi kerak edi (116 soat), C 7-dekabrda (116 soat), D 120 soatni tugatgan. B ning sanasidan rosa 14 kun o'tgan, u hali o'qiyotganlar qatorida va sanasi A nikidan oldin; C dan 15 kun o'tgan. Tartib: B, A, C, D.

Imtihonga qo'yilmaydiganlar va xavf ostidagilar ro'yxatlarida ham guruhlar shu tartibda, guruh ichida o'quvchilar alifbo bo'yicha turadi. Ism ostidagi telefon — vaucher ro'yxatidagi raqam; u yerda yozilmagan bo'lsa, hech narsa chiqmaydi.

**«—»** — o'tilgan soat va o'rtacha davomatda: davomat yuklanmagan yoki guruh hali boshlanmagan bo'lsa; o'rtacha davomatda yana: o'quvchisi yo'q bo'lsa. Qolgan kunlarda: guruh tugagan yoki tugash sanasi noma'lum bo'lsa.

**Kodda:** `exam.group_states`, sonlari — `exam.group_counts`; bitta guruh — `exam.group_state`, uning o'quvchilari — `exam.group_students`.

## Imtihonga qo'yilmaydiganlar

**Savol:** guruhi tugagan o'quvchilardan kimning soati imtihon uchun yetmaydi?

```text
qo'yilmaydi = guruhda kamida 120 soat o'tilgan va o'quvchi 60 soatdan kam qatnashgan
```

Ikkala chegara `exam` sozlamasida turadi: `group_hours` va `min_attendance_hours` (TZ 2.4-band).

**Misol.** Guruh 120 soatni tugatdi. 59,5 soat qatnashgan o'quvchi qo'yilmaydi, rosa 60 soat qatnashgani qo'yiladi.

**E'tibor bering:**

- Ro'yxatda hamma tugagan guruhlar bor, eng yangi boshlangani tepada. Filtr faqat kurs bo'yicha ishlaydi, bu — guruhning kursi.
- Guruh davomati to'liq yuklangan bo'lsin. Bir oyi yetishmasa, soatlar kam chiqadi va o'quvchi ro'yxatga xato tushadi.
- Davomati umuman yuklanmagan guruhning o'quvchilari ro'yxatga kirmaydi: ular haqida hali hech narsa deb bo'lmaydi.
- Bosh sahifadagi son va ogohlantirishlar faqat oxirgi 30 kunda darsi bo'lgan guruhlar bo'yicha (sozlamada `exam.recent_days`). Kunlar bugundan emas, bazadagi eng oxirgi davomat kunidan sanaladi. Eski guruhlar «Guruhlar» sahifasida to'liq ko'rinadi.

**«—»** — hali hech qanday davomat yuklanmagan bo'lsa. Hammaning soati yetarli bo'lsa — 0.

**Kodda:** ro'yxat — `exam.exam_lists`, maydon `not_admitted`; qoidaning o'zi — `exam.exam_mark`.

## Xavf ostidagilar

**Savol:** guruh hali tugamagan, lekin kimning soati imtihonga yetmay qolishi mumkin?

Ikki alohida belgi bor. 120 va 60 — yuqoridagi `exam` sozlamasi.

| Belgi | Ma'nosi | Sharti |
|---|---|---|
| Imkonsiz | qolgan darslarning hammasiga kelsa ham yetmaydi | qatnashgan + (120 − o'tilgan) < 60 |
| Shu sur'atda yetmaydi | hali ulgurishi mumkin, lekin hozirgidek qatnashsa yetmaydi | qatnashgan ÷ o'tilgan × 120 < 60 |

Birinchi shart bajarilsa, ikkinchisi tekshirilmaydi. Hech biri bajarilmasa — «yaxshi».

**Misol.** Guruhda 90 soat o'tildi, 30 soat qoldi:

| Qatnashgan | Hammasiga kelsa | Shu sur'atda | Belgi |
|---|---|---|---|
| 29,5 | 59,5 | 39,3 | imkonsiz |
| 30 | 60 | 40 | shu sur'atda yetmaydi |
| 44,5 | 74,5 | 59,3 | shu sur'atda yetmaydi |
| 45 | 75 | 60 | yaxshi |

**E'tibor bering:** kurs boshida «shu sur'atda yetmaydi» belgisi ko'p chiqadi. Birinchi darsga kelmagan o'quvchining davomati 0%, ikkinchisiga kelsa 50% bo'ladi va belgi yo'qoladi.

**«—»** — imtihonga qo'yilmaydiganlar bilan bir xil. Davomati yuklanmagan guruhda o'quvchining soatlari va belgisi ham «—».

**Kodda:** `exam.exam_lists`, maydon `at_risk`; har bir o'quvchining belgisi — `mark`. Jadvaldagi ustunlarni `exam.StudentHours` hisoblaydi, sahifa ularni API dan tayyor oladi: qatnashgan — `attended_hours`, hammasiga kelsa — `reachable_hours`, shu sur'atda — `projected_hours`, imtihongacha yetmayotgani — `missing_hours`.

## Tabel

**Savol:** tumandagi o'quvchilar oyning qaysi kuni necha soat qatnashdi?

Bir oy va tanlangan tuman(lar) uchun jadval: har o'quvchiga bitta qator, oyning har kuniga bitta ustun, oxirida JAMI (TZ 2.7 va 4.10-bandlar).

```text
kun katagi = shu kuni qatnashgan soati, hamma guruhlari bo'yicha qo'shilgan
JAMI       = oyning hamma kunlari yig'indisi
```

| Katakda | Ma'nosi |
|---|---|
| son | necha soat qatnashgani |
| 0 | dars bo'lgan, o'quvchi kelmagan |
| bo'sh | shu kuni uning darsi bo'lmagan |

**Misol.** O'quvchi 1-dekabrda 4 soat qatnashdi, 2-dekabrda kelmadi, 3-dekabrda bir guruhda 4 soat, boshqasida 2,5 soat o'tirdi. Kataklar: 4; 0; 6,5. JAMI — 10,5.

**E'tibor bering:**

- Har xil yo'nalishdagi o'quvchilar bitta jadvalda, familiya bo'yicha o'zbek alifbosi tartibida turadi: Z dan keyin O', G', Sh, Ch, Ng.
- Shu oyda davomati bor hamma o'quvchi chiqadi, stipendiya olishi tekshirilmaydi. Oy bo'yi bir marta ham kelmagani JAMI 0 bilan turadi.
- Tuman — vaucher tizimidagi tuman, lid kartochkasidagi emas. Tumani tanilmaganlarni alohida tanlasa bo'ladi.
- Shanba va yakshanba dam olish kuni deb belgilanadi, bayramlar belgilanmaydi.
- Bir odam tizimda ikki ariza bilan tursa va ikkalasida ham davomati bo'lsa, u ikki qatorda chiqadi: adash odamlarni bitta qilib qo'ymaslik uchun qatorlar birlashtirilmaydi.

**Jadval bo'sh** — tanlangan oy va tuman bo'yicha davomat yo'q.

**Kodda:** `tabel.month_table`, alifbo tartibi — `exam.ALPHABET`.

## Reklama

**Savol:** reklamaga qancha pul ketdi, bitta lid, bitta «keladi» va bitta vaucher qanchaga tushdi?

```text
sarf                  = davr kunlaridagi sarf yig'indisi, har bir valyuta alohida
bitta lid narxi       = sarf ÷ lidlar
bitta «keladi» narxi  = sarf ÷ joriy holati «keladi» bo'lgan lidlar
bitta vaucher narxi   = sarf ÷ vaucher tizimida bor lidlar
```

**Misol.** Bir haftada 30 $ sarflandi va 8 ta lid keldi: 3 tasi «keladi», 2 tasi vaucher tizimida bor. Bitta lid — 3,75 $, bitta «keladi» — 10 $, bitta vaucher — 15 $. Bosh sahifada birinchi ikkitasi turadi.

### Qaysi kunlar hisobga kiradi

Sarf bir fayldan, lidlar boshqasidan keladi. Shuning uchun faqat **ikkalasi ham yuklangan kunlar** olinadi: birinchi reklama kunidan oxirgisigacha, lekin birinchi lid kunidan oldingisi ham, [so'nggi ma'lumot kunidan](#qaysi-vaqt-holatiga-kora) keyingisi ham emas. Lidlar xuddi shu filtrlar bilan sanaladi.

- Reklama fayli 15-dekabrda tugasa, 16-dekabrdan keyingi lidlar kirmaydi: aks holda fayl qancha eskirsa, narx shuncha arzon ko'rinardi.
- Lidlar 16-dekabrda tugasa, 17-dekabrdan keyingi sarf kirmaydi: aks holda narx qimmat ko'rinardi. 16-dekabrning o'zi kiradi, garchi u hali tugamagan bo'lsa ham.
- Lidlar 10-dekabrdan boshlansa, undan oldingi sarf ham kirmaydi: unga bo'linadigan lid yo'q.
- Ikkita reklama fayli orasida 3 kun yoki undan ko'p bo'shliq qolgan bo'lsa (biri 5-dekabrda tugab, keyingisi 13-dekabrda boshlansa), o'sha kunlarning lidlari ham kirmaydi: ularga qancha ketgani noma'lum, lidlari qo'shilsa, narx arzon ko'rinardi. 1–2 kunlik bo'shliq dam olish kuni deb olinadi. Bitta fayl ichidagi sarfsiz kunlar bo'shliq emas: u kunlari 0 sarflangani ma'lum. Reklama to'xtatilgan kunlar faylda bo'lmasa va ikki fayl orasiga tushsa, ular ham bo'shliq bo'lib ko'rinadi. Unda oldingi va keyingi kunlarni ham olgan bitta hisobot yuklang.

Hisob qaysi kunlar bo'yicha ekani raqam yonida yoziladi. Kunlik grafik va kampaniyalar jadvali ham shu kunlar bo'yicha, shuning uchun hammasining yig'indisi bir xil. Bu yerda doim butun kunlar olinadi: reklama fayli soatni bilmaydi.

**Misol.** Reklama fayli 14–18-dekabrni qamraydi: 6, 4, 2, 50 va 70 $. Lidlar 14-dekabrda 1 ta, 15-dekabrda 2 ta, 16-dekabrda 1 ta, undan keyingilari hali yuklanmagan. Hisob 14–16-dekabr bo'yicha: 6 + 4 + 2 = 12 $, bitta lid 12 ÷ 4 = 3 $. Hamma sarf olinsa, 132 ÷ 4 = 33 $ chiqardi.

### Filtrlar sarfga qanday ta'sir qiladi

| Filtr | Natija |
|---|---|
| Kurs | nomida shu kurs yozilgan kampaniyalar. Umumiy kampaniya hech bir kursga qo'shilmaydi, shuning uchun kurslar sarfi birga jami sarfdan kam chiqishi mumkin |
| Kurs — «tanilmagan» | «—»: nomida kurs yo'q kampaniya hamma kursga lid olib keladi, uni kursi tanilmagan lidlarga bo'lish noto'g'ri bo'lardi |
| Manba | tanlanganlar ichida Meta forma bo'lsa — sarf to'liq olinadi, bo'lmasa — «—» |
| Tuman, operator | «—»: reklama faylida bunday ma'lumot yo'q |

### Kampaniyalar jadvali

Kampaniya yoki e'lonlar guruhi bo'yicha, eng ko'p sarflangani tepada:

| Ustun | Qanday chiqadi |
|---|---|
| Sarf, ko'rsatishlar, bosishlar | kunlar yig'indisi |
| CTR | bosishlar ÷ ko'rsatishlar |
| Kabinet lidlari | reklama kabinetining o'zi sanagani; kanaldagi lidlar soni boshqacha bo'lishi mumkin |
| Kabinet lidi narxi | sarf ÷ kabinet lidlari |

**Misol.** 20 $ sarf, 2 000 ko'rsatish, 100 bosish, 6 ta kabinet lidi: CTR — 5%, kabinet lidi — 3,33 $.

**E'tibor bering:**

- Filtrsiz bo'linuvchi — hamma sarf, bo'luvchi — hamma lid, saytdan kelgani ham. Faqat reklama lidlari narxi uchun manbada Meta formani tanlang.
- Kunlik grafikda sarf bo'lmagan kun 0 bo'ladi. Ikkala fayl qamragan kunlardan tashqaridagilari — «—»: ular haqida ma'lumot to'liq emas.

**«—»** — sababi ham qaytadi:

| Sabab | Qachon |
|---|---|
| `no_data` | davr va kursga mos birorta qator yo'q. Bu nol emas: kunlar hali yuklanmagan yoki kampaniya nomida kurs yozilmagan bo'lishi mumkin |
| `leads_not_loaded` | sarf bor, lekin faqat lidlari hali yuklanmagan kunlarda: davr so'nggi ma'lumotdan keyin boshlangan yoki bazada hali birorta lid yo'q |
| `not_attributable` | sarfni bunday filtr bo'yicha ajratib bo'lmaydi |

Sarf bor-u, narx «—» bo'lsa — bo'lishga lid yo'q, operatorlar ishi yoki vaucher ro'yxati hali yuklanmagan. Kampaniyalar jadvalida — davrning birorta faylida bunday ustun bo'lmasa: qolgan kunlar yig'indisi butun davrniki bo'lib ko'rinardi.

**Kodda:** `ads.ad_summary`; kunlar bo'yicha — `ads.daily_spend`, kampaniyalar — `ads.campaigns`; hisobga kiradigan kunlar — `ads.covered_days`.

## Ma'lumot sifati

**Savol:** kartochkalar qanchalik to'liq va tushunarli to'ldirilgan?

Faqat shu ko'rsatkichda **hamma kartochka** sanaladi, tanilmaganlari ham.

```text
ulush = shunday nuqsoni bor kartochkalar ÷ hamma kartochkalar
```

| Nuqson | Qachon sanaladi | Nima qilish mumkin |
|---|---|---|
| Yaroqli telefoni yo'q | birorta ham to'g'ri raqam yozilmagan | formada raqam tekshiruvini kuchaytirish |
| Kursi tanilmagan | biror narsa yozilgan, lekin lug'atda yo'q | Sozlamalarda shu yozuvni kursga biriktirish |
| Kursi yozilmagan | kurs o'rni bo'sh | formada kursni majburiy qilish |
| Tumani tanilmagan | biror narsa yozilgan, lekin lug'atda yo'q | Sozlamalarda shu yozuvni tumanga biriktirish |
| Tumani yozilmagan | tuman o'rni bo'sh | formada tumanni majburiy qilish |
| Tanilmagan kartochka | panel matnni lid sifatida o'qiy olmagan | «tanilmadi» ro'yxatini ko'rib chiqish |
| Takror ariza | shu odam oldin ham yozgan | — |

**Qayerda.** Bosh sahifaning oxiridagi «Ma'lumot sifati» kartasi, administrator va rahbar uchun. Unda besh qator bor: to'g'ri telefoni yo'q, kursi aniqlanmagan, tumani aniqlanmagan, panel o'qiy olmagan, takror ariza. «Kursi aniqlanmagan» — kursi tanilmagan va yozilmagan lidlar birga, lekin panel o'qiy olmagan kartochkalarsiz: qator bosilganda ochiladigan ro'yxatda ham aynan shuncha lid turadi. Tuman ham shunday. Lidlar ro'yxatida telefon bo'yicha filtr yo'q, shuning uchun birinchi qator bosilmaydi.

**Misol.** 8 ta kartochkadan 3 tasida to'g'ri telefon yo'q: 3 ÷ 8 = 37,5%. Kursi 2 tasida tanilmagan, 2 tasida yozilmagan, shu to'rttadan bittasini panel umuman o'qiy olmagan: kursi aniqlanmagan — 2 + 2 − 1 = 3 ta.

Bitta kartochkada bir nechta nuqson bo'lishi mumkin, shuning uchun ulushlar yig'indisi 100% ga teng bo'lishi shart emas.

**Bosh sahifadagi «kursi tanilmagan» ogohlantirishi** torroq sanaydi: faqat Sozlamalardagi «Tanilmaganlar» ro'yxatida chiqadigan yozuvli lidlarni, chunki kursga faqat shularni biriktirsa bo'ladi. Masalan, 7 ta liddan 2 tasida «haydovchi», 3 tasida «bepul kurs», 1 tasida «-» yozilgan, bittasining kursi tanilgan. Ogohlantirishda 2 ta lid turadi (2 ÷ 7 = 29%): «bepul kurs» hech qaysi kursni aytmaydi, uni ro'yxat ham ko'rsatmaydi.

**«—»** — davrda kartochka bo'lmasa.

**Kodda:** `quality.data_quality`.

## Kunlar bo'yicha grafik

**Savol:** lidlar va natijalar kundan kunga qanday o'zgaryapti?

Davrning har kuni uchun, lid **kelgan kuni** bo'yicha: lidlar, ulardan birinchi arizalar, ishlov berilganlar, olti holat, vaucher tizimida borlar, o'qiyotganlar va tugatganlar. Lidsiz kun ham 0 bilan chiqadi.

- **Birinchi arizalar** — oldin yozmagan odamlarning lidlari. Bu davrdagi odamlar soni emas: o'tgan oy ham yozgan odam bu yerga kirmaydi, odamlar soniga esa kiradi.
- Bugun «keladi» bo'lgan lid o'zi kelgan kunda ko'rinadi. Operatorning kunlik ishi alohida grafik: `operators.operator_days`.
- «O'qiyapti» va «tugatgan» bu yerda ikki alohida son; voronkada esa tugatganlar «o'qiyapti» bosqichiga ham kiradi.

**«—»** — vaucher ro'yxati yuklanmaguncha vaucher sonlari o'rnida, [operatorlar ishi yuklanmaguncha](#operatorlar-ishi-hali-yuklanmagan-bolsa) ishlov berilganlar va holatlar o'rnida; javoblari [hali yuklanmagan](#reaksiyalar-lidlardan-oldin-tugasa) kunlarda ham. Davrda kartochka bo'lmasa grafikning o'zi bo'sh.

**Kodda:** `daily.daily_series`.

### `kpi_daily` jadvali

Grafik tez ochilishi uchun kunlik sonlar oldindan hisoblab qo'yiladi: jami, har bir kurs, tuman va manba bo'yicha (lid kelgan kun), har bir operator bo'yicha (ish qilingan kun).

| Tanlangan filtr | Qayerdan olinadi |
|---|---|
| filtr yo'q yoki faqat bitta qiymat: bitta kurs, tuman yoki manba | `kpi_daily` |
| bitta operatorning kunlik ishi (`operator_days`) | `kpi_daily` |
| bir nechta qiymat yoki bir nechta filtr | `leads` va `lead_events` dan |
| [tugamagan davr](#oldingi-davr-bilan-solishtirish) bilan solishtiriladigan davr | `leads` va `lead_events` dan: jadvalda faqat butun kunlar bor |

Ikkala yo'l bir xil son beradi, buni tasodifiy ma'lumotdagi test tekshiradi. Odamlar soni, mediana va voronka kunlar yig'indisidan chiqmaydi, ular doim lidlarning o'zidan hisoblanadi.

## Dasturchi uchun

| Modul | Funksiyalar | Natija |
|---|---|---|
| `filters` | `Filters`, `Filters.previous`, `Filters.shifted`, `share`, `change`; shartlar: `lead_conditions`, `event_conditions`, `answer_conditions`; `has_work_data` | hisobot nimani qamrashi |
| `leads` | `lead_counts`, `breakdown`, `response_times`, `neglected_leads`, `data_as_of`, `data_reach`, `has_answers` | lidlar |
| `operators` | `operator_table`, `operator_days` | operatorlar ishi |
| `funnel` | `funnel`, `funnel_by` | voronka |
| `coverage` | `voucher_coverage`, `coverage_by` | vaucher qamrovi |
| `exam` | `group_states`, `group_counts`, `group_students`, `exam_lists`, `exam_mark`, `StudentHours` | guruhlar, imtihonga qo'yilmaydiganlar, xavf ostidagilar |
| `tabel` | `month_table` | oylik davomat jadvali |
| `ads` | `covered_days`, `ad_summary`, `daily_spend`, `campaigns` | reklama sarfi va narxlar |
| `quality` | `data_quality` | ma'lumot sifati |
| `daily` | `daily_series`, `rebuild_daily` | kunlik sonlar |

- **Birliklar:** ulush — 0 dan 1 gacha kasr, vaqt — soniya, kun — Toshkent kuni. Formatlash va o'zbekcha matnlar bu qatlamda yo'q.
- **`None` — «—» degani.** Davr bo'sh bo'lsa funksiya `None` yoki bo'sh ro'yxat qaytaradi, alohida qiymat aniqlanmagan bo'lsa shu maydon `None` bo'ladi. Yangi ulush kerak bo'lsa `share()` dan foydalaning, nolga bo'lish o'sha yerda hal qilingan.
- **Filtrdagi `0`** — «tanilmagan» yoki «noma'lum». Guruh kalitida o'sha narsa `None` bo'ladi.
- **0 yoki `None`?** Operatorlar ishidan chiqadigan yangi son qo'shsangiz, hammasi nol bo'lib qolganda `has_answers(db, filters)` dan so'rang: javoblar yuklanmagan bo'lsa, natija `None` bo'lsin.
- **`Filters.until`** — davr ichidagi lahza, undan keyingi hech narsa sanalmaydi. Uni qo'lda bermang: `previous(as_of)` va `shifted(kun, as_of)` tugamagan davr uchun o'zi qo'yadi. Yangi shart yozsangiz, `lead_conditions`, `event_conditions` yoki `answer_conditions` dan foydalaning, shunda lahza ham hisobga olinadi.
- **`rebuild_daily(db, settings)`** hamma kunni qaytadan sanaydi. `days` berilsa, faqat o'sha kunlar: o'zgargan lidlar kelgan va ular ustida ish qilingan kunlarning hammasi, sana o'zgargan bo'lsa eskisi ham. Solishtirish, sozlama, kurs yoki operator o'zgarsa, hammasi qayta sanaladi. Bir vaqtda ikki marta ishga tushirmang.
- **Ikkala baza.** So'rovlar PostgreSQL va SQLite da bir xil ishlaydi. SQLite da `percentile_cont` yo'q, shuning uchun unga shu funksiya o'zimizdan qo'shiladi (`app/db/functions.py`); qo'lda hisoblangan misollar ikkala bazada ham bir xil chiqishi testda tekshiriladi.
