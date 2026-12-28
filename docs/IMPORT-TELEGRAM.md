# Telegram eksportini yuklash

Lidlar, operatorlarning reaksiyalari va izohlari panelga ikkita fayldan keladi: **lidlar kanali** va unga ulangan **muhokama guruhi** eksporti. Panel Telegram'ga o'zi ulanmaydi va u yerga hech narsa yozmaydi. Importning umumiy qoidalari — [IMPORT.md](IMPORT.md), talab manbasi — [TZ.md](../TZ.md) 2.1 va 4.9-bandlar.

- [Eksport qilish](#eksport-qilish)
- [Yuklash](#yuklash)
- [Eksportdan bilib bo'lmaydigan narsalar](#eksportdan-bilib-bolmaydigan-narsalar)
- [Qoidalar](#qoidalar)
- [Xato kodlari](#xato-kodlari)
- [Dasturchi uchun](#dasturchi-uchun)

## Eksport qilish

Bu ish faqat kompyuterdagi **Telegram Desktop** ilovasida bo'ladi (Mac'da — Telegram Lite). Telefonda, Telegram Web'da va Mac App Store'dagi Telegram'da bunday tugma yo'q [7].

1. Lidlar kanalini oching.
2. O'ng yuqoridagi **⋮** → **Export chat history** (ruscha: «Экспорт истории чата»).
3. Rasm, video, fayl kabi hamma belgilarni olib tashlang: panelga faqat matn kerak.
4. **Format** qatorini bosib, **JSON** ni tanlang. Odatda HTML turadi, panel uni o'qiy olmaydi.
5. Sanalarni o'zgartirmang (butun tarix) va **Export** ni bosing.
6. Tayyor papkada `result.json` fayli bo'ladi.
7. Xuddi shuni **muhokama guruhi** uchun ham takrorlang. Papkalar alohida bo'ladi, fayl nomi bir xil.

Telegram Desktop endigina o'rnatilgan bo'lsa, eksport uchun 24 soatgacha kutish so'ralishi mumkin. So'rovni telefondagi Telegram'da tasdiqlasangiz, kutilmaydi [7].

## Yuklash

- «Import» sahifasiga ikkala `result.json` ni birma-bir yuklang. **Tartibi ahamiyatsiz.** Ikkala papkani bitta ZIP qilib yuklasa ham bo'ladi.
- **Har kuni yoki kun ora** takrorlang. Ikki kundan oshsa, panel ma'lumotni «eskirgan» deb belgilaydi (chegara Sozlamalarda).
- Har safar **butun tarixni** eksport qiling: eski lidlarga qo'yilgan yangi belgilar ham shunda yangilanadi. Fayl juda kattalashsa, oxirgi 2 oy ham yetadi, avval yuklanganlar o'chib ketmaydi.
- Faylda odamlarning ismi va telefoni bor. Uni hech kimga yubormang, yuklab bo'lgach kompyuterdan ham o'chiring.

Bir necha kunlik papkalarni bitta ZIP qilsa ham bo'ladi: qaysi biri yangiroq ekanini panel fayl ichidagi vaqtdan biladi.

Butun akkaunt eksporti ham o'qiladi. Undan faqat lidlar kanali va uning guruhi olinadi, shaxsiy yozishmalarga tegilmaydi. Panel lidlar kanalini uch belgidan taniydi: postlarning kamida yarmi kartochka, kamida to'rtdan birida ism o'z nomi bilan yozilgan («Ism: …») va telefonlar har xil. Shuning uchun kurs reklamasi (hamma postda bitta telefon) va vakansiya kanallari olinmaydi. Kartochkalari faqat nomsiz bo'lgan kanalni alohida eksport qiling.

Adashib markazning ochiq kanali yuklansa ham, reklamalar lidga aylanmaydi: kartochkaga o'xshagan 10 tadan ko'p postda bir xil telefon takrorlansa va ism deyarli yozilmagan bo'lsa, fayl olinmaydi (`telegram_no_cards`).

### Natijadagi sonlar

Import tarixidagi «qator» — fayldagi bitta xabar.

| Kalit (`summary`) | Ma'nosi |
|---|---|
| `leads`, `comments` | Lidlar va izohlar: `new` — yangi, `updated` — o'zgargan, `unchanged` — o'zgarmagan |
| `cards` | Kartochkalar: `ok` — o'qildi, `partial` — bir qismi o'qildi, `unrecognized` — tanilmadi |
| `reactions` | `added` — qo'shilgan, `removed` — olib tashlangan reaksiyalar |
| `unknown_emoji` | Sozlamadagi jadvalda yo'q reaksiyalar (`custom` — premium emoji) |
| `skipped` | Olinmagan xabarlar, sababi bilan (pastdagi jadval) |
| `chats` | O'qilgan chatlar. `is_older: true` — bundan yangiroq eksport avval yuklangan |

| `skipped` | Sababi |
|---|---|
| `unchanged` | Avvalgi importdan beri o'zgarmagan |
| `service`, `poll`, `media`, `empty` | Xizmat xabari, so'rovnoma, lidga tegishli bo'lmagan matnsiz rasm yoki ovoz, bo'sh xabar |
| `not_card` | Kanaldagi e'lon, salomlashish: lid emas |
| `chat` | Guruhdagi oddiy suhbat |
| `no_lead` | Izoh yozilgan post o'chirilgan yoki hali yuklanmagan |
| `unsupported` | Telegram Desktop eskirgan, bu xabarni yoza olmagan. Ilovani yangilang |

**Yangi** lidlar bo'yicha yana uchta son bor. Ular kartochkadagi so'z sozlamada yo'qligini bildiradi:

- `missing` — kursi (`course`) yoki tumani (`district`) topilmagan kartochkalar soni;
- `unknown_labels` — shu kartochkalardagi notanish maydon nomlari va ular nechta kartochkada uchragani, masalan `{"Qiziqishi": 57}`. Uchtadan kam uchragani yozilmaydi: u odamning ismi bo'lishi mumkin;
- `other_people` — bitta postga bir nechta odam yozilgan bo'lsa, lid bo'lmay qolganlari soni.

### Yangi so'z qo'shilgandan keyin

Sozlamalardagi «Kartochka so'zlari» o'zgarsa, bazadagi hamma lidning kartochkasi o'zi qayta o'qiladi. **Lid deb olinmagan** xabarlar (`not_card`) esa bazada yo'q: ularni o'qish uchun eksport faylini yana yuklab, «Baribar qayta yuklash» ni bosing.

## Eksportdan bilib bo'lmaydigan narsalar

| Nima noma'lum | Panel nima qiladi |
|---|---|
| **Kanal postiga** kim reaksiya qo'ygani: Telegram faqat sonini ko'rsatadi [8] | Operator — shu lid ostidagi eng yaqin izoh muallifi, `operator_inferred` belgisi bilan. Izoh bo'lmasa — noma'lum. Ishi hisobotda sanalmaydigan odam (rahbar, avtomatik javob beradigan bot) hisobga olinmaydi, aks holda reaksiya ham sanalmay qolardi |
| Kanaldagi reaksiya vaqti | Taxminiy vaqt olinadi va javob tezligi hisobiga kirmaydi |
| Guruhdagi postga 3 tadan ko'p odam bir xil reaksiya qo'ysa, hammasining ismi: Telegram oxirgi 3 tasini beradi [4] | Avvalgi eksportlarda ko'ringan odamlar esda qoladi, qolgani nomsiz yoziladi |
| Reaksiya almashtirilgan bo'lsa, avvalgisi | Eksport — bir lahzalik surat. Oradagi o'zgarishlar faqat tez-tez yuklansa ko'rinadi |
| Anonim admin yoki kanal nomidan yozgan odam | Yozuvdagi nom saqlanadi, operator noma'lum |
| O'chirilgan postlar | Avval yuklangan lid panelda qoladi |

Shuning uchun operatorlarga maslahat: belgini **guruhdagi** postga, **o'z nomidan** qo'yish. Shunda kim va qachon ekani aniq bo'ladi.

## Qoidalar

### Qaysi xabar lid bo'ladi

| Xabar | Natija |
|---|---|
| Kanal posti yoki uning guruhdagi nusxasi, kamida bitta maydon tanildi | Lid |
| Shu yerdagi qisqa matn (60 so'zgacha): maydon tanilmadi, lekin telefonga o'xshash raqam, ikkita «nom: qiymat» qatori yoki «YANGI ARIZA» kabi sarlavha bor | Lid, **«tanilmadi»** ro'yxatida |
| Kanaldagi boshqa matn | Lid emas (`not_card`) |
| Boshqa xabarga javob | Izoh. Kanalda javob bo'lib kelgan to'liq kartochka — lid |
| Lid ostidagi matnsiz ovozli xabar, rasm yoki fayl | Izoh, matni bo'sh. Albom — bitta izoh |
| Kanalga yana bir marta uzatilgan eski lid | Yangi lid (takror ariza) |
| Guruhda qo'lda yozilgan to'liq kartochka (nomlari bilan ism va telefon) | Lid |
| Guruhga boshqa joydan uzatilgan kartochka, oddiy gap | Lid emas (`chat`) |

Bitta post — bitta lid. Bir postga bir nechta odam yozilsa, birinchisi olinadi, qolgan raqamlar qo'shimcha telefon bo'lib qoladi; nechta odam qolib ketgani import natijasida yoziladi (`other_people`).

Lid posti keyin tahrirlanib, kartochka bo'lmay qolsa (masalan, o'rniga «dubl» deb yozilsa), lid o'zining eski ma'lumoti bilan qoladi, yangi izoh va reaksiyalar unga qo'shilaveradi.

### Kartochka qanday o'qiladi

- Maydon **nomidagi so'z** bo'yicha topiladi: «Ism», «Ismingiz», «Исми», «F.I.Sh.» — bitta maydon. Tartib, bo'sh qator, emoji, qalin yozuv, `:` o'rniga `-` yoki qiymatning keyingi qatorda turishi xalaqit bermaydi.
- Nomsiz kartochkada («Malika, 00 111 22 33, massaj, Chilonzor») telefon va yosh ko'rinishidan, kurs va tuman lug'atdan topiladi, qolgan birinchi so'z — ism. Bir nechta kurs yozilsa, hammasi olinadi, birinchisi asosiy hisoblanadi.
- Ba'zi ismlar tuman nomi hamdir: Ulug'bek, Furqat, Muborak, Shirin. Nomsiz kartochkada ism o'rnida tursa, ular ism deb olinadi.
- **Notanish nom:** maydon nomi sozlamada bo'lmasa («Qiziqishi: massaj»), lekin qiymati lug'atdagi kurs yoki tuman bo'lsa, kartochkada boshqa kurs yoki tuman yozilmagan taqdirda shu qiymat olinadi. «Manba», «Filial», «Operator», «Ish joyi», «Tug'ilgan joyi» kabi maydonlar bundan mustasno: ular odam nimani o'rganishi yoki qayerda yashashini bildirmaydi.
- «Telegram ID: 712345678» kabi ID raqam to'qqiz xonali bo'lsa ham telefon deb olinmaydi.
- «Qo'shimcha aloqa»dagi ism lidning ismi o'rniga o'tmaydi, faqat telefoni qo'shiladi.
- Xato raqam ham saqlanadi va kartochkaning qolgan qismini o'qishga xalaqit bermaydi. Asosiy telefon — birinchi **to'g'ri** raqam. Nomsiz kartochkada 7–13 xonali yozuv telefon deb olinadi, 998 bilan boshlansa — 15 xonagacha. 998 bilan boshlanmagan 14 xonali yozuv olinmaydi: JShShIR ham 14 xonali [10].
- Holatlar: `ok` — ism yoki telefon va yana bitta maydon bor; `partial` — foydali narsa bor, lekin bu yetmaydi; `unrecognized` — hech narsa tanilmadi. Ismi nomlanmagan, ortiqcha gapi ko'p (8 so'zdan ortiq) matn e'lon hisoblanadi; otasining ismi bilan yozilgan to'liq ism bu songa kirmaydi.

### Manba qanday aniqlanadi

Eksportda postni qaysi bot yozgani yo'q. Shuning uchun manba kartochkaning ko'rinishidan **taxmin qilinadi**, yuqoridan pastga birinchi mos kelgani olinadi:

| Belgi | Manba |
|---|---|
| Matnda yoki post imzosida «Instagram», «insta» | Instagram bot |
| «YANGI ARIZA» yoki shu shaklning kamida uchta nomi: Ismi, Yoshi, Raqami, Tuman, Tanlagan kursi, Qo'shimcha aloqa | Sayt |
| Kamida uchta nom: Ism, Telefon raqami, Yoshi, tumani, kurs | Meta forma |
| Boshqasi | Boshqa |

Instagram botining haqiqiy kartochkasi ko'rilmagan ([SAVOLLAR.md](../SAVOLLAR.md), 6-savol) — bu qator taxmin.

Taxmin faqat noma'lum («Boshqa») manbaning o'rniga yoziladi. Bot [kirish API si](API.md) orqali manbani aniq aytgan bo'lsa, eksport uni almashtirmaydi. Bot aytgan ism, telefon, yosh, tuman va kurs ham saqlanib qoladi.

### Post va nusxasi qanday ulanadi

Telegram har bir kanal postini guruhga o'zi ko'chiradi, izohlar shu nusxa ostida yoziladi. Faylda nusxaning qaysi **kanaldan** ekani bor, qaysi **postdan** ekani yo'q. Panel ularni matni bir xilligi va vaqti yaqinligi (5 daqiqagacha) bo'yicha ulaydi. Matn ikki eksport orasida tahrirlangan bo'lsa, vaqti 10 soniya ichida turgan yagona post olinadi. Bir odam bir xil formani ikki marta yuborsa, ikkita lid qoladi.

Izohga yozilgan javoblar ham, rasmga yozilgan javoblar ham shu lidning izohi. Avval yuklangan post va izohlarga yozilgan yangi javoblar ham joyini topadi.

### Reaksiyalar

- Ma'nosi Sozlamalardagi jadvaldan olinadi. Jadvalda yo'q reaksiya ham saqlanadi, lekin holat bermaydi. Izohga qo'yilgan reaksiya hisobga olinmaydi.
- Keyingi eksportda yo'qolgan reaksiya tarixda «olib tashlangan» bo'lib qoladi, qayta paydo bo'lsa tiklanadi. O'sha odam o'sha belgini keyinroq qayta qo'ysa (masalan, ikkinchi qo'ng'iroqdan keyin 🆒), birinchi vaqti ham saqlanadi.
- Bir xil reaksiya kanal postida ham, nusxasida ham ko'rinsa, bir marta sanaladi.
- Bot kirish API si orqali jonli yuborgan reaksiya eksportdagi eng oxirgi vaqtdan keyin qo'yilgan bo'lsa, unga tegilmaydi: fayl u haqda hali bilmaydi.

### Eskiroq fayl yuklansa

Panel har chat bo'yicha fayldagi eng oxirgi vaqtni eslab qoladi. Undan eskiroq eksport faqat yetishmagan lid va izohlarni qo'shadi, borini o'zgartirmaydi. Bitta ZIP ichidagi bir nechta eksport uchun ham shunday.

## Xato kodlari

| Kod | Matni |
|---|---|
| `telegram_html` | Bu HTML ko'rinishidagi eksport. Qaytadan eksport qilib, format sifatida JSON ni tanlang |
| `telegram_broken` | Fayl oxirigacha yozilmagan yoki buzilgan. Qaytadan eksport qiling |
| `telegram_not_export` | Bu Telegram chatining eksporti emas |
| `telegram_no_result` | Arxivda `result.json` topilmadi |
| `telegram_private_chat` | Bu shaxsiy yozishma. Lidlar kanali yoki uning muhokama guruhini eksport qiling |
| `telegram_no_cards` | Faylda lid ham, lidga yozilgan izoh ham topilmadi (yoki bu bitta telefon takrorlanadigan reklama kanali). To'g'ri chat eksport qilinganini tekshiring |
| `telegram_bad_source` | Lid manbasi noto'g'ri tanlangan |
| `file_has_password`, `file_unpacks_too_large` | [IMPORT.md](IMPORT.md) dagidek |

Bitta xabardagi muammo — `telegram_bad_message` (`row` — xabarning chatdagi tartib raqami, `column` — buzilgan maydon, `params.chat` — chat nomi). U importni to'xtatmaydi.

## Dasturchi uchun

| Fayl | Vazifasi |
|---|---|
| `services/importers/telegram_reader.py` | Faylni o'qish: JSON yoki ZIP, xabarlar bittalab (`JsonStream`). `is_export` — fayl Telegram eksportimi |
| `services/importers/telegram_export.py` | Xabar → lid, izoh, reaksiya; post va nusxani ulash; hisobot |
| `services/leads_card.py` | Kartochka parseri, manba, «tanilmadi» qoidasi. So'zlar va shakllar — `CardFormats` (pydantic, JSON bo'lib saqlanadi) |
| `services/leads_writer.py` | Lid va hodisalarni bazaga yozish; kirish API si uchun ham |

**Yangi kartochka shakli** uchun kod yozilmaydi: `CardFormats` ga so'z (`course: [..., "fakultet"]`) yoki `CardLayout` (nomi, manbasi, belgilari) qo'shiladi. So'z o'zak ko'rinishida beriladi, o'zbekcha qo'shimchalar va kirill yozuvi o'zi tushuniladi. Tuman nomiga o'xshash ismlar — `leads_card.py` dagi `_NAMES_OF_BOTH` ro'yxatida.

**Tashqi ID lar.** Bot kelajakda shu formulani ishlatsa, eksport va API bir-birini takrorlamaydi. Chat ID — `-100` old qo'shimchasisiz.

| Nima | ID |
|---|---|
| Kanal posti (lid) | `tg:<kanal>:<post>` |
| Guruhdagi nusxasi | `tg:<guruh>:<nusxa>` (`leads.thread_external_id`; kanal hali yuklanmagan bo'lsa, lidning o'z ID si ham shu) |
| Izoh | `tg:<guruh>:<xabar>` |
| Reaksiya | `<xabar ID si>:r:<emoji>:<odam ID si>`; nomsizi — `…:#1`, `…:#2`; qayta qo'yilganining avvalgisi — `…@<unix vaqt>` |

`lead_events.raw_actor_id`: odamlar uchun `operators.telegram_id` bilan bir xil raqam, anonim adminlar uchun `channel<raqam>`.

**O'lchov** (2026-12-29, sintetik kanal va guruh: 68,9 ming xabar, 18,2 ming lid, 28,5 ming izoh, 45 MB; ikkala fayl birga): SQLite'da 34 soniya protsessor vaqti va 217 MB xotira, PostgreSQL'da 48 soniya va 185 MB (baza serverining o'zi hisobga kirmaydi). Guruh faylini o'zgarishsiz qayta yuklash — 17 soniya. Xotira fayl hajmiga deyarli bog'liq emas: 100 MB li guruh eksporti (78,5 ming lid) 215 MB bilan o'qilgan, uni `json.load` bilan ochishning o'zi 790 MB oladi.

### Format haqida nima aniq, nima yo'q

Tekshirilgan sana: **2026-12-22**. Haqiqiy eksport fayli ko'rilmagan (TZ 8-bo'lim, 10-band), shuning uchun birinchi haqiqiy importdan keyin `summary` sonlarini kanaldagi postlar soni bilan solishtiring.

**Aniq** (Telegram Desktop'ning manba kodida ko'rilgan):

- Bitta chat eksporti — `name`, `type`, `id`, `messages`; butun akkauntda chatlar `chats.list` va `left_chats.list` ichida. `id` old qo'shimchasiz [2].
- `date` — eksport qilgan kompyuterning mahalliy vaqti, mintaqasi yozilmaydi; `date_unixtime` — aniq vaqt [2]. Panel ikkalasining farqidan kompyuter mintaqasini topadi. `date_unixtime` bo'lmasa, Toshkent vaqti deb oladi.
- `reactions`: `type` (`emoji`, `custom_emoji`, `paid`), `count`, `emoji`, ro'yxat bo'lsa `recent` ichida `from`, `from_id`, `date` (faqat mahalliy vaqt) [2]. Rasmiy sxema sahifasida reaksiyalar tasvirlanmagan [1].
- Eksport reaksiya qo'yganlarning to'liq ro'yxatini alohida so'ramaydi, xabar bilan kelgan qisqa ro'yxatni yozadi [3].
- Nusxada `forwarded_from`, `forwarded_from_id` va `saved_from` bor, asl postning raqami yo'q [2]. Telegram Desktop'ning o'zi ham nusxani guruh xabarining «saved from» maydonida kanal turganidan taniydi [5].
- Boy formatli xabarda `text` o'rniga `rich_message` keladi [2]; panel uning matnini oladi.

**Aniq emas:**

- `edited` vaqti reaksiya qo'yilganda ham o'zgarishi foydalanuvchilar xabaridan ma'lum [6], rasmiy hujjatda yo'q. Panel undan faqat nomsiz reaksiyaning taxminiy vaqti sifatida foydalanadi.
- Kanal posti va nusxasining reaksiyalari umumiymi yoki alohidami — manba topilmadi `[TEKSHIRILSIN]`. Panel ikkala holatda ham ikki marta sanamaydi.
- Sana oralig'i bilan eksport eski versiyalarda ishlamagani haqida shikoyatlar bor [9]; bu panelga xalaqit bermaydi, faqat fayl kattaroq chiqadi.

### Manbalar

1. [Telegram Data Export Schema](https://core.telegram.org/import-export) — rasmiy sxema
2. [export_output_json.cpp](https://upd.dev/telegramdesktop/tdesktop/raw/branch/dev/Telegram/SourceFiles/export/output/export_output_json.cpp), [export_data_types.cpp](https://upd.dev/telegramdesktop/tdesktop/raw/branch/dev/Telegram/SourceFiles/export/data/export_data_types.cpp) — Telegram Desktop kodi (GitHub'dagi reponing ko'zgusi, `dev` shoxi)
3. [export_api_wrap.cpp](https://upd.dev/telegramdesktop/tdesktop/raw/branch/dev/Telegram/SourceFiles/export/export_api_wrap.cpp) — eksport paytidagi so'rovlar
4. [TDLib: messageReaction](https://core.telegram.org/tdlib/docs/classtd_1_1td__api_1_1message_reaction.html) — ko'pi bilan 3 ta oxirgi odam, faqat shaxsiy chat va guruhlarda
5. [history_item.cpp](https://upd.dev/telegramdesktop/tdesktop/raw/branch/dev/Telegram/SourceFiles/history/history_item.cpp), [Discussion groups](https://core.telegram.org/api/discussion) — muhokama guruhidagi nusxalar
6. [bugs.telegram.org/c/45276](https://bugs.telegram.org/c/45276) — reaksiya tahrir vaqtini o'zgartirishi haqida
7. [Export Telegram chat history](https://thedroidguy.com/export-telegram-chat-history-step-by-step-guide-for-beginners-1262085), [kod.ru](https://kod.ru/kak-eksportirovat-istoriyu-chatov-iz-telegram), [unisender.com](https://www.unisender.com/ru/blog/kak-sdelat-bekap-telegram/) — eksport qadamlari, 24 soatlik kutish (norasmiy manbalar)
8. [Лайфхакер: реакции в Telegram](https://lifehacker.ru/reakcii-v-telegram/) — kanalda faqat sonlar ko'rinishi (norasmiy manba)
9. [bugs.telegram.org/c/10566](https://bugs.telegram.org/c/10566) — sana oralig'i bo'yicha eksport
10. [ID-kartadagi JShShIR](https://kun.uz/news/2026/01/26/jshshirni-qanday-aniqlash-mumkin) — JShShIR 14 ta raqamdan iborat
