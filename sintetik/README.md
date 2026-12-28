# Sintetik ma'lumot

Bu papka o'ylab topilgan o'quv markazini «quradi»: lidlar, qo'ng'iroqlar, vaucher fuqarolari, guruhlar, davomat, reklama sarfi. Hech bir ism yoki raqam real odamniki emas: ismlar ro'yxatdan tasodifiy yig'iladi, telefonlar mavjud bo'lmagan `+998 00 …` diapazonidan.

- `people.py` — odamlar, ism va telefonning har xil yozilishi
- `catalog.py` — kurslar, tumanlar, operatorlar, izohlar va ularning erkin yozilish variantlari
- `world.py` — 6 oylik hayot simulyatsiyasi (bitta urug' va sana har doim bir xil natija beradi)
- `files.py` — shu hayotni haqiqiy eksport fayllari ko'rinishida yozadi: Telegram JSON (kanal va guruh), «Kursga yozilganlar», vaucher ro'yxati, davomat, reklama CSV
- `namunalar/` — kichik tayyor fayllar (120 lid, 60 kun): panelning «Import» sahifasida sinab ko'rish uchun. Qayta yaratish: repo ildizida `python -m sintetik`

Hammasini bazaga yuklash: repo ildizida `make demo`. Demo bugungi kun va hozirgi soat bilan tugaydi: hali bo'lmagan qo'ng'iroq unda yo'q.

## Ataylab qilingan xatolar

Real fayllar toza bo'lmaydi, shuning uchun demo va namunalarda xatolar ham bor (`WorldConfig.has_mistakes`). Ular «Tanilmagan» va «Muammoli qatorlar» ro'yxatlarida ko'rinadi, importni to'xtatmaydi. Sonini `backend/tests/test_synthetic_world.py` aniq tekshiradi.

| Fayl | Xato |
|---|---|
| Telegram | har 100 postdan bittasini panel o'qiy olmaydi: faqat sarlavha, telefon aralash erkin gap yoki botning xato xabari |
| «Kursga yozilganlar» | 3 qatorda ism ham, telefon ham yo'q; 1% telefonda ikki raqam yetishmaydi; 2 kishi ikki marta yozilgan |
| Vaucher ro'yxati | 1 qatorda ism yo'q, 4 qatorda sana `31.02.2026`, 1 ariza ikki marta |
| Davomat | har oy varag'ida bitta katakda soat o'rnida «?» yoki «касал» |
| Reklama | tepada jami qatori; kampaniyasi yo'q, sarfi yo'q va sanasi `12/05/2026` bo'lgan bittadan qator |

Bundan tashqari har doim: telefonning 9 xil yozilishi va 2,5% xatosi, lotin va kirill, faqat ismli lidlar (30%), takror arizalar (8%), lug'atda yo'q kurs va tumanlar, lidga aloqasi yo'q postlar.
