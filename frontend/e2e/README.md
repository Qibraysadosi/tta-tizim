# Brauzer testlari

Uch xil ishga tushirish bor. Hammasi kompyuterdagi Google Chrome'da, telefon va kompyuter o'lchamida ishlaydi.

| Buyruq | Nima qiladi | Nima kerak |
|---|---|---|
| `npm run e2e:shell` | Panel qobig'ini tekshiradi: kirish, menyu, rollar, filtrlar, mavzu, sessiya | hech narsa: API brauzer ichida soxta javoblar bilan almashtiriladi, ilovani testning o'zi yig'adi va ochadi |
| `npm run e2e:shots` | `docs/skrinshotlar/` uchun rasmlar oladi (`*.shots.ts` fayllari) | hech narsa: xuddi shunday |
| `npm run e2e` | Butun tizimni tekshiradi (`*.spec.ts` fayllari) | sintetik ma'lumotli ishlab turgan server: avval `make demo`, so'ng server. Manzili `E2E_BASE_URL` da, sukut bo'yicha `http://127.0.0.1:8000` |

## Yangi test yozish

- Soxta API: `support/mock-api.ts`. Yangi yo'l kerak bo'lsa, javobini shu fayldagi `answer()` ga qo'shing. Ismlar faqat o'ylab topilgan bo'lsin.
- Rasm: `support/screenshot.ts` dagi `saveScreenshot(page, "03-lidlar")`. Nom boshidagi raqam TZ 4.8-banddagi sahifa raqami; `00` qobiqning o'zi. `-telefon` yoki `-kompyuter` qo'shimchasi avtomatik qo'yiladi.
- `/api/` so'rovlarini ushlashda yo'lni to'liq tekshiring (`pathname.startsWith("/api/")`): `**/api/**` andozasi `src/api/` dagi modullarni ham ushlab qoladi.
