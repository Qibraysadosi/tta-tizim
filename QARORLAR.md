# QARORLAR — TTA nazorat paneli

Har bir qaror: sana, nima, kim qaror qildi (egasi yoki taxmin), nega. Yangi qaror pastga qo'shiladi.

1. **2026-12-22 · egasi.** Tizim — faqat nazorat paneli: mavjud Telegram kanali, Google Sheets jadvali va botlar o'z o'rnida qoladi; panel faqat hisobot va tahlil ko'rsatadi, tashqi tizimlarga yozmaydi.
2. **2026-12-22 · taxmin.** Texnologiyalar egasining OnlineKurs loyihasi bilan bir xil: FastAPI + SQLAlchemy + PostgreSQL, React + TypeScript + Vite + Tailwind, Docker + Caddy.
3. **2026-12-22 · egasi.** Solishtirish qoidalari (Q1–Q3) egasining qoidalari; natija — oddiy bitta jadval (bor / yo'q).
4. **2026-12-22 · taxmin.** Chegara sanalari (2026-08-01 va 2026-07-15) — shu kunning o'zi ham kiradi (≥).
5. **2026-12-22 · taxmin.** Q3 qoidasi faqat Q1 ishlamagan hollarda, ism bo'yicha qo'llanadi; sozlamada o'chirib-yoqiladi.
6. **2026-12-22 · taxmin.** Q1 (to'liq ism mosligi) uchun sana cheklovi yo'q; 2026-08-01 chegarasi faqat ismi to'liq bo'lmagan lidlarga tegishli.
7. **2026-12-22 · taxmin.** Sukut bo'yicha faqat TTA ga tegishli fuqarolar nomzod; «hamma muassasalar» sozlamada yoqiladi.
8. **2026-12-22 · taxmin.** Reaksiyani kim qo'ygani eksportda bo'lmasa, operator shu lid ostidagi eng yaqin izoh muallifidan olinadi; bo'lmasa «noma'lum».
9. **2026-12-22 · taxmin.** Ish vaqti: dushanba–shanba, 09:00–18:00 (Toshkent); qarovsiz lid chegarasi 3 ish soati. Sozlamada o'zgartiriladi.
10. **2026-12-22 · taxmin.** Kod, commit va izohlar ingliz tilida; interfeys va hujjatlar o'zbek tilida (lotin).
11. **2026-12-22 · egasi.** Repo hozircha ochiq (public). Real ma'lumot va sirlar repoga tushmaydi — faqat sintetik ma'lumot.
12. **2026-12-22 · taxmin.** Q2(b) dagi «shu ismli fuqaro yagona» sharti 2026-08-01 dan keyin qo'shilgan fuqarolar orasida tekshiriladi.
13. **2026-12-22 · taxmin.** TZ jadvallariga ikkita yordamchi jadval qo'shildi: `import_mappings` (ustunlarni moslash ustasining eslab qolgan javoblari) va `report_files` (Hisobotlar sahifasidagi oldingi hisobotlar ro'yxati). Muqobili — `settings` ichida saqlash edi, lekin tarix va qidiruv noqulay bo'lardi.
14. **2026-12-22 · taxmin.** Fon ishlari (import, qayta hisoblash) ilovaning o'zida bajariladi; navbat serveri (Redis, Celery) yo'q. Sabab: bitta markaz uchun yuk kichik, o'rnatish va kuzatish ancha oson. Server o'chib qolsa, chala import «uzildi» deb belgilanadi va fayl qayta yuklanadi.
15. **2026-12-22 · taxmin.** PDF uchun reportlab tanlandi (WeasyPrint emas): tizim kutubxonalari kerak emas, Docker image kichik bo'ladi.
16. **2026-12-22 · taxmin.** Frontend: Tailwind CSS 3 va TypeScript 5.9 — eskiroq telefonlardagi brauzerlar bilan moslik va lint vositalari qo'llab-quvvatlashi uchun.
17. **2026-12-22 · taxmin.** «17 yoshdan katta» sharti 17 yoshning o'zini ham o'z ichiga oladi (TZ A-ilovasida «mos emas» deb faqat 17 dan kichik ko'rsatilgan). Chegara sozlamada.
18. **2026-12-22 · taxmin.** Q3 qoidasi TZ 4.6 dagidek ishlaydi: Q1 topmagan to'liq ismli lidga ham familiyasiz, ism bo'yicha qo'llanadi. Bunda familiya boshqa bo'lgani uchun natija yonida doim «tekshirib ko'ring» belgisi turadi. Sozlamada «faqat ismi to'liq bo'lmagan lidlarga» holatiga o'tkazsa bo'ladi. Muqobili — Q3 ni to'liq ismli lidlarga umuman qo'llamaslik edi; bu egasining qoidasini toraytirgan bo'lardi (SAVOLLAR 3).
19. **2026-12-22 · taxmin.** Parser taniy olmagan kartochkalar «tanilmadi» ro'yxatiga tushadi va «Ma'lumot sifati» da ko'rinadi, lekin lidlar soniga qo'shilmaydi: ular reklama yoki oddiy xabar bo'lishi mumkin.
20. **2026-12-22 · taxmin.** Operator ko'rsatkichlari hodisa (reaksiya, izoh) kuni bo'yicha, qolgan ko'rsatkichlar lid kelgan kun bo'yicha hisoblanadi. Operatorning «natijasi» — uning o'zi o'sha lidga qo'ygan oxirgi holat.
21. **2026-12-22 · taxmin.** Voronkada bosqich soni — shu bosqichga **yoki undan keyingisiga** yetgan lidlar. Masalan, vaucher tizimida bor odamga «keladi» qo'yilmagan bo'lsa ham, u «keladi» bosqichidan o'tgan sanaladi. Shunda konversiya 100% dan oshmaydi; bosqichning o'z soni ham yonida ko'rsatiladi.
22. **2026-12-22 · taxmin.** Eksportda reaksiya vaqti bo'lmasa, u javob vaqti hisobiga kirmaydi; bir lidda bir nechta reaksiya bo'lsa, joriy holat tartib bilan tanlanadi: keladi → rad etdi → o'ylayapti → raqam yo'q → ko'tarmadi (sozlamada o'zgartiriladi).
23. **2026-12-22 · taxmin.** «Hisobotda sanalmaydi» deb belgilangan operator (masalan, rahbarning o'zi yoki yordamchi bot) harakatlari hech bir ko'rsatkichga kirmaydi.
24. **2026-12-22 · taxmin.** Qarovsiz lidlar «hozir»ga emas, bazadagi eng so'nggi ma'lumot vaqtiga nisbatan hisoblanadi: eksport kechagi bo'lsa, undan keyingi soatlar lidni qarovsiz qilib ko'rsatmaydi. Sahifada qaysi vaqt holati ekani yoziladi.
25. **2026-12-22 · taxmin.** Pasport, JShShIR kabi ustunlar importda umuman o'qilmaydi; yuklangan fayl import tugagach serverdan o'chiriladi (`KEEP_UPLOADS=false`).
26. **2026-12-22 · taxmin.** Reklama sarfi tuman yoki operator bo'yicha bo'linmaydi (reklama faylida bunday ma'lumot yo'q) — bunday filtrda narx ko'rsatkichlari «—» bo'ladi. Kurs bo'yicha sarf kampaniya nomidan aniqlanadi. Har xil valyutalar qo'shilmaydi.
27. **2026-12-22 · taxmin.** Telefon faqat to'liq yozilgan bo'lsa qabul qilinadi: raqami yetishmaydigani (`90 12 34`) noto'g'ri deb belgilanadi va solishtirishda ishlatilmaydi. Lid kartochkasidagi 998 bilan boshlanmagan 14 xonali raqam telefon deb olinmaydi, chunki u JShShIR bo'lishi mumkin.
28. **2026-12-22 · taxmin.** «Muhammad Ali» kabi qo'sh ism familiya hisoblanmaydi — bunday lid «ismi to'liq emas» sanaladi. O'xshash, lekin har xil bo'lgan 26 juft ism (Hasan va Husan, Akrom va Ikrom, Jamol va Jamil va h.k.) hech qachon imlo xatosi deb qaralmaydi.
29. **2026-12-22 · taxmin.** Ism-familiya aynan mos, lekin otasining ismi boshqa bo'lsa — topiladi, yonida «tekshirib ko'ring» belgisi turadi. Ism-familiyada xato ham bo'lsa, otasining ismi ham boshqa bo'lsa — boshqa odam. Ruscha talaffuz bo'yicha yozilgani (Qurbonov — Kurbanov) ham belgi bilan topiladi; kirillcha yozilgani (Каримова — Karimova) belgisiz, to'liq mos sanaladi.
30. **2026-12-22 · taxmin.** Lidlar jadvali CSV ko'rinishida yuklansa, faqat avval CSV dan kelgan qatorlarni almashtiradi, Excel fayldagi qatorlarga tegmaydi. Ism yoki kurs ustuni yo'q varaq o'qilmaydi va import natijasida nomi bilan ko'rsatiladi.
31. **2026-12-22 · taxmin.** Kunlik grafikda operator filtri qo'yilsa, lid o'zi kelgan kunda sanaladi; operatorning o'z ko'rsatkichlari esa u ishlagan kun bo'yicha (20-qaror).
32. **2026-12-22 · taxmin.** Butun akkaunt eksporti yuklansa, panel faqat lid kartochkalari ko'p bo'lgan kanal va guruhlarni o'qiydi, shaxsiy yozishmalarga qaramaydi. Bitta shaxsiy suhbat eksporti rad etiladi.
33. **2026-12-22 · taxmin.** Lid kartochkasidagi so'zlar (Ism, F.I.Sh., Telefon raqami …) sozlamada turadi: yangi bot boshqa so'z ishlatsa, dasturchisiz qo'shiladi.
34. **2026-12-22 · taxmin.** Docker image bitta: ichida backend ham, tayyor interfeys ham bor; 1 GB xotirali server uchun mo'ljallangan. Baza faqat ichki tarmoqda, tashqariga faqat Caddy ochiq.
35. **2026-12-22 · taxmin.** Davomati umuman yuklanmagan guruh haqida panel hech narsa demaydi («—»): 0 soat deb olinsa, eski guruhlarning hamma o'quvchisi «imtihonga qo'yilmaydi» bo'lib chiqardi.
36. **2026-12-22 · taxmin.** Bosh sahifadagi «imtihonga qo'yilmaydi» soni va o'quvchilar haqidagi ogohlantirishlar faqat oxirgi 30 kunda darsi bo'lgan guruhlar bo'yicha (sozlamada o'zgaradi). Aks holda bu son yildan-yilga faqat o'sib borardi. Eski guruhlar «Guruhlar» sahifasida to'liq turadi.
37. **2026-12-22 · taxmin.** Bitta lid, «keladi» va vaucher narxi faqat reklama fayli qamragan kunlardagi lidlar bo'yicha hisoblanadi; hisob qaysi kunlar bo'yicha ekani yonida yoziladi. Kursi tanilmagan lidlar uchun narx hisoblanmaydi.
38. **2026-12-22 · taxmin.** Tabelda 0 — dars bo'lgan, o'quvchi kelmagan; bo'sh katak — dars bo'lmagan. Shanba va yakshanba dam olish kuni deb kulrang chiqadi. Vaucher tizimida ikki ariza bilan turgan odam ikki qatorda chiqadi.
39. **2026-12-22 · taxmin.** Kunlik PDF telefon ekraniga moslangan: kengligi tor, balandligi mazmuniga qarab, doim bitta bet. Tugamagan kun hisobotda belgilanadi va oldingi kun bilan foizda solishtirilmaydi. Tugamagan hafta va oy bugun bilan tugaydi.
40. **2026-12-22 · taxmin.** Hisobot fayllari butun markazni qamraydi, shuning uchun ularni faqat administrator va rahbar oladi. Solishtirish jadvali ko'pi bilan 50 000 qator. Fayllar administrator o'chirmaguncha saqlanadi (SAVOLLAR 12).
41. **2026-12-22 · taxmin.** Telefonlarni to'liq ko'rish huquqi yo'q odam raqamning bir qismi bo'yicha qidira olmaydi: aks holda yashirilgan raqamlarni birma-bir topib olsa bo'lardi. To'liq raqam bo'yicha qidirish ishlaydi.
42. **2026-12-22 · taxmin.** Operator tanlangan filtrda «ishlov berilgan ulush» va «qarovsiz lidlar» ko'rsatilmaydi (ular doim 100% va 0 chiqardi); o'rniga operatorning o'z ishi ko'rsatiladi.
43. **2026-12-22 · taxmin.** Vaucher ro'yxati, jadval yoki davomat faylida bazadagilarning beshdan biridan ko'pi yo'q bo'lsa, panel ularni o'zicha hisobdan chiqarmaydi: import to'xtab, «bu to'liq ro'yxatmi?» deb so'raydi.
44. **2026-12-22 · taxmin.** Reklama fayli kunlarga bo'linmagan bo'lsa (bitta qator butun davrniki), panel uni qaytaradi va sarfni kunlarga o'zicha taqsimlamaydi. Muqobili — teng bo'lib yozish edi, lekin bu o'ylab topilgan raqam bo'lardi.
45. **2026-12-22 · taxmin.** Reklamaning bir kuni avval kampaniya, keyin e'lonlar bo'yicha yuklansa, yangisi eskisining o'rnini oladi: aks holda pul ikki marta sanalardi. Bir xil kesimda esa faqat yangilanadi va qo'shiladi.
46. **2026-12-22 · taxmin.** Reklama faylidagi «Results» soni faqat natija turi lid bo'lsa (yoki turi umuman yozilmagan bo'lsa) lid deb olinadi. `12/05/2026` kabi sanani panel taxmin qilmaydi, qator xato sanaladi.
47. **2026-12-22 · taxmin.** Kirish API si: bir xil ID bilan kelgan yozuv o'zgarmagan bo'lsa «takror», o'zgargan bo'lsa yangilanadi. Odam xato yozgani uchun (telefon, yosh, kurs) lid rad etilmaydi; bot xatosi (mintaqasiz vaqt, noto'g'ri tur) rad etiladi. Bitta xato yozuv qolganlarini to'xtatmaydi.
48. **2026-12-22 · taxmin.** Kirish API si bitta so'rovda 200 tagacha yozuv va 1 MB qabul qiladi. So'rovlar importlar bilan bitta navbatda turadi: 20 soniyada navbat kelmasa, «band» javobi qaytadi va hech narsa saqlanmaydi.
49. **2026-12-22 · taxmin.** Audit jurnaliga API tokenni yaratish va bekor qilish yoziladi, botdan kelgan har bir lid emas: aks holda jurnal kuniga yuzlab bir xil qatorga to'lib ketardi.
50. **2026-12-22 · taxmin.** Zaxiradan tiklash hozirgi baza ustiga yozilmaydi: nusxa yangi bazaga o'qiladi, tekshiriladi va keyin o'rin almashadi. Tiklashdan oldin hozirgi holatdan ham nusxa olinadi.
