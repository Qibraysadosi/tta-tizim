# HOLAT — TTA nazorat paneli
Yangilandi: 2026-12-29 05:27 (Toshkent) · Ishchi: asosiy · **Asosiy navbat yopildi, ish to'xtatilgan**

## Bir qarashda
- Bajarildi: 23 / 23 band (100%) — yozilgan, sinalgan, mustaqil ko'rikda topilgan asosiy xatolari tuzatilgan
- Oxirgi 12 soatda: 19 band
- Hozir: hech narsa ketmayapti. Soatlik vazifa to'xtatib qo'yildi, lekin o'chirilmadi: o'chirilsa, uning chatlari ham o'chib ketadi
- Davom ettirish uchun chatga «davom et» deb yozing: qo'shimcha 9 band va mayda topilmalar [NAVBAT.md](NAVBAT.md) oxirida
- Panel hali serverga **o'rnatilmagan** va **real fayllar bilan sinalmagan**

## Ko'rishga tayyor
- [docs/skrinshotlar/README.md](docs/skrinshotlar/README.md) — hamma sahifaning va tayyor PDF, Excel, Word fayllarining rasmlari (ma'lumot o'ylab topilgan)
- [docs/QOLLANMA.md](docs/QOLLANMA.md) — rahbar, operator va administrator uchun qo'llanma
- [docs/ORNATISH.md](docs/ORNATISH.md) — serverga o'rnatish; 2-bo'lim oxirida demo nusxani sinab ko'rish yo'li
- [docs/XAVFSIZLIK.md](docs/XAVFSIZLIK.md) — nima himoyalangan, sizdan nima kerak
- [docs/API.md](docs/API.md) — botlar panelga lid yuborishi uchun yo'riqnoma

## Sizdan kerak
1. **Panel qaysi serverga o'rnatilsin?** (16-savol) O'zim o'rnatmadim: TZ taqiqlagan. Yo'riqnoma tayyor, avval demo nusxani ko'rish mumkin.
2. **Q3 qoidasi haqida qaror** ([SAVOLLAR.md](SAVOLLAR.md), 3-savol). To'liq ismli lid tizimda topilmasa, faqat ismi bir xil odam bo'lsa ham «bor» deyilsinmi? Sinovda haqiqatan borlari 19%, panel ko'rsatgani 45%. Tavsiya: qoidani faqat familiyasi yozilmagan lidlarga qo'llash (35%).
3. Vaucher tizimidagi Excel (1-savol) va davomat faylining (2-savol) ustun nomlari. Faqat sarlavhalar kerak, ma'lumotsiz.
4. Kurslarning to'liq ro'yxati (9-savol). Hozir 9 ta kurs kiritilgan.
5. Operatorlar reaksiyani kanalda qo'yadimi yoki muhokama guruhida (11-savol).

## Muammolar
- Vaucher, davomat, Telegram va reklama fayllarining haqiqiysi hali sinalmagan: birinchi yuklashda ustunlarni qo'lda moslash kerak bo'lishi va yangi xato chiqishi mumkin.
- Tezlik talabining bir qismi bajarilmadi: birinchi vaucher ro'yxati va juda katta davomat fayli (50 000 qator) 60 soniya o'rniga 1–3 daqiqada yuklanadi. Yuklash fonda ketadi, sahifalar ishlab turadi. Bir oylik oddiy davomatga bu taalluqli emas.
- Disk to'lib borayotganini panel oldindan aytmaydi.
- 13 ta mayda topilma tuzatilmagan (ro'yxati NAVBAT.md da), hech biri raqamni jimgina buzmaydi.
- 22-dekabrda parallel ishchi sinov paytida xato qildi: 4 ta so'rov begona saytga (`sync.sh`) ketib qolgan. Ichida faqat o'ylab topilgan ma'lumot bor edi ([JURNAL.md](JURNAL.md)).

## Bosqichlar
| Bosqich | Jami | Tayyor |
|---|---|---|
| Asos (P00–P04) | 5 | 5 |
| Importlar (P05–P09) | 5 | 5 |
| Mantiq (P10–P12) | 3 | 3 |
| Interfeys (P13–P16) | 4 | 4 |
| Yakun (P17–P22) | 6 | 6 |
| Qo'shimcha (TZ 6.1) | 9 | 0 |
