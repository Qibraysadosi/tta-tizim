# NAVBAT — TTA nazorat paneli

Qoidalar: `TZ.md` 6-bo'lim (qabul mezonlari va bog'liqliklar o'sha yerdagi jadvalda). Belgilar: `[ ]` bajarilmagan · `[x]` tayyor · `[!]` chiqmadi (sababi `JURNAL.md` da).
Bir-biriga bog'liq bo'lmagan paketlar parallel bajariladi. Band matni o'zgartirilmaydi; yangi bandlar pastga qo'shiladi.

## Asosiy ish paketlari
- [ ] P00 — Arxitektura hujjati, repo skeleti, Makefile, CI
- [ ] P01 — Baza modellari va migratsiyalar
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

## Parallel ishchi band qilgan paketlar
Egasi soatlik sessiyaga «davom et» deb yozgani uchun `asosiy` bilan bir vaqtda bajarilyapti. Ijara (`holat/ijara.json`) `asosiy` da qoladi. Shu yerdagi paketni boshqa ishchi olmasin.
- P19 — soatlik-0401, 2026-12-22 04:01 UTC dan. Fayllar: `deploy/`, `compose.yaml`, `.dockerignore`, `docs/ORNATISH.md`, `.github/workflows/docker.yml`.
