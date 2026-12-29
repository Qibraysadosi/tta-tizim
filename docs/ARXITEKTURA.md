# Arxitektura — TTA nazorat paneli

Bu hujjat dasturchi uchun: tizim qanday bo'laklardan iborat, ma'lumot qaysi yo'ldan o'tadi, qaysi qoida qaysi faylda turadi. Talablar manbasi — [TZ.md](../TZ.md), qabul qilingan qarorlar — [QARORLAR.md](../QARORLAR.md).

## 1. Bir qarashda

```text
 Fayllar (qo'lda yuklanadi)            Kelajakda botlar
 Telegram JSON · XLSX · CSV            POST /api/ingest/*
          │                                   │
          ▼                                   ▼
 ┌─────────────────────────  Backend (FastAPI)  ─────────────────────────┐
 │ importers ──► normalize ──► baza jadvallari ──► leads_state, dublikat │
 │                                   │                                   │
 │                                   ├──► matching (Q1–Q3) ──► matches   │
 │                                   └──► metrics ──► kpi_daily          │
 │ api/routes ◄── metrics, matching, exports (Excel, PDF, Word)          │
 └───────────────────────────────────┬───────────────────────────────────┘
                                     ▼
                    Frontend (React): brauzer yoki Telegram Mini App
```

Bitta Docker image: backend tayyor frontend fayllarini ham o'zi tarqatadi. Yonida faqat PostgreSQL turadi. Tashqi bulut xizmati, navbat serveri yoki kesh serveri yo'q.

## 2. Tamoyillar

1. **Faqat ko'rish.** Tashqi tizimga (Telegram, Google, Meta, vaucher tizimi) so'rov yuboradigan kod yo'q. Panel faqat o'z bazasiga yozadi: import, sozlamalar, foydalanuvchilar, audit.
2. **Bitta qoida — bitta joy.** Solishtirish qoidalari faqat `services/matching`, ko'rsatkich formulalari faqat `services/metrics`. API va eksportlar hisoblamaydi, tayyor natijani oladi.
3. **Xom ma'lumot saqlanadi.** Kartochka matni, xom ism, xom telefon o'zgarmaydi; tozalangan qiymatlar yonida alohida turadi va istalgan payt qayta hisoblanadi.
4. **Qayta yuklash xavfsiz.** Har qatorning barqaror kaliti bor (`external_id` yoki `row_key`): bir faylni ikki marta yuklash dublikat yaratmaydi.
5. **Vaqt.** Bazada UTC, kunlar bo'yicha guruhlash va ko'rsatish — Toshkent vaqtida (`core/clock.py`). Shu sabab `leads.received_day` kabi tayyor «mahalliy kun» ustunlari bor.
6. **Ruxsat backend'da.** Interfeys tugmani yashirishi mumkin, lekin tekshiruv har doim API da.
7. **Kam ma'lumot.** Pasport, JShShIR kabi ustunlar importda umuman o'qilmaydi; yuklangan fayl importdan keyin o'chiriladi (`KEEP_UPLOADS=false`).

## 3. Papkalar

| Joy | Vazifasi |
|---|---|
| `backend/app/core` | muhit sozlamalari, vaqt, parol va token, ruxsatlar |
| `backend/app/db` | baza ulanishi, migratsiyalar, boshlang'ich lug'atlar |
| `backend/app/models` | jadvallar ([MALUMOT-LUGATI.md](MALUMOT-LUGATI.md)) |
| `backend/app/schemas` | API kirish va chiqish shakllari |
| `backend/app/services/normalize` | telefon, ism, kurs, tuman tozalash — bazasiz, sof funksiyalar |
| `backend/app/services/importers` | besh turdagi fayl importi, ustunlarni moslash |
| `backend/app/services/matching` | lid ↔ vaucher solishtirish |
| `backend/app/services/metrics` | hamma ko'rsatkichlar ([KORSATKICHLAR.md](KORSATKICHLAR.md)) |
| `backend/app/services/exports` | Excel, PDF, Word |
| `backend/app/api/routes` | HTTP yo'llari ([API.md](API.md)) |
| `frontend/src` | sahifalar, komponentlar, API mijozi, `i18n` lug'ati |
| `sintetik` | sintetik ma'lumot generatori va namunaviy fayllar |
| `deploy` | Dockerfile, compose, Caddy namunasi, zaxira skripti |

## 4. Ma'lumot yo'li

1. **Yuklash.** `POST /api/imports` faylni `DATA_DIR/uploads` ga yozadi, xeshini hisoblaydi, turini aniqlaydi va `import_batches` yozuvini ochadi.
2. **Ustunlarni moslash.** Jadval fayllarida sarlavha qatori topiladi. Shu sarlavhali fayl avval yuklangan bo'lsa, saqlangan moslash ishlaydi; aks holda holat `needs_mapping` bo'ladi va interfeysda usta ochiladi.
3. **Import.** Fon vazifasida ishlaydi (alohida jarayon yoki navbat serveri kerak emas). Xato qator importni to'xtatmaydi, hisobotga tushadi.
4. **Qayta hisoblash.** Import tugagach ketma-ket: lid holati va javob vaqti → dublikatlar → solishtirish → `kpi_daily`.
5. **Ko'rsatish.** Sahifalar metrics natijasini oladi. Bitta kesimli grafiklar `kpi_daily` dan, murakkab filtrlar to'g'ridan-to'g'ri `leads` dan hisoblanadi.

## 5. Ichki kelishuvlar (modullar orasidagi shartnoma)

### 5.1. `services/normalize`

`split_phones`, `normalize_phone`, `mask_phone`; `parse_name`, `same_person_key`, `name_similarity`; `DictionaryIndex.find / find_all`. Bazaga murojaat qilmaydi.

### 5.2. `services/dictionaries.py`

`load_dictionaries(db)` — kurs, tuman, manba, operator va muassasa lug'atlarini bazadan bir marta o'qib, qidiruvga tayyor holda beradi. Importlar va kirish API si faqat shundan foydalanadi.

### 5.3. `services/importers`

Har tur bitta modul: `telegram_export`, `sheet`, `voucher`, `attendance`, `ads`. Hammasi `base.py` dagi bitta ko'rinishga amal qiladi:

```python
class Importer(Protocol):
    kind: ImportKind
    def run(self, ctx: ImportContext) -> None: ...
```

`ImportContext` sessiya, fayl yo'li, moslash, lug'atlar, sozlamalar va qator hisoblagichini (`ctx.report`) olib yuradi. Batch hayot sikli (holatlar, xato, fayl o'chirish, qayta hisoblash) — faqat `importers/service.py` da.

### 5.4. `services/leads_state.py` va `services/duplicates.py`

Hodisalar (reaksiya, izoh) o'zgargach lidning `current_status`, `first_response_at`, `responder_id` kabi hosila maydonlarini qayta hisoblaydi va takror arizalarni birinchi lidga bog'laydi.

### 5.5. `services/matching`

`engine.py` — sof funksiyalar (bazasiz), `service.py` — bazadan o'qib, `matches` jadvalini yangilaydi. Qoidalar TZ 4.6-band bo'yicha, parametrlar `matching` sozlamasida.

### 5.6. `services/metrics`

Kirish — `Filters` (davr, kurs, tuman, manba, operator), chiqish — aniq turlangan natijalar. Bo'lib bo'lmaydigan joyda `None` qaytadi, interfeys uni «—» qilib ko'rsatadi.

## 6. Kirish va ruxsatlar

- Brauzer: login va parol → qisqa muddatli access token (xotirada) + `HttpOnly` cookie'dagi refresh token.
- Telegram Mini App: `initData` imzosi tekshiriladi, foydalanuvchi `telegram_id` bo'yicha topiladi. Interfeys Telegram'ning tayyor skriptini yuklamaydi: kerakli bir necha xabarni o'zi yuboradi (`frontend/src/lib/telegram-bridge.ts`), ranglarni `telegram-theme.ts` moslaydi.
- Hisobot fayli Telegram ichida 5 daqiqalik imzolangan havola bilan yuklanadi (`TokenKind.REPORT_LINK`): u yerda brauzerdagi kabi yuklab olib bo'lmaydi.
- Kirish API si: alohida tokenlar (`api_tokens`), bazada faqat xeshi turadi.
- Rollar: `admin`, `rahbar`, `operator` — jadval TZ 4.11-bandda, kodda `core/permissions.py`.

## 7. Baza

Ishchi muhitda PostgreSQL 16, test va lokal ishda SQLite. Shu sabab so'rovlar ORM orqali yoziladi va bazaga xos funksiyalar ishlatilmaydi yoki ikkala variant bilan yoziladi. Migratsiyalar — Alembic (`backend/app/db/migrations/versions`, tartib raqami bilan); test modellar va migratsiyalar bir xilligini, orqaga qaytishini tekshiradi. Birinchi migratsiya (`0001`) endi o'zgartirilmaydi, buni ham test kuzatadi: o'rnatilgan baza uni qayta ishga tushirmaydi. Modellar o'zgarsa, yangi fayl qo'shiladi.

## 8. Tezlik

Talab (TZ 4.14): 200 000 lid bilan asosiy sahifalar 1,5 soniyadan tez ochiladi, 50 000 qatorli Excel importi 60 soniyadan oshmaydi.

**Qanday o'lchanadi.** GitHub → Actions → «Speed» → «Run workflow». Bo'sh PostgreSQL 16 ikki yillik o'ylab topilgan 200 000 lid bilan to'ldiriladi, keyin `backend/scripts/bench.py` (sahifalar) va `backend/scripts/bench_imports.py` (importlar) ishlaydi; 30 kunlik ustun 1,5 soniyadan yoki qayta yuklash 60 soniyadan oshsa, ish qizil bo'ladi. Baza sozlamalari standart. Kod o'zgarsa va tezlikka shubha tug'ilsa, shu ishni qayta ishga tushiring.

**Natija** (2026-12-29, commit `a95dbaa`; GitHub'ning `ubuntu-latest` mashinasi: 4 yadro, 16 GB, AMD EPYC 7763). Sahifa — uning eng sekin so'rovi, millisekund; bitta administrator, filtrsiz:

| Sahifa | 30 kun | 365 kun | 730 kun |
|---|---|---|---|
| Bosh sahifa | 305 | 630 | 517 |
| Lidlar | 36 | 100 | 116 |
| Lid kartochkasi | 20 | 19 | 19 |
| Operatorlar | 77 | 683 | 1 251 |
| Voronka | 191 | 484 | 742 |
| Vaucher solishtirish | 197 | 201 | 294 |
| Guruhlar | 103 | 103 | 103 |
| Tabel | 315 | 397 | 401 |
| Reklama | 127 | 405 | 373 |
| Ma'lumot sifati | 27 | 425 | 536 |

Keyingi o'lchovda (`34b9ad2`, AMD EPYC 9V45) hamma sahifa ikki yillik davrda ham 0,75 soniyadan tez ochildi. To'rt kishi bir vaqtda ochsa, bosh sahifa uch barobar sekinroq (mustaqil ko'rikda 0,3 o'rniga 1,1 soniya).

Import — fayl tanlangandan hamma sahifa yangi raqamni ko'rsatguncha (o'qish, yozish, hamma lidni qayta solishtirish va kunlik jadval). Bir kechada to'rt marta, to'rt xil commit bilan o'lchandi:

| 50 000 qatorli to'liq ro'yxat | Yangi | O'zgargan | O'zgarmagan | Soniya |
|---|---|---|---|---|
| «Kursga yozilganlar» | 8 492 | 24 012 | 17 496 | 14, 14, 18, 24 |
| Vaucher tizimi | 12 501 | 0 | 37 499 | 37, 40, 54, 58 |

Bu — qayta yuklash: qatorlarning ko'pi bazada allaqachon bor. **Birinchi yuklash va davomat sekinroq**, ular 60 soniyadan oshishi mumkin (shu ishning bazani to'ldirish bosqichi, to'rt marta o'lchandi, 200 000 lid bor bazada):

| Birinchi yuklash | Qator | Soniya | 50 000 qatorga (chiziqli hisob) |
|---|---|---|---|
| Vaucher tizimi | 37 499 | 42, 45, 62, 65 | 56–87 |
| Davomat (oyma-oy varaqlar, har kunga ustun) | 69 378–69 872 | 90, 106, 133, 195 | 64–140 |

Vaucher ro'yxati qayta yuklanganda ham chegaraga yaqin: protsessori sekinroq serverda yoki hamma qator o'zgargan bo'lsa, 60 soniyadan oshadi. Import fonda ishlaydi, sahifalar shu payt eski raqamni ko'rsatib turadi. Vaqtning uchdan biridan yarmigacha 200 000 lidni qayta solishtirishga ketadi; lid kamroq bo'lsa, import ham tezroq. 50 000 qatorli davomat — 200 000 lidli bazada taxminan 17 oylik fayl, bir oyligi 3 000 qatorga yaqin.

Bot yuborgan bitta lid ham butun vaucher ro'yxati bilan solishtiriladi: 50 000 fuqaro bilan 1,4–2,2 soniya. Ko'p lid bo'lsa, bot ularni bitta so'rovda yuborsin (API.md).

**Nima tez qiladi:**

- **Kunlik jadval** (`kpi_daily`): grafiklar va kunlik qatorlar tayyor sonlardan o'qiladi. Importdan keyin u bazaning o'zida qayta to'ldiriladi, kirish API sidan keyin esa faqat o'zgargan kunlar.
- **Qoplovchi indekslar**: davr bo'yicha sanoq jadvalning o'ziga bormasdan, indeksdan o'qiladi (`leads`, `lead_events`, `matches`, `attendance`).
- **Bir so'rovda bir marta**: bosh sahifaning plitka, narx va ogohlantirishlari bir xil sonni so'raydi, baza uni bir marta sanaydi.
- **Mediana va 90-persentil** bazaning o'zida hisoblanadi (`app/db/functions.py`), qatorlar Python'ga olinmaydi.
- **Excel** faylning XML matni qatorma-qator o'qiladi; ismlar bir marta tahlil qilinib, eslab qolinadi.
- **Solishtirish**: har lid butun ro'yxat bilan emas, umumiy yozilish shakli bor ismlar bilangina taqqoslanadi (`matching/engine.py`). Bazaga faqat o'zgargan javob yoziladi, har 2 000 tasi bitta so'rov bilan (`app/db/bulk.py`).

## 9. Frontend: sahifa qanday yoziladi

React 18, TypeScript, Tailwind, TanStack Query, Recharts. Boshqa interfeys kutubxonasi yo'q. Hamma umumiy bo'lak yonma-yon ko'rinadigan sahifa — `/dev/ui` (`npm run dev`, keyin <http://localhost:5173/dev/ui>); u ishchi yig'maga kirmaydi.

| `frontend/src` ichida | Nima turadi |
|---|---|
| `pages` | sahifalar; katta sahifaning bo'laklari o'z papkasida (`LeadsPage.tsx` va `leads/`) |
| `components/ui`, `filters`, `charts`, `layout` | umumiy bo'laklar |
| `api` | server bilan yagona aloqa: `client.ts`, `query.ts`; `schema.d.ts` backend'dan yasaladi (`make api-types`) |
| `hooks`, `lib` | sahifalar uchun hook'lar; sof funksiyalar: format, kunlar, filtrlar, saralash |
| `i18n/uz` | hamma matn, har sahifaga bitta fayl |
| `styles/tokens.css` | hamma rang, yorug' va qorong'i mavzu |

### 9.1. Yangi sahifa

1. `components/layout/navigation.ts` ga bitta yozuv qo'shing: manzil, nom, belgi, ruxsat (`anyOf`) va sahifa kodi. Menyu ham, yo'l ham shundan yasaladi. Ichki sahifa (`/lidlar/:id`) `routes.tsx` dagi `DETAILS` ga yoziladi.
2. Matnlarni `i18n/uz/<sahifa>.ts` ga yozing.
3. Sahifaning o'zi:

```tsx
const FIELDS = ["course", "source"] as const;

export default function AdsPage() {
  const { queryString } = useFilters(FIELDS);
  const query = useApiQuery<Schema<"Ads">>(`/api/ads?${queryString}`);
  return (
    <Page title={t("nav.ads")}>
      <FilterBar fields={FIELDS} />
      <StaleBanner kinds={["ads"]} />
      <Card title={t("ads.spend")}>
        <QueryView query={query}>{(ads) => <Spend ads={ads} />}</QueryView>
      </Card>
    </Page>
  );
}
```

Ichki sahifada `<Page backTo="/lidlar">`: «Orqaga» foydalanuvchi kelgan joyga, o'sha qidiruv va filtrlar bilan qaytaradi; havola tashqaridan ochilgan bo'lsa, `backTo` ga olib boradi.

### 9.2. Kelishuvlar

- **Filtrlar manzilda turadi**, shuning uchun havola, qayta yuklash va «orqaga» ularni saqlaydi. `useFilters` va `FilterBar` ga bir xil ro'yxat beriladi: `queryString` ga faqat shu maydonlar tushadi, boshqa sahifada tanlangani manzilda qoladi, lekin raqamni bildirmasdan toraytirmaydi. Davrga bog'liq bo'lmagan sahifa — `hasPeriod={false}`.
- **Sahifaning o'z holati** (qidiruv, varaq raqami, tanlangan ro'yxat) ham manzilda: `usePageParams`. Boshqa sahifaga filtrlar bilan havola — `useFilteredLink`; foydalanuvchiga yopiq bo'lishi mumkin bo'lsa — `useOpenLink`.
- **Ma'lumot** faqat `useApiQuery(yo'l)` bilan o'qiladi, yo'l — kesh kaliti. Filtr o'zgarganda eski javob xira holda turadi, boshqa yozuvga (`/api/leads/2`) o'tganda esa darhol yo'qoladi. Yuklanish, xato va eskirgan javob haqidagi xabarni `QueryView` ko'rsatadi; kartalari o'zida bo'lgan mazmunga — `QueryCards`.
- **Yozish**: `useMutation` va `api.post / patch / delete`; fayl — `uploadForm` va `downloadFile`, hisobot tuzish — `api/reports.ts`. Xato matni — `errorText(error)`. `fetch` to'g'ridan-to'g'ri chaqirilmaydi.
- **Kutish chegarasi**: o'qish 30 soniya, yozish 2 daqiqa, fayl 5 daqiqa; keyin `timeout` xatosi. Aloqa uzilsa yoki server xato qaytarsa, o'qish ikki marta takrorlanadi.
- **Sessiya** bilan sahifa shug'ullanmaydi: token xotirada turadi va o'zi yangilanadi, sessiya tugasa kirish sahifasi ochiladi va keyin shu joyga qaytiladi. Chiqish brauzerning hamma oynalarida amal qiladi va keshni tozalaydi.
- **Ruxsat**: `useCan()("export")` faqat keraksiz tugmani yashiradi, qarorni API qabul qiladi. Operator faqat o'z lidlarini oladi, unda operator filtri yo'q.
- **Matn** kodga yozilmaydi: `t("ads.spend")`, sanoqli ot — `tn("leads.count", 5)`. So'z tartibi ham lug'atda qolsin (`"{previous} {change}"`): rus tili qo'shilganda faqat yangi lug'at kerak bo'ladi.
- **Raqam, pul, sana** — `lib/format.ts`. `null` («hisoblab bo'lmaydi») hamma joyda «—», hech qachon 0 emas. `formatMoney` API yuborgan matnni ham oladi. Kunlar — Toshkent bo'yicha (`lib/dates.ts`), «bugun» — `useToday()`: ochiq qolgan sahifa yarim tundan keyin yangi kunga o'tadi.
- **Grafiklar**: vaqt bo'yicha — `LineTrend`, tarkibi bilan — `StackedBars`, nomlarni taqqoslash — `HorizontalBars`, bosqichlar — `FunnelChart`, qo'ng'iroq natijalari — `StatusStrip`, chegaraga nisbatan — `Meter`. `null` — uzilish. 45 kundan uzun davrda ustunlar 7 kunlik, keyin oylik yig'indi bo'ladi; o'rtacha va ulushlarni qo'shib bo'lmaydi, ularga `isSummable={false}`. Chiziqli grafik bir-ikki kun uchun kichik jadvalga aylanadi. Holat ranglari — `STATUS_MARK`.
- **Jadval** — `DataTable`: kompyuterda jadval, telefonda qator ostma-ost bloklar; ustunning telefondagi joyi `phone` bilan beriladi. Ismlar o'zbek alifbosi tartibida (`lib/sorting.ts`).
- **Plitka** — `StatTile`. Kimdir harakat qilishi kerak bo'lgan raqam: `tone="attention"` — allaqachon yomon (qizil), `tone="warning"` — hali tuzatsa bo'ladi; nol bo'lsa — oddiy.
- **Rang** faqat tokenlardan (`text-ink-2`, `bg-accent-soft`) va faqat ma'no uchun; yonida so'z yoki belgi turadi. Matn 4,5:1, grafik belgilar 3:1 — `tokens.test.ts` tekshiradi.
- **Telefon birinchi**: 360 px kenglikda yon tomonga surilish yo'q, bosiladigan joy kamida 44 px. Kompyuter ko'rinishi `lg:` (1024 px) dan boshlanadi.

### 9.3. Testlar

| Buyruq (`frontend` ichida) | Nima tekshiradi |
|---|---|
| `npm test` | funksiyalar va komponentlar. `renderApp(<X />, { at, role, data })` — router, foydalanuvchi va tayyor API javoblari bilan; `showWideLayout()` — kompyuter ko'rinishi |
| `npm run e2e:shell` | kirish, menyu, filtrlar, mavzu, sessiya — soxta API bilan, Chrome'da |
| `npm run e2e` | sahifalar haqiqiy server va sintetik ma'lumot bilan ([e2e/README.md](../frontend/e2e/README.md)) |
| `npm run e2e:telegram` | Mini App: kirish, fayllar, «orqaga», mavzu; Telegram o'rnida soxta dastur |
| `npm run lint`, `npm run typecheck` | kod uslubi va turlar |
