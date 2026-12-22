# Brauzer testlari

To'rt xil ishga tushirish bor. Hammasi kompyuterdagi Google Chrome'da, telefon va kompyuter o'lchamida ishlaydi.

| Buyruq | Nima qiladi | Nima kerak |
|---|---|---|
| `npm run e2e:shell` | Panel qobig'ini tekshiradi: kirish, menyu, rollar, filtrlar, mavzu, sessiya | hech narsa: API brauzer ichida soxta javoblar bilan almashtiriladi, ilovani testning o'zi yig'adi va ochadi |
| `npm run e2e:shots` | `docs/skrinshotlar/` uchun rasmlar oladi (`*.shots.ts` fayllari) | hech narsa: xuddi shunday |
| `npm run e2e` | Sahifalarni haqiqiy server va sintetik ma'lumot bilan tekshiradi (`pages/` papkasi) | `make setup` qilingan bo'lsin. Demo serverni testning o'zi ochadi (`serve.sh`); bazani to'ldirish birinchi safar bir-ikki daqiqa oladi, keyin tayyori ishlatiladi. Ishlab turgan boshqa server bo'lsa, manzilini `E2E_BASE_URL` da bering |
| `npm run e2e:telegram` | Panelni Telegram Mini App sifatida tekshiradi: kirish, bir telefondagi bir nechta odam, fayllar, «orqaga», mavzu, Telegram Web | `npm run e2e` bilan bir xil. Haqiqiy Telegram kerak emas: uning o'rnida `support/telegram.ts`, server o'ylab topilgan bot tokeni bilan ochiladi, internet brauzerga yopiq |

Demo serverni qo'lda ochish: `sh frontend/e2e/serve.sh 8201`. Loginlar: `admin`, `rahbar`, `operator`, parol — `demo-parol-2026`. Hammasi vaqtinchalik papkada turadi, repo va mahalliy baza o'zgarmaydi.

## Yangi test yozish

- Sahifa testi: `pages/<sahifa>.spec.ts`, yordamchilar — `support/demo.ts` (`signIn`, `DemoApi`). Ekrandagi raqamni API javobi bilan solishtiring.
- Soxta API: `support/mock-api.ts`. Yangi yo'l kerak bo'lsa, javobini shu fayldagi `answer()` ga qo'shing. Ismlar faqat o'ylab topilgan bo'lsin.
- Sahifa rasmi: o'sha spec faylida, `E2E_SHOTS=1 npm run e2e` bilan ishga tushganda olinadi. `support/screenshot.ts` dagi `saveScreenshot(page, "03-lidlar")`. Nom boshidagi raqam TZ 4.8-banddagi sahifa raqami; `00` qobiqning o'zi. `-telefon` yoki `-kompyuter` qo'shimchasi avtomatik qo'yiladi.
- `/api/` so'rovlarini ushlashda yo'lni to'liq tekshiring (`pathname.startsWith("/api/")`): `**/api/**` andozasi `src/api/` dagi modullarni ham ushlab qoladi.
