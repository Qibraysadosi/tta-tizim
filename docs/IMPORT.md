# Import — fayllarni panelga yuklash

Panel ma'lumotni faqat siz yuklagan fayllardan oladi. U Telegram, Google Sheets, vaucher tizimi yoki reklama kabinetiga o'zi ulanmaydi va ularda hech narsani o'zgartirmaydi. Talab manbasi — [TZ.md](../TZ.md) 2-bo'lim va 4.9-band.

- [Umumiy qoidalar](#umumiy-qoidalar)
- [Ustunlarni moslash ustasi](#ustunlarni-moslash-ustasi)
- [Telegram eksporti](IMPORT-TELEGRAM.md) (alohida hujjat)
- [Kursga yozilganlar](#kursga-yozilganlar)
- [Vaucher ro'yxati](#vaucher-royxati)
- [Davomat va guruhlar](#davomat-va-guruhlar)
- [Reklama sarfi](#reklama-sarfi)
- [Xato kodlari](#xato-kodlari)
- [Dasturchi uchun](#dasturchi-uchun)

## Umumiy qoidalar

### Fayl qanday yo'l bosadi

1. **Yuklash.** «Import» sahifasida faylni tanlaysiz. Panel uning turini ichidagi yozuvlarga qarab aniqlaydi, fayl nomi ahamiyatsiz.
2. **Turi noma'lum bo'lsa,** panel taxmin qilmaydi, sizdan so'raydi.
3. **Ustunlar.** Jadval fayli birinchi marta kelganda usta ochiladi va qaysi ustun nima ekanini tasdiqlaysiz. Keyingi safar shu ustunli fayl savolsiz yuklanadi.
4. **Import** fonda ishlaydi, sahifani yopsangiz ham to'xtamaydi. Bir vaqtda bitta fayl ishlanadi, qolganlari navbatda turadi.
5. **Natija.** Import tarixida nechta qator yangi, yangilangan, o'zgarmagan va xato ekani ko'rinadi. Ko'rsatkichlar shu zahoti qayta hisoblanadi.

| Holat | Ma'nosi |
|---|---|
| Turi tanlanmagan (`uploaded`) | Fayl qabul qilindi, turini siz tanlaysiz |
| Ustunlar kutilmoqda (`needs_mapping`) | Ustaning savollariga javob kerak |
| Ishlanmoqda (`running`) | Import ketyapti yoki navbatda turibdi |
| Tugadi (`done`) | Ma'lumot bazada |
| Chiqmadi (`failed`) | Bazadagi ma'lumot o'zgarmadi, sababi yonida yozilgan |

### Qayta yuklash xavfsiz

- **Aynan o'sha fayl** ikkinchi marta import qilinmaydi: panel avvalgi natijani ko'rsatadi. Baribir kerak bo'lsa, «qayta yuklash» tanlanadi.
- **Yangilangan fayl** dublikat yaratmaydi. Har qator o'z kaliti bo'yicha topiladi: yangisi qo'shiladi, o'zgargani yangilanadi, o'zgarmagani o'tkazib yuboriladi.
- **Xato qator** importni to'xtatmaydi. U hisobotga tushadi, qolganlari yuklanadi.
- **Import yo to'liq bajariladi, yo umuman bajarilmaydi.** O'rtada xato chiqsa yoki server o'chib qolsa, baza avvalgi holatida qoladi. Bunda faylni qaytadan yuklang.
- **Adashib tanlangan ustun** tuzatilsa, uning izi ham ketadi: [Noto'g'ri javobni tuzatish](#notogri-javobni-tuzatish).

### Ma'lumot qachon eskiradi

Har manbaning muddati «Sozlamalar → Imtihon va ma'lumot eskirishi» sahifasida turadi. Panel yuklangan kunni emas, **fayl ichidagi oxirgi kunni** hisoblaydi: o'tgan haftalik eksport bugun yuklansa ham, eski sanaladi. «Import» sahifasida ikkala kun yonma-yon yoziladi: «yuklangan 29-dekabr, ma'lumot 20-dekabrgacha».

| Manba | Qaysi kun olinadi |
|---|---|
| Lidlar (Telegram) | Oxirgi xabar kuni |
| Davomat | Soat yozilgan oxirgi dars kuni |
| Reklama sarfi | Fayldagi oxirgi kun |
| Vaucher ro'yxati | Yuklangan kun. Oxirgi ariza sanasi faqat ko'rsatiladi: bir hafta yangi ariza bo'lmasligi mumkin |
| «Kursga yozilganlar» | Yuklangan kun, chunki jadvalda sana yo'q |

Bu qoidadan oldin yuklangan fayllarning oxirgi kuni yozib qo'yilmagan, ular yuklangan kuni bo'yicha sanaladi.

### Qanday fayllar bo'ladi

| Talab | Qiymati |
|---|---|
| Turlari | Excel (`.xlsx`) va CSV; Telegram uchun JSON |
| CSV yozuvi | UTF-8, UTF-16 yoki eski kirill Windows (cp1251); ajratgich — vergul, nuqtali vergul yoki tab, panel o'zi topadi. Kirill yozuvli ro'yxatni Excel'da «CSV UTF-8» qilib saqlang: oddiy «CSV»da қ, ғ, ҳ harflari «?»ga aylanadi va bunday fayl qaytariladi |
| Fayl hajmi | 200 MB gacha (`MAX_UPLOAD_MB`) |
| Qatorlar | bitta varaqda 200 000 gacha |
| Ustunlar | birinchi 512 tasi |
| Sarlavha | varaqning birinchi 60 qatori ichida |

Eski `.xls`, `.ods` va parol qo'yilgan fayl ochilmaydi. Uni Excel'da ochib, «Saqlash turi: Excel Workbook (.xlsx)» bilan parolsiz qayta saqlang.

### Sarlavha qatori

Panel sarlavhani o'zi topadi. Unga jadval nomi, birlashtirilgan kataklar, bo'sh qatorlar, sarlavha ostidagi «1, 2, 3…» raqamlari va ikki qatorli sarlavha xalaqit bermaydi. Bitta «F.I.Sh.» yozuvi familiya, ism va otasining ismi turgan uch ustun ustida bo'lishi ham mumkin. Lotin, kirill, ruscha va inglizcha nomlar tushuniladi.

Bitta varaqda bitta jadval bo'lsin. Pastroqda ustunlari boshqa yana bir jadval boshlansa, fayl qaytariladi: aks holda uning ma'lumoti birinchi jadvalning ustunlariga yozilib ketardi. Davomatda esa bir varaqda bir nechta guruhning jadvali ketma-ket turishi mumkin, har biri o'z kunlari bilan o'qiladi.

Bir nechta qatorga cho'zilgan birlashtirilgan katakning qiymati shu qatorlarning hammasiga tegishli.

Faylda bir nechta varaq bo'lsa, hammasi ko'riladi. Kerakli ustunlari topilmagan varaq o'qilmaydi va natijada nomi bilan aytiladi.

### Nimalar o'qilmaydi

- **Pasport, JShShIR, STIR, tug'ilgan sana** va shunga o'xshash ustunlar. Ular hatto ustada ham ko'rinmaydi. Pasport raqami va JShShIR boshqa nom ostida tursa ham, ko'rinishidan taniladi. Tug'ilgan sana ham: ko'p katagida 15 yildan uzoq sana turgan ustun o'qilmaydi. Faqat yil yozilgan bo'lsa (`1998`), sarlavhasida «yil» so'zi bor ustun shunday tekshiriladi.
- Yashirilgan ustun va varaqlar, sarlavhasi bo'sh ustunlar.
- «Jami», «Itogo» kabi yakun qatorlari, bo'sh qatorlar, takrorlangan sarlavhalar.
- Formulalar: panel ularni hisoblamaydi, faylda saqlangan tayyor natijani oladi.

Excel'da filtr bilan yashirilgan **qatorlar** o'qiladi: filtr qo'yilgan faylni ham bemalol yuklayvering.

### Shaxsiy ma'lumot

Yuklangan fayl serverda tasodifiy nom bilan turadi va import tugashi bilan (muvaffaqiyatli bo'lsa ham, bo'lmasa ham) o'chiriladi. Usta javobini kutayotgan fayl bir hafta saqlanadi, keyin o'chiriladi. Asl fayllar saqlanib qolsin desangiz, `KEEP_UPLOADS=true` qo'yiladi — tavsiya etilmaydi.

Xatolar hisobotida qator raqami va muammo turi yoziladi, ism yoki telefon yozilmaydi. Kim qachon nima yuklagani audit jurnalida qoladi.

## Ustunlarni moslash ustasi

Usta bitta savol beradi: faylning qaysi ustuni panelning qaysi maydoniga to'g'ri keladi? Panel javobni oldindan taklif qiladi, siz tekshirib tasdiqlaysiz.

**Taklif qayerdan olinadi:** avval ustun nomi, nomlar teng kelsa — ustun ostidagi qiymatlar solishtiriladi. Masalan, ikkita «Telefon» ustunidan ichida haqiqiy raqam bori tanlanadi. Har ustun yonida bir nechta namuna qiymat turadi.

**Usta qachon ochiladi:**

| Vaziyat | Nima bo'ladi |
|---|---|
| Shu ustunli fayl birinchi marta kelgan | Usta ochiladi |
| Ustunlar avvalgidek, tartibi boshqacha bo'lsa ham | Usta ochilmaydi, saqlangan javob ishlaydi |
| Ustun qo'shilgan, olib tashlangan yoki nomi o'zgargan | Usta ochiladi, avvalgi javoblar tayyor turadi |
| Davomat faylida kunlar o'zgargan (har oy yangi sanalar) | Usta ochilmaydi: kun ustunlari hisobga olinmaydi |
| Holat ustunida yangi matn paydo bo'lgan | Usta ochiladi, yangi matn belgilangan bo'ladi |
| Saqlangan javob bilan oxirgi safar hamma qator xato chiqqan | Usta ochiladi: o'sha javob yana ishlatilsa, fayl yana qaytardi |

**Holat matnlari.** Vaucher tizimidagi «Ўқишни тугатган» kabi yozuvlar panel kodlariga moslanadi. Har matn uchun bir marta javob berasiz, lotin yoki kirillda, katta yoki kichik harfda yozilgani farq qilmaydi. Javobsiz qolgan matn keyingi yuklashda yana so'raladi.

### Noto'g'ri javobni tuzatish

Natija sahifasidagi «Ustunlarni qayta moslash» tugmasini bosing yoki shu faylni qaytadan yuklab, shu tugmani tanlang. Usta avvalgi javob bilan ochiladi, tuzatib tasdiqlaysiz. Yangi javob keyingi fayllarga ham o'tadi.

Aynan shu fayl qayta o'qilganda avvalgi xato o'qishning izi qolmaydi:

| Avval nima bo'lgan | Tuzatgandan keyin |
|---|---|
| Noto'g'ri ustundan odamlar qo'shilgan | Ular hisobdan chiqadi (`taken_back`) |
| Noto'g'ri ustundan reklama qatori yoki davomat kuni qo'shilgan | O'chiriladi, aks holda pul yoki soat ikki marta sanalardi |
| Shu qator boshqa faylda ham kelgan | Qoladi: boshqa import tasdiqlagan narsa olib tashlanmaydi |
| Eslab qolingan noto'g'ri javob bilan yana bir nechta fayl o'qilgan | Har birini tuzating. Faylning faqat oxirgi o'qilishi hisobga olinadi: hammasi tuzatilgach, ortiqcha qator qolmaydi |
| Noto'g'ri ustun yangi guruh ochgan | Guruhda hech kim va hech qanday dars bo'lmasa, o'chiriladi |
| «Ha, to'liq ro'yxat» adashib tanlangan, odamlar hisobdan chiqqan | «Yo'q, faqat bir qismi» deb javob berilsa, ular qaytadi (`brought_back`) |

**Cheklovlar:**

- «Aynan shu fayl» — bir baytigacha o'sha fayl. Excel'da ochib qayta saqlangani boshqa fayl sanaladi. Unda ortiqcha odamlar faqat «Ha, to'liq ro'yxat» javobi bilan hisobdan chiqadi.
- Fayl turi adashib tanlangan bo'lsa (masalan, vaucher ro'yxati «Kursga yozilganlar» deb yuklangan), o'sha turda kirgan qatorlar o'zi chiqmaydi. O'sha turning to'liq ro'yxatini qayta yuklang.
- Boshqa fayldan kelgan odamning ma'lumotini noto'g'ri ustun almashtirib qo'ygan bo'lsa, tuzatilgan o'qish uni qayta yozadi. Tuzatilgan javobda bunday ustun umuman bo'lmasa, almashgan qiymat qoladi.
- Davomatda «Ha» adashib tanlanib, boshqa fayldan kelgan kunlar o'chgan bo'lsa, «Yo'q» deb tuzatish ularni qaytarmaydi. O'sha avvalgi davomat faylini «Baribir qayta yuklash» bilan yuklang.
- Telegram eksportida ustun tanlanmaydi, shuning uchun unda bunday xato bo'lmaydi.

### «Bu to'liq ro'yxatmi?»

Ayrim fayllarda shu savol ham bor:

- **Ha** (odatda shunday) — fayl ro'yxatning hammasi. Unda yo'q odamlar «ro'yxatda yo'q» deb belgilanadi va hisobdan chiqadi. Ular o'chirilmaydi: keyingi faylda yana ko'rinsa, qaytadi.
- **Yo'q** — faylda faqat bir qismi bor. Panel yangilarini qo'shadi va o'zgarganlarini yangilaydi, qolganlariga tegmaydi.

Javob eslab qolinadi. «Ha» deb turib, keyin bir qismi (masalan, bitta tuman) yuklansa, panel buni sezadi: bazadagilarning beshdan biridan ko'pi (va kamida 6 kishi) faylda bo'lmasa, import to'xtab, savol qayta beriladi. Ustadagi javob buning o'rnini bosmaydi: nechta odam yetishmasligi shundagina ma'lum bo'ladi. Javob berilguncha bazada hech narsa o'zgarmaydi.

«Yo'q» ham eslab qolinadi, lekin keyingi fayllarda panel hech narsa sezmaydi: ro'yxatdan chiqqan odamlar jimgina hisobda qolaveradi. Shuning uchun natija sahifasida fayl qanday o'qilgani, bazadagi necha kishi unda yo'qligi va «Javobni o'zgartirish» tugmasi turadi.

## Kursga yozilganlar

Markaz qo'lda yuritadigan Google Sheets jadvali.

**Faylni olish:** jadvalda «Файл → Скачать → Microsoft Excel (.xlsx)» (inglizcha: File → Download). Shunda hamma varaqlar bitta faylda keladi. CSV da faqat ochiq turgan varaq bo'ladi.

| Maydon | Ustun nomi (misollar) | Majburiymi |
|---|---|---|
| F.I.Sh. | F.I.Sh., Ф.И.О., Ism familiya | ha |
| Telefon | Telefon, Telefon raqami, Тел. | yo'q |
| Kurs | Tanlagan kursi, Kurs, Yo'nalish | yo'q |
| Izoh | Vaucher bo'yicha izoh, Izoh, Примечание | yo'q |

Namuna (o'ylab topilgan):

| № | F.I.Sh. | Telefon raqami | Tanlagan kursi | Vaucher bo'yicha izoh |
|---|---|---|---|---|
| 1 | Karimova Dilnoza Alisher qizi | +998 00 111-11-11 | Massaj | vaucher olgan |
| 2 | Aliyev Vali | 00 222 22 22, 00 333 33 33 | kompyuter va massaj | |

### Qatorlar qanday o'qiladi

- Yozuvning asli saqlanadi, yoniga tozalangani qo'yiladi: ism lotinda, telefon `+998…` ko'rinishida, kurs lug'atdagi nomi bilan.
- Bitta katakda bir nechta telefon yoki kurs bo'lishi mumkin. Birinchi kurs asosiy, qolganlari qo'shimcha.
- Ism ham, telefon ham yo'q qator — xato, u olinmaydi.
- Telefon noto'g'ri yozilgan bo'lsa, odam baribir yuklanadi, qator hisobotda ko'rsatiladi. Excel `001234567` kabi raqam boshidagi nollarni olib tashlashi mumkin: telefon ustunini «Matn» ko'rinishida saqlang.
- Lug'atda yo'q kurs «tanilmadi» bo'lib qoladi. Uni «Sozlamalar → Tanilmaganlar» bo'limida kursga biriktiring: panel bazadagi hamma qatorni o'zi qayta hisoblaydi, faylni qayta yuklash shart emas.

### Qatorning kaliti

Qator **ism, birinchi telefon va kurs** bo'yicha tanib olinadi.

| Jadvalda nima o'zgardi | Panelda nima bo'ladi |
|---|---|
| Izoh yoki ismning yozilishi («qizi» → «kizi», kirill → lotin) | Qator yangilanadi |
| Qator boshqa joyga ko'chdi | O'zgarmagan sanaladi, yangi o'rni saqlanadi |
| Bir odam shu kursga ikki marta yozilgan | Bitta qator qoladi; birinchisida izoh bo'lmasa, ikkinchisidan olinadi |
| Odam boshqa kursga ham yozildi | Alohida qator |
| Telefon yoki kurs boshqasiga almashtirildi | Yangi qator; eskisi to'liq ro'yxatda hisobdan chiqadi |
| Qator o'chirildi | To'liq ro'yxatda hisobdan chiqadi, bazada qoladi |

### Bir nechta varaq

- Har oy uchun alohida varaq ochilgan bo'lsa, hammasi o'qiladi. Ustun nomlari varaqlarda biroz farq qilsa ham bo'ladi («Telefon» va «Tel.»).
- Kurs ustuni yo'q varaq (masalan, xodimlar ro'yxati) o'qilmaydi.
- Varaqni o'qib bo'lmasa (masalan, sarlavhasi o'chib ketgan), undagi odamlar hisobdan chiqarilmaydi.
- CSV da bitta varaq bo'ladi, shuning uchun u Excel fayldan kelgan boshqa varaqlardagi odamlarga tegmaydi.

O'qilgan va o'qilmagan varaqlar nomi natijada aytiladi.

### Natijadagi qo'shimcha sonlar

| Kalit (`summary`) | Ma'nosi |
|---|---|
| `sheets`, `skipped_sheets` | O'qilgan va o'qilmagan varaqlar |
| `repeated_rows` | Faylda takror yozilgan odamlar |
| `invalid_phones` | Telefoni noto'g'ri qatorlar |
| `unknown_courses` | Kursi (yoki kurslaridan biri) lug'atda topilmagan qatorlar |
| `is_part` | Fayl qanday o'qildi: `true` — ro'yxatning bir qismi, `false` — to'liq ro'yxat |
| `left_out` | To'liq ro'yxatda yo'qligi uchun hisobdan chiqqanlar |
| `not_in_file` | Faylda yo'q, lekin u ro'yxatning bir qismi deb o'qilgani uchun hisobda qolganlar |
| `taken_back` | Shu fayl avval noto'g'ri ustun bilan o'qilganda kirgan va endi hisobdan chiqqan qatorlar |
| `brought_back` | Shu fayl avval to'liq ro'yxat deb o'qilganda chiqib ketgan va endi qaytgan odamlar |

Oxirgi ikkitasi [xato tuzatilganda](#notogri-javobni-tuzatish)gina bo'ladi.

## Vaucher ro'yxati

Xodim vaucher tizimidan yuklab oladigan Excel: «Касб-ҳунарга ўқитиш ваучерлари (Фуқаролар аризалари)». Har qator — bitta ariza. Bir odam ikki marta ariza bergan bo'lsa, panelda ham ikki qatorda turadi.

Haqiqiy faylning ustun nomlari hali ma'lum emas, shuning uchun birinchi yuklashda usta ochiladi. Panel quyidagi nomlarni kirill, lotin va rus tilida o'zi taniydi:

| Maydon | Ustun nomi (misollar) | Nimaga kerak | Majburiymi |
|---|---|---|---|
| F.I.Sh. | Фуқаронинг Ф.И.Ш., Ф.И.О. гражданина | lidlar bilan solishtirish | ha |
| Familiya, otasining ismi | Фамилияси, Отасининг исми, Отчество | faqat ism uch ustunga bo'lingan bo'lsa; bunda F.I.Sh. o'rniga «Исми» tanlanadi | yo'q |
| Ariza raqami | Ариза рақами, № заявления | qatorni keyingi faylda tanish | yo'q |
| Telefon | Телефон рақами, Контактный телефон | Q2 qoidasi | yo'q |
| Tuman | Туман (шаҳар), Район | tuman kesimi, tabel | yo'q |
| Ta'lim muassasasi | Таълим муассасаси, Ўқув маркази | bizning fuqarolarni ajratish | yo'q |
| Yo'nalish | Йўналиш, Касб номи, Направление | kurs, Q3 qoidasi | yo'q |
| Holat | Ҳолати, Статус | voronka: o'qiyapti, tugatgan | yo'q |
| Qo'shilgan sana | Тизимга қўшилган сана, Ариза санаси | Q2 qoidasi | yo'q |
| Vaucher berilgan sana | Ваучер берилган сана, Дата выдачи | Q3 qoidasi | yo'q |
| Guruh | Гуруҳ рақами, Номер группы | guruhlar va davomat | yo'q |

Pasport, JShShIR va tug'ilgan sana ustunlari o'qilmaydi va ustada ko'rinmaydi. JShShIR boshqa nom ostida tursa ham, raqamning ko'rinishidan taniladi.

Namuna (o'ylab topilgan):

| Т/р | Ариза рақами | Фуқаронинг Ф.И.Ш. | Туман (шаҳар) | Таълим муассасаси | Йўналиш | Ҳолати | Тизимга қўшилган сана |
|---|---|---|---|---|---|---|---|
| 1 | S-00001 | Каримова Дилноза Алишер қизи | Яшнобод тумани | Тошкент таълим академияси | Массаж | Ўқимоқда | 01.10.2026 |
| 2 | S-00002 | Алиев Вали Анвар ўғли | Қибрай тумани | «Намуна касб маркази» НТМ | Тикувчилик | Янги ариза | 02.10.2026 |

### Holat matnlari

Panel har matnga kod taklif qiladi, siz tasdiqlaysiz.

| Kod | Matn misollari |
|---|---|
| `ariza` | Янги ариза, Кўриб чиқилмоқда, На рассмотрении |
| `berilgan` | Ваучер берилган, Тасдиқланган, Ваучер выдан |
| `oqiyapti` | Ўқимоқда, Ўқишни бошлаган, Обучается |
| `tugatgan` | Ўқишни тугатган, Сертификат берилган, Завершил обучение |
| `rad_etilgan` | Рад этилган, Бекор қилинган, Отказано |
| `boshqa` | Ўқишдан четлаштирилган, Тугатмаган, Муддати ўтган |

Kod berilmagan matn yo'qolmaydi: qator holatsiz yuklanadi va keyingi safar yana so'raladi. Bir nechta qatorda uchragan matn natijada ham aytiladi. Bir marta uchragani aytilmaydi: u holat emas, biror odam haqidagi izoh bo'lishi mumkin.

### Qator qanday taniladi

Ariza raqami bo'lsa — shu raqam bo'yicha. Bo'lmasa — F.I.Sh. (otasining ismi bilan), yo'nalish, muassasa va qo'shilgan sana bo'yicha.

| Faylda nima bo'ldi | Panelda nima bo'ladi |
|---|---|
| Holat, telefon, tuman, vaucher sanasi yoki guruh o'zgardi | Qator yangilanadi |
| Ism, yo'nalish yoki qo'shilgan sana tuzatildi | Ariza raqami bo'lsa, qator yangilanadi. Bo'lmasa, yangi qator ochiladi, eskisi to'liq ro'yxatda hisobdan chiqadi. Faqat sanasi tuzatilgan, guruhi esa o'sha bo'lsa, qator yangilanadi |
| Bitta ariza ikki marta yozilgan | Bitta qator qoladi, holati ilgarilagani: «Рад этилган» emas, «Ўқимоқда» |
| Ariza raqami ustuni endi paydo bo'ldi | Odamlar tanib olinadi, takrorlanmaydi |
| Biror ustun bu faylda yo'q | Avvalgi ma'lumot o'zgarmaydi |
| Qator yo'qoldi | To'liq ro'yxatda hisobdan chiqadi, bazada qoladi |

Adashib ariza raqami o'rniga «Т/р» tanlansa yoki bitta raqam turli arizalarda uchrasa, u kalit bo'lmaydi va saqlanmaydi. Aks holda keyingi faylda bir odamning ma'lumoti boshqasiga yozilib ketardi.

Ismdan boshqa hech narsasi yo'q qator ariza deb olinmaydi (`only_name`): jadval ostidagi «Mas'ul xodim: …» kabi yozuv shunday ko'rinadi. Ismdan tashqari 3 tadan kam ustun tanlangan bo'lsa, bu qoida ishlamaydi: telefoni yozilmagan odam tushib qolardi.

### Bizning fuqarolar va guruhlar

- Muassasa matnida markazimiz nomi yoki uning boshqa yozilishi (`organizations` lug'ati) uchrasa, fuqaro bizniki. Muassasa ustuni bo'lmasa, hamma qator bizniki deb olinadi va bu natijada aytiladi.
- Faylda uchragan yangi guruh ochiladi, lekin faqat o'z fuqarolarimiz uchun: «1-guruh» har bir markazda bor. Markazning o'zida guruh raqami takrorlanmasligi kerak. «MAS-01» va «МАС-01» — bitta guruh.
- Guruh katagi bo'sh bo'lsa, fuqaro guruhdan chiqadi. Shu guruhda davomati bo'lsa, qoladi. «—», «0», «yo'q», «guruhsiz», «biriktirilmagan» kabi yozuv ham bo'sh katak sanaladi.

### Davomat bilan bog'lanishi

Vaucher ro'yxati va davomatni qaysi tartibda yuklash farq qilmaydi. Davomatdan ma'lum o'quvchi ro'yxatda topilsa, yangi qator ochilmaydi: o'sha qator to'ldiriladi, soatlari saqlanadi. Buning uchun familiya va ismi bir xil, yana guruhi, otasining ismi yoki kursi ham mos bo'lishi kerak. Bir nechta odam mos kelsa, panel taxmin qilmaydi va ularni qo'shmaydi.

Kimligini aniqlab bo'lmagani uchun ikki qator bo'lib qolgan o'quvchi keyingi ro'yxatda ma'lumot yetarli bo'lsa, bitta qatorga birlashadi, soatlari saqlanadi.

Faqat davomatdan ma'lum, ro'yxatda hali uchramagan o'quvchi hisobdan chiqarilmaydi.

### To'liq bo'lmagan fayl

Tizimda bitta tuman yoki holat bo'yicha filtrlab olingan fayl — to'liq ro'yxat emas. Bunday faylda ko'p odam yetishmasa, panel «Bu to'liq ro'yxatmi?» deb qayta so'raydi: «Yo'q» deb javob bering. Shundan keyin to'liq faylni yuklaganda «ustunlarni qayta moslash»ni tanlab, javobni «Ha»ga qaytaring.

Adashib yuklab qo'ygan bo'lsangiz, to'liq ro'yxatni qayta yuklang, hammasi joyiga qaytadi.

### Natijadagi qo'shimcha sonlar

`sheets`, `skipped_sheets`, `repeated_rows`, `invalid_phones`, `is_part`, `left_out`, `not_in_file`, `taken_back` va `brought_back` ma'nosi [Kursga yozilganlar](#natijadagi-qoshimcha-sonlar)dagidek.

| Kalit (`summary`) | Ma'nosi |
|---|---|
| `ours` | Bizning fuqarolar. 0 bo'lsa, markaz nomi faylda boshqacha yozilgan |
| `all_ours` | Muassasa ustuni yo'q, hamma qator bizniki deb olindi |
| `joined` | Bazadagi eski qatoriga ulangan fuqarolar, masalan davomatdan ma'lum bo'lganlar |
| `new_groups` | Yangi ochilgan guruhlar |
| `left_out_with_hours` | Hisobdan chiqqanlardan davomati borlari. Ismi, familiyasi yoki ariza sanasi tuzatilgan bo'lsa, soatlar eski qatorda qolgan: davomat faylini qayta yuklang, soatlar yangi qatorga o'tadi |
| `last_day` | Eng oxirgi «Qo'shilgan sana» |
| `unused_numbers` | Ariza raqami kalitga yaramagan qatorlar |
| `invalid_dates` | Noto'g'ri yozilgan sanalar |
| `unknown_courses`, `unknown_districts` | Yo'nalishi yoki tumani lug'atda yo'q bizning fuqarolar |
| `unknown_statuses`, `unknown_status_texts` | Holatiga kod berilmagan qatorlar soni va kamida ikki qatorda uchragan matnlar (ko'pi bilan 20 ta) |

## Davomat va guruhlar

Vaucher tizimidagi guruhlar va o'quvchilar qatnashgan soatlar. Imtihonga qo'yilmaydiganlar ro'yxati va oylik tabel shundan chiqadi.

Haqiqiy faylning ko'rinishi hali ma'lum emas ([SAVOLLAR.md](../SAVOLLAR.md), 2-savol). Panel uch xil varaqni tushunadi. Ular bitta faylda birga turishi, har oy alohida varaqda bo'lishi mumkin. Namunalardagi odamlar o'ylab topilgan.

**1. Jurnal** — har o'quvchiga bitta qator, har dars kuniga bitta ustun:

| T/r | Guruh raqami | F.I.Sh. | 01.12.2026 | 02.12.2026 | 03.12.2026 | Jami soat |
|---|---|---|---|---|---|---|
| 1 | MAS-01 | Karimova Dilnoza Alisher qizi | 4 | 4 | | 8 |
| 2 | MAS-01 | Aliyev Vali Anvar o'g'li | + | й | | 4 |

**2. Ro'yxat** — o'quvchining har bir kuni alohida qatorda:

| Guruh | F.I.Sh. | Sana | Soat |
|---|---|---|---|
| MAS-01 | Karimova Dilnoza Alisher qizi | 01.12.2026 | 4 |

**3. Guruhlar** — bo'lmasa ham bo'ladi:

| Guruh raqami | Yo'nalish | Boshlangan sana | Tugash sanasi | Rejadagi soat | O'tilgan soat |
|---|---|---|---|---|---|
| MAS-01 | Massaj | 13.11.2026 | 24.12.2026 | 120 | 112 |

| Maydon | Ustun nomi (misollar) | Qaysi varaqda kerak |
|---|---|---|
| Guruh | Guruh raqami, Гуруҳ, Номер группы | hammasida, majburiy |
| F.I.Sh. | F.I.Sh., Ўқувчи, ФИО слушателя. «O'qituvchi F.I.Sh.» ustuni bunga taklif qilinmaydi | 1 va 2 |
| Familiya, otasining ismi | Фамилия, Отасининг исми, Отчество | ism uch ustunga bo'lingan bo'lsa; bunda F.I.Sh. o'rniga «Ismi» tanlanadi |
| Ariza raqami | Ариза рақами, Номер заявки | 1 va 2, ixtiyoriy |
| Kun | Sana, Dars sanasi, Дата занятия | 2 |
| Soat | Soat, Qatnashgan soati, Davomat, Часы | 2 |
| Yo'nalish | Йўналиш, Kasb nomi, Профессия | 3; 1 va 2 da ham bo'lishi mumkin |
| Sanalar, rejadagi va o'tilgan soat | yuqoridagidek, Дата начала, Проведено часов | 3 |

Guruh ustuni bo'lmasa, usta «Guruh» uchun yana ikki joyni taklif qiladi:

- **Jadval ustidagi yozuv** — «Guruh: MAS-01», «MAS-01 guruhi», «Группа № 5». O'quvchilar orasida alohida qatorda tursa ham bo'ladi: undan pastdagilar shu guruhniki.
- **Varaq nomi** — har guruh o'z varag'ida bo'lsa. Oy va yil olib tashlanadi: «MAS-01 noyabr» va «MAS-01 dekabr» — bitta guruh.

Guruh hech qayerda yozilmagan bo'lsa, fayl olinmaydi. Ustun bor-u, katak bo'sh bo'lsa (birlashtirilmagan bo'lsa), shu qator xatoga tushadi.

### Kun ustunlari

- Sana to'liq (`01.12.2026`), yilsiz (`01.12`, `1-dekabr`) yoki faqat kun raqami (`1`, `2`, `3`) bo'lishi mumkin. Yonidagi hafta kuni xalaqit bermaydi.
- Faqat kun raqami bo'lsa, oyni varaq nomiga, jadval tepasiga yoki kunlar ustiga yozing: «12.2026», «Dekabr 2026» yoki «Dekabr». Bitta oy ichidagi davr ham bo'ladi: «01.12.2026 – 31.12.2026». Yil yozilmasa, o'tgan eng yaqin shu oy olinadi.
- Oy yozilmagan yoki ikki joyda ikki xil yozilgan bo'lsa, varaq o'qilmaydi.
- Hali kelmagan kunlar olinmaydi.
- **Kun ustunlarini yashirmang.** Yashirin ustun o'qilmaydi, undagi soatlar bazaga tushmaydi. Panel buni sezsa, ogohlantiradi va shu varaqda ko'rinmagan kunlarning eski soatlarini saqlab qoladi.

### Katakdagi yozuv

| Katakda | Ma'nosi |
|---|---|
| Son: `4`, `2,5`, `4 soat`, `3:30` | Shuncha soat qatnashgan |
| `+`, `keldi`, `bor`, `✓` | Qatnashgan. Bir dars necha soatligini usta so'raydi (odatda 4) |
| `0`, `-`, `й`, `н`, `yo'q`, `kelmadi` | Dars bo'lgan, o'quvchi kelmagan: 0 soat |
| Bo'sh | O'sha kuni dars bo'lmagan |
| Boshqa yozuv (`к`, `kasal`, `?`), 12 dan katta son | Xato: katak olinmaydi, bazada soat bo'lsa, o'zgarmaydi. «К» jurnallarda «касал» degani, «келди» emas |

Bir kunda ikki dars bo'lsa (ikki ustun, ikki qator yoki ikki varaq), soatlar qo'shiladi. Bir xil kunlar ikki varaqda uchrasa, panel ogohlantiradi (`same_days_twice`). Varaqning aynan nusxasi (o'quvchilari, kunlari va soatlari bir xil), masalan «Dekabr (2)», ikkinchi marta qo'shilmaydi (`sheet_copied`). Nomlari ikki fanni aytsa («Nazariya», «Amaliyot»), bu nusxa emas, soatlar qo'shiladi.

Jadvalda faqat kelmaganlar belgilanib, qolgan kataklar bo'sh qolgan bo'lsa, bironta ham soat chiqmaydi: bo'sh katak «dars bo'lmagan» degani. Panel buni sezib, ogohlantiradi (`only_absences`). Kelganlarga «+» yoki soat yozing.

«Jami» qatorlari, hafta kunlari va jadval ostidagi imzolar o'quvchi deb olinmaydi.

### O'quvchi qanday topiladi

1. Ariza raqami ustuni bo'lsa — shu raqam bo'yicha. Bazada bu raqam ismi umuman boshqa odamniki bo'lsa, qator olinmaydi (`number_of_another`): raqamlar bir qatorga siljib ketsa, hamma qo'shnisining soatini olardi.
2. Shu guruhdagi shu ismli fuqaro. Otasining ismi ikki joyda ham yozilgan bo'lsa, u ham mos kelishi kerak.
3. Guruhda bo'lmasa — shu kursdagi shu ismli fuqaro. Kurs noma'lum yoki odam boshqa guruhda bo'lsa, otasining ismi bir xil bo'lishi shart.
4. Hech kim topilmasa, o'quvchi bazaga qo'shiladi. Vaucher ro'yxati keyin yuklansa, o'sha qator to'ldiriladi.

Ism qisqartirilgan bo'lsa (`Karimova D.A.`), qator olinmaydi: bir guruhdagi ikki Karimova bitta odam bo'lib qolardi.

Bir nechta odam mos kelsa, panel taxmin qilmaydi, qator xatoga tushadi. Faylda ariza raqami ustuni bo'lsa, bunday odamlar ham ajraladi.

Ikki holatda o'quvchi qo'shiladi, lekin panel ogohlantiradi:

- Guruhda ismi bitta harfga farq qiladigan boshqa o'quvchi bor (`similar_student`). Bitta odam bo'lsa, faylda ismini bir xil yozing.
- Shu ismli odam vaucher ro'yxatida bor, lekin kurs noma'lum bo'lgani uchun bitta odam ekani isbotlanmadi (`maybe_doubled`). U ikki marta sanaladi. Faylga guruhning yo'nalishini qo'shib, davomatni, keyin vaucher ro'yxatini qayta yuklang.

Guruhini almashtirgan o'quvchi oxirgi darsi bo'lgan guruhda ko'rinadi, eski soatlari eski guruhida qoladi.

### Tuzatilgan fayl

Fayl o'zidagi guruhlar va oylar bo'yicha bazadagi davomatni almashtiradi:

| Faylda nima o'zgardi | Panelda nima bo'ladi |
|---|---|
| Soat tuzatildi | Yangilanadi |
| Kun ustuni olib tashlandi yoki bo'shatildi | O'sha kungi soatlar o'chadi. Aks holda jami soat ko'p chiqib, o'quvchi imtihonga adashib qo'yilardi |
| O'quvchining qatori olib tashlandi | Shu oylardagi soatlari o'chadi; boshqa darsi qolmasa, guruhdan chiqadi |
| Ism tuzatildi | Soatlar to'g'ri ismga o'tadi, eskisi hisobdan chiqadi |
| Guruh yoki guruhning shu oyi faylda yo'q | O'zgarmaydi |
| Qatorda xato bor | Shu ismli o'quvchining bazadagi soatlari qoladi |

**«Bu to'liq ro'yxatmi?»** Davomatda bu savol shuni bildiradi: faylda shu guruhlarning shu oylardagi hamma darslari bormi?

- **Ha** — jadvaldagi hamma qoida ishlaydi.
- **Yo'q** — faylda bir hafta yoki o'quvchilarning bir qismi bor. Panel fayldagi kunlarni yozadi, unda yo'q kun va o'quvchilarga tegmaydi.

Eng qulayi — har safar oy boshidan bugungacha bo'lgan davrni yuklab, «Ha» deb javob berish. «Ha» turganda bir haftalik fayl yuklansa, panel ko'p yozuv o'chishini sezadi va savolni qayta beradi (`looks_partial`). Bu yerda `stored` va `missing` odamlarni emas, kunlik yozuvlarni sanaydi: bir o'quvchining bir kuni — bitta yozuv.

### Guruhning o'tilgan soati

- Faylda «O'tilgan soat» yozilgan bo'lsa, o'sha olinadi. Yozilmagan yoki 0 bo'lsa, panel hisoblaydi: har dars kunidagi eng ko'p qatnashilgan soat qo'shib chiqiladi. Masalan, 1-dekabrda bir o'quvchi 4 soat, boshqasi 2 soat, 2-dekabrda ikkalasi 3 soatdan o'tirgan bo'lsa, o'tilgan soat 4 + 3 = 7.
- Rejadagi soat yozilmagan bo'lsa, 120 deb olinadi.
- O'tilgan soat rejadan oshsa ham qirqilmaydi. «124 / 120» faylda ortiqcha kun borligini bildiradi.

### Davomat natijasidagi sonlar

`sheets` va `skipped_sheets` ma'nosi [Kursga yozilganlar](#natijadagi-qoshimcha-sonlar)dagidek.

| Kalit (`summary`) | Ma'nosi |
|---|---|
| `groups`, `new_groups` | Fayldagi guruhlar; shundan yangi ochilganlari |
| `unknown_courses` | Yo'nalishi lug'atda topilmagan guruhlar |
| `students`, `new_students` | Fayldagi o'quvchilar; shundan bazada topilmay, yangi qo'shilganlari |
| `maybe_doubled` | Yangi qo'shilganlardan ismi vaucher ro'yxatida ham borlari: bitta odam ikki marta sanalayotgan bo'lishi mumkin |
| `not_in_list` | Vaucher ro'yxatida endi yo'q o'quvchilar. Soatlari saqlanadi, lekin ular guruhda ko'rinmaydi |
| `days_new`, `days_updated`, `days_removed` | Qo'shilgan, o'zgargan va o'chgan kunlik yozuvlar |
| `is_part` | Fayl qanday o'qildi: `true` — davomatning bir qismi, `false` — shu oylarning hamma darslari |
| `left_out` | Faylda endi yo'qligi uchun guruhdan chiqqan o'quvchilar |
| `last_day` | Soat yozilgan oxirgi dars kuni |

### Davomatdagi xatolar

| Kod | Ma'nosi | Nima olinmadi |
|---|---|---|
| `no_group` | Guruh raqami yo'q | qator |
| `no_name` | Ism yo'q yoki uni o'qib bo'lmaydi | qator |
| `student_ambiguous` | Shu ismli bir nechta odam bor, qaysi biri ekani noma'lum | qator |
| `student_repeated` | O'quvchi shu varaqda yana bir marta yoki boshqacha yozilgan | qator; birinchisi olinadi |
| `name_shortened` | Ism qisqartirilgan: `Karimova D.A.` | qator |
| `number_of_another` | Ariza raqami bazada boshqa odamniki: ismlar umuman o'xshamaydi | qator |
| `similar_student` | Guruhda ismi juda o'xshash boshqa o'quvchi bor | hammasi olindi |
| `days_missing` | Varaqda kunlar yo'q, faqat jami soatlar yozilgan | varaq |
| `hours_invalid` `{day}` | Yozuv soatga o'xshamaydi yoki bir kunda 12 soatdan oshgan | katak |
| `date_invalid` `{day}` | Sanani o'qib bo'lmadi, oyda bunday kun yo'q yoki dars kuni 5 yildan eski (yili xato yozilgan) | ustun; ro'yxatda qator; guruhning sanasi |
| `day_in_future` `{day}` | Hali kelmagan kunga soat yozilgan | ustun; ro'yxatda qator |
| `month_unknown` | Kunlarning oyi yozilmagan yoki ikki xil yozilgan | varaq |
| `hidden_columns` | Kunlar orasida yashirilgan yoki nomsiz ustun bor | o'sha ustun |
| `same_days_twice` | Bir xil kunlar ikki varaqda bor, soatlar qo'shildi | hammasi olindi |
| `sheet_copied` | Varaq boshqa varaqning aynan nusxasi | varaq |
| `only_absences` | Faqat kelmaganlar belgilangan yoki hech narsa belgilanmagan, bironta ham soat yo'q | hammasi olindi |

## Reklama sarfi

Meta reklama kabinetidan (Ads Manager) yuklab olinadigan hisobot: qaysi kuni qaysi kampaniyaga qancha pul ketgani.

**Faylni olish:** Ads Reporting (ruscha «Отчеты по рекламе») sahifasida hisobotni bir marta tuzib, saqlab qo'ying. Keyin faqat davrini almashtirasiz.

1. **Breakdown** («Разбивка») ro'yxatidan Campaign name, Ad set name, Ad name va albatta **By time → Day** («По времени → День») ni tanlang.
2. Ustunlarga Amount spent, Impressions, Link clicks va Leads ni qo'shing. Filtr qo'ymang.
3. **Export** tugmasida CSV ni yoki «raw data» ko'rinishidagi `.xlsx` ni tanlang, «Include summary row» belgisini olib tashlang.
4. Faylni Excel'da ochib qayta saqlamasdan yuklang: Excel sana va raqamlarning yozilishini o'zgartirib yuborishi mumkin.

Har safar kamida oxirgi 2 haftani oling: kabinet o'tgan kunlarning raqamini ham aniqlashtirib turadi. Takror kelgan kunlar ikki marta sanalmaydi.

| Maydon | Ustun nomi (misollar) | Majburiymi |
|---|---|---|
| Kun | Day, День, Sana; ular bo'lmasa — Reporting starts | ha |
| Oxirgi kun | Reporting ends | kun o'rnida Reporting starts bo'lsa |
| Kampaniya | Campaign name, Название кампании | ha |
| Sarf | Amount spent (USD), Сумма затрат (USD), Потраченная сумма | ha |
| E'lonlar guruhi | Ad set name, Название группы объявлений | yo'q |
| E'lon | Ad name, Название объявления | yo'q |
| Valyuta | Currency, Валюта | yo'q |
| Ko'rsatishlar | Impressions, Показы | yo'q |
| Bosishlar | Link clicks, Клики по ссылке; bo'lmasa — Clicks (all), Клики (все) | yo'q |
| Lidlar | Leads, Лиды; bo'lmasa — On-Facebook leads, Website leads | yo'q |
| Natijalar | Results, Результаты | yo'q |
| Natija turi | Result type, Result indicator | yo'q |

Namuna (o'ylab topilgan):

| Campaign name | Ad set name | Ad name | Day | Amount spent (USD) | Impressions | Link clicks | Leads |
|---|---|---|---|---|---|---|---|
| Lid - Massaj - dekabr | Toshkent 22-45 | Video 1 | 2026-12-01 | 12.40 | 3180 | 64 | 5 |

### Kunlarga bo'linmagan hisobot

«Day» tanlanmasa, bitta qator butun davrniki bo'ladi: «1–21-dekabr, 100 $». Qaysi kuni qancha ketgani faylda yo'q, panel uni o'zicha taqsimlamaydi va faylni `ads_not_daily` xatosi bilan qaytaradi. Hisobotga **By time → Day** ni qo'shib, qaytadan eksport qiling. Davrning boshi va oxiri bitta kun bo'lsa, fayl olinadi.

### Reklama qatorlari qanday o'qiladi

- **Yakun qatori** (nomlari bo'sh qator) olinmaydi, aks holda sarf ikki barobar chiqardi. Kampaniyaning umumiy qatori va guruhlari birga yozilgan bo'lsa, faqat guruhlari olinadi. E'lonlari ko'rsatilmagan guruhning o'z qatori esa yakun emas, u olinadi.
- **Nomi yo'q, lekin kuni bor qator** faqat summasi shu kunning (yoki butun hisobotning) yig'indisiga teng bo'lsa yakun sanaladi. Aks holda u xato (`campaign_missing`): masalan, «formatted» ko'rinishdagi `.xlsx` da kampaniya nomi birlashtirilgan katakda faqat bir marta yoziladi. Bunday faylni CSV yoki «raw data» qilib qayta eksport qiling.
- **Qo'shimcha bo'linish** (yosh, jins, joylashuv, soat) qo'shib yuboriladi: bitta e'lonning bir kuni panelda bitta qator bo'ladi.
- **Sana** `2026-12-01` yoki `01.12.2026` ko'rinishida bo'lsin. `12/05/2026` — 12-maymi yoki 5-dekabrmi, noma'lum: panel taxmin qilmaydi, qator xato sanaladi. Shu ustunda `25/12/2026` ham bo'lsa, kun birinchi yozilgani aniq bo'ladi va hammasi o'qiladi. Bitta katakda ikki sana turgan (`2026-12-01-2026-12-07`) yoki hali kelmagan kun yozilgan qator ham xato.
- **Raqam** `1,234.56` ham, `1 234,56` ham bo'lishi mumkin. Bo'sh katak va «—» — nol. Sarf manfiy bo'lsa yoki e'lon ko'rsatilgan-u, sarfi bo'sh bo'lsa, qator xato sanaladi.
- **Valyuta** sarf ustunining nomidan («Amount spent (USD)», «Sarf ($)»), alohida valyuta ustunidan yoki summaning yonidan (`12.50 USD`) olinadi. Hech qayerda bo'lmasa, valyutasiz saqlanadi. Har xil valyutalar hech qachon qo'shilmaydi.
- **Kurs** kampaniya nomidan topiladi: «Lid - Massaj - dekabr», «MASSAJ_22-45». Unda kurs bo'lmasa yoki bir nechta bo'lsa, guruh nomiga qaraladi. Baribir aniq bo'lmasa, kampaniya umumiy sanaladi. «Video» so'zining o'zi kurs emas, reklamaning ko'rinishi deb olinadi.

### Kabinet sanagan lidlar

- «Leads» ustuni bo'lsa, shu olinadi.
- Bo'lmasa «Results» olinadi, agar «Result type» yoki «Result indicator» ustuni uni lid desa. Natija bosish yoki yozishma bo'lsa, lidlar soni «—» bo'ladi.
- Natija turi faylda umuman yozilmagan bo'lsa, «Results» lid deb olinadi. Boshqa maqsadli kampaniyalaringiz ham bo'lsa, hisobotga «Leads» ustunini qo'shing.

Bu son ma'lumot uchun: bitta lid narxi kanalga tushgan lidlar bo'yicha hisoblanadi ([KORSATKICHLAR.md](KORSATKICHLAR.md#reklama)).

### Reklama qatorining kaliti

Qator **kun, kampaniya, guruh va e'lon nomi** bo'yicha tanib olinadi. Oxirgi yuklangan fayl to'g'ri sanaladi.

| Yangi faylda | Panelda nima bo'ladi |
|---|---|
| O'sha kunning raqami o'zgargan | Qator yangilanadi |
| Ayrim e'lonlar yo'q | Avvalgi qatorlari qoladi |
| Biror ustun yo'q (masalan, Impressions yoki valyuta) | Avvalgi soni qoladi |
| O'sha kun va kampaniya boshqa kesimda: avval kampaniya bo'yicha edi, endi e'lonlar bo'yicha yoki aksincha | Shu pulning eski qatorlari o'chirilib, o'rniga yangilari yoziladi, aks holda u ikki marta sanalardi. Faylda yo'q guruhning qatori qoladi |
| Kampaniya, guruh yoki e'lonning nomi o'zgargan | Kabinet o'tgan kunlarni ham yangi nom bilan beradi. Eski nom faylda yo'q, yangisi panelda hali yo'q va kunlarining kamida yarmida sarfi, ko'rsatishlari va bosishlari bir xil bo'lsa, eski qatorlar yangisiga almashtiriladi |

**Cheklovlar:**

- Nom o'zgarganini panel faqat Impressions yoki Link clicks ustuni bor va kesimi avvalgidek (masalan, yana e'lonlar bo'yicha) bo'lgan hisobotdan biladi. Faqat sarf teng bo'lishi isbot emas: ikki kampaniyaning kunlik budjeti bir xil bo'lishi mumkin. Aks holda o'sha kunlar ikki marta sanaladi.
- Reklama kabineti ikkita bo'lsa, ularni bitta hisobotda eksport qiling: alohida fayllarda bir xil nomli kampaniyalar bir-birini almashtiradi.

### Reklama natijasidagi qo'shimcha sonlar

| Kalit (`summary`) | Ma'nosi |
|---|---|
| `first_day`, `last_day` | Fayldagi birinchi va oxirgi kun |
| `spend` | Olingan jami sarf, har valyuta alohida. Uni kabinetdagi Amount spent yig'indisi bilan solishtiring |
| `sum_rows` | Olinmagan yakun qatorlari |
| `merged_rows` | Boshqa qatorga qo'shilgan yoki boshqa varaqda takrorlangan qatorlar |
| `replaced_rows` | Boshqa kesimda yoki eski nomi bilan turgani uchun bazadan o'chirilgan qatorlar |
| `taken_back` | Shu fayl avval noto'g'ri ustun bilan o'qilganda kirgan va [tuzatilganda](#notogri-javobni-tuzatish) o'chirilgan qatorlar |
| `campaigns_without_course` | Nomidan kursi topilmagan kampaniyalar (ko'pi bilan 50 tasi) |
| `sheets`, `skipped_sheets` | O'qilgan va o'qilmagan varaqlar |

`sum_rows` va `merged_rows` import tarixida «o'zgarmagan» qatorlar ichida sanaladi.

### Ustun nomlari qayerda tekshirilgan

Nomlar 2026-12-22 da ochiq manbalardan tekshirildi, qavsda — manbaning o'z sanasi. Meta'ning yordam sahifalari dasturga to'liq ochilmaydi, ularda faqat sarlavhalar ko'rindi.

| Manba | Nimani tasdiqlaydi |
|---|---|
| [Ours Privacy](https://docs.oursprivacy.com/docs/channels/import-meta-ads) | Campaign name, Ad set name, Ad name, Amount spent (USD), Impressions, Clicks (all), Results, Reporting starts, Reporting ends; By time → Day |
| [Explore My Data](https://exploremydata.com/dashboards/facebook-ads-dashboard) | shular (Clicks (all) dan tashqari), Link clicks, Result indicator |
| [Reportiful](https://reportiful.com/guide/) (2026-10-14) | Day, Link clicks, Reporting starts, Reporting ends; By time → Day |
| [NRE](https://github.com/nextreport-app/NRE/pull/550) (2026-10-22), [Meta Ads report generator](https://github.com/saizul/meta-ads-report-generator) | Day, Result type |
| [marlin-gantt](https://github.com/KimberleyMarlin/marlin-gantt/pull/175) (2026-11-24) | Leads, Result indicator, Currency; yakun qatorida nomlar bo'sh |
| [Dashops](https://dashops.io/resources/meta-ads-performance-report-template) (2026-11-26) | Leads, Link clicks, Results |
| [LeadSync](https://leadsync.me/blog/how-to-check-facebook-ad-leads/) (2026-07-10), [Benly](https://benly.ai/learn/dimensions-metrics/facebook-ads-dimensions-metrics) (2026-04-14) | On-Facebook leads |
| [Meta yordami](https://www.facebook.com/business/help/674769555983979) | Link clicks va Clicks (all) — ikki xil son |
| [NestScale](https://nestscale.com/blog/facebook-ads-reporting.html) (2026-07-24), [Polymer](https://www.polymersearch.com/blog/how-to-analyze-facebook-ads) (2024-01-29), [EA market testing](https://globalimpact.gitbook.io/untitled/marketing-and-testing-opportunities-tools-tips/collecting-data-trial-outcomes/facebook-meta-ads-interface) | Include summary row; yakun qatorida kampaniya nomi bo'sh (oxirgisi) |
| [Hey Sage](https://www.heysage.com.au/meta-ads-report) (2026-12), [NestScale](https://nestscale.com/blog/facebook-ads-reporting.html) | CSV va «raw data» `.xlsx` |
| [SCAN](https://help.scananalytics.ru/ruchnaya-zagruzka-dannyh-po-reklame-iz-facebook-ads/) | Название кампании, Название группы объявлений, Название объявления, Сумма затрат (USD), Показы, Клики по ссылке; oxirgi 2 haftani olish |
| [ROMI center](https://help-ru.romi.center/facebook-opisanie-connectora-polei-i-metric) | Название кампании, Название группы объявлений, Название объявления, Показы, Клики (все) |
| [Aksanov: kabinet](https://aksanov.digital/blog/meta-ads/interface-kabineta) (2026-09-10), [tahlil](https://aksanov.digital/kak-analizirovat-reklamu-v-facebook-ads) (2026-09-14) | Сумма затрат, Показы, Клики по ссылке, Результаты; Разбивка → День |
| [Roman.ua](https://roman.ua/smm/reklama-v-facebook/) (2023-06-05) | По времени → День |
| [Teletype](https://teletype.in/@irina.poleznaya/qUuNLl8nesY) (2021-08-13) | Клики по ссылке, Клики (все) |
| [Spark](https://spark.ru/startup/mnews-agency/blog/74241/kak-analizirovat-targetirovannuyu-reklamu) (2021-03-23) | Результаты, Потраченная сумма |
| [Netologiya](https://netology.ru/blog/facebook-glavnye-metriki) (2017-11-17), [SMMplanner](https://smmplanner.com/blog/kak-otsienit-effiektivnost-rieklamy-v-instaghramie-mietriki-i-instrumienty/amp/) (2021-04-14) | Лиды; birinchisida Потраченная сумма ham |

[TEKSHIRILSIN] Currency nomi faqat bitta manbada uchradi. Reporting starts, Reporting ends, Result type, Result indicator va Currency ning ruscha nomi topilmadi. Panel «Дата начала отчетности», «Дата окончания отчетности», «Тип результата», «Индикатор результата» va «Валюта»ni taniydi. Kabinetda boshqacha yozilgan bo'lsa, ustun ustada qo'lda tanlanadi.

## Xato kodlari

Server kod qaytaradi, matnini interfeys lug'ati beradi. `{…}` — kod bilan birga keladigan qiymat.

**Fayl import qilinmadi** (`summary.code`):

| Kod | Sababi va nima qilish kerak |
|---|---|
| `file_not_xlsx` | Boshqa ko'rinishdagi jadval: eski `.xls`, LibreOffice'ning `.ods` fayli yoki Excel nomi bilan saqlangan veb-sahifa. `.xlsx` qilib qayta saqlang |
| `file_has_password` | Faylga parol qo'yilgan. Parolsiz saqlang |
| `file_not_table` | Bu jadval emas (masalan, PDF yoki Word) |
| `file_broken` | Fayl buzilgan. Qaytadan yuklab oling yoki Excel'da ochib, qayta saqlang |
| `file_unpacks_too_large` | Fayl ochilganda haddan tashqari katta bo'lib ketadi |
| `too_many_rows` `{max}` | Bitta varaqda juda ko'p qator. Faylni bo'laklarga ajrating |
| `header_not_found` | Sarlavha qatori topilmadi. Birinchi qatorga ustun nomlarini yozing |
| `no_rows` | Jadvalda sarlavhadan boshqa narsa yo'q |
| `second_table` `{sheet}`, `{row}` | Varaqda ikkinchi jadval bor. Har jadvalni alohida varaqqa ko'chiring |
| `file_letters_lost` | CSV faylda қ, ғ, ҳ harflari yo'qolgan. «CSV UTF-8» yoki `.xlsx` qilib qayta saqlang |
| `days_missing` | Davomat faylida kunlar topilmadi. Har kungi soat kerak, jami soatning o'zi yetarli emas |
| `all_rows_failed` | Hamma qatorda xato. Ko'pincha noto'g'ri ustun tanlangani uchun; bazadagi ro'yxat o'zgarmadi. Shu fayl qayta yuklansa, usta yana ochiladi |
| `ads_not_daily` `{first}`, `{last}` | Reklama hisoboti kunlarga bo'linmagan. Ads Manager'da **By time → Day** ni qo'shib, qaytadan eksport qiling |
| `kind_not_supported` `{kind}` | Bu turdagi fayl hali qo'llab-quvvatlanmaydi |
| `file_missing` | Yuklangan fayl serverda topilmadi. Qaytadan yuklang |
| `interrupted` | Import paytida server qayta ishga tushgan. Qaytadan yuklang |
| `expired` | Usta savoliga bir hafta javob berilmadi, fayl o'chirildi |
| `internal` | Dasturdagi xato; tafsiloti server jurnalida (shaxsiy ma'lumotsiz) |

**Import to'xtab, savol berdi** (`needs_mapping` holatidagi `summary.code`):

| Kod | Savol |
|---|---|
| `looks_partial` `{missing, stored}` | Bazadagi `stored` kishidan `missing` tasi faylda yo'q. Bu to'liq ro'yxatmi? |

**So'rov qabul qilinmadi** (HTTP javobi):

| Kod | Sababi |
|---|---|
| `file_required`, `file_empty` | Fayl yuborilmagan yoki bo'sh |
| `file_too_large` `{max_mb}` | Fayl ruxsat etilgan hajmdan katta |
| `import_not_found` | Bunday import yo'q |
| `import_not_waiting` | Bu import javob kutmayapti (masalan, tugma ikki marta bosilgan) |
| `mapping_field_required` `{field}` | Majburiy maydonga ustun tanlanmagan |
| `mapping_header_used_twice` `{field}` | Bitta ustun ikki maydonga tanlangan |
| `mapping_unknown_field`, `mapping_unknown_header`, `mapping_unknown_code` `{field}`, `mapping_unknown_option` `{option}` | Faylda yoki panelda yo'q narsa yuborilgan |
| `mapping_option_invalid` `{option}` | Usta savoliga yaramaydigan javob: masalan, soat o'rniga «ha» yoki 0 |

**Qatordagi muammolar** (`errors`, ko'pi bilan 500 ta; `row` — Excel'dagi qator raqami, `params.sheet` — varaq nomi):

| Kod | Ma'nosi | Qator olindimi |
|---|---|---|
| `no_name_and_phone` | Ism ham, telefon ham yo'q | yo'q |
| `phone_invalid` | Telefonda raqam yetishmaydi yoki ortiqcha | ha |
| `name_unreadable` | Ism o'rnida o'qib bo'lmaydigan yozuv | ha |
| `no_name` | Ism yo'q yoki uni o'qib bo'lmaydi | yo'q |
| `only_name` | Ismdan boshqa hech narsa yozilmagan: jadval ostidagi imzo bo'lishi mumkin | yo'q |
| `date_invalid` | Sanani o'qib bo'lmadi, bo'sh qoldirildi | ha |
| `campaign_missing` | Kampaniya nomi yo'q, lekin guruh yoki e'lon nomi bor yoki summasi hech qanday yakunga to'g'ri kelmaydi (ko'pincha birlashtirilgan katak) | yo'q |
| `day_invalid` | Reklama kuni yo'q, aniq emas (masalan, `12/05/2026`), bitta katakda ikki sana bor yoki kun hali kelmagan | yo'q |
| `row_not_daily` | Sarf bir necha kunniki yoki davrning oxiri yozilmagan | yo'q |
| `spend_invalid` | Sarf o'qilmadi, manfiy yoki e'lon ko'rsatilgan-u, sarfi bo'sh | yo'q |
| `currency_conflict` | Ustun nomidagi va valyuta ustunidagi valyuta har xil yoki bitta e'lonning bir kuni ikki xil valyutada | yo'q |
| `currency_invalid` | Valyuta ustunida `USD` kabi uch harfli kod emas, boshqa yozuv | ha |
| `number_invalid` | Ko'rsatishlar, bosishlar yoki lidlar soni o'qilmadi | ha, bu son «—» bo'ladi |

## Dasturchi uchun

Kod — `backend/app/services/importers`:

| Fayl | Vazifasi |
|---|---|
| `service.py` | Hayot sikli: yuklash, usta, fon ishi, tozalash. `on_startup` — server ishga tushganda bir marta chaqiriladi |
| `files.py`, `cells.py` | Faylni ochish, himoya chegaralari, sana va raqamlarni o'qish |
| `tabular.py` | Sarlavhani topish; `Table`, `Record` |
| `mapping.py`, `wizard.py` | Ustun takliflari, javobni tekshirish va eslab qolish, usta sahifasi |
| `snapshot.py` | Qatorlarni kalit bo'yicha yozish (`upsert`), to'liq ro'yxat (`leave_out`), shu faylning avvalgi o'qishlari (`history`) |
| `detect.py`, `registry.py` | Turini aniqlash, importerlar ro'yxati |
| `ads.py` | Reklama sarfi: yakunlar, kesimlar, valyuta, lidlar |
| `freshness.py` | Har manbaning oxirgi yangilangan vaqti va ichidagi oxirgi kun |

**Yangi jadval turi qo'shish:** `TabularImporter`dan meros olib, `kind`, `fields`, `marker` va `run` ni yozing, so'ng `registry.py` ga bitta qator qo'shing. Namuna — `sheet.py`. Usta, saqlangan javob, turni aniqlash, xatolar va fayl bilan ishlash o'zi ishlaydi.

- `FieldSpec.patterns` tozalangan sarlavhaga qo'llanadi (lotin, kichik harf, tinish belgisisiz), shuning uchun bitta andoza ikkala alifboga yetadi. Avval eng aniq andoza yoziladi.
- `marker` — faqat shu turdagi faylda uchraydigan yozuvlar (sarlavha, jadval nomi yoki varaq nomi). Bitta ham `marker` topilmasa, fayl turi taxmin qilinmaydi.
- Holat ustuni: `kind="status"` va `codes`; importda `value_code(ctx.mapping, "status", record.get("status"))`. Javobsiz matn uchun `None` qaytadi.
- `options` — ustaning savollari: `True`/`False` yoki 1 dan boshlanadigan butun son (namuna — `attendance.py` dagi `lesson_hours`).
- `ctx.report.fail` — qator olinmadi, `ctx.report.note` — olindi, lekin muammosi bor. Parametrlarga ism yoki telefon yozilmaydi.
- `upsert` ga beriladigan sonlar ustun aniqligiga yaxlitlangan bo'lsin, aks holda qator har safar «yangilangan» ko'rinadi.
- Har import qaysi qatorlarni qo'shgani va uchratganini `import_batches.options` ga `id` oraliqlari qilib yozadi: `rows_added`, `rows_met`, `rows_left`, `rows_out`, guruhlar uchun `groups_…`, davomatda yana `days_…` va `students_…`. Shu fayl (bir xil `sha256`) qayta o'qilganda `history` xato o'qishning izini shundan topadi. Har faylning faqat oxirgi o'qilishi dalil bo'ladi: ikkita xato o'qish bir-birining qatorini tasdiqlamaydi. API bu yozuvlarni bermaydi.
- `summary["last_day"]` (ISO sana) yozilsa, manbaning yoshi shu kundan sanaladi. Kunlik manbalar ro'yxati — `freshness.DAILY`.

**API** (`import` ruxsati; `freshness` — hamma foydalanuvchiga):

| So'rov | Vazifasi |
|---|---|
| `POST /api/imports` | `file`, ixtiyoriy `kind`, `force` (baribir yuklash), `remap` (ustunlarni qayta moslash). 201 — yangi import, 200 va `duplicate: true` — fayl avval yuklangan |
| `GET /api/imports`, `GET /api/imports/{id}` | Tarix; bitta import va xatolari. `status` (takrorlansa ham bo'ladi) faqat shu holatdagilarni beradi |
| `GET /api/imports/{id}/preview` | Usta sahifasi. `pick=maydon:ustun` — foydalanuvchi hozir tanlagan ustun; holat ustuni almashsa, matnlar shu bilan qayta so'raladi |
| `POST /api/imports/{id}/mapping` | Usta javobi: `columns`, `values`, `options`. Importni boshlaydi |
| `POST /api/imports/{id}/kind` | Fayl turini tanlash yoki tuzatish |
| `GET /api/imports/freshness` | Manbalarning oxirgi yangilangan vaqti (`last_import_at`), ichidagi oxirgi kun (`data_until`), yoshi sanaladigan kun (`as_of`) va eskirgani (`is_stale`) |
