# Ma'lumot lug'ati — TTA nazorat paneli

Dasturchi uchun: bazada qaysi jadvallar bor, har bir maydon nimani bildiradi, qiymati qayerdan keladi va qanday kodlar uchraydi. Talab manbasi — [TZ.md](../TZ.md) 4.3-band, qarorlar — [QARORLAR.md](../QARORLAR.md), jadvallar kodi — `backend/app/models`, umumiy tuzilma — [ARXITEKTURA.md](ARXITEKTURA.md).

Jadval, maydon yoki kod qo'shsangiz, o'chirsangiz yoki nomini o'zgartirsangiz, shu hujjatni ham yangilang: `backend/tests/test_data_dictionary.py` farqni topib, xato beradi.

## 1. Umumiy qoidalar

### 1.1. «Turi» ustunidagi belgilar

| Yozilishi | Ma'nosi | PostgreSQL | SQLite |
|---|---|---|---|
| butun son | sanoq yoki raqam; Telegram ID uchun 64 bitli | `integer`, `bigint` | `INTEGER` |
| kasr son | soat, pul miqdori, o'xshashlik darajasi | `numeric`, `double precision` | `NUMERIC`, `FLOAT` |
| matn | erkin matn | `varchar`, `text` | `VARCHAR`, `TEXT` |
| kod | yopiq ro'yxatdagi qisqa qiymat (`app/models/enums.py`); ma'nolari shu hujjatdagi «Kod, Ma'nosi» jadvallarida | `varchar` | `VARCHAR` |
| ha/yo'q | mantiqiy qiymat | `boolean` | `0` yoki `1` |
| sana | kalendar kuni, soatsiz | `date` | `YYYY-MM-DD` matni |
| vaqt | aniq lahza, UTC | `timestamptz` | UTC vaqti, mintaqa belgisisiz |
| JSON | ro'yxat yoki obyekt | `jsonb` | JSON matni |
| → jadval | o'sha jadval `id` siga havola | tashqi kalit | tashqi kalit |
| PK | asosiy kalit yoki uning bir qismi | | |
| oxiridagi `?` | maydon bo'sh (NULL) bo'lishi mumkin | | |

Bo'sh qiymat — «noma'lum» yoki «yo'q» degani, nol emas. Interfeys uni «—» qilib ko'rsatadi.

Kodni ilova tekshiradi (`code_column`): ro'yxatda yo'q qiymat bazaga yozilmaydi, o'qilganda `enums.py` a'zosi bo'lib qaytadi. O'zbekcha nomlari interfeys lug'atida (`frontend/src/i18n`).

### 1.2. Vaqt va kunlar

- Hamma lahza UTC da saqlanadi va faqat ko'rsatishda Toshkent vaqtiga (UTC+5) o'tkaziladi. Mintaqasi ko'rsatilmagan `datetime` bazaga yozilmaydi: `UTCDateTime` turi (`app/db/base.py`) xato beradi.
- Hisobotlar Toshkent kunlari bo'yicha guruhlanadi. Toshkentda yangi kun UTC bo'yicha 19:00 da boshlanadi, shuning uchun kunni lahzadan SQL da ajratmang. U oldindan hisoblab yozilgan: `leads.received_day`, `lead_events.occurred_day`, `kpi_daily.day`. Masalan, lid Toshkent vaqti bilan 22-dekabr 01:00 da kelgan bo'lsa, `received_at` — 21-dekabr 20:00 UTC, `received_day` — 22-dekabr.
- Fayldan olingan sanalar (`added_on`, `voucher_on`, `starts_on`, `ends_on`, `attendance.day`, `ad_spend.day`) — oddiy kalendar kuni, ular mintaqaga o'tkazilmaydi.

### 1.3. Xom va tozalangan qiymatlar

`raw_` bilan boshlanadigan maydon — manbadagi yozuvning o'zi, u tuzatilmaydi. Tozalangan qiymat yonida turadi: `raw_name` → `full_name`, `name_key`; `raw_course` → `course_id`; `raw_status` → `status_code`. Qoida yoki lug'at o'zgarsa, tozalangan qiymat xom yozuvdan qayta hisoblanadi.

Xom yozuv bor-u, tozalangani bo'sh bo'lsa (masalan, `raw_course` yozilgan, `course_id` bo'sh), qiymat «tanilmadi» sanaladi va Sozlamalarda lug'atga qo'shish uchun chiqadi.

### 1.4. Kalitlar va qayta yuklash

- `id` — ichki tartib raqami, tashqi tizimda ma'nosi yo'q.
- `external_id` — manbadagi xabarning kaliti, `row_key` — jadval faylidagi qatorning kaliti. Ikkalasi yagona va barqaror: shu ma'lumot qayta yuklansa, yangi qator qo'shilmaydi, mavjudi yangilanadi.
- `name_key` — ismlarni solishtirish kaliti (TZ 4.4): familiya va ism olinadi, otasining ismi kirmaydi. Alifbo, so'zlar tartibi va ko'p adashtiriladigan harflar unga ta'sir qilmaydi. Yagona emas: adashlarning kaliti bir xil.

### 1.5. Hosila maydonlar

Bular boshqa jadvallardan hisoblanadi, qo'lda tahrirlanmaydi va istalgan payt qaytadan yasaladi:

- `leads` dagi holat, javob va takroriylik maydonlari — `services/leads_state.py`, `services/duplicates.py`;
- `matches` — `services/matching`;
- `kpi_daily` — `services/metrics`.

### 1.6. JSON maydonni o'zgartirish

JSON qiymatni joyida o'zgartirsangiz, SQLAlchemy buni sezmaydi va bazaga yozmaydi: `course.aliases.append("montaj")` jimgina yo'qoladi. Yangi qiymat bering: `course.aliases = [*course.aliases, "montaj"]`.

### 1.7. O'chirish

Amalda qatorlar o'chirilmaydi: lidlar doim saqlanadi (TZ 4.5), kurs, tuman, operator va foydalanuvchida esa `is_active` belgisi olib tashlanadi. Shunga qaramay qator o'chirilsa, baza bunday yo'l tutadi:

| O'chirilgan qator | Natija |
|---|---|
| lid | telefonlari, hodisalari va `matches` qatori ham o'chadi; unga bog'langan takror arizalarda `duplicate_of_id` bo'shaydi |
| «Kursga yozilganlar» qatori | `matches` qatori ham o'chadi |
| fuqaro | davomati ham o'chadi; `matches.citizen_id` bo'shaydi |
| guruh | davomati ham o'chadi; fuqarolarning `group_id` maydoni bo'shaydi |
| lid manbasi | lidi bor manbani o'chirib bo'lmaydi |
| kurs, tuman, operator, foydalanuvchi, import, ustun moslash | unga qaragan havolalar bo'shaydi |

### 1.8. Shaxsiy ma'lumot

- Pasport va JShShIR hech bir jadvalda yo'q: bunday ustunlar importda o'qilmaydi, `row_key` ham ulardan yasalmaydi.
- Odamlarning ma'lumoti bor jadvallar: `leads`, `lead_phones`, `lead_events`, `sheet_enrollments`, `voucher_citizens`, `matches`, `users`; fayllar — `report_files` ro'yxatidagilar. Bazaning zaxira nusxasi ham shunday himoya qilinadi.
- Telefon faqat `lead_phones` da emas: u `leads.raw_text`, `lead_events.text` va `sheet_enrollments.raw_phone` ichida ham uchraydi. `phones:view` ruxsati yo'q rolga ko'rsatishda raqamlar shu joylarning hammasida yashiriladi (TZ 4.11).

## 2. Jadvallar qanday bog'langan

`A ──< B` — bitta A ga bir nechta B tegishli. `A ─── B` — birga bir.

```text
 sources ───┐
 courses ───┼──< leads ──< lead_phones
 districts ─┘      │  ├──< lead_events >── operators ──< users
                   │  └──< leads               takror ariza → birinchi lid (duplicate_of_id)
                   │
                   └─── matches >── voucher_citizens ──< attendance >── voucher_groups
                           │               └──>── voucher_groups        hozirgi guruhi (group_id)
 sheet_enrollments ────────┘

 operators ──< leads                 birinchi javob bergan va oxirgi holatni qo'ygan operator
 courses   ──< sheet_enrollments, voucher_citizens, voucher_groups, ad_spend
 districts ──< voucher_citizens

 import_mappings ──< import_batches ──< leads, lead_events, sheet_enrollments, voucher_citizens,
                                        voucher_groups, attendance, ad_spend
 users ──< import_batches, import_mappings, settings, api_tokens, report_files, audit_log

 Havolasi yo'q jadvallar: organizations, kpi_daily
```

`matches` da har bir lid va har bir «Kursga yozilganlar» qatori uchun bittadan yozuv bor; bir nechta lid bitta fuqaroga qarashi mumkin.

## 3. Markaz, odamlar va lug'atlar

### `organizations`

O'quv markazining o'zi: vaucher ro'yxatidagi qaysi muassasa «bizniki» ekanini shu jadval aytadi.

- **Bitta qator** — bizniki sanaladigan bitta muassasa (odatda jadvalda bitta qator bo'ladi).
- **Qayerdan** — boshlang'ich ro'yxat ([LUGATLAR.md](LUGATLAR.md)), keyin Sozlamalar sahifasi.

| Maydon | Turi | Izoh |
|---|---|---|
| `id` | butun son, PK | Ichki raqam |
| `name` | matn | To'liq rasmiy nomi |
| `short_name` | matn | Qisqa nomi, masalan TTA |
| `aliases` | JSON | Vaucher ro'yxatida uchraydigan boshqa yozilishlari (matnlar ro'yxati). Muassasa matnida `name`, `short_name` yoki shu variantlardan biri butun so'z bo'lib kelsa, fuqaro bizniki bo'ladi (`voucher_citizens.is_ours`) |
| `created_at` | vaqt | Qator qo'shilgan vaqt |

**Yagona kalit:** `name`.

### `users`

Panelga kira oladigan odamlar.

- **Bitta qator** — bitta hisob (akkaunt). Call-center operatori bu yerda bo'lishi shart emas: operatorlar alohida `operators` jadvalida.
- **Qayerdan** — admin Sozlamalarda qo'shadi, birinchi admin — server buyruq qatoridan.

| Maydon | Turi | Izoh |
|---|---|---|
| `id` | butun son, PK | Ichki raqam |
| `full_name` | matn | F.I.Sh.: import tarixi va audit jurnalida kim ekani shu ism bilan ko'rinadi |
| `login` | matn | Brauzerdan kirish nomi, kichik harflarda saqlanadi |
| `password_hash` | matn? | Parolning Argon2 xeshi, parolning o'zi saqlanmaydi. Bo'sh bo'lsa, faqat Telegram Mini App orqali kiriladi |
| `role` | kod | Huquqlar to'plami, quyidagi jadvalga qarang |
| `telegram_id` | butun son? | Odamning Telegram raqamli ID si: Mini App kirgan odamni shu bo'yicha taniydi. Bo'sh bo'lsa, Telegram orqali kira olmaydi |
| `operator_id` | → operators? | Bu hisob qaysi operatorniki. `operator` roli o'z ko'rsatkichlarini shu bog'lanish orqali ko'radi, unda majburiy |
| `is_active` | ha/yo'q | Yo'q bo'lsa, kira olmaydi. Hisob o'chirilmaydi: import tarixi va audit unga havola qiladi |
| `token_version` | butun son | Kirish tokenlari avlodi. Parol almashsa, hisob faolsizlantirilsa yoki «hamma qurilmalardan chiqish» bosilsa, bittaga oshadi va avval berilgan tokenlar darhol ishlamay qoladi |
| `last_login_at` | vaqt? | Oxirgi muvaffaqiyatli kirish; bo'sh — hali kirmagan |
| `updated_at` | vaqt | Qator oxirgi o'zgargan vaqt |
| `created_at` | vaqt | Hisob ochilgan vaqt |

**`role` kodlari** (`Role`, huquqlar — `core/permissions.py`)

| Kod | Ma'nosi |
|---|---|
| `admin` | Hamma sahifa, import, sozlamalar, foydalanuvchilar va tokenlar |
| `rahbar` | Hamma sahifani ko'radi va eksport qiladi; import va sozlamalar yo'q |
| `operator` | Bosh sahifa va o'z ko'rsatkichlari; telefon raqamlari qisman yashirin |

**Yagona kalitlar:** `login`; `telegram_id`.

### `operators`

Lidlar bilan ishlaydigan call-center operatorlari.

- **Bitta qator** — kanalda reaksiya qo'yadigan yoki izoh yozadigan bitta odam (yoki bot).
- **Qayerdan** — Sozlamalar sahifasi. Import hodisa muallifini shu tartibda taniydi: `telegram_id`, keyin `telegram_username`, keyin ism (`display_name` va `aliases`).

| Maydon | Turi | Izoh |
|---|---|---|
| `id` | butun son, PK | Ichki raqam |
| `display_name` | matn | Hisobot va ro'yxatlarda ko'rinadigan ism |
| `telegram_username` | matn? | Telegram username. `@` belgisi, `t.me` havolasi va katta-kichik harf solishtirishda ahamiyatsiz |
| `telegram_id` | butun son? | Telegram raqamli ID si — eng ishonchli belgi, chunki ism va username o'zgarishi mumkin |
| `aliases` | JSON | Eksportda uchraydigan boshqa ismlari (matnlar ro'yxati), masalan eski profil nomi |
| `counts_in_reports` | ha/yo'q | Yo'q bo'lsa, bu odamning reaksiya va izohlari saqlanadi, lekin hech bir ko'rsatkichga kirmaydi: lid holatiga ham, javob vaqtiga ham (rahbarning o'zi, yordamchi bot) |
| `is_active` | ha/yo'q | Hozir ishlaydimi. Ishdan ketgan operator o'chirilmaydi, eski ko'rsatkichlari qoladi |
| `created_at` | vaqt | Ro'yxatga qo'shilgan vaqt |

**Yagona kalitlar:** `telegram_username`; `telegram_id`.

### `courses`

Kurslar (yo'nalishlar) lug'ati.

- **Bitta qator** — hisobotlarda alohida ko'rinadigan bitta kurs.
- **Qayerdan** — boshlang'ich ro'yxat ([LUGATLAR.md](LUGATLAR.md)), keyin Sozlamalar sahifasi.

| Maydon | Turi | Izoh |
|---|---|---|
| `id` | butun son, PK | Ichki raqam; lid, guruh va fuqarolar shunga bog'lanadi |
| `code` | matn | O'zgarmas qisqa lotincha kalit, masalan `massaj`. Boshlang'ich ro'yxat qatorni shu bo'yicha topadi |
| `name` | matn | Ekranda va hisobotda ko'rinadigan nomi |
| `aliases` | JSON | Boshqa yozilishlari (matnlar ro'yxati): «videomontaj», «mobilografiya», «montaj» — bitta kurs. Tanilmagan yozuv Sozlamalarda shu yerga qo'shiladi |
| `sort_order` | butun son | Ro'yxat va filtrlardagi o'rni, kichigi oldinda |
| `is_active` | ha/yo'q | Yo'q bo'lsa, filtrlarda ko'rinmaydi. Yozilishlari baribir taniladi, shuning uchun eski va yangi hisobotlar o'zgarmaydi; faol kurs o'sha yozilishni olgan bo'lsa, lidlar faol kursga o'tadi |

**Yagona kalitlar:** `code`; `name`.

### `districts`

Tuman va shaharlar lug'ati.

- **Bitta qator** — bitta tuman yoki shahar; har viloyatda «tuman ko'rsatilmagan» degan umumiy qator ham bor.
- **Qayerdan** — boshlang'ich ro'yxat ([LUGATLAR.md](LUGATLAR.md)), keyin Sozlamalar sahifasi.

| Maydon | Turi | Izoh |
|---|---|---|
| `id` | butun son, PK | Ichki raqam; lid va fuqarolar shunga bog'lanadi |
| `code` | matn | O'zgarmas lotincha kalit, viloyati bilan: `toshkent-sh-chilonzor` |
| `name` | matn | Lotincha nomi, ekranda shu ko'rinadi. Har xil viloyatda bir xil nom bo'lishi mumkin, shuning uchun yagona emas |
| `name_cyr` | matn | Kirillcha nomi: vaucher ro'yxatidagi yozuvni tanish uchun. Bo'lmasa — bo'sh matn |
| `region` | matn | Viloyat nomi; ro'yxatda guruhlash va bir xil nomlarni ajratish uchun |
| `aliases` | JSON | Boshqa yozilishlari (matnlar ro'yxati), jumladan eski va ruscha nomlari |
| `sort_order` | butun son | Ro'yxat va filtrlardagi o'rni, kichigi oldinda |
| `is_active` | ha/yo'q | Yo'q bo'lsa, filtrlarda ko'rinmaydi. Yozilishlari baribir taniladi (kursdagi kabi) |

**Yagona kalit:** `code`.

### `sources`

Lid qaysi yo'l bilan kelgani.

- **Bitta qator** — bitta manba. Ro'yxat yopiq: yangi manba faqat kodga qo'shiladi (`SourceCode`).
- **Qayerdan** — boshlang'ich ro'yxat.

| Maydon | Turi | Izoh |
|---|---|---|
| `id` | butun son, PK | Ichki raqam; lidlar shunga bog'lanadi |
| `code` | kod | Manba kodi, kirish API sida ham shu yuboriladi |
| `name` | matn | Ekranda ko'rinadigan nomi |
| `sort_order` | butun son | Ro'yxat va filtrlardagi o'rni, kichigi oldinda |

**`code` kodlari** (`SourceCode`)

| Kod | Ma'nosi |
|---|---|
| `meta_form` | Instagram yoki Facebook reklamasidagi Meta lid formasi |
| `instagram_bot` | Instagram yozishmalariga javob beradigan bot |
| `site` | Saytdagi ariza formasi |
| `manual` | Xodim kanalga qo'lda yozgan lid |
| `other` | Boshqa yoki aniqlab bo'lmagan manba |

**Yagona kalit:** `code`.

## 4. Lidlar

### `leads`

Panelning asosiy jadvali: lidlar kanalidagi kartochkalar.

- **Bitta qator** — kanaldagi bitta kartochka, ya'ni bitta ariza. Bir odam ikki marta ariza qoldirsa, ikkita qator bo'ladi. Qatorlar o'chirilmaydi va birlashtirilmaydi (TZ 4.5).
- **Qayerdan** — Telegram eksporti yoki kirish API si. Holat, javob va takroriylik maydonlari hisoblanadi (1.5-band).

| Maydon | Turi | Izoh |
|---|---|---|
| `id` | butun son, PK | Ichki raqam |
| `external_id` | matn | Manbadagi kalit: Telegramda `tg:<chat>:<xabar>`, kirish API sida yuboruvchi bergan qiymat. Qayta yuklashda lid shu bo'yicha topiladi. Kanal posti hali yuklanmagan bo'lsa, vaqtincha guruhdagi nusxaning kaliti turadi |
| `thread_external_id` | matn? | Kanal postining muhokama guruhidagi avtomatik nusxasi kaliti. Izohlar shu nusxaga javob bo'lib yoziladi va u orqali lidga bog'lanadi. Bo'sh — nusxa hali yuklanmagan yoki lid Telegramdan emas |
| `source_id` | → sources | Lid qaysi yo'l bilan kelgani |
| `received_at` | vaqt | Kartochka kanalga tushgan lahza; javob vaqti shundan sanaladi |
| `received_day` | sana | `received_at` ning Toshkent kuni; davr filtri va guruhlash shu bo'yicha |
| `raw_text` | matn | Kartochkaning to'liq matni, o'zgarishsiz (ichida telefon ham bor). Parser yaxshilansa, lid shundan qayta o'qiladi |
| `parse_state` | kod | Kartochka qanchalik tushunilgani |
| `parse_format` | matn? | Tanilgan kartochka formatining nomi, masalan `meta_forma`. Ma'lum formatga o'xshamasa: `labelled` — maydon nomlari bor, `short` — nomsiz qisqa yozuv. `api+name+district` — lid API dan kelgan va shu maydonlarni yuboruvchining o'zi aytgan (kartochkadagidan boshqacha): import va qayta hisoblash ularni o'zgartirmaydi. Bo'sh — kartochka tanilmagan |
| `raw_name` | matn | Kartochkadagi ism, qanday yozilgan bo'lsa shunday; ism yo'q bo'lsa — bo'sh matn |
| `full_name` | matn | Ekranda ko'rinadigan tozalangan ism: lotin yozuvida, familiya — ism — otasining ismi tartibida |
| `last_name` | matn? | Familiya; ajratib bo'lmasa — bo'sh |
| `first_name` | matn? | Ism; «Dilnoza» kabi bitta so'z shu yerga tushadi |
| `middle_name` | matn? | Otasining ismi |
| `name_key` | matn | Solishtirish kaliti (1.4-band); ism yo'q bo'lsa — bo'sh matn |
| `name_level` | kod | Ism to'liqligi. Solishtirish qoidalari shunga qarab tanlanadi: Q2 faqat `first_only` uchun |
| `age` | butun son? | Kartochkadagi yosh; bo'sh — yozilmagan yoki yoshga o'xshamaydigan son. «Mos» yoki «mos emas» belgisi saqlanmaydi, ko'rsatishda `leads.min_age` sozlamasi bilan solishtiriladi |
| `raw_district` | matn? | Kartochkadagi tuman yozuvi |
| `district_id` | → districts? | Tanilgan tuman; yozuv bor-u, bu maydon bo'sh bo'lsa — «tanilmadi» |
| `raw_course` | matn? | Kartochkadagi kurs yozuvi, bir nechta kurs bo'lsa hammasi |
| `course_id` | → courses? | Asosiy kurs — yozuvda birinchi tanilgani. Kurs kesimidagi hisobot shu bo'yicha |
| `extra_course_ids` | JSON | O'sha kartochkada tanlangan qolgan kurslar (`courses.id` lar ro'yxati) |
| `current_status` | kod? | Qo'ng'iroqning hozirgi natijasi. Hamma reaksiyaning vaqti aniq bo'lsa — eng oxirgisi, birortasiniki taxminiy bo'lsa — `status_map.priority` tartibida birinchi turgani. Bo'sh — «holatsiz» |
| `current_status_at` | vaqt? | Shu holatni bergan reaksiya vaqti |
| `status_operator_id` | → operators? | Shu holatni qo'ygan operator; bo'sh — holat yo'q yoki operator noma'lum |
| `first_response_at` | vaqt? | Vaqti aniq birinchi reaksiya yoki izoh. Javob yo'q bo'lsa yoki hamma vaqt taxminiy bo'lsa — bo'sh |
| `first_response_sec` | butun son? | Lid kelganidan birinchi javobgacha o'tgan soniya, kechasi va dam olish kunlari bilan |
| `first_response_work_sec` | butun son? | O'sha oraliqning ish vaqtiga to'g'ri kelgan qismi, soniyada (`work` sozlamasi) |
| `responder_id` | → operators? | Birinchi javob bergan operator. Vaqti aniq hodisa bo'lmasa, operatori ma'lum birinchi hodisadan olinadi. Bo'sh — javob yo'q yoki operator noma'lum |
| `events_count` | butun son | Reaksiya va izohlar soni; hisobotda sanalmaydigan operatorlarniki kirmaydi, keyin olib tashlangan reaksiya kiradi. 0 — lidga hali hech kim tegmagan, qarovsiz lidlar shundan topiladi |
| `comments_count` | butun son | Shulardan izohlar soni |
| `duplicate_of_id` | → leads? | Shu odamning eng birinchi arizasi; zanjir bo'lmaydi, uchinchi ariza ham birinchisiga bog'lanadi. Bo'sh — bu arizaning o'zi birinchi |
| `import_batch_id` | → import_batches? | Qatorni qo'shgan yoki oxirgi marta o'zgartirgan import; bo'sh — fayldan kelmagan |
| `updated_at` | vaqt | Qator oxirgi o'zgargan vaqt; hosila maydonlar qayta hisoblanganda ham yangilanadi |
| `created_at` | vaqt | Lid bazaga birinchi yozilgan vaqt (kanalga tushgan vaqt emas) |

Ariza takror sanaladi, agar asosiy telefoni oldingi arizaniki bilan bir xil bo'lsa yoki ism kaliti va istalgan bitta telefoni mos kelsa (TZ 4.5). Davrdagi noyob odamlar soni — birinchi arizalarning takrorlanmaydigan soni: har bir lid uchun `duplicate_of_id`, u bo'sh bo'lsa `id` olinadi.

**`parse_state` kodlari** (`ParseState`)

| Kod | Ma'nosi |
|---|---|
| `ok` | Tushunildi: ism yoki telefon va yana kamida bitta maydon topildi |
| `partial` | Foydali ma'lumot bor, lekin kam: masalan, faqat telefon |
| `unrecognized` | Tanilmadi: «tanilmadi» ro'yxatida turadi, lidlar soniga qo'shilmaydi (QARORLAR 19) |

**`name_level` kodlari** (`NameLevel`)

| Kod | Ma'nosi |
|---|---|
| `none` | Ism yo'q yoki o'qib bo'lmaydi |
| `first_only` | Familiyasiz: faqat ism, yonida otasining ismi bo'lishi mumkin |
| `first_last` | Ism va familiya |
| `full` | Familiya, ism va otasining ismi |

**`current_status` kodlari** (`LeadStatus`; qaysi reaksiya qaysi kod ekani — `status_map` sozlamasida)

| Kod | Ma'nosi |
|---|---|
| `kotarmadi` | Telefonni ko'tarmadi |
| `keladi` | Keladi |
| `rad_etdi` | Rad etdi |
| `raqam_yoq` | Raqam yo'q, umuman bog'lanib bo'lmaydi |
| `oylayapti` | O'ylab ko'radi yoki Telegramdan yozadi |

**Yagona kalitlar:** `external_id`; `thread_external_id`.

**Muhim indekslar:** `received_day` — davr hisobotlari; `first_response_at` — operatorlarning javob vaqti (PostgreSQL da ikkalasining ichida hisobotga kerakli qisqa ustunlar ham bor, shuning uchun uzun matnli qatorlar o'qilmaydi); `received_at` — ro'yxat tartibi va qarovsiz lidlar; `responder_id` — operatorning lidlari; `parse_state` — tanilmaganlar ro'yxati; `name_key`, `duplicate_of_id` — takror arizalar.

### `lead_phones`

Lidning telefon raqamlari.

- **Bitta qator** — kartochkada yozilgan bitta raqam. Telefonsiz lidda qator bo'lmaydi.
- **Qayerdan** — kartochka matni; `services/normalize` ajratadi va tozalaydi.

| Maydon | Turi | Izoh |
|---|---|---|
| `id` | butun son, PK | Ichki raqam |
| `lead_id` | → leads | Raqam qaysi lidniki |
| `position` | butun son | Kartochkadagi tartibi, 0 dan boshlab |
| `e164` | matn? | Tozalangan raqam: `+998XXXXXXXXX`. Yaroqsiz raqamda bo'sh |
| `raw` | matn | Kartochkadagi yozilishi; yaroqsiz raqamni odam ko'zi bilan tekshirish uchun |
| `is_primary` | ha/yo'q | Asosiy raqam. Takror arizalar avvalo shu bo'yicha topiladi |
| `is_valid` | ha/yo'q | 9 yoki 12 xonali qoidaga (TZ 4.4) mos kelganmi. Yaroqsiz raqam ulushi «Ma'lumot sifati»da ko'rinadi |

**Yagona kalit:** `lead_id` + `position`.

**Muhim indeks:** `e164` — bir xil raqamli lidlarni topish.

### `lead_events`

Operatorlar lid ustida qilgan ishlar tarixi.

- **Bitta qator** — bitta reaksiya yoki bitta izoh.
- **Qayerdan** — Telegram eksporti yoki kirish API si. Lidning holati va javob vaqti shu qatorlardan hisoblanadi.

| Maydon | Turi | Izoh |
|---|---|---|
| `id` | butun son, PK | Ichki raqam |
| `external_id` | matn | Hodisaning barqaror kaliti: takror yuklansa, ikkinchi qator paydo bo'lmaydi. Izohda — xabarning kaliti, reaksiyada — `<xabar>:r:<emoji>:<kim>` |
| `lead_id` | → leads | Hodisa qaysi lid ostida |
| `kind` | kod | Reaksiya yoki izoh |
| `occurred_at` | vaqt | Hodisa vaqti. `time_estimated` belgisi bo'lsa — taxminiy: eng yaqin izohning yoki postning vaqti |
| `occurred_day` | sana | `occurred_at` ning Toshkent kuni; operator ko'rsatkichlari shu bo'yicha guruhlanadi (QARORLAR 20) |
| `time_estimated` | ha/yo'q | Ha bo'lsa, manba reaksiya qachon qo'yilganini aytmagan. Bunday hodisa javob vaqti hisobiga kirmaydi (QARORLAR 22) |
| `status_code` | kod? | Reaksiya bildirgan holat: `leads.current_status` kodlaridan biri. Izohda va jadvalda yo'q reaksiyada bo'sh |
| `emoji` | matn? | Reaksiyaning o'zi. Reaksiya-holat jadvali o'zgarsa, `status_code` shundan qayta aniqlanadi |
| `text` | matn? | Izoh matni: «2 marta qildim, ko'tarmadi». Reaksiyada va matnsiz ovozli xabar yoki rasmda bo'sh |
| `operator_id` | → operators? | Kim qilgani; bo'sh — «noma'lum» |
| `operator_inferred` | ha/yo'q | Ha bo'lsa, manba reaksiya egasini aytmagan va operator eng yaqin izoh muallifidan olingan (QARORLAR 8) |
| `raw_actor` | matn? | Muallif manbada qanday yozilgan bo'lsa shunday: ismi yoki username |
| `raw_actor_id` | matn? | Manbadagi muallif ID si: odamda faqat raqam, kanal yoki guruhda old qo'shimcha bilan (`channel123`). Operator keyinroq qo'shilsa, eski hodisalari shu orqali unga bog'lanadi |
| `removed_at` | vaqt? | Reaksiya olib tashlangani aniqlangan vaqt: keyingi eksportda u yo'q yoki qaytadan qo'yilgan. Qator tarixda qoladi, lekin joriy holatga ta'sir qilmaydi |
| `import_batch_id` | → import_batches? | Qatorni qo'shgan yoki oxirgi marta o'zgartirgan import; bo'sh — fayldan kelmagan |

**`kind` kodlari** (`EventKind`)

| Kod | Ma'nosi |
|---|---|
| `reaction` | Postga qo'yilgan reaksiya |
| `comment` | Post ostiga yozilgan izoh |

**Yagona kalit:** `external_id`.

**Muhim indekslar:** `lead_id` + `occurred_at` — lid tarixi; `occurred_day` — operatorlar jadvali (PostgreSQL da unga kerakli ustunlar bilan); `operator_id` + `occurred_day` — bitta operatorning ishi; `raw_actor_id` — operatorni keyin bog'lash.

## 5. Yozilganlar, vaucher tizimi va solishtirish

### `sheet_enrollments`

«Kursga yozilganlar» jadvali.

- **Bitta qator** — o'sha jadvaldagi bitta qator, ya'ni bitta odamning bitta kursga yozilishi.
- **Qayerdan** — egasi Google Sheets dan yuklab olgan XLSX yoki CSV fayl; panel jadvalga o'zi ulanmaydi.

| Maydon | Turi | Izoh |
|---|---|---|
| `id` | butun son, PK | Ichki raqam |
| `row_key` | matn | Ism kaliti, birinchi telefon va kursdan hisoblangan kalit. Qator raqami unga kirmaydi: jadvalda qatorlar surilsa ham, qayta yuklash yangi yozuv yaratmaydi |
| `sheet_name` | matn | Fayl ichidagi varaq nomi; CSV da bo'sh matn |
| `row_number` | butun son | Oxirgi yuklangan fayldagi qator raqami — asl jadvaldan topib tekshirish uchun |
| `raw_phone` | matn | Telefon katagidagi yozuv, qanday bo'lsa shunday |
| `phones` | JSON | Shu yozuvdan ajratilgan yaroqli raqamlar (`+998XXXXXXXXX` ko'rinishida ro'yxat) |
| `raw_course` | matn? | Kurs katagidagi yozuv |
| `course_id` | → courses? | Tanilgan asosiy kurs; yozuv bor-u, bo'sh bo'lsa — «tanilmadi» |
| `extra_course_ids` | JSON | Katakda yana kurs yozilgan bo'lsa, ularning `courses.id` lari |
| `voucher_note` | matn? | Xodimning vaucher bo'yicha izohi, faqat ko'rsatish uchun: solishtirishga ta'sir qilmaydi |
| `is_active` | ha/yo'q | Yo'q bo'lsa, qator eng so'nggi to'liq faylda uchramagan: jadvaldan olib tashlangan yoki ismi tuzatilib, yangi qatorga aylangan |
| `import_batch_id` | → import_batches? | Qatorni qo'shgan yoki oxirgi marta o'zgartirgan import; bo'sh — fayldan kelmagan |
| `raw_name` | matn | F.I.Sh. katagidagi yozuv |
| `full_name` | matn | Tozalangan ism, lotin yozuvida |
| `last_name` | matn? | Familiya; ajratib bo'lmasa — bo'sh |
| `first_name` | matn? | Ism |
| `middle_name` | matn? | Otasining ismi |
| `name_key` | matn | Solishtirish kaliti, `leads.name_key` bilan bir xil qoidada |
| `name_level` | kod | Ism to'liqligi, `leads.name_level` kodlari |
| `updated_at` | vaqt | Qator oxirgi o'zgargan vaqt |
| `created_at` | vaqt | Qator bazaga birinchi yozilgan vaqt |

**Yagona kalit:** `row_key`.

### `voucher_citizens`

Davlat vaucher tizimidagi fuqarolar — solishtirishning ikkinchi tomoni.

- **Bitta qator** — vaucher ro'yxatidagi bitta qator, ya'ni fuqaroning bitta arizasi. Bir odam tizimga ikki marta ariza bergan bo'lsa, u ikki qatorda turadi.
- **Qayerdan** — xodim tizimdan yuklab olgan Excel. Panel tizimga kirmaydi. Davomat faylida bor-u, ro'yxatda hali uchramagan o'quvchi ham shu yerga yoziladi (`origin`).

| Maydon | Turi | Izoh |
|---|---|---|
| `id` | butun son, PK | Ichki raqam |
| `row_key` | matn | Qatorning barqaror kaliti. Holat unga kirmaydi: «o'qiyapti» «tugatgan»ga aylanganda shu qator yangilanadi |
| `origin` | kod | Fuqaro bazaga qaysi fayldan kirgani |
| `application_no` | matn? | Tizimdagi ariza raqami, faylda shunday ustun bo'lsa |
| `phones` | JSON | Yaroqli telefonlar ro'yxati; faylda telefon bo'lmasa — bo'sh ro'yxat. Q2(a) qoidasi shundan foydalanadi |
| `raw_district` | matn? | Fayldagi tuman yozuvi (odatda kirillda) |
| `district_id` | → districts? | Tanilgan tuman; vaucher qamrovi va oylik tabel shu bo'yicha ajratiladi |
| `institution` | matn? | Ta'lim muassasasi, fayldagi yozilishi bilan |
| `is_ours` | ha/yo'q | Muassasa bizniki ekani (`organizations` nomlari bo'yicha). Sukut bo'yicha solishtirishda faqat shular nomzod (QARORLAR 7) |
| `raw_direction` | matn? | Fayldagi yo'nalish yozuvi |
| `course_id` | → courses? | Yo'nalishga mos kurs; Q3 qoidasi lidning kursini shu bilan solishtiradi |
| `raw_status` | matn? | Fayldagi holat matni, masalan «Ўқишни тугатган» |
| `status_code` | kod? | Shu matnning kodi; matn va kod mosligi import ustasida bir marta beriladi. Bo'sh — faylda holat yo'q yoki matniga kod tanlanmagan |
| `added_on` | sana? | Tizimga qo'shilgan sana. Q2 faqat `matching.added_since` kuni yoki undan keyin qo'shilganlarga qaraydi |
| `voucher_on` | sana? | Vaucher berilgan sana. Q3 faqat `matching.voucher_since` kuni yoki undan keyingilarga qaraydi. Bo'sh — vaucher hali berilmagan yoki faylda yo'q |
| `is_active` | ha/yo'q | Yo'q — qator vaucher ro'yxatining oxirgi to'liq faylida uchramadi (o'chirilmaydi, lekin solishtirish, guruh va tabelda qatnashmaydi). Davomat faylidan kelgan fuqaroga bu qoida qo'llanmaydi |
| `group_id` | → voucher_groups? | Hozirgi guruhi; bo'sh — hali guruhga olinmagan |
| `import_batch_id` | → import_batches? | Qatorni qo'shgan yoki oxirgi marta o'zgartirgan import; bo'sh — fayldan kelmagan |
| `raw_name` | matn | Ro'yxatdagi F.I.Sh. (kirillda) |
| `full_name` | matn | Tozalangan ism, lotin yozuvida |
| `last_name` | matn? | Familiya; ajratib bo'lmasa — bo'sh |
| `first_name` | matn? | Ism; Q2 va Q3 qoidalari shuni solishtiradi |
| `middle_name` | matn? | Otasining ismi |
| `name_key` | matn | Solishtirish kaliti, `leads.name_key` bilan bir xil qoidada |
| `name_level` | kod | Ism to'liqligi, `leads.name_level` kodlari |
| `updated_at` | vaqt | Qator oxirgi o'zgargan vaqt |
| `created_at` | vaqt | Qator bazaga birinchi yozilgan vaqt (tizimga qo'shilgan sana emas) |

**`status_code` kodlari** (`VoucherStatus`)

| Kod | Ma'nosi |
|---|---|
| `ariza` | Ariza berilgan, vaucher hali chiqmagan |
| `berilgan` | Vaucher berilgan, o'qish boshlanmagan |
| `oqiyapti` | O'qiyapti |
| `tugatgan` | O'qishni tugatgan |
| `rad_etilgan` | Rad etilgan yoki bekor qilingan |
| `boshqa` | Yuqoridagilarning hech biriga to'g'ri kelmaydi, asl matni `raw_status` da |

**`origin` kodlari** (`CitizenOrigin`)

| Kod | Ma'nosi |
|---|---|
| `voucher` | Vaucher ro'yxatidan |
| `attendance` | Davomat faylidan: vaucher ro'yxatida hali uchramagan |

**Yagona kalit:** `row_key`.

**Muhim indekslar:** `name_key`, `added_on` — solishtirish nomzodlari; `is_ours` + `status_code` — qamrov va voronka; `district_id` — tabel; `group_id` — guruh ro'yxati; `application_no` — davomat faylidagi odamni topish.

### `voucher_groups`

O'quv guruhlari.

- **Bitta qator** — vaucher tizimidagi bitta guruh.
- **Qayerdan** — davomat va guruhlar fayli yoki vaucher ro'yxatidagi guruh ustuni.

| Maydon | Turi | Izoh |
|---|---|---|
| `id` | butun son, PK | Ichki raqam |
| `code` | matn | Guruhning tizimdagi kodi; qayta yuklashda guruh shu bo'yicha topiladi |
| `raw_direction` | matn? | Fayldagi yo'nalish yozuvi |
| `course_id` | → courses? | Yo'nalishga mos kurs; bo'sh — «tanilmadi» |
| `starts_on` | sana? | O'qish boshlangan kun |
| `ends_on` | sana? | O'qish tugagan yoki tugashi rejalangan kun |
| `planned_hours` | kasr son | Rejadagi soat, odatda 120 (TZ 2.4) |
| `held_hours` | kasr son | Hozirgacha o'tilgan soat. `planned_hours` ga yetganda guruh tugagan sanaladi va 60 soat sharti tekshiriladi |
| `import_batch_id` | → import_batches? | Qatorni qo'shgan yoki oxirgi marta o'zgartirgan import; bo'sh — fayldan kelmagan |
| `updated_at` | vaqt | Qator oxirgi o'zgargan vaqt |
| `created_at` | vaqt | Guruh bazaga birinchi yozilgan vaqt |

**Yagona kalit:** `code`.

### `attendance`

Davomat: imtihonga qo'yish sharti va oylik tabel shundan hisoblanadi.

- **Bitta qator** — bitta o'quvchi bitta guruhda bitta kunda qatnashgan soat.
- **Qayerdan** — davomat fayli.

| Maydon | Turi | Izoh |
|---|---|---|
| `id` | butun son, PK | Ichki raqam |
| `citizen_id` | → voucher_citizens | O'quvchi |
| `group_id` | → voucher_groups | Dars qaysi guruhda bo'lgani. O'quvchi guruhini almashtirsa, eski soatlari eski guruhida qoladi |
| `day` | sana | Dars kuni |
| `hours` | kasr son | Shu kuni qatnashgan soati, 0,01 aniqlikda. Bir kunda ikki dars bo'lsa — yig'indisi. Imtihonga qo'yilish uchun o'quvchining guruhdagi yig'indisi kamida 60 bo'lishi kerak (`exam` sozlamasi) |
| `import_batch_id` | → import_batches? | Qatorni qo'shgan yoki oxirgi marta o'zgartirgan import; bo'sh — fayldan kelmagan |

**Yagona kalit:** `citizen_id` + `group_id` + `day` — tuzatilgan fayl qayta yuklansa, soat yangilanadi.

**Muhim indekslar:** `citizen_id` + `group_id` + `day` — tinglovchining o'z guruhidagi soatlari (PostgreSQL da `hours` ham indeksning ichida); `group_id` + `day` — guruh davomati.

### `matches`

Lid yoki jadval qatori vaucher tizimida bormi — solishtirish natijasi (TZ 4.6).

- **Bitta qator** — bitta lidning yoki bitta «Kursga yozilganlar» qatorining javobi. Har biriga bittadan yozuv, qayta hisoblanganda shu yozuv yangilanadi.
- **Qayerdan** — `services/matching` hisoblaydi; qo'lda o'zgartirilmaydi.

| Maydon | Turi | Izoh |
|---|---|---|
| `id` | butun son, PK | Ichki raqam |
| `lead_id` | → leads? | Tekshirilgan lid. `sheet_enrollment_id` bilan aynan bittasi to'ldiriladi, buni baza tekshiradi |
| `sheet_enrollment_id` | → sheet_enrollments? | Tekshirilgan jadval qatori |
| `citizen_id` | → voucher_citizens? | Topilgan fuqaro; natija «yo'q» bo'lsa — bo'sh |
| `is_found` | ha/yo'q | Natija: «bor» yoki «yo'q» |
| `rule` | kod? | Birinchi mos kelgan qoida; natija «yo'q» bo'lsa — bo'sh |
| `confidence` | kasr son? | Ism o'xshashligi, 0 dan 1 gacha. `matching` sozlamasidagi ikki chegara bilan solishtiriladi; topilmasa — bo'sh |
| `flags` | JSON | Natija yonidagi belgilar (kodlar ro'yxati), belgi bo'lmasa — bo'sh ro'yxat |
| `detail` | JSON | Natija izohi: nima mos kelgani va boshqa nomzodlar. Faqat tushuntirish uchun, hisobga kirmaydi |
| `rules_version` | matn | Hisoblashda ishlatilgan qoida va sozlamalar versiyasi; sozlama o'zgarsa, eskirgan natija shundan bilinadi |
| `computed_at` | vaqt | Hisoblangan vaqt |

**`rule` kodlari** (`MatchRule`; tekshirish tartibi yuqoridan pastga)

| Kod | Ma'nosi |
|---|---|
| `Q1` | F.I.Sh. mos (kamida ism va familiya) |
| `Q2a` | Lidda faqat ism bor; telefoni ham mos, fuqaro `matching.added_since` dan boshlab qo'shilgan |
| `Q2b` | Lidda faqat ism bor; shu muddatda qo'shilganlar orasida bunday ismli fuqaro yagona |
| `Q3` | Ism va kurs yo'nalishi mos, vaucher `matching.voucher_since` dan boshlab berilgan |

**`flags` kodlari** (`MatchFlag`)

| Kod | Ma'nosi |
|---|---|
| `tekshirib_koring` | Natija «bor», lekin ism aynan bir xil emas — odam ko'zi bilan tekshirsin |
| `bir_nechta_nomzod` | Bir nechta fuqaro teng mos keldi, bittasi tanlandi |
| `ism_yoq` | Lidda ism yo'q, solishtirib bo'lmadi |

**Yagona kalitlar:** `lead_id`; `sheet_enrollment_id`.

**Muhim indekslar:** `lead_id` — hisobotlarda lidga ulash (PostgreSQL da natija ustunlari bilan); `is_found` + `rule` — sahifa filtri; `citizen_id` — fuqaroga bog'langan lidlar.

## 6. Reklama va ko'rsatkichlar

### `ad_spend`

Reklama sarfi.

- **Bitta qator** — bitta e'lonning bitta kundagi natijasi.
- **Qayerdan** — Meta reklama kabinetidan yuklab olingan CSV.

| Maydon | Turi | Izoh |
|---|---|---|
| `id` | butun son, PK | Ichki raqam |
| `row_key` | matn | Kun, kampaniya, guruh va e'londan yasalgan kalit: kabinet raqamni keyin aniqlashtirsa, shu qator yangilanadi |
| `day` | sana | Sarf kuni, reklama kabinetidagi sana bo'yicha |
| `campaign` | matn | Kampaniya nomi |
| `ad_set` | matn? | E'lonlar guruhi nomi; hisobotda bu kesim bo'lmasa — bo'sh |
| `ad` | matn? | E'lon nomi; hisobotda bu kesim bo'lmasa — bo'sh |
| `spend` | kasr son | Sarflangan pul, `currency` valyutasida; panel so'mga o'tkazmaydi |
| `currency` | matn | Valyuta kodi, masalan USD; faylda bo'lmasa — bo'sh matn. Har xil valyutadagi sarf bir-biriga qo'shilmaydi (QARORLAR 26) |
| `impressions` | butun son? | E'lon necha marta ko'rsatilgani. Bo'sh — hisobotda bunday ustun yo'q (nol emas) |
| `clicks` | butun son? | Bosishlar soni. Bo'sh — hisobotda bunday ustun yo'q |
| `reported_leads` | butun son? | Kabinetning o'zi sanagan lidlar. Ma'lumot uchun: lid narxi kanaldagi lidlar (`leads`) bo'yicha hisoblanadi |
| `course_id` | → courses? | Kampaniya yoki guruh nomidan tanilgan kurs; kurs bo'yicha narx shundan. Bo'sh — nomda kurs yo'q |
| `import_batch_id` | → import_batches? | Qatorni qo'shgan yoki oxirgi marta o'zgartirgan import; bo'sh — fayldan kelmagan |
| `updated_at` | vaqt | Qator oxirgi o'zgargan vaqt |
| `created_at` | vaqt | Qator bazaga birinchi yozilgan vaqt |

**Yagona kalit:** `row_key`.

**Muhim indeks:** `day` + `campaign` — davr va kampaniya kesimi.

### `kpi_daily`

Oldindan hisoblangan kunlik sonlar: bosh sahifa va grafiklar tez ochilishi uchun.

- **Bitta qator** — bitta kun va bitta kesim qiymati (masalan, 22-dekabr, kurs: Massaj).
- **Qayerdan** — import tugagach `services/metrics` hisoblaydi. Asl ma'lumot emas: jadvalni bo'shatib, qayta to'ldirsa bo'ladi. Formulalar — [KORSATKICHLAR.md](KORSATKICHLAR.md).

| Maydon | Turi | Izoh |
|---|---|---|
| `day` | sana, PK | Toshkent kuni: lid kelgan kun, operator kesimida esa operator harakat qilgan kun (QARORLAR 20) |
| `dimension` | kod, PK | Kesim turi |
| `key` | butun son, PK | Kesim qiymatining `id` si: kurs, tuman, manba yoki operator. 0 — «noma'lum», `all` kesimida doim 0 |
| `leads` | butun son | Lidlar soni; tanilmagan kartochkalar kirmaydi (QARORLAR 19) |
| `first_time` | butun son | Shulardan birinchi arizalar (`duplicate_of_id` bo'sh). Davrdagi noyob odamlar soni emas: ilgari ham ariza bergan odam bu yerga kirmaydi |
| `processed` | butun son | Ishlov berilganlar: kamida bitta reaksiya yoki izohi bor lidlar |
| `kotarmadi` | butun son | Joriy holati «ko'tarmadi» bo'lgan lidlar |
| `keladi` | butun son | Joriy holati «keladi» bo'lgan lidlar |
| `rad_etdi` | butun son | Joriy holati «rad etdi» bo'lgan lidlar |
| `raqam_yoq` | butun son | Joriy holati «raqam yo'q» bo'lgan lidlar |
| `oylayapti` | butun son | Joriy holati «o'ylayapti» bo'lgan lidlar |
| `no_status` | butun son | Holatsiz lidlar: reaksiya yo'q yoki u holat bildirmaydi |
| `in_voucher` | butun son | Vaucher tizimida «bor» deb topilgan lidlar (`matches.is_found`, fuqaro ro'yxatda faol) |
| `studying` | butun son | Topilgan fuqarosining holati `oqiyapti` bo'lgan lidlar |
| `finished` | butun son | Topilgan fuqarosining holati `tugatgan` bo'lgan lidlar |

Lid kesimlarida (hammasi, kurs, tuman, manba) sonlar kunlar bo'yicha qo'shiladi: davr uchun qiymat — kunlar yig'indisi. Operator kesimida qo'shilmaydi: ikki kun ishlangan bitta lid ikki marta sanaladi, shuning uchun u faqat kunlik grafik uchun. Mediana va noyob odamlar soni qo'shilmaydi, ular har safar `leads` dan hisoblanadi. Operator kesimida holat ustunlari lidning joriy holatini emas, shu operatorning o'zi qo'ygan oxirgi holatni sanaydi (QARORLAR 20).

**`dimension` kodlari** (`KpiDimension`)

| Kod | Ma'nosi |
|---|---|
| `all` | Hammasi, kesimsiz |
| `course` | Kurslar bo'yicha |
| `district` | Tumanlar bo'yicha |
| `source` | Lid manbalari bo'yicha |
| `operator` | Operatorlar bo'yicha |

## 7. Import va xizmat jadvallari

### `import_batches`

Importlar tarixi. Har bir import qilingan qator o'z yozuviga shu yerdan havola oladi (`import_batch_id`).

- **Bitta qator** — bitta yuklangan fayl va u bilan nima bo'lgani.
- **Qayerdan** — Import sahifasi (`services/importers/service.py`).

| Maydon | Turi | Izoh |
|---|---|---|
| `id` | butun son, PK | Ichki raqam |
| `kind` | kod? | Fayl turi. Bo'sh — tur hali aniqlanmagan, foydalanuvchi tanlaydi |
| `status` | kod | Import qaysi bosqichda |
| `file_name` | matn | Foydalanuvchi faylining nomi, faqat ekranda ko'rsatish uchun |
| `file_size` | butun son | Hajmi, baytda |
| `sha256` | matn | Fayl mazmunining xeshi. Shu fayl avval muvaffaqiyatli import qilingan bo'lsa, qayta ishlanmaydi. Yagona emas: foydalanuvchi ataylab qayta yuklashi mumkin |
| `stored_name` | matn? | `DATA_DIR/uploads` dagi vaqtinchalik nomi. Import tugab, fayl o'chirilgach bo'shaydi |
| `uploaded_by_id` | → users? | Kim yuklagani |
| `mapping_id` | → import_mappings? | Qaysi ustun moslash ishlatilgani; Telegram eksportida ustun yo'q, shuning uchun bo'sh |
| `options` | JSON | Ustadagi ha/yo'q savollarining shu fayl uchun javoblari |
| `started_at` | vaqt? | Ishlov boshlangan vaqt; bo'sh — navbatda yoki ustunlar kutilmoqda |
| `finished_at` | vaqt? | Tugagan yoki to'xtagan vaqt. Har tur bo'yicha oxirgi `done` vaqti — «ma'lumot qachon yangilangan» |
| `rows_total` | butun son | Jami qatorlar: quyidagi to'rttasining yig'indisi |
| `rows_new` | butun son | Bazaga yangi qo'shilganlar |
| `rows_updated` | butun son | Bazada bor edi, qiymati o'zgardi |
| `rows_skipped` | butun son | O'zgarmagan yoki ataylab o'tkazib yuborilgan |
| `rows_error` | butun son | Xato sababli olinmagan |
| `errors` | JSON | Qatorlardagi muammolar ro'yxati, ko'pi bilan 500 ta: qator raqami, ustun, xato kodi va tafsiloti. Butun shaxsiy yozuv bu yerga yozilmaydi |
| `summary` | JSON | Import chiqmagan bo'lsa — sababi, aks holda turga xos qo'shimcha hisoblagichlar |
| `created_at` | vaqt | Fayl yuklangan vaqt |

**`kind` kodlari** (`ImportKind`)

| Kod | Ma'nosi |
|---|---|
| `telegram` | Telegram Desktop eksporti: lidlar kanali yoki muhokama guruhi |
| `sheet` | «Kursga yozilganlar» jadvali |
| `voucher` | Vaucher tizimi ro'yxati |
| `attendance` | Davomat va guruhlar |
| `ads` | Meta reklama sarfi |

**`status` kodlari** (`ImportStatus`)

| Kod | Ma'nosi |
|---|---|
| `uploaded` | Fayl qabul qilindi, turi aniqlanmadi — foydalanuvchi tanlaydi |
| `needs_mapping` | Ustunlarni moslash ustasining javobi kutilmoqda; sababi savol bo'lsa, `summary` da kodi turadi (`looks_partial`) |
| `running` | Ishlanmoqda yoki oldingi import tugashini kutmoqda |
| `done` | Tugadi; ayrim qatorlar xato bo'lishi mumkin (`rows_error`) |
| `failed` | Import chiqmadi, bazadagi ma'lumot o'zgarmadi; sababi `summary` da |

**Muhim indekslar:** `sha256` — faylni qayta tanish; `kind` + `created_at` — tarix va manbaning yangiligi.

### `import_mappings`

Ustunlarni moslash ustasining eslab qolgan javoblari.

> **TZ 4.3 ro'yxatida yo'q, qo'shimcha jadval.** Sababi: TZ 4.9 ustadagi tanlovni saqlab, keyingi safar avtomatik qo'llashni talab qiladi. `settings` ichida saqlash mumkin edi, lekin sarlavhalar bo'yicha qidirish va tarixini ko'rish noqulay bo'lardi (QARORLAR 13).

- **Bitta qator** — bir turdagi faylning bitta sarlavhalar to'plami uchun berilgan javob.
- **Qayerdan** — Import sahifasidagi usta.

| Maydon | Turi | Izoh |
|---|---|---|
| `id` | butun son, PK | Ichki raqam |
| `kind` | kod | Fayl turi, `import_batches.kind` kodlari |
| `signature` | matn | Sarlavhalar to'plamining xeshi. Bir xil sarlavhali fayl kelsa, javob shu bo'yicha topiladi va usta ochilmaydi. Ustunlar tartibi ta'sir qilmaydi |
| `headers` | JSON | Fayldagi sarlavhalar ro'yxati; ma'lumot qatorlari saqlanmaydi |
| `columns` | JSON | Tanlov: panel maydoni → fayldagi ustun |
| `value_map` | JSON | Holat matnlarining kodi: panel maydoni → matn → kod, masalan «o'qishni tugatgan» → `tugatgan` |
| `options` | JSON | Ustadagi ha/yo'q savollarining javoblari, keyingi faylda ham qo'llanadi |
| `created_by_id` | → users? | Javobni oxirgi marta bergan foydalanuvchi |
| `last_used_at` | vaqt? | Oxirgi marta qo'llangan vaqt; bo'sh — hali qo'llanmagan |
| `created_at` | vaqt | Birinchi marta saqlangan vaqt |

**Yagona kalit:** `kind` + `signature`.

### `settings`

Egasi Sozlamalar sahifasida o'zgartiradigan qoidalar.

- **Bitta qator** — sozlamalarning bitta bo'limi. Qator bo'lmasa, sukut qiymatlar ishlaydi, shuning uchun bo'sh jadval ham to'g'ri holat.
- **Qayerdan** — Sozlamalar sahifasi. Qiymatni `services/app_settings.py` tekshiradi, noto'g'ri qiymat saqlanmaydi.

| Maydon | Turi | Izoh |
|---|---|---|
| `key` | kod, PK | Bo'lim kodi, quyidagi jadvalga qarang |
| `value` | JSON | Bo'limning hamma qiymatlari bitta obyektda |
| `updated_by_id` | → users? | Oxirgi o'zgartirgan foydalanuvchi |
| `updated_at` | vaqt | Oxirgi o'zgartirilgan vaqt |
| `created_at` | vaqt | Bo'lim birinchi marta saqlangan vaqt |

**`key` kodlari** (`SECTIONS`, `services/app_settings.py`)

| Kod | Ma'nosi |
|---|---|
| `status_map` | Qaysi reaksiya qaysi holat; vaqti noma'lum reaksiyalar ichida qaysi biri ustun |
| `matching` | Solishtirish qoidalari: sana chegaralari, Q3 ni yoqish va doirasi, hamma muassasalar, o'xshashlik chegaralari |
| `work` | Call-center ish kunlari va soatlari (Toshkent vaqti) |
| `leads` | Qarovsiz lid chegarasi (ish soatida) va eng kichik yosh |
| `exam` | Guruh soati, imtihonga qo'yish uchun eng kam davomat, guruh oxirgi darsidan keyin necha kun ogohlantirishlarda turishi |
| `tabel` | Tabelga imzo qo'yadiganlar: lavozimi va F.I.Sh. |
| `cards` | Lid kartochkasini o'qish so'zlari (ism, telefon, kurs … qanday yozilishi) va manbani bildiradigan ko'rinishlar |
| `freshness` | Har bir manba necha kundan keyin eskirgan sanalishi |

Jadvalda yana bitta xizmat qatori bor, kaliti `recalculation` (`services/recalculate.py`): sozlama o'zgargach nimalar qayta hisoblanishi kerakligi, oxirgi hisoblash qachon boshlanib, qanday tugagani. Server hisoblash paytida to'xtab qolsa, u qayta ishga tushganda o'zi boshlanadi, ketma-ket ko'pi bilan 3 marta. Uni foydalanuvchi o'zgartirmaydi.

### `api_tokens`

Kirish API si kalitlari ([API.md](API.md)).

- **Bitta qator** — bitta bot yoki saytga berilgan token.
- **Qayerdan** — admin Sozlamalarda yaratadi. Tokenning o'zi faqat yaratilgan paytda bir marta ko'rsatiladi.

| Maydon | Turi | Izoh |
|---|---|---|
| `id` | butun son, PK | Ichki raqam |
| `name` | matn | Token kimga berilgani, masalan «Instagram bot» |
| `prefix` | matn | Tokenning bosh belgilari: ro'yxatda qaysi token ekanini tanish uchun, kirish uchun yetarli emas |
| `token_hash` | matn | Tokenning xeshi. So'rov kelganda token shu bo'yicha topiladi; xeshdan tokenni tiklab bo'lmaydi |
| `scopes` | JSON | Nimaga ruxsat berilgani (kodlar ro'yxati) |
| `created_by_id` | → users? | Yaratgan admin |
| `last_used_at` | vaqt? | Oxirgi so'rov vaqti; bo'sh — hali ishlatilmagan |
| `revoked_at` | vaqt? | Bekor qilingan vaqt; to'ldirilgan bo'lsa, token ishlamaydi |
| `created_at` | vaqt | Yaratilgan vaqt |

**`scopes` kodlari** (`TokenScope`)

| Kod | Ma'nosi |
|---|---|
| `ingest:leads` | Lid yuborish |
| `ingest:events` | Reaksiya va izoh yuborish |

**Yagona kalit:** `token_hash`.

### `report_files`

Tayyorlangan hisobot fayllari.

> **TZ 4.3 ro'yxatida yo'q, qo'shimcha jadval.** Sababi: TZ 4.8 ning 10-bandi «Hisobotlar» sahifasida oldingi hisobotlar ro'yxatini talab qiladi, buning uchun fayl va uning davri eslab qolinishi kerak (QARORLAR 13).

- **Bitta qator** — diskda saqlangan bitta eksport fayli.
- **Qayerdan** — foydalanuvchi hisobot yuklab olganda (`services/exports`).

| Maydon | Turi | Izoh |
|---|---|---|
| `id` | butun son, PK | Ichki raqam |
| `kind` | kod | Hisobot turi |
| `period_start` | sana? | Hisobot davrining birinchi kuni; davrsiz hisobotda bo'sh |
| `period_end` | sana? | Davrning oxirgi kuni, o'zi ham kiradi |
| `params` | JSON | `order` — hisobot qaysi davr va filtr bilan so'ralgani (tabelda oy va tuman); `full_phones` — telefonlar to'liq yozilganmi. To'liq raqamli faylni faqat raqamlarni ko'rish huquqi bor odam yuklab oladi |
| `file_name` | matn | Foydalanuvchi yuklab oladigan fayl nomi |
| `stored_name` | matn | `DATA_DIR/reports` dagi nomi |
| `file_size` | butun son | Hajmi, baytda |
| `created_by_id` | → users? | Hisobotni olgan foydalanuvchi |
| `created_at` | vaqt | Tayyorlangan vaqt; ichidagi raqamlar shu paytdagi holat |

Tabel, lidlar va solishtirish fayllarida odamlarning F.I.Sh. va telefoni bor: `DATA_DIR/reports` papkasi bazaning o'zidek himoya qilinadi.

**`kind` kodlari** (`ReportKind`)

| Kod | Ma'nosi |
|---|---|
| `daily_pdf` | Kunlik xulosa, PDF |
| `weekly_xlsx` | Haftalik hisobot, Excel |
| `monthly_xlsx` | Oylik hisobot, Excel |
| `leads_xlsx` | «Lidlar» sahifasidagi ro'yxat, Excel |
| `matching_xlsx` | Vaucher solishtirish jadvali, Excel |
| `tabel_docx` | Oylik davomat tabeli, Word |

**Muhim indeks:** `kind` + `created_at` — oldingi hisobotlar ro'yxati.

### `audit_log`

Kim, qachon, nima qilgani: kirish, import, eksport, sozlama va hisoblar o'zgarishi (TZ 4.12).

- **Bitta qator** — bitta harakat. Qatorlar faqat qo'shiladi, o'zgartirilmaydi.
- **Qayerdan** — backend o'zi yozadi (`services/audit.py`).

| Maydon | Turi | Izoh |
|---|---|---|
| `id` | butun son, PK | Ichki raqam |
| `at` | vaqt | Harakat vaqti |
| `user_id` | → users? | Kim qilgani; bo'sh — noma'lum login bilan urinish yoki server buyruq qatoridan bajarilgan ish |
| `action` | matn | Harakat nomi, masalan `login`, `login_failed`, `phone_search`, `import_done`, `user_updated` |
| `object_type` | matn? | Nima ustida bajarilgani, masalan `user` yoki `import_batch` |
| `object_id` | matn? | O'sha narsaning `id` si yoki kaliti. Kirish urinishlarida — loginning xeshi: odamlar login o'rniga parol yoki telefon yozib yuborishi mumkin. Operator to'liq raqam qidirganda (`phone_search`) — raqamning xeshi |
| `ip` | matn? | So'rov kelgan manzil: IPv4 to'liq, IPv6 esa tarmog'i bilan (`/64`), chunki bitta qurilma manzilini tez-tez almashtiradi. Buyruq qatoridan bo'lsa — bo'sh |
| `detail` | JSON | Qo'shimcha tafsilot, masalan nimalar o'zgargani. Parol va token yozilmaydi, telefonga o'xshash raqamlar yashiriladi |

**Muhim indekslar:** `action` + `at` — kirish urinishlari va telefon qidirishni cheklash, tur bo'yicha filtr; `at`, `user_id` — jurnalni ko'rish.
