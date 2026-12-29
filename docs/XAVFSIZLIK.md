# Xavfsizlik

Panelda bir necha ming odamning ismi, telefoni, tumani va davomati turadi. Bu hujjat uni nima himoya qilishini, sizdan nima kerakligini va qaysi cheklovlar ataylab qoldirilganini aytadi. Tekshirilgan sana: 2026-12-29.

## Nima himoyalangan

| Xavf | Himoya |
|---|---|
| Begona odam kiradi | Hamma sahifa va fayl faqat kirgandan keyin ochiladi. Parol bazada o'qib bo'lmaydigan ko'rinishda turadi. Bir login bilan bir joydan 5 marta xato kirilsa, 15 daqiqa kutiladi. Oson parol (`12345678`, telefon raqami, `parol2026`) qabul qilinmaydi |
| Xodim ortiqcha narsani ko'radi | Ruxsatni server tekshiradi. Operator faqat o'zi ishlagan lidlarni ko'radi, telefonlar `+998 90 *** ** 67` ko'rinishida. Yashirin raqamni qidiruv bilan topib bo'lmasligi uchun qidiruv soni cheklangan |
| Telegram orqali soxta kirish | Telegram imzosi tekshiriladi. Faqat siz raqamini yozgan odam kiradi |
| Zararli fayl yoki matn | Fayl turi va hajmi tekshiriladi, formulalar bajarilmaydi. Ism o'rniga yozilgan kod sahifada ham, Excel'da ham oddiy matn bo'lib chiqadi |
| Ma'lumot serverdan chiqib ketadi | Baza internetga ulanmagan. Panel faqat HTTPS orqali ochiladi va boshqa tizimlarga so'rov yubormaydi. Yuklangan fayl importdan keyin o'chiriladi, pasport va JShShIR ustunlari o'qilmaydi |
| Kim nima qilgani noma'lum qoladi | Kirish, import, hisobot yuklab olish, hisob va sozlama o'zgarishlari «Sozlamalar» → «Amallar tarixi»da |

## Sizdan nima kerak

**Doim:**

- **Rolni kamroq bering.** Administrator — faqat siz va o'rinbosaringiz. «Rahbar» hamma telefonni to'liq ko'radi va yuklab oladi. Qo'ng'iroq qiladigan odam — «Operator».
- **Har kimga alohida hisob.** Bitta loginni ikki kishi ishlatsa, kim nima qilganini bilib bo'lmaydi. Panel yaratgan parolni qoldiring.
- **`.env` faylini hech kimga yubormang.** Undagi `SECRET_KEY` ni bilgan odam istalgan hisob nomidan kira oladi.
- **Zaxira nusxalar parol bilan yopilmagan.** Ularda hamma ma'lumot bor. Kompyuterga olgan nusxani parolli diskda saqlang, Telegram orqali yubormang.
- **Oyda bir marta** serverda `sh deploy/update.sh` ni bajaring va «Hisobotlar»dagi keraksiz fayllarni o'chiring: ular o'zi o'chmaydi.

**Biror narsa bo'lsa:**

| Vaziyat | Aniq qadamlar |
|---|---|
| Xodim ketdi | «Sozlamalar» → «Foydalanuvchilar» → odam → «Panelga kira oladi»ni o'chiring → saqlang. Hamma qurilmadan darhol chiqadi. Operator bo'lsa, «Operatorlar»dagi «Hozir ishlaydi»ni o'chirish ham yetadi. Uning kompyuterida qolgan Excel fayllarni panel o'chira olmaydi |
| Xodim telefonini yo'qotdi | Shu sahifada «Telegram ID raqami»ni o'chirib, saqlang, so'ng «Yangi parol qo'yish» |
| O'z telefoningiz yo'qoldi | Boshqa qurilmadan kirib, o'z hisobingizda ham shuni qiling, keyin qaytadan kirasiz. Kira olmasangiz: [ORNATISH.md](ORNATISH.md), 9-bo'lim, «Parol unutilgan» |
| Bot tokeni begonaga ko'rindi | «Sozlamalar» → «API tokenlar» → «To'xtatish», keyin yangisini yarating. Bu token bilan ma'lumotni o'qib bo'lmaydi, lekin soxta lid yuborish yoki bor lidni o'zgartirish mumkin. Shunday bo'lgan bo'lsa, oldingi kunning nusxasidan tiklang |
| Telegram botining tokeni ko'rindi | @BotFather'da `/token` bilan yangisini oling va eskisidan farq qilishini tekshiring: ORNATISH.md, 7-bo'lim. Buni kechiktirmang: u bilan Telegram'ga ulangan xodim nomidan kirsa bo'ladi |
| `.env` begonaga tushdi | Unda `SECRET_KEY` ga yangi qiymat yozing (yaratish buyrug'i `.env.example` da), Telegram bot tokenini almashtiring, so'ng `docker compose up -d`. Hamma qaytadan kiradi. Baza paroli qolsa ham bo'ladi: baza tashqaridan ochilmaydi |
| «Amallar tarixi»da notanish kirish | O'sha hisobga yangi parol qo'ying: hamma qurilmadan chiqadi |
| Zaxiradan tikladingiz | «Foydalanuvchilar» va «API tokenlar»ni ko'rib chiqing: keyin yopilganlari yana ochilgan bo'ladi |

## Ma'lum va qabul qilingan

| Cheklov | Nega shunday |
|---|---|
| Kirish faqat parol yoki Telegram bilan, SMS-kod yo'q | SMS uchun tashqi xizmat kerak, panel esa hech qayerga so'rov yubormaydi |
| Brauzer 30 kun parol so'ramaydi | Har kuni parol yozdirsa, odamlar oson parol tanlaydi. Umumiy kompyuterda «Chiqish»ni bosing. Qidirilgan ism va telefon brauzer tarixida qoladi, uni ham tozalang |
| Telegram ichida hisobot havolasi 5 daqiqa parolsiz ochiladi | Telegram boshqacha yuklab ololmaydi. Xohlamasangiz, faylni brauzerdan oling |
| Kim qaysi lidni ochib ko'rgani yozilmaydi, faqat fayl yuklab olgani yoziladi | Jurnal kuniga minglab qatorga to'lib ketardi |
| Lidlar va fuqarolar o'zi o'chmaydi, bitta odamni o'chirish tugmasi ham yo'q | Topshiriqda yo'q. Kerak bo'lsa, muddatini yozing (SAVOLLAR.md) |
| Hujum paytida yangi joydan kirib bo'lmay qolishi mumkin | Parol topishga urinishlar cheklangani uchun. Avval kirgan manzilingizdan kirasiz |
| Serverga kira olgan odam hamma narsani ko'radi. Administrator ataylab tayyorlangan fayl bilan panelni bir necha daqiqaga to'xtatib qo'ya oladi | Panel administrator va server egasidan himoyalanmagan. Server parolini hech kimga bermang |

Ma'lumotni qaysi serverda saqlash mumkinligi — alohida savol: ORNATISH.md, «Avval o'qing».

## Nima tekshirildi

Panel sinov serverida, o'ylab topilgan ma'lumot bilan ishga tushirilib, mustaqil tekshirildi: 61 ta server manzili har bir rol bilan va kirmasdan; parol topish, soxta va muddati o'tgan ruxsatlar; Telegram kirishi; zararli fayllar; sahifaga kod kiritish; 14 mingdan ortiq buzuq so'rov; jurnal va repo tarixida parol yoki telefon bor-yo'qligi. Topilgan kamchiliklar tuzatildi yoki yuqoridagi jadvalga yozildi.

**Tekshirilmadi:** sizning haqiqiy serveringiz, domeningiz va undagi boshqa dasturlar; haqiqiy Telegram ilovasi; ko'p kompyuterdan bir vaqtda qilinadigan hujum; sizning kompyuter va telefoningiz.
