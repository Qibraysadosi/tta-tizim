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
- Telegram Mini App: `initData` imzosi tekshiriladi, foydalanuvchi `telegram_id` bo'yicha topiladi.
- Kirish API si: alohida tokenlar (`api_tokens`), bazada faqat xeshi turadi.
- Rollar: `admin`, `rahbar`, `operator` — jadval TZ 4.11-bandda, kodda `core/permissions.py`.

## 7. Baza

Ishchi muhitda PostgreSQL 16, test va lokal ishda SQLite. Shu sabab so'rovlar ORM orqali yoziladi va bazaga xos funksiyalar ishlatilmaydi yoki ikkala variant bilan yoziladi. Migratsiyalar — Alembic (`backend/app/db/migrations/versions`, tartib raqami bilan); test modellar va migratsiyalar bir xilligini, orqaga qaytishini tekshiradi.

## 8. Tezlik

O'lchovlar P20 ish paketida to'ldiriladi (TZ 4.14).
