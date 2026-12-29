# JURNAL — TTA nazorat paneli

Har bir sikl uchun 2–5 qator: vaqt (UTC), ishchi, nima qilindi. Yangi yozuv pastga qo'shiladi.

## 2026-12-22 01:44 UTC · tayyorlov
- Repo boshlandi: TZ.md, CLAUDE.md, NAVBAT.md, HOLAT.md, QARORLAR.md, SAVOLLAR.md, holat/ijara.json.
- Ish hali boshlanmagan; birinchi ishchi TZ.md 7.3-banddan boshlaydi.

## 2026-12-22 02:05–03:12 UTC · asosiy
- 7.3-band bajarildi: soatlik davomchi vazifa yaratildi (avtomatik tasdiqlash), egasiga xabar yuborildi.
- P00 (skelet, Makefile, CI — GitHub'da yashil), P01 (22 jadval, migratsiya, ma'lumot lug'ati; mustaqil ko'rikdagi 5 ta asosiy topilma tuzatildi), P04 (kirish, rollar, audit) push qilindi.
- Sintetik «dunyo» generatori va 220 tuman / 9 kurs lug'ati tayyor.
- Parallel ketyapti: P02 testlari, P05 (Telegram importi), P06 (import asosi), P10 (solishtirish), P11 (ko'rsatkichlar), P13 (frontend asosi), P04 ko'rigi.

## 2026-12-22 03:12–04:30 UTC · asosiy
- Push qilindi: P02 (tozalash, 1240+ test), P03 generatori, P05 (Telegram importi, sozlamadagi kartochka so'zlari, ZIP), P06 (import asosi va usta), P10 (solishtirish), P11 (ko'rsatkichlar, guruh, tabel, reklama), P13 (frontend asosi), P18 server qismi, P19 (Docker paketi, toza Docker'da sinaldi).
- P04 mustaqil ko'rigi: o'tmadi, 4 ta asosiy topilma (so'rov hajmi cheklanmagan, kirish urinishlari faqat manzil bo'yicha sanaladi, ikki marta bosilganda 500, parol tiklash poygasi). Tuzatilyapti.
- Parallel ketyapti: P07, P08, P12, P16. `soatlik-0401`: P09, P17 va P19 ga qo'shimchalar.

## 2026-12-22 03:58–06:35 UTC · soatlik-0401
- Egasi soatlik sessiyaga «davom et» deb yozdi: `asosiy` bilan parallel, ijarasiga tegmasdan ishlandi.
- Xavfsizlik: `.env` da bo'sh qolgan `TELEGRAM_BOT_TOKEN` bilan istalgan odam ulangan foydalanuvchi nomidan kira olardi. Tuzatildi, testi bor.
- P19 ga qo'shildi: `compose.yaml`, `init-env.sh`, `smoke-test.sh` va uning CI oqimi. Mustaqil ko'rik 3 ta og'ir topilma berdi (eng yomoni: tiklash skripti tiklanayotgan eski nusxani o'chirib yuborardi) — hammasi tuzatildi va sinovga kiritildi.
- P09 va P17 yozildi, PostgreSQL'da ham yashil; mustaqil ko'rikda. `main` dagi ikkita PostgreSQL test xatosi tuzatildi.
- **Xato:** mahalliy sinov buyrug'ida `*` qo'shtirnoqsiz qolib, 4 ta so'rov begona saytga (`sync.sh`) ketdi. Ichida faqat o'ylab topilgan ma'lumot bor edi: sinov logini va paroli, ~10 MB soxta jadval. Keyingi sinovlar faqat 127.0.0.1 ga cheklangan.

## 2026-12-22 04:30–07:30 UTC · asosiy
- Push qilindi: P07, P08 (fayl to'liq ro'yxatga o'xshamasa, savol beradi), P12 (14 ta o'qish yo'li, sozlamalar, lug'atlar, qayta hisoblash), P16 (Excel, PDF, Word tabel), P14 va P15 (sahifalar testlari va skrinshotlari bilan), demo server.
- Ko'riklar: P04 (4 asosiy topilma) va P13 (7 asosiy topilma) — hammasi tuzatildi, hujumlar qayta sinaldi.
- `soatlik-1105` bilan ikki marta yozilgan joylar birlashtirildi (demo buyrug'i, xato matnlari).

## 2026-12-22 07:30–10:25 UTC · asosiy
- Push qilindi: 200 000 lidda sahifalar tezligi (indekslar, soddalashgan so'rovlar), P16 ko'rigining 5 ta asosiy topilmasi, P18 (Mini App interfeysi), P15 import va sozlamalar sahifalarining to'liq varianti, bir haftadan qisqa davrni solishtirish qoidasi (QARORLAR 57), CI ga sahifa testlari.
- Toza nusxada: backend 3643 test o'tdi, 16 tasi o'tkazib yuborildi; frontend 579 test o'tdi, yig'ma tayyor. Brauzer testlari shu nusxada qayta ishga tushirilmadi.
- O'lchov: 50 000 qatorli jadval importi 96 s, vaucher ro'yxati 465 s (band kompyuterda) — talab 60 s, tuzatish kerak.
- P07/P08, P12, P14, P15 ko'riklari va P16 ning mayda tuzatishlari haftalik limit tugagani uchun yarim yo'lda to'xtadi (limit 29-dekabr 01:00 Toshkent vaqtida yangilanadi).
- **Egasi 15:21 da hammasini to'xtatishni so'radi.** Soatlik vazifa pauzaga qo'yildi, ijara bo'shatildi. Ish egasi «davom et» deganda davom etadi.

## 2026-12-28 19:00–21:25 UTC · asosiy
- Egasi 00:00 da (Toshkent) «Davom ettir» dedi; ish 22-dekabrda to'xtagan joyidan davom etdi. Yangi muddat aytilmadi, shuning uchun TZ dagi muddat amalda: 29-dekabr 06:00.
- Mustaqil ko'riklar tugadi: P02 (o'tdi), P07/P08 (13 ta asosiy topilma), P09 (5), P10 (2), P12 (3), P14 (11), P15 (12), P17 (5), P19 (8). P02, P09, P16, P17 va P19 topilmalari tuzatilib, push qilindi; qolganlari ustida ishchilar ishlayapti.
- P19: tiklash skripti begona yoki yangiroq nusxani qabul qilib, haqiqiy bazani o'chirib yuborishi mumkin edi; yangilash yarmida uzilsa, panel ishlamay qolardi. Endi nusxa alohida bazada tekshiriladi, uzilgan ish o'zi ortga qaytadi. 74 ta tekshiruvli o'rnatish sinovi GitHub'da ham o'tdi.
- Import tezlashtirildi: solishtirish dvigateli, ismlarni va Excel faylni o'qish. GitHub serverida 200 000 lidli bazaga 50 000 qatorli jadval 14 soniyada, vaucher ro'yxati 40 soniyada yuklandi (talab — 60).
- Foydalanuvchi qo'llanmasi (`docs/QOLLANMA.md`) yozildi. GitHub'dagi testlar parallel ishlaydigan bo'ldi: 28 daqiqa o'rniga taxminan 10 daqiqa.
- Ketyapti: P21 xavfsizlik ko'rigi, P05+P03 ko'rigi, TZ bo'yicha qabul tekshiruvi, P12/P14/P15 tuzatishlari.

## 2026-12-28 21:25–23:05 UTC · asosiy
- Ko'riklar tugadi: P03, P05 (6 ta asosiy topilma), P21 (xavfsizlik: 1 ta asosiy, 15 ta mayda) va TZ bo'yicha qabul tekshiruvi (186 talab: 144 bajarilgan, 18 ataylab boshqacha, 18 chala, 2 yo'q, 4 tasini bu yerda tekshirib bo'lmaydi). Hamma asosiy topilma tuzatildi.
- Eng muhimlari: operator yashirin raqamni qidiruv bilan topa olardi (cheklandi); reklama posti lid bo'lib tushardi; ovozli xabar javob sanalmasdi; javoblari yuklanmagan lidlar «qarovsiz» ko'rinardi; noto'g'ri ustun bilan yuklangan qatorlar tuzatilgandan keyin ham hisobda qolardi; telefoni boshqa odam «bor» deb belgisiz chiqardi.
- Qo'shildi: bosh sahifada «Ma'lumot sifati», zaxira nusxa to'xtasa ogohlantirish, kirishdan Word tabelgacha bitta brauzer testi, `docs/XAVFSIZLIK.md`.
- `81a1cad`: GitHub'da testlar yashil (Python 3.11 va 3.13, SQLite va PostgreSQL, brauzer testlari). **Tuzatish:** bu yerda avval «Docker o'rnatish sinovi ham yashil» deb yozilgan edi, bu xato: u yiqilgan, sababi keyingi yozuvda.
- 22:00 da ish muhiti qayta ishga tushdi, yarmida qolgan ishchilar davom ettirildi, hech narsa yo'qolmadi.
- Ketyapti: import tuzatishlarini va raqamlarni ikkinchi marta mustaqil tekshirish, qo'llanma va rasmlar, lidlar ro'yxatini Excel qilish.

## 2026-12-28 23:05 – 2026-12-29 00:30 UTC · asosiy
- Oxirgi mustaqil tekshiruvlar tugadi, hech biri birinchi urinishda o'tmadi; topilgan hamma asosiy xato tuzatildi: P06–P08 (4 ta), P11 (5 ta), reklama fayllari orasidagi bo'shliq qoidasi (2 ta), P18 Mini App (2 ta), P20 tezlik (1 ta).
- Eng muhimlari: bir xil noto'g'ri javob bilan o'qilgan ikki fayl tuzatilgandan keyin ham bir-birining xato qatorini ushlab turardi; ro'yxat tuzatilgach o'quvchining soatlari 0 bo'lib qolardi; «Nazariya» va «Amaliyot» varaqlari nusxa sanalib, soatlarning yarmi yo'qolardi; yuklanmay qolgan reklama hisoboti lid narxini arzon ko'rsatardi; bitta manzildan kelgan 5 ta soxta so'rov butun ofisni Mini App'dan 15 daqiqaga chiqarib qo'yardi.
- Docker o'rnatish sinovi `81a1cad` da yiqilgan ekan (kechqurun «yashil» deb yozganim xato). Sababi `deploy/update.sh` da haqiqiy xato: uzilib qolgan nusxa olish yoki tiklashdan qolgan konteyner bo'lsa, panel yangilanmasdi. Tuzatildi, sinovga kiritildi.
- Tezlik: sahifalar 200 000 lidda talabdan tez. 60 soniyalik import chegarasi esa faqat qayta yuklashda bajariladi: birinchi vaucher ro'yxati va katta davomat fayli 1–3 daqiqa oladi. Hujjat to'g'rilandi (QARORLAR 109).
- Qo'shildi: lidlar ro'yxatining Excel fayli, qo'ng'iroq qilinadigan o'quvchilar telefoni, tayyor PDF, Excel va Word fayllarining rasmlari.
- `8bb9efb`: GitHub'da hamma sinov yashil. Server qismi 4 176 ta test (Python 3.11 va 3.13, SQLite va PostgreSQL, qamrov 99%), sahifalar 669 ta, brauzerda 225 ta, Docker'da noldan o'rnatish, tiklash va yangilash. Undan keyin faqat hujjatlar o'zgardi.
- Asosiy navbat yopildi. TZ 6.1 bandlari boshlanmadi: ko'rik va GitHub sinovi bilan 06:00 gacha ulgurmasdi. Ijara bo'shatildi. Soatlik vazifa o'chirilmadi, to'xtatib qo'yildi: o'chirilsa, egasi yozishgan chatlar ham o'chib ketardi. Mayda topilmalar va keyingi bandlar NAVBAT.md oxirida.
