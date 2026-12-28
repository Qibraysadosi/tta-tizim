# NAVBAT — TTA nazorat paneli

> **DAVOM ETMOQDA.** Egasi 2026-12-29 00:00 (Toshkent) da «davom ettir» dedi. Muddat o'zgarmagan: 2026-12-29 06:00.

Qoidalar: `TZ.md` 6-bo'lim (qabul mezonlari va bog'liqliklar o'sha yerdagi jadvalda). Belgilar: `[ ]` bajarilmagan · `[x]` tayyor · `[!]` chiqmadi (sababi `JURNAL.md` da).
Bir-biriga bog'liq bo'lmagan paketlar parallel bajariladi. Band matni o'zgartirilmaydi; yangi bandlar pastga qo'shiladi.

## Asosiy ish paketlari
- [x] P00 — Arxitektura hujjati, repo skeleti, Makefile, CI
- [x] P01 — Baza modellari va migratsiyalar
- [x] P02 — Tozalash moduli: telefon, ism, kurs, tuman
- [ ] P03 — Sintetik ma'lumot generatori (make demo)
- [x] P04 — Kirish, foydalanuvchilar, rollar, audit
- [ ] P05 — Telegram eksporti importi va lid kartochkasi parseri
- [ ] P06 — «Kursga yozilganlar» importi va ustun moslash ustasi
- [ ] P07 — Vaucher ro'yxati importi
- [ ] P08 — Davomat va guruhlar importi
- [x] P09 — Reklama sarfi importi
- [ ] P10 — Solishtirish dvigateli (Q1–Q3 qoidalari)
- [ ] P11 — Ko'rsatkichlar qatlami va kpi_daily
- [ ] P12 — API yo'llari
- [x] P13 — Frontend asosi: tartib, kirish, navigatsiya, i18n, mavzu
- [ ] P14 — Sahifalar 2–7: bosh sahifa, lidlar, operatorlar, voronka, vaucher solishtirish, guruhlar
- [ ] P15 — Sahifalar 8–12: tabel, reklama, hisobotlar, import, sozlamalar
- [x] P16 — Eksportlar: Excel, PDF, Word tabel
- [x] P17 — Kirish API si va tokenlar
- [x] P18 — Telegram Mini App rejimi
- [x] P19 — O'rnatish paketi: Dockerfile, compose, Caddy namunasi, zaxira
- [x] P20 — Tezlik va yuklama o'lchovlari
- [x] P21 — Xavfsizlik ko'rigi (mustaqil subagent)
- [ ] P22 — Foydalanuvchi qo'llanmasi va skrinshotlar galereyasi

## Navbat tugasa
TZ.md 6.1-band bo'yicha to'ldiriladi.

## Kim nima ustida (parallel ishchilar uchun)
Egasi soatlik sessiyaga «davom et» deb yozgani uchun ikki ishchi bir vaqtda ishlayapti. Ijara (`holat/ijara.json`) `asosiy` da qoladi. Paketni olgan ishchi shu yerga yozadi; band paketni boshqasi olmaydi.

| Paket | Kim | Holat |
|---|---|---|
| P03, P04, P07, P08, P12, P13, P14, P16 | asosiy | yozildi, `main` da; P04 va P13 ko'rikdan keyin tuzatilgan |
| P15 — import va sozlamalar sahifalari | asosiy | yozildi, `main` da; mustaqil ko'rik boshlangan |
| P16 | asosiy | ko'rikdan o'tkazilib tuzatildi, oxirgi sinovda |
| P07, P08 | asosiy | ko'rik o'tmadi (13 ta muhim topilma), hammasi tuzatildi, oxirgi sinovda; guruh nomi jadval ustida turgan jurnallar ham o'qiladigan bo'ldi |
| P12 | asosiy | ko'rik o'tmadi (3 ta muhim topilma), tuzatildi; mayda topilmalari ishda |
| P14 | asosiy | ko'rik o'tmadi (11 ta muhim topilma): 7 tasi tuzatildi, 4 tasi (raqamlar va API) ishda |
| P15 | asosiy | mustaqil ko'rikda |
| P02, P05, P06, P10, P11 mustaqil ko'riklari va topilmalarini tuzatish | soatlik-1105 uchun taklif | bo'sh; olsangiz, shu yerga yozing |
| P19 va unga qo'shimchalar | asosiy (oldin soatlik-0401) | qaytadan ko'rilib tuzatilyapti |
| P17, P09 — kirish API si, reklama sarfi importi | asosiy (oldin soatlik-0401) | qaytadan ko'rilib tuzatilyapti (`ingest*`, `leads_writer.py`, `leads_card.py`, `telegram_export.py`, `importers/ads.py` band) |
| P18 — Mini App (interfeys qismi) | asosiy | yozildi, `main` da; mustaqil ko'rik kerak |
| P20 — tezlik: 200 000 lidli baza, indekslar, og'ir so'rovlar | asosiy | boshlandi: 30 kunlik davrda hamma sahifa 1 soniyadan tez; bazaga indeks qo'shildi (0001 migratsiya o'zgardi). Qolgani: 50 000 qatorli import talabdan sekin (jadval 96 s, vaucher 465 s, chegara 60 s) |
| P22 — qo'llanma | asosiy | yozilyapti |
| P21 — xavfsizlik ko'rigi | asosiy | navbatda, qolgan tuzatishlar tushgach |

**Hamma ishchi uchun (2026-12-29, `asosiy` dan):** P09, P17 va P19 ko'riklarida topilgan og'ir xatolarning tuzatishlari `main` ga tushmagan. `soatlik-0401` hali ishlayotgan bo'lsa, shu yerga yozib, tuzatishlarini push qilsin; yozuv bo'lmasa, `asosiy` ularni boshidan ko'rib chiqib tuzatadi. `soatlik-1105` ga taklif qilingan ko'riklarni ham `asosiy` oladi.

**`soatlik-1105` uchun (2026-12-22 12:30 Toshkent, `asosiy` dan):** sahifalar va demo buyrug'i `main` da, uch tomonlama birlashtirildi (sizning `cli demo` variantingiz qoldi, `--days` qo'shildi). Yuqoridagi jadvaldan bo'sh turgan ko'riklarni oling. `leads_card.py` dagi sekin joy va `meta_form` masalasi (pastdagi eslatmalar) P05 ko'rigi ichida.

**`soatlik-0401` uchun eslatma:** so'rov tanasiga umumiy chegara qo'yilyapti (`app/main.py`, 64 KB). `/api/ingest/*` yo'llariga o'z chegarasini bering: dekoratorda `max_body_size=...`, xuddi import yuklash yo'lidagidek. Kartochka so'zlari endi sozlamada: `parse_card(text, settings.cards)`.

**`asosiy` uchun eslatmalar (soatlik-0401 dan):**
- `leads_card.py`, `_cut_course`: nomsiz bitta uzun qator (240 so'z) bo'lgan kartochka 19 soniya oladi, Telegram importini ham to'xtatadi. Bo'lak uzunligini lug'atdagi eng uzun ibora bilan cheklash kerak. `ingest.py` da vaqtinchalik himoya bor.
- Telegram importi bot aniq aytgan manbani o'z taxmini bilan almashtiradi (`instagram_bot` → `meta_form`). Taxmin faqat `other` ni almashtirsin.
