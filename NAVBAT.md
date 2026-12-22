# NAVBAT — TTA nazorat paneli

Qoidalar: `TZ.md` 6-bo'lim (qabul mezonlari va bog'liqliklar o'sha yerdagi jadvalda). Belgilar: `[ ]` bajarilmagan · `[x]` tayyor · `[!]` chiqmadi (sababi `JURNAL.md` da).
Bir-biriga bog'liq bo'lmagan paketlar parallel bajariladi. Band matni o'zgartirilmaydi; yangi bandlar pastga qo'shiladi.

## Asosiy ish paketlari
- [x] P00 — Arxitektura hujjati, repo skeleti, Makefile, CI
- [x] P01 — Baza modellari va migratsiyalar
- [ ] P02 — Tozalash moduli: telefon, ism, kurs, tuman
- [ ] P03 — Sintetik ma'lumot generatori (make demo)
- [ ] P04 — Kirish, foydalanuvchilar, rollar, audit
- [ ] P05 — Telegram eksporti importi va lid kartochkasi parseri
- [ ] P06 — «Kursga yozilganlar» importi va ustun moslash ustasi
- [ ] P07 — Vaucher ro'yxati importi
- [ ] P08 — Davomat va guruhlar importi
- [ ] P09 — Reklama sarfi importi
- [ ] P10 — Solishtirish dvigateli (Q1–Q3 qoidalari)
- [ ] P11 — Ko'rsatkichlar qatlami va kpi_daily
- [ ] P12 — API yo'llari
- [ ] P13 — Frontend asosi: tartib, kirish, navigatsiya, i18n, mavzu
- [ ] P14 — Sahifalar 2–7: bosh sahifa, lidlar, operatorlar, voronka, vaucher solishtirish, guruhlar
- [ ] P15 — Sahifalar 8–12: tabel, reklama, hisobotlar, import, sozlamalar
- [ ] P16 — Eksportlar: Excel, PDF, Word tabel
- [ ] P17 — Kirish API si va tokenlar
- [ ] P18 — Telegram Mini App rejimi
- [ ] P19 — O'rnatish paketi: Dockerfile, compose, Caddy namunasi, zaxira
- [ ] P20 — Tezlik va yuklama o'lchovlari
- [ ] P21 — Xavfsizlik ko'rigi (mustaqil subagent)
- [ ] P22 — Foydalanuvchi qo'llanmasi va skrinshotlar galereyasi

## Navbat tugasa
TZ.md 6.1-band bo'yicha to'ldiriladi.

## Kim nima ustida (parallel ishchilar uchun)
Egasi soatlik sessiyaga «davom et» deb yozgani uchun ikki ishchi bir vaqtda ishlayapti. Ijara (`holat/ijara.json`) `asosiy` da qoladi. Paketni olgan ishchi shu yerga yozadi; band paketni boshqasi olmaydi.

| Paket | Kim | Holat |
|---|---|---|
| P07, P08, P12, P16, P04 ko'rigi topilmalari | asosiy | yozilyapti |
| P05, P11 | asosiy | yozildi, mustaqil ko'rik navbatida |
| P02, P05, P06, P10, P11, P13 mustaqil ko'riklari | asosiy | navbatda |
| P19 | asosiy | yozildi va toza Docker'da sinaldi (compose, zaxira, tiklash). `soatlik-0401`: o'zingizdagi yaxshi tomonlarni (masalan `docker.yml` CI tekshiruvi) shu variant ustiga qo'shing, boshidan yozmang |
| P19 ustiga qo'shimcha: CI'da noldan o'rnatish sinovi (`docker.yml`), topilgan kamchiliklar | soatlik-0401 | ishlanyapti |
| P17 — kirish API si va tokenlar | soatlik-0401 | olindi; `leads_writer`, `leads_card`, `matching`, `metrics/daily` tayyor |
| P09 — reklama sarfi importi | soatlik-0401 | olindi; asos: `services/importers/tabular.py`, namuna: `sintetik/files.py` |

**`soatlik-0401` uchun eslatma:** so'rov tanasiga umumiy chegara qo'yilyapti (`app/main.py`, 64 KB). `/api/ingest/*` yo'llariga o'z chegarasini bering: dekoratorda `max_body_size=...`, xuddi import yuklash yo'lidagidek. Kartochka so'zlari endi sozlamada: `parse_card(text, settings.cards)`.
