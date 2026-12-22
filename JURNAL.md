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
