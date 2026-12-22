# Import — fayllarni panelga yuklash

Panel ma'lumotni faqat siz yuklagan fayllardan oladi. U Telegram, Google Sheets, vaucher tizimi yoki reklama kabinetiga o'zi ulanmaydi va ularda hech narsani o'zgartirmaydi. Talab manbasi — [TZ.md](../TZ.md) 2-bo'lim va 4.9-band.

- [Umumiy qoidalar](#umumiy-qoidalar)
- [Ustunlarni moslash ustasi](#ustunlarni-moslash-ustasi)
- [Telegram eksporti](IMPORT-TELEGRAM.md) (alohida hujjat)
- [Kursga yozilganlar](#kursga-yozilganlar)
- [Vaucher ro'yxati](#vaucher-royxati)
- [Davomat va guruhlar](#davomat-va-guruhlar)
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

### Qanday fayllar bo'ladi

| Talab | Qiymati |
|---|---|
| Turlari | Excel (`.xlsx`) va CSV; Telegram uchun JSON |
| CSV yozuvi | UTF-8, UTF-16 yoki eski kirill Windows (cp1251); ajratgich — vergul, nuqtali vergul yoki tab, panel o'zi topadi |
| Fayl hajmi | 200 MB gacha (`MAX_UPLOAD_MB`) |
| Qatorlar | bitta varaqda 200 000 gacha |
| Ustunlar | birinchi 512 tasi |
| Sarlavha | varaqning birinchi 60 qatori ichida |

Eski `.xls`, `.ods` va parol qo'yilgan fayl ochilmaydi. Uni Excel'da ochib, «Saqlash turi: Excel Workbook (.xlsx)» bilan parolsiz qayta saqlang.

### Sarlavha qatori

Panel sarlavhani o'zi topadi. Unga jadval nomi, birlashtirilgan kataklar, bo'sh qatorlar, sarlavha ostidagi «1, 2, 3…» raqamlari va ikki qatorli sarlavha xalaqit bermaydi. Lotin, kirill, ruscha va inglizcha nomlar tushuniladi.

Faylda bir nechta varaq bo'lsa, hammasi ko'riladi. Kerakli ustunlari topilmagan varaq o'qilmaydi va natijada nomi bilan aytiladi.

### Nimalar o'qilmaydi

- **Pasport, JShShIR, STIR, tug'ilgan sana** va shunga o'xshash ustunlar. Ular hatto ustada ham ko'rinmaydi.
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

**Holat matnlari.** Vaucher tizimidagi «Ўқишни тугатган» kabi yozuvlar panel kodlariga moslanadi. Har matn uchun bir marta javob berasiz, lotin yoki kirillda, katta yoki kichik harfda yozilgani farq qilmaydi. Javobsiz qolgan matn keyingi yuklashda yana so'raladi.

**Noto'g'ri javobni tuzatish.** Faylni qaytadan yuklab, «ustunlarni qayta moslash»ni tanlang. Usta avvalgi javob bilan ochiladi, tuzatib tasdiqlaysiz. Yangi javob keyingi fayllarga ham o'tadi.

**«Bu to'liq ro'yxatmi?»** Ayrim fayllarda shu savol ham bor:

- **Ha** (odatda shunday) — fayl ro'yxatning hammasi. Unda yo'q odamlar «ro'yxatda yo'q» deb belgilanadi va hisobdan chiqadi. Ular o'chirilmaydi: keyingi faylda yana ko'rinsa, qaytadi.
- **Yo'q** — faylda faqat bir qismi bor. Panel yangilarini qo'shadi va o'zgarganlarini yangilaydi, qolganlariga tegmaydi.

Javob eslab qolinadi. «Ha» deb turib, keyin bir qismi (masalan, bitta tuman) yuklansa, panel buni sezadi: bazadagilarning beshdan biridan ko'pi (va kamida 21 kishi) faylda bo'lmasa, import to'xtab, savol qayta beriladi. Javob berilguncha bazada hech narsa o'zgarmaydi.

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

**Cheklov:** bir nechta qatorga cho'zilgan birlashtirilgan katakning qiymati faqat birinchi qatorga tegishli bo'ladi. Kurs nomini har qatorga yozing.

### Natijadagi qo'shimcha sonlar

| Kalit (`summary`) | Ma'nosi |
|---|---|
| `sheets`, `skipped_sheets` | O'qilgan va o'qilmagan varaqlar |
| `repeated_rows` | Faylda takror yozilgan odamlar |
| `invalid_phones` | Telefoni noto'g'ri qatorlar |
| `unknown_courses` | Kursi (yoki kurslaridan biri) lug'atda topilmagan qatorlar |
| `left_out` | To'liq ro'yxatda yo'qligi uchun hisobdan chiqqanlar |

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

Kod berilmagan matn yo'qolmaydi: qator holatsiz yuklanadi, matni natijada aytiladi va keyingi safar yana so'raladi.

### Qator qanday taniladi

Ariza raqami bo'lsa — shu raqam bo'yicha. Bo'lmasa — F.I.Sh. (otasining ismi bilan), yo'nalish, muassasa va qo'shilgan sana bo'yicha.

| Faylda nima bo'ldi | Panelda nima bo'ladi |
|---|---|
| Holat, telefon, tuman, vaucher sanasi yoki guruh o'zgardi | Qator yangilanadi |
| Ism, yo'nalish yoki qo'shilgan sana tuzatildi | Ariza raqami bo'lsa, qator yangilanadi. Bo'lmasa, yangi qator ochiladi, eskisi to'liq ro'yxatda hisobdan chiqadi |
| Bitta ariza ikki marta yozilgan | Bitta qator qoladi, holati ilgarilagani: «Рад этилган» emas, «Ўқимоқда» |
| Ariza raqami ustuni endi paydo bo'ldi | Odamlar tanib olinadi, takrorlanmaydi |
| Biror ustun bu faylda yo'q | Avvalgi ma'lumot o'zgarmaydi |
| Qator yo'qoldi | To'liq ro'yxatda hisobdan chiqadi, bazada qoladi |

Adashib ariza raqami o'rniga «Т/р» tanlansa yoki bitta raqam turli arizalarda uchrasa, u kalit bo'lmaydi va saqlanmaydi. Aks holda keyingi faylda bir odamning ma'lumoti boshqasiga yozilib ketardi.

### Bizning fuqarolar va guruhlar

- Muassasa matnida markazimiz nomi yoki uning boshqa yozilishi (`organizations` lug'ati) uchrasa, fuqaro bizniki. Muassasa ustuni bo'lmasa, hamma qator bizniki deb olinadi va bu natijada aytiladi.
- Faylda uchragan yangi guruh ochiladi, lekin faqat o'z fuqarolarimiz uchun: «1-guruh» har bir markazda bor. Markazning o'zida guruh raqami takrorlanmasligi kerak. «MAS-01» va «МАС-01» — bitta guruh.
- Guruh katagi bo'sh bo'lsa, fuqaro guruhdan chiqadi. Shu guruhda davomati bo'lsa, qoladi.

### Davomat bilan bog'lanishi

Vaucher ro'yxati va davomatni qaysi tartibda yuklash farq qilmaydi. Davomatdan ma'lum o'quvchi ro'yxatda topilsa, yangi qator ochilmaydi: o'sha qator to'ldiriladi, soatlari saqlanadi. Buning uchun familiya va ismi bir xil, yana guruhi, otasining ismi yoki kursi ham mos bo'lishi kerak. Bir nechta odam mos kelsa, panel taxmin qilmaydi va ularni qo'shmaydi.

Faqat davomatdan ma'lum, ro'yxatda hali uchramagan o'quvchi hisobdan chiqarilmaydi.

### To'liq bo'lmagan fayl

Tizimda bitta tuman yoki holat bo'yicha filtrlab olingan fayl — to'liq ro'yxat emas. Bunday faylda ko'p odam yetishmasa, panel «Bu to'liq ro'yxatmi?» deb qayta so'raydi: «Yo'q» deb javob bering. Shundan keyin to'liq faylni yuklaganda «ustunlarni qayta moslash»ni tanlab, javobni «Ha»ga qaytaring.

Adashib yuklab qo'ygan bo'lsangiz, to'liq ro'yxatni qayta yuklang, hammasi joyiga qaytadi.

### Natijadagi qo'shimcha sonlar

`sheets`, `skipped_sheets`, `repeated_rows`, `invalid_phones` va `left_out` ma'nosi [Kursga yozilganlar](#natijadagi-qoshimcha-sonlar)dagidek.

| Kalit (`summary`) | Ma'nosi |
|---|---|
| `ours` | Bizning fuqarolar. 0 bo'lsa, markaz nomi faylda boshqacha yozilgan |
| `all_ours` | Muassasa ustuni yo'q, hamma qator bizniki deb olindi |
| `joined` | Bazadagi eski qatoriga ulangan fuqarolar, masalan davomatdan ma'lum bo'lganlar |
| `new_groups` | Yangi ochilgan guruhlar |
| `unused_numbers` | Ariza raqami kalitga yaramagan qatorlar |
| `invalid_dates` | Noto'g'ri yozilgan sanalar |
| `unknown_courses`, `unknown_districts` | Yo'nalishi yoki tumani lug'atda yo'q bizning fuqarolar |
| `unknown_statuses`, `unknown_status_texts` | Holatiga kod berilmagan qatorlar soni va o'sha matnlar (ko'pi bilan 20 ta) |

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
| F.I.Sh. | F.I.Sh., Ўқувчи, ФИО слушателя | 1 va 2 |
| Familiya, otasining ismi | Фамилия, Отасининг исми, Отчество | ism uch ustunga bo'lingan bo'lsa; bunda F.I.Sh. o'rniga «Ismi» tanlanadi |
| Ariza raqami | Ариза рақами, Номер заявки | 1 va 2, ixtiyoriy |
| Kun | Sana, Dars sanasi, Дата занятия | 2 |
| Soat | Soat, Qatnashgan soati, Davomat, Часы | 2 |
| Yo'nalish | Йўналиш, Kasb nomi, Профессия | 3; 1 va 2 da ham bo'lishi mumkin |
| Sanalar, rejadagi va o'tilgan soat | yuqoridagidek, Дата начала, Проведено часов | 3 |

Har qatorda guruh raqami bo'lsin: birlashtirilgan katakning qiymati faqat birinchi qatorga tegishli. Guruh nomi faqat jadval tepasida yozilgan fayl hozircha o'qilmaydi.

### Kun ustunlari

- Sana to'liq (`01.12.2026`), yilsiz (`01.12`, `1-dekabr`) yoki faqat kun raqami (`1`, `2`, `3`) bo'lishi mumkin. Yonidagi hafta kuni xalaqit bermaydi.
- Faqat kun raqami bo'lsa, oyni varaq nomiga, jadval tepasiga yoki kunlar ustiga yozing: «12.2026», «Dekabr 2026» yoki «Dekabr». Yil yozilmasa, o'tgan eng yaqin shu oy olinadi.
- Oy yozilmagan yoki ikki joyda ikki xil yozilgan bo'lsa, varaq o'qilmaydi.
- Hali kelmagan kunlar olinmaydi.
- **Kun ustunlarini yashirmang.** Yashirin ustun o'qilmaydi, undagi soatlar bazaga tushmaydi. Panel buni sezsa, ogohlantiradi va shu varaqda ko'rinmagan kunlarning eski soatlarini saqlab qoladi.

### Katakdagi yozuv

| Katakda | Ma'nosi |
|---|---|
| Son: `4`, `2,5`, `4 soat`, `3:30` | Shuncha soat qatnashgan |
| `+`, `к`, `keldi`, `bor`, `✓` | Qatnashgan. Bir dars necha soatligini usta so'raydi (odatda 4) |
| `0`, `-`, `й`, `н`, `yo'q`, `kelmadi` | Dars bo'lgan, o'quvchi kelmagan: 0 soat |
| Bo'sh | O'sha kuni dars bo'lmagan |
| Boshqa yozuv (`kasal`, `?`), 24 dan katta son | Xato: katak olinmaydi, bazada soat bo'lsa, o'zgarmaydi |

Bir kunda ikki dars bo'lsa (ikki ustun, ikki qator yoki ikki varaq), soatlar qo'shiladi. Faylda varaqning nusxasi qolib ketgan bo'lsa ham shunday bo'ladi, shuning uchun bir xil kunlar ikki varaqda uchrasa, panel ogohlantiradi.

«Jami» qatorlari, hafta kunlari va jadval ostidagi imzolar o'quvchi deb olinmaydi.

### O'quvchi qanday topiladi

1. Ariza raqami ustuni bo'lsa — shu raqam bo'yicha.
2. Shu guruhdagi shu ismli fuqaro. Otasining ismi ikki joyda ham yozilgan bo'lsa, u ham mos kelishi kerak.
3. Guruhda bo'lmasa — shu kursdagi shu ismli fuqaro. Kurs noma'lum yoki odam boshqa guruhda bo'lsa, otasining ismi bir xil bo'lishi shart.
4. Hech kim topilmasa, o'quvchi bazaga qo'shiladi. Vaucher ro'yxati keyin yuklansa, o'sha qator to'ldiriladi.

Bir nechta odam mos kelsa, panel taxmin qilmaydi, qator xatoga tushadi. Faylda ariza raqami ustuni bo'lsa, bunday odamlar ham ajraladi.

Guruhini almashtirgan o'quvchi oxirgi darsi bo'lgan guruhda ko'rinadi, eski soatlari eski guruhida qoladi.

### Tuzatilgan fayl

Fayl o'zidagi guruhlar va oylar bo'yicha bazadagi davomatni almashtiradi:

| Faylda nima o'zgardi | Panelda nima bo'ladi |
|---|---|
| Soat tuzatildi | Yangilanadi |
| Kun ustuni olib tashlandi yoki bo'shatildi | O'sha kungi soatlar o'chadi. Aks holda jami soat ko'p chiqib, o'quvchi imtihonga adashib qo'yilardi |
| O'quvchining qatori olib tashlandi | Shu oylardagi soatlari o'chadi; boshqa darsi qolmasa, guruhdan chiqadi |
| Ism tuzatildi | Soatlar to'g'ri ismga o'tadi, eskisi hisobdan chiqadi |
| Guruh yoki oy faylda yo'q | O'zgarmaydi |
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
| `not_in_list` | Vaucher ro'yxatida endi yo'q o'quvchilar. Soatlari saqlanadi, lekin ular guruhda ko'rinmaydi |
| `days_new`, `days_updated`, `days_removed` | Qo'shilgan, o'zgargan va o'chgan kunlik yozuvlar |
| `left_out` | Faylda endi yo'qligi uchun guruhdan chiqqan o'quvchilar |

### Davomatdagi xatolar

| Kod | Ma'nosi | Nima olinmadi |
|---|---|---|
| `no_group` | Guruh raqami yo'q | qator |
| `no_name` | Ism yo'q yoki uni o'qib bo'lmaydi | qator |
| `student_ambiguous` | Shu ismli bir nechta odam bor, qaysi biri ekani noma'lum | qator |
| `student_repeated` | O'quvchi shu varaqda yana bir marta yoki boshqacha yozilgan | qator; birinchisi olinadi |
| `hours_invalid` `{day}` | Yozuv soatga o'xshamaydi yoki bir kunda 24 soatdan oshgan | katak |
| `date_invalid` `{day}` | Sanani o'qib bo'lmadi yoki oyda bunday kun yo'q | ustun; ro'yxatda qator; guruhning sanasi |
| `day_in_future` `{day}` | Hali kelmagan kunga soat yozilgan | ustun; ro'yxatda qator |
| `month_unknown` | Kunlarning oyi yozilmagan yoki ikki xil yozilgan | varaq |
| `hidden_columns` | Kunlar orasida yashirilgan yoki nomsiz ustun bor | o'sha ustun |
| `same_days_twice` | Bir xil kunlar ikki varaqda bor, soatlar qo'shildi | hammasi olindi |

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
| `all_rows_failed` | Hamma qatorda xato. Ko'pincha noto'g'ri ustun tanlangani uchun; bazadagi ro'yxat o'zgarmadi |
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
| `date_invalid` | Sanani o'qib bo'lmadi, bo'sh qoldirildi | ha |

## Dasturchi uchun

Kod — `backend/app/services/importers`:

| Fayl | Vazifasi |
|---|---|
| `service.py` | Hayot sikli: yuklash, usta, fon ishi, tozalash. `on_startup` — server ishga tushganda bir marta chaqiriladi |
| `files.py`, `cells.py` | Faylni ochish, himoya chegaralari, sana va raqamlarni o'qish |
| `tabular.py` | Sarlavhani topish; `Table`, `Record` |
| `mapping.py`, `wizard.py` | Ustun takliflari, javobni tekshirish va eslab qolish, usta sahifasi |
| `snapshot.py` | Qatorlarni kalit bo'yicha yozish (`upsert`), to'liq ro'yxat (`leave_out`) |
| `detect.py`, `registry.py` | Turini aniqlash, importerlar ro'yxati |
| `freshness.py` | Har manbaning oxirgi yangilangan vaqti |

**Yangi jadval turi qo'shish:** `TabularImporter`dan meros olib, `kind`, `fields`, `marker` va `run` ni yozing, so'ng `registry.py` ga bitta qator qo'shing. Namuna — `sheet.py`. Usta, saqlangan javob, turni aniqlash, xatolar va fayl bilan ishlash o'zi ishlaydi.

- `FieldSpec.patterns` tozalangan sarlavhaga qo'llanadi (lotin, kichik harf, tinish belgisisiz), shuning uchun bitta andoza ikkala alifboga yetadi. Avval eng aniq andoza yoziladi.
- `marker` — faqat shu turdagi faylda uchraydigan yozuvlar (sarlavha, jadval nomi yoki varaq nomi). Bitta ham `marker` topilmasa, fayl turi taxmin qilinmaydi.
- Holat ustuni: `kind="status"` va `codes`; importda `value_code(ctx.mapping, "status", record.get("status"))`. Javobsiz matn uchun `None` qaytadi.
- `options` — ustaning savollari: `True`/`False` yoki 1 dan boshlanadigan butun son (namuna — `attendance.py` dagi `lesson_hours`).
- `ctx.report.fail` — qator olinmadi, `ctx.report.note` — olindi, lekin muammosi bor. Parametrlarga ism yoki telefon yozilmaydi.
- `upsert` ga beriladigan sonlar ustun aniqligiga yaxlitlangan bo'lsin, aks holda qator har safar «yangilangan» ko'rinadi.

**API** (`import` ruxsati; `freshness` — hamma foydalanuvchiga):

| So'rov | Vazifasi |
|---|---|
| `POST /api/imports` | `file`, ixtiyoriy `kind`, `force` (baribir yuklash), `remap` (ustunlarni qayta moslash). 201 — yangi import, 200 va `duplicate: true` — fayl avval yuklangan |
| `GET /api/imports`, `GET /api/imports/{id}` | Tarix; bitta import va xatolari |
| `GET /api/imports/{id}/preview` | Usta sahifasi. `pick=maydon:ustun` — foydalanuvchi hozir tanlagan ustun; holat ustuni almashsa, matnlar shu bilan qayta so'raladi |
| `POST /api/imports/{id}/mapping` | Usta javobi: `columns`, `values`, `options`. Importni boshlaydi |
| `POST /api/imports/{id}/kind` | Fayl turini tanlash yoki tuzatish |
| `GET /api/imports/freshness` | Manbalarning oxirgi yangilangan vaqti va eskirgani |
