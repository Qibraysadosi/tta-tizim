# HOLAT — TTA nazorat paneli
Yangilandi: 2026-12-22 12:45 (Toshkent) · Ishchi: asosiy (parallel: soatlik-0401, soatlik-1105)

## Bir qarashda
- Bajarildi: 4 / 23 band (17%) — yozilgan, mustaqil ko'rikdan o'tgan va topilmalari tuzatilgan
- Yana 14 band yozilib, `main` ga qo'yilgan, mustaqil ko'rikda yoki ko'rik navbatida
- Qolgani: import va sozlamalar sahifalari (yakunlanmoqda), Telegram ichida ochilish (yozilyapti), tezlik o'lchovi, xavfsizlik ko'rigi, foydalanuvchi qo'llanmasi
- Hozir: importlar, API, eksportlar va sahifalar 2–7 mustaqil ko'rikda

## Ko'rishga tayyor
- [Bosh sahifa](docs/skrinshotlar/02-bosh-sahifa-telefon.png), [lid kartochkasi](docs/skrinshotlar/03-lidlar-kartochka-telefon.png), [voronka](docs/skrinshotlar/05-voronka-telefon.png), [vaucher solishtirish](docs/skrinshotlar/06-vaucher-telefon.png), [reklama](docs/skrinshotlar/09-reklama-telefon.png) — telefondagi ko'rinishi, sintetik ma'lumot bilan (sahifalar hali mustaqil ko'rikda)
- [docs/ORNATISH.md](docs/ORNATISH.md) — serverga o'rnatish; 2-bo'lim oxirida o'ylab topilgan ma'lumotli demo nusxani sinab ko'rish yo'li bor
- [docs/KORSATKICHLAR.md](docs/KORSATKICHLAR.md) — har bir raqam qanday hisoblanishi, misollar bilan

## Sizdan kerak
1. **Q3 qoidasi haqida qaror** ([SAVOLLAR.md](SAVOLLAR.md), 3-savol). To'liq ismli lid tizimda topilmasa, faqat ismi bir xil odam bo'lsa ham «bor» deyilsinmi? Sintetik sinovda haqiqiysi 17%, panel ko'rsatgani 83%. Tavsiya: qoidani faqat familiyasi yozilmagan lidlarga qo'llash.
2. Vaucher tizimidan yuklab olinadigan Excel faylning ustun nomlari (1-savol) va davomat faylining ko'rinishi (2-savol): guruh nomi ustunda yoziladimi yoki jadval tepasidami? Faqat sarlavhalar kerak, ma'lumotsiz.
3. Kurslarning to'liq ro'yxati (9-savol). Hozir 9 ta kurs kiritilgan.
4. Operatorlar reaksiyani kanalda qo'yadimi yoki muhokama guruhida (11-savol).
5. Tayyor hisobot fayllari qancha saqlansin (12-savol). Tavsiya: 90 kun.

## Muammolar
- Parallel ishchi sinov paytida xato qildi: buyruqdagi `*` belgisi sabab 4 ta so'rov begona saytga (`sync.sh`) ketib qolgan. Ichida faqat o'ylab topilgan ma'lumot bor edi (sinov logini, soxta jadval). Keyingi sinovlar faqat shu kompyuterning o'ziga cheklandi. Batafsil — [JURNAL.md](JURNAL.md).

## Bosqichlar
| Bosqich | Jami | Tayyor | Yozilgan, ko'rikda |
|---|---|---|---|
| Asos (P00–P04) | 5 | 3 | 2 |
| Importlar (P05–P09) | 5 | 0 | 5 |
| Mantiq (P10–P12) | 3 | 0 | 3 |
| Interfeys (P13–P16) | 4 | 1 | 2 |
| Yakun (P17–P22) | 6 | 0 | 2 |
