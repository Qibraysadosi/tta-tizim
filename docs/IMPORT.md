# Import — fayllarni panelga yuklash

Panel ma'lumotni faqat siz yuklagan fayllardan oladi. U Telegram, Google Sheets, vaucher tizimi yoki reklama kabinetiga o'zi ulanmaydi va ularda hech narsani o'zgartirmaydi. Talab manbasi — [TZ.md](../TZ.md) 2-bo'lim va 4.9-band.

- [Umumiy qoidalar](#umumiy-qoidalar)
- [Ustunlarni moslash ustasi](#ustunlarni-moslash-ustasi)
- [Telegram eksporti](IMPORT-TELEGRAM.md) (alohida hujjat)
- [Kursga yozilganlar](#kursga-yozilganlar)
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

- **Pasport, JShShIR, STIR** va shunga o'xshash ustunlar. Ular hatto ustada ham ko'rinmaydi.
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
- Lug'atda yo'q kurs «tanilmadi» bo'lib qoladi. Uni Sozlamalarda lug'atga qo'shing, keyingi yuklashda qatorga biriktiriladi.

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

**Qatordagi muammolar** (`errors`, ko'pi bilan 500 ta; `row` — Excel'dagi qator raqami, `params.sheet` — varaq nomi):

| Kod | Ma'nosi | Qator olindimi |
|---|---|---|
| `no_name_and_phone` | Ism ham, telefon ham yo'q | yo'q |
| `phone_invalid` | Telefonda raqam yetishmaydi yoki ortiqcha | ha |
| `name_unreadable` | Ism o'rnida o'qib bo'lmaydigan yozuv | ha |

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
