# HOLAT — TTA nazorat paneli
Yangilandi: 2026-12-29 02:30 (Toshkent) · Ishchi: asosiy · Muddat — bugun 06:00

## Bir qarashda
- Bajarildi: 9 / 23 band (39%) — yozilgan, mustaqil ko'rikdan o'tgan va asosiy topilmalari tuzatilgan
- Yana 13 band yozilib, `main` ga qo'yilgan: 7 tasining ko'rigi tugagan, topilmalari tuzatilyapti; 6 tasining ko'rigi yoki o'lchovi tugamagan
- Qolgani 1 band: xavfsizlik ko'rigi, hozir ketyapti
- Bugun 00:00 dan beri: 5 band yopildi (P02, P09, P16, P17, P19)

## Ko'rishga tayyor
- [docs/ORNATISH.md](docs/ORNATISH.md) — serverga o'rnatish, zaxira nusxa, tiklash va yangilash; 2-bo'lim oxirida o'ylab topilgan ma'lumotli demo nusxani sinab ko'rish yo'li bor
- [docs/API.md](docs/API.md) — botlar panelga lid yuborishi uchun yo'riqnoma
- [docs/QOLLANMA.md](docs/QOLLANMA.md) — rahbar, operator va administrator uchun qo'llanma (matni yozilgan, ayrim rasmlari hali yangilanadi)

## Sizdan kerak
1. **Q3 qoidasi haqida qaror** ([SAVOLLAR.md](SAVOLLAR.md), 3-savol). To'liq ismli lid tizimda topilmasa, faqat ismi bir xil odam bo'lsa ham «bor» deyilsinmi? Sinovda haqiqatan borlari 19%, panel ko'rsatgani 45%. Tavsiya: qoidani faqat familiyasi yozilmagan lidlarga qo'llash (35%).
2. Vaucher tizimidan yuklab olinadigan Excel faylning ustun nomlari (1-savol) va davomat faylining ko'rinishi (2-savol): guruh nomi ustunda yoziladimi yoki jadval tepasidami? Faqat sarlavhalar kerak, ma'lumotsiz.
3. Kurslarning to'liq ro'yxati (9-savol). Hozir 9 ta kurs kiritilgan.
4. Operatorlar reaksiyani kanalda qo'yadimi yoki muhokama guruhida (11-savol).
5. Tayyor hisobot fayllari qancha saqlansin (12-savol). Tavsiya: 90 kun.

## Muammolar
- Import va sahifalar ko'rigida topilgan xatolarning bir qismi hali tuzatilyapti (P07, P08, P10, P12, P14, P15). Eng muhimi: faylda ustunlar noto'g'ri moslanib, keyin to'g'rilansa, birinchi yuklashning xato qatorlari ham hisobda qolib ketadi.
- Panel hali hech qayerga o'rnatilmagan va real fayllar bilan sinalmagan: vaucher va davomat fayllarining haqiqiy ko'rinishi noma'lum.
- 22-dekabrda parallel ishchi sinov paytida xato qildi: 4 ta so'rov begona saytga (`sync.sh`) ketib qolgan. Ichida faqat o'ylab topilgan ma'lumot bor edi. Batafsil — [JURNAL.md](JURNAL.md).

## Bosqichlar
| Bosqich | Jami | Tayyor | Yozilgan, ko'rikda yoki tuzatishda |
|---|---|---|---|
| Asos (P00–P04) | 5 | 4 | 1 |
| Importlar (P05–P09) | 5 | 1 | 4 |
| Mantiq (P10–P12) | 3 | 0 | 3 |
| Interfeys (P13–P16) | 4 | 2 | 2 |
| Yakun (P17–P22) | 6 | 2 | 3 |
