# NAVBAT — TTA nazorat paneli

> **ASOSIY NAVBAT YOPILDI, ISH TO'XTATILGAN.** Muddat 2026-12-29 06:00 (Toshkent) edi. Egasi «davom et» desa, ish «Navbat tugasa» bo'limidan davom etadi.

Qoidalar: `TZ.md` 6-bo'lim (qabul mezonlari va bog'liqliklar o'sha yerdagi jadvalda). Belgilar: `[ ]` bajarilmagan · `[x]` tayyor · `[!]` chiqmadi (sababi `JURNAL.md` da).
Bir-biriga bog'liq bo'lmagan paketlar parallel bajariladi. Band matni o'zgartirilmaydi; yangi bandlar pastga qo'shiladi.

## Asosiy ish paketlari
- [x] P00 — Arxitektura hujjati, repo skeleti, Makefile, CI
- [x] P01 — Baza modellari va migratsiyalar
- [x] P02 — Tozalash moduli: telefon, ism, kurs, tuman
- [x] P03 — Sintetik ma'lumot generatori (make demo)
- [x] P04 — Kirish, foydalanuvchilar, rollar, audit
- [x] P05 — Telegram eksporti importi va lid kartochkasi parseri
- [x] P06 — «Kursga yozilganlar» importi va ustun moslash ustasi
- [x] P07 — Vaucher ro'yxati importi
- [x] P08 — Davomat va guruhlar importi
- [x] P09 — Reklama sarfi importi
- [x] P10 — Solishtirish dvigateli (Q1–Q3 qoidalari)
- [x] P11 — Ko'rsatkichlar qatlami va kpi_daily
- [x] P12 — API yo'llari
- [x] P13 — Frontend asosi: tartib, kirish, navigatsiya, i18n, mavzu
- [x] P14 — Sahifalar 2–7: bosh sahifa, lidlar, operatorlar, voronka, vaucher solishtirish, guruhlar
- [x] P15 — Sahifalar 8–12: tabel, reklama, hisobotlar, import, sozlamalar
- [x] P16 — Eksportlar: Excel, PDF, Word tabel
- [x] P17 — Kirish API si va tokenlar
- [x] P18 — Telegram Mini App rejimi
- [x] P19 — O'rnatish paketi: Dockerfile, compose, Caddy namunasi, zaxira
- [x] P20 — Tezlik va yuklama o'lchovlari
- [x] P21 — Xavfsizlik ko'rigi (mustaqil subagent)
- [x] P22 — Foydalanuvchi qo'llanmasi va skrinshotlar galereyasi

## Navbat tugasa
Asosiy navbat yopilgan, bu bandlar boshlanmagan. Tartibi TZ.md 6.1-banddan.

- [ ] E1 — Butun tizimni yangi ko'z bilan qayta ko'rish: har bir sahifa va har bir import uchun mustaqil tekshiruvchi
- [ ] E2 — Kogorta tahlili: qaysi haftada kelgan lidlarning qanchasi qaysi bosqichga yetgan
- [ ] E3 — Izohlar tahlili: rad etish sabablari kalit so'zlar bo'yicha
- [ ] E4 — Tumanlar xaritasi (SVG): lidlar va vaucher qamrovi
- [ ] E5 — Ogohlantirishlar markazi: e'tibor talab qiladigan hamma narsa bitta ro'yxatda
- [ ] E6 — Prognoz: keyingi hafta kutilayotgan lidlar soni
- [ ] E7 — Rus tilidagi interfeys
- [ ] E8 — Telefon bosh ekraniga o'rnatiladigan rejim (PWA)
- [ ] E9 — Testlar qamrovi, sekin joylar, kodni soddalashtirish

### Ko'riklardan qolgan mayda topilmalar
Hech biri raqamni jimgina buzmaydi; keyingi ishchi shulardan boshlashi mumkin.

- [ ] Tezlik: katta davomat fayli (50 000 qator) 60 soniyadan oshadi. Bazaga `COPY` bilan yozish va fuqarolar o'zgarmagan bo'lsa, lidlarni qayta solishtirmaslik (`services/pipeline.py`)
- [ ] Tezlik: bot yuborgan har bir lid butun vaucher ro'yxatini o'qitadi (`matching/service.py`). Ro'yxat o'zgarmaguncha tayyor solishtirgichni saqlab turish
- [ ] Tezlik: ikki yillik davrda «Operatorlar» 1,5 soniyaga yaqin; `work_mem` ni 16 MB qilib o'lchab ko'rish
- [ ] Import: davomatda ariza raqami bor, lekin ismi ikki xato bilan yoki yangi familiya va bosh harflar bilan yozilgan qator «boshqa odamniki» deb olinmaydi (sababi yoziladi)
- [ ] Import: raqamsiz davomat fayli o'quvchining eski familiyasi bilan kelsa, ikkinchi o'quvchi ochiladi; natijada faqat «yangi o'quvchi: 1» ko'rinadi
- [ ] Import: xuddi shu noto'g'ri javob bilan yana qaysi fayllar o'qilgani natijada aytilsin
- [ ] Import: bir-ikki qatorli faylda yili 2062 deb yozilgan sana ustunni tug'ilgan sana qilib ko'rsatadi
- [ ] Reklama: faylning o'zida yozilgan davrni eslab qolish, shunda reklama to'xtatilgan kunlar bo'shliq bo'lib ko'rinmaydi
- [ ] «Operatorlar»: faqat kanal eksporti yangilangan bo'lsa, javoblar qaysi vaqtgacha ma'lumligi yozilsin (bosh sahifada yozilgan)
- [ ] Mini App: `#tgWebApp…` qo'shilgan manzil oddiy brauzerda ham rangni o'zgartiradi (faqat rang)
- [ ] Demo ma'lumotda kanalning o'zida qo'yilgan reaksiya yo'q
- [ ] Kod: qidiruv sozlamalari ikki joyda yozilgan; bosh sahifa voronkani ikki marta so'raydi
- [ ] Lokal ish (SQLite): o'chirilgan qatorning raqami yangisiga beriladi, tuzatilgan importda bu chalkashlik keltirishi mumkin. Serverda (PostgreSQL) bunday bo'lmaydi
