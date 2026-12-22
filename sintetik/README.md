# Sintetik ma'lumot

Bu papka o'ylab topilgan o'quv markazini «quradi»: lidlar, qo'ng'iroqlar, vaucher fuqarolari, guruhlar, davomat, reklama sarfi. Hech bir ism yoki raqam real odamniki emas: ismlar ro'yxatdan tasodifiy yig'iladi, telefonlar mavjud bo'lmagan `+998 00 …` diapazonidan.

- `people.py` — odamlar, ism va telefonning har xil yozilishi
- `catalog.py` — kurslar, tumanlar, operatorlar, izohlar va ularning erkin yozilish variantlari
- `world.py` — 6 oylik hayot simulyatsiyasi (bitta urug' va sana har doim bir xil natija beradi)
- `files.py` — shu hayotni haqiqiy eksport fayllari ko'rinishida yozadi: Telegram JSON (kanal va guruh), «Kursga yozilganlar», vaucher ro'yxati, davomat, reklama CSV
- `namunalar/` — kichik tayyor fayllar (120 lid, 60 kun): panelning «Import» sahifasida sinab ko'rish uchun. Qayta yaratish: repo ildizida `python -m sintetik`

Hammasini bazaga yuklash: repo ildizida `make demo`.
