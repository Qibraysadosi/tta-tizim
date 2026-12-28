# Lug'atlar: tumanlar, kurslar, manbalar, muassasa

Odamlar tuman va kurs nomini har xil yozadi: «komp savodxonlik», «chilonzor t», «Кибрай». Panel ularni lug'at yordamida bitta nomga keltiradi. Baza birinchi marta to'ldirilganda quyidagi tayyor ro'yxatlar yuklanadi, keyin ularni **Sozlamalar** sahifasida o'zingiz o'zgartirasiz.

| Lug'at | Soni | Fayl (`backend/app/db/seed_data/`) |
|---|---|---|
| Tumanlar | 220: 206 ta tuman va shahar + 14 ta «tuman ko'rsatilmagan» | `districts.json` |
| Kurslar | 9 | `courses.json` |
| Lid manbalari | 5: Meta forma, Instagram bot, Sayt, Qo'lda, Boshqa | `sources.json` |
| Muassasa | 1: Toshkent ta'lim akademiyasi (TTA) | `organizations.json` |

## Yangi yozilishni qo'shish

1. Lug'atda yo'q yozuv «tanilmadi» bo'lib turadi, lidning o'zi yo'qolmaydi.
2. **Sozlamalar** sahifasida shu yozuvni kerakli tuman yoki kursga biriktirasiz.
3. Bitta yozilish faqat bitta tumanga (yoki bitta kursga) tegishli bo'lsin.
4. Kerak bo'lmagan tuman yoki kursni o'chirmang, «faol emas» qiling: o'chirilgan tayyor qator dastur keyingi safar ishga tushganda yana qo'shiladi.

Dastur qayta ishga tushganda faqat yetishmagan qator qo'shiladi. Siz o'zgartirgan nom, yozilish variantlari va «faol emas» belgisi joyida qoladi.

## Tumanlar

| Hudud | Tuman | Shahar | Jami |
|---|---|---|---|
| Toshkent shahri | 12 | – | 12 |
| Toshkent viloyati | 15 | 7 | 22 |
| Andijon viloyati | 14 | 2 | 16 |
| Buxoro viloyati | 11 | 2 | 13 |
| Farg'ona viloyati | 15 | 4 | 19 |
| Jizzax viloyati | 12 | 1 | 13 |
| Namangan viloyati | 11 | 1 | 12 |
| Navoiy viloyati | 8 | 3 | 11 |
| Qashqadaryo viloyati | 14 | 2 | 16 |
| Qoraqalpog'iston Respublikasi | 16 | 1 | 17 |
| Samarqand viloyati | 14 | 2 | 16 |
| Sirdaryo viloyati | 8 | 3 | 11 |
| Surxondaryo viloyati | 14 | 1 | 15 |
| Xorazm viloyati | 11 | 2 | 13 |
| **Jami** | **175** | **31** | **206** |

Har bir hududda yana bitta umumiy qator bor, masalan «Samarqand viloyati (tuman ko'rsatilmagan)». So'nggi yillarda tuzilgan birliklar ham kiritilgan: Toshkent tumani va Taxiatosh (2017), Bo'zatov, Bandixon va G'ozg'on (2019), Yangihayot va Tuproqqal'a (2020), Ko'kdala (2022).

### Bir xil nomlar qanday ajratiladi

- **Viloyat nomining o'zi** yozilsa («Samarqand», «Farg'ona», «Sirdaryo») — umumiy qator. «Toshkent» — «Toshkent shahri (tuman ko'rsatilmagan)».
- **Shahar va tuman nomi bir xil bo'lsa**, nomning o'zi tumanni bildiradi, chunki kartochkada tuman so'raladi: «Bekobod» — tuman, «Bekobod shahri» — shahar. Shunday 12 juftlik bor: Bekobod, Guliston, Kattaqo'rg'on, Kogon, Nukus, Ohangaron, Qarshi, Shahrisabz, Termiz, Urganch, Xiva, Yangiyo'l.
- **Viloyat bilan nomdosh tumanlar** «tumani» so'zi bilan yozilgan: Andijon, Buxoro, Farg'ona, Namangan, Samarqand, Sirdaryo va Toshkent tumani. «O'zbekiston tumani» ham shunday: «O'zbekiston» deb yozilsa, bu mamlakat nomi, tuman tanilmaydi.
- **Namangan shahri ichidagi** Davlatobod va Yangi Namangan tumanlari «Namangan shahri» deb olinadi: davlat statistikasi ularni alohida ko'rsatmaydi.
- **Eski nomlar ham taniladi:** Sobir Rahimov → Olmazor, Hamza → Yashnobod, Akmal Ikromov → Uchtepa, To'ytepa → Nurafshon, Bo'z → Bo'ston, Jizzax tumani → Sharof Rashidov.
- **Ayrim tuman markazlari ham:** Keles → Toshkent tumani, G'azalkent → Bo'stonliq, Eshonguzar → Zangiota, Do'stobod → Quyichirchiq, Yaypan → O'zbekiston tumani, Pitnak → Tuproqqal'a.
- **Rasmiy manbalarda ikki xil yozilgan nomlar** farmon ilovasidagidek olindi, ikkinchisi variant bo'ldi: Shayxontohur (Shayxontoxur), Marhamat (Marxamat), Shahrixon (Shaxrixon), Bag'dod (Bog'dod), Ellikqal'a (Ellikkala), Qonliko'l (Qanliko'l), Hazorasp (Xazorasp). Sergeli tumanining rasmiy nomi — Sirg'ali.

### Tasdiqlanmagan o'zgarishlar

1. **Samarqand tumani.** Senat 2026-yil 8-avgustda tumanni tugatishni ma'qullagan, yeri Samarqand shahri va qo'shni tumanlarga o'tadi. Qaror qachon kuchga kirgani — [TEKSHIRILSIN]. Lug'atda qoldirildi: bu nom lidlarda va vaucher ro'yxatida hali uchrashi mumkin.
2. **Sirdaryo viloyati.** 2026-yil 2-dekabrda uni «Turon viloyati» deb nomlash taklif qilingan, 25-dekabrdagi Murojaatnomada esa Toshkent viloyatining unga yaqin tumanlari ham Turonga o'tkazilishi aytilgan ([Daryo](https://daryo.uz/2026/12/25/toshkent-viloyatining-ayrim-hududlari-yangi-turon-viloyati-tarkibiga-otkaziladi/), 2026-12-29 da ko'rilgan). Qaysi tumanlar o'tishi va qonun qabul qilingani — [TEKSHIRILSIN]. «Turon viloyati» yozuvi hozirdan Sirdaryo deb taniladi, ko'rinadigan nom o'zgarmagan.
3. **Yangi Toshkent.** 2026-yil 10-noyabrdagi farmon bilan alohida hokimlik tuzilmoqda, hududiy maqomi hali belgilanmagan — [TEKSHIRILSIN]. Shu sabab alohida qator yo'q, bunday yozuv «tanilmadi» bo'ladi.

2026-yilda Zarafshon, Qiziriq, Guliston va Shirin bo'yicha chiqqan xabarlar faqat chegaraga tegishli, ro'yxatga ta'sir qilmaydi.

## Kurslar

Buxgalteriya · Kompyuter savodxonligi · Massaj · Vizaj · Videomontaj va mobilografiya · SMM · Tikuvchilik · Elektromontyor · Pazandachilik.

Bu — **ishchi taxmin**: ro'yxat TZ va undagi namunalardan yig'ilgan, yozilish variantlari esa odatiy erkin yozuvlar asosida tuzilgan. Markazda boshqacha bo'lsa, Sozlamalarda to'g'rilang. Videomontaj, mobilografiya va montaj — bitta kurs (TZ 4.4-band). Qandolatchilik yoki kosmetologiya kabi boshqa yo'nalishlar ataylab qo'shilmagan: ular yaqin kursga adashib yozilib qolmasin.

## Muassasa

Vaucher ro'yxatidagi fuqaro muassasa nomi bo'yicha «bizniki» deb belgilanadi. Lotin va kirill yozuvlari, «NTM» va «MCHJ» qo'shilgan ko'rinishlari kiritilgan. «TTA» qisqartmasini Toshkent tibbiyot akademiyasi ham ishlatadi: ro'yxatda begona fuqarolar paydo bo'lsa, avval shuni tekshiring.

## Manbalar

Hammasi 2026-12-22 da ochib tekshirildi.

| Manba | Nima olindi |
|---|---|
| [Milliy statistika qo'mitasi, 2.01.02.0001-ko'rsatkich](https://api.siat.stat.uz/media/uploads/sdmx/sdmx_data_246.pdf) (2026-11-12 dagi tahrir, MHOBT tasniflagichi) | 206 birlikning to'liq ro'yxati, ruscha nomlari, birliklar tuzilgan yillar |
| [PF-6034-son farmon (2020-07-24), 10-ilova, amaldagi tahriri](https://lex.uz/acts/-4910826) | tuman va shaharlarning lotincha yozilishi |
| [PF-3400-son farmon (2004-02-20), 7-ilova, amaldagi tahriri](https://lex.uz/uz/acts/1681577) | kirillcha yozilishi |
| [907-II-son qaror](https://lex.uz/ru/docs/-2467307), [Daryo](https://daryo.uz/2017/08/25/toytepa-shahri-nomi-nurafshon-shahri-deb-ozgartirildi/), [Kun.uz](https://kun.uz/news/2019/09/30/andijon-viloyatining-boz-tumani-boston-tumaniga-ozgartirildi) | Hamza → Yashnobod (2014), To'ytepa → Nurafshon (2017), Bo'z → Bo'ston (2019) |
| Vikipediya: [Olmazor](https://www.wikiwand.com/en/articles/Olmazor), [Uchtepa](https://en.wikipedia.org/wiki/Uchtepa), [Sharof Rashidov](https://en.wikipedia.org/wiki/Sharof_Rashidov_District), [Davlatobod](https://en.wikipedia.org/wiki/Davlatobod_District), [Yangi Namangan](https://en.wikipedia.org/wiki/New_Namangan_District) | eski nomlar, Namangan shahri ichidagi tumanlar |
| [Golden Pages, ma'muriy bo'linish](https://www.goldenpages.uz/uz/administrative/) | tuman markazlari (Keles, G'azalkent va boshqalar) |
| [Gazeta.uz](https://www.gazeta.uz/ru/2026/08/10/samarkand-region/), [UzDaily](https://www.uzdaily.uz/ru/senat-uprazdnil-samarkandskii-raion-rasshiril-gorod/) | Samarqand tumani |
| [UzA](https://uza.uz/oz/posts/sirdaryo-viloyati-nomini-turon-viloyati-deb-ozgartirish-tashabbusi-ilgari-surildi_948715) | «Turon viloyati» taklifi |
| [Gazeta.uz](https://www.gazeta.uz/oz/2026/11/12/yangi-toshkent/) | Yangi Toshkent hokimligi |
| [Gazeta.uz](https://www.gazeta.uz/ru/2026/09/12/borders/), [Gazeta.uz](https://www.gazeta.uz/oz/2026/08/18/sirdaryo/) | faqat chegarasi o'zgargan hududlar |
| [Spot](https://www.spot.uz/oz/2025/01/27/free-courses/) | vaucher bo'yicha o'qitiladigan kasblarning yozilishi |
